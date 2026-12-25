#include <SKSE/Impl/PCH.h>
#include <RE/A/Actor.h>
#include <RE/B/BShkbAnimationGraph.h>
#include <RE/H/hkbBehaviorGraph.h>
#include <RE/H/hkbBehaviorGraphData.h>
#include <RE/H/hkbClipGenerator.h>
#include <RE/H/hkbGeneratorOutput.h>
#include <RE/N/NiNode.h>
#include <imgui.h>
#include <fstream>
#include "animation.h"
#include "reload.h"
#include "sets.h"
#include "desktop.h"
#include "capture_gate.h"

namespace reload {
namespace {
    using namespace std;
    using Output = RE::hkbGeneratorOutput;
    using Clip = RE::hkbClipGenerator;
    using Update = void (*)(Clip*,const RE::hkbContext*,float);
    Update update;
    using Generate = void (*)(RE::hkbClipGenerator*, const RE::hkbContext*, const Output**, Output*, float);
    using Partial = void (*)(const void*,float,uint32_t,void*,uint32_t,float*,void*);
    Generate generate;
    Partial spline, interleaved;
    uintptr_t splineTable, rawTable, bindingTable, controlTable, graphTable, nodeTable, motionTable;
    struct Spec {
        uint32_t clip, binding, file[3], tracks, floats, mapped, floatMapped, blend, marker, owners;
        float duration;
        char skeleton[128], bone[128], asset[256], watch[256];
    } spec;
    static_assert(sizeof(Spec)==820);
    vector<int16_t> mapping, floatMapping;
    Capture* capture;
    uint32_t* counter;
    atomic_uint32_t target;
    atomic_bool enabled, bypass;
    atomic_uint32_t sampled;
    uint32_t firstTag;
    char rejection[160]{};

    template<class T> T field(const void* p,size_t offset=0)
    {
        T value;
        memcpy(&value,static_cast<const byte*>(p)+offset,sizeof(value));
        return value;
    }

    // Non-owning Havok views. With +08 zero, Add/RemoveReference are no-ops.
    struct Array { const void* data; uint32_t count, capacity; };
    struct Interleaved {
        uintptr_t table;
        uint64_t header;
        uint32_t type;
        float duration;
        uint32_t bones, floats;
        const void* motion;
        Array annotations, poses, slots;
    };
    static_assert(offsetof(Interleaved,poses)==0x38 && sizeof(Interleaved)==0x58);
    struct alignas(16) Motion {
        uintptr_t table;
        uint64_t header;
        float axes[8], duration;
        uint32_t pad;
        Array samples;
    };
    static_assert(offsetof(Motion,samples)==0x38 && sizeof(Motion)==0x50);
    struct alignas(16) Quad { float v[4]; };
    struct Revision {
        uint32_t serial;
        bool overridePose;
        Payload meta;
        vector<Quad> storage;
        Motion motion;
        Interleaved animation;
        bool needsUpdate() const {
            return overridePose && (meta.changes || meta.motion || meta.duration!=spec.duration);
        }
    };
    atomic<shared_ptr<const Revision>> published;
    struct Scope {
        const void* animation;
        const Revision* edit;
        bool applied;
        float generated, time, rootZ;
        uint32_t partial;
    };
    thread_local Scope* scope;

    void sample(const void* anim,float time,uint32_t n,void* out,uint32_t floats,float* values,void* cache)
    {
        auto s = scope;
        auto original = field<uintptr_t>(anim)==rawTable ? interleaved : spline;
        if (!s || s->animation!=anim || !out || !n || n>spec.tracks || floats>spec.floats ||
            (floats && !values) || !(time>=0 && time<=spec.duration))
            return original(anim,time,n,out,floats,values,cache);
        s->partial = n;
        s->time = time;
        if (s->edit && s->edit->overridePose) {
            const auto& view = s->edit->animation;
            s->time = min(view.duration,time*(view.duration/spec.duration));
            interleaved(&view,s->time,n,out,floats,values,nullptr);
            s->applied = true;
        } else original(anim,time,n,out,floats,values,cache);
        if (spec.marker<n) s->generated = field<float>(out,48*spec.marker+8);
        s->rootZ = field<float>(out,8);
    }

    float sceneZ(const RE::BShkbAnimationGraph& graph)
    {
        const auto& nodes = graph.boneNodes;
        if (nodes.data() && nodes.size()<=1024 && nodes.size()<=nodes.capacity()) {
            for (auto& entry : nodes) {
                auto p = entry.node;
                if (p && field<uintptr_t>(p)==nodeTable && p->name.c_str() && !strcmp(p->name.c_str(),spec.bone))
                    return p->local.translate.z;
            }
        }
        return 0;
    }

    const RE::BShkbAnimationGraph* owner(const RE::hkbContext* context)
    {
        if (!context || !context->character) return nullptr;
        const auto graph = context->character->behaviorGraph.get();
        if (!graph) return nullptr;
        auto w = reinterpret_cast<const RE::BShkbAnimationGraph*>(graph->userData);
        if (!w || field<uintptr_t>(w)!=graphTable || &w->characterInstance!=context->character ||
            w->behaviorGraph!=graph || !w->holder || !w->projectName.c_str() ||
            strcmp(w->projectName.c_str(),animation::editor.project)) return nullptr;
        auto table = field<const void*>(w,0x200);
        if (!table || field<uint32_t>(table,0x50)<=spec.binding) return nullptr;
        const auto entries = field<const byte*>(table,0x40);
        return entries && !memcmp(entries+spec.binding*32,spec.file,sizeof(spec.file)) ? w : nullptr;
    }

    const void* original(const RE::hkbClipGenerator& clip)
    {
        auto c = clip.animationControl.get();
        if (!c || field<uintptr_t>(c)!=controlTable || clip.mapperData) return nullptr;
        auto b = c->binding;
        auto matches = [](const auto& live, const auto& expected) {
            return live.size()==expected.size() && (expected.empty() ||
                (live.data() && equal(expected.begin(),expected.end(),live.data())));
        };
        if (!b || field<uintptr_t>(b)!=bindingTable || !matches(b->transformTrackToBoneIndices,mapping) ||
            !matches(b->floatTrackToFloatSlotIndices,floatMapping) || field<uint8_t>(b,0x40)!=spec.blend ||
            !b->originalSkeletonName.data() || strcmp(b->originalSkeletonName.data(),spec.skeleton)) return nullptr;
        auto a = b->animation.get();
        if (!a || (field<uintptr_t>(a)!=splineTable && field<uintptr_t>(a)!=rawTable) ||
            a->duration!=spec.duration || a->numberOfTransformTracks!=int(spec.tracks) ||
            a->numberOfFloatTracks!=int(spec.floats)) return nullptr;
        return a;
    }

    struct Trigger { float time; byte rest[28]; };
    struct TriggerView { uintptr_t table, header; Array list; };
    struct Binding { alignas(16) byte bytes[0x48]; };

    bool retime(const Clip& clip,const RE::hkbContext& context,const Payload& meta,
                TriggerView& view,Trigger* items)
    {
        auto source = clip.triggers.get();
        if (!source || !context.behavior || !context.behavior->data) return false;
        const auto strings = context.behavior->data->stringData.get();
        const auto& list = source->triggers;
        if (!strings || !strings->eventNames.data() || !list.data() || list.size()<=0 || list.size()>256) return false;
        memcpy(items,list.data(),list.size()*sizeof(Trigger));
        for (unsigned j=0;j<meta.changes;++j) {
            const auto& event = meta.events[j];
            unsigned matches = 0;
            for (unsigned i=0;i<list.size();++i) {
                const auto& t = list[i];
                const unsigned id = t.event.id;
                if (!t.isAnnotation || t.relativeToEndOfClip || abs(t.localTime-event.oldTime)>.00001f ||
                    id>=strings->eventNames.size()) continue;
                auto name = strings->eventNames[id].data();
                if (!name || strcmp(name,event.name)) continue;
                items[i].time = event.time;
                ++matches;
            }
            if (matches!=1) return false;
        }
        view = {field<uintptr_t>(source),0,{items,uint32_t(list.size()),0x80000000u|list.size()}};
        return true;
    }

    void advance(Clip* clip,const RE::hkbContext* context,float dt)
    {
        desktop::CaptureGate gate;
        if (!gate) return update(clip,context,dt);
        const auto w = enabled && !bypass && clip->animationBindingIndex==spec.binding ? owner(context) : nullptr;
        const auto edit = w && w->holder->GetFormID()==target ? published.load() : nullptr;
        if (!edit || !edit->needsUpdate() || field<uintptr_t>(clip,0x30)==8 ||
            atomic_ref(capture->failed).load()==edit->serial)
            return update(clip,context,dt);
        auto anim = original(*clip);
        Trigger items[256];
        TriggerView view{};
        const auto& meta = edit->meta;
        if (!anim || (meta.motion && (clip->flags&32)) || (meta.changes && !retime(*clip,*context,meta,view,items)) ||
            (meta.duration!=spec.duration && (clip->cropStartAmountLocalTime || clip->cropEndAmountLocalTime ||
             clip->enforcedDuration>0 || clip->echos.size()))) {
            atomic_ref(capture->failed).store(edit->serial);
            return update(clip,context,dt);
        }
        // 59253 reads binding through the private control. Only the clone's
        // trigger pointer and control binding are borrowed for this call.
        auto c = clip->animationControl.get();
        const auto binding = c->binding;
        Binding copy;
        memcpy(copy.bytes,binding,sizeof(*binding));
        const auto replacement = &edit->animation;
        memcpy(copy.bytes+0x18,&replacement,sizeof(replacement));
        const auto triggers = clip->triggers.get();
        auto triggerView = &view;
        if (meta.changes) memcpy(&clip->triggers,&triggerView,8);
        c->binding = reinterpret_cast<RE::hkaAnimationBinding*>(copy.bytes);
        const float ratio = meta.duration/spec.duration;
        clip->localTime *= ratio;
        clip->time *= ratio;
        update(clip,context,dt);
        clip->localTime /= ratio;
        clip->time /= ratio;
        c->localTime = clip->localTime;
        c->binding = binding;
        if (meta.changes) memcpy(&clip->triggers,&triggers,8);
        atomic_ref(capture->updated).store(edit->serial);
    }

    // Sample a bounded batch from a validated, live Skyrim spline, never from
    // user-supplied compressed bytes. The node owns the binding for this call.
    void exportSpline(const void* anim)
    {
        auto* state=desktop::state();
        if (!state) return;
        const auto frames=atomic_ref(state->frames).load();
        if (!frames) return;
        static atomic_flag writing;
        if (writing.test_and_set()) return;
        auto progress=atomic_ref(state->filled);
        const auto start=progress.load();
        if (start<frames) {
            const auto poseBytes=size_t(frames)*spec.tracks*48;
            if (field<uintptr_t>(anim)!=splineTable || field<uint32_t>(anim,0x38)!=frames ||
                frames<2 || poseBytes+size_t(frames)*spec.floats*4>capacity) {
                progress.store(UINT32_MAX);
            } else {
                const auto end=min(start+16,frames);
                alignas(16) float floats[128]{};
                for (auto i=start;i<end;++i) {
                    float time=spec.duration*(float(i)/float(frames-1));
                    auto output=capture->bytes+size_t(i)*spec.tracks*48;
                    spline(anim,time,spec.tracks,output,spec.floats,floats,nullptr);
                    memcpy(capture->bytes+poseBytes+size_t(i)*spec.floats*4,floats,spec.floats*4);
                }
                progress.store(end);
            }
        }
        writing.clear();
    }

    void clipPose(RE::hkbClipGenerator* clip,const RE::hkbContext* context,const Output** inputs,
                  Output* output,float offset)
    {
        desktop::CaptureGate gate;
        if (!gate) return generate(clip,context,inputs,output,offset);
        auto w = enabled && offset==0 && clip->animationBindingIndex==spec.binding ? owner(context) : nullptr;
        auto anim = w ? original(*clip) : nullptr;
        const auto actor = w ? w->holder->GetFormID() : 0;
        if (anim && actor && actor==target) exportSpline(anim);
        auto revision = anim && actor && actor==target && !bypass ? published.load() : nullptr;
        if (revision && revision->needsUpdate() && (atomic_ref(capture->updated).load()!=revision->serial ||
            atomic_ref(capture->failed).load()==revision->serial)) revision.reset();
        Scope local{anim,revision.get()};
        auto outer = exchange(scope,anim ? &local : nullptr);
        generate(clip,context,inputs,output,offset);
        scope = outer;
        if (!w || !enabled) return;
        auto i = atomic_ref(capture->count).fetch_add(1);
        if (i>=size(capture->samples)) return;
        auto& row = capture->samples[i];
        row.actor = actor;
        row.draw = atomic_ref(*counter).load();
        row.revision = revision ? revision->serial : 0;
        row.applied = local.applied;
        row.local = clip->localTime;
        row.generated = local.generated;
        row.scene = sceneZ(*w);
        row.binding = clip->animationBindingIndex;
        row.partial = local.partial;
        row.flags = clip->flags;
        row.sampled = local.time;
        row.rootZ = local.rootZ;
        memcpy(row.motion,&clip->extractedMotion.translation,sizeof(row.motion));
        if (local.applied) sampled = row.revision;
        atomic_ref(row.ready).store(1);
    }

    bool prepare(Revision& r)
    {
        const auto& m = r.meta;
        if (m.frames<2 || m.frames>699050 || m.motion>16384 || m.motion==1 ||
            m.changes>size(m.events) || (m.codec!=1 && m.codec!=5) ||
            !(m.duration>=.25f*spec.duration && m.duration<=4*spec.duration)) return false;
        const size_t count = size_t(m.frames)*spec.tracks, floats = size_t(m.frames)*spec.floats;
        const size_t tail = count*3+(floats+3)/4;
        const size_t total = tail+(m.motion ? m.motion+2 : 0);
        if (total>capacity/16) return false;
        for (unsigned i=0;i<m.changes;++i) {
            const auto& e = m.events[i];
            if (!*e.name || e.name[95] || !(e.time>=0 && e.time<=m.duration &&
                e.oldTime>=0 && e.oldTime<=spec.duration)) return false;
        }
        r.storage.resize(total);
        memcpy(r.storage.data(),capture->bytes,total*16);
        for (auto& quad : r.storage)
            for (float v : quad.v) if (!isfinite(v) || abs(v)>100000) return false;
        for (size_t i=0; i<count; ++i) {
            auto q = r.storage[3*i+1].v;
            auto s = r.storage[3*i+2].v;
            const auto norm = q[0]*q[0]+q[1]*q[1]+q[2]*q[2]+q[3]*q[3];
            if (abs(norm-1)>.002f || r.storage[3*i].v[3] || s[3] ||
                abs(s[0])>100 || abs(s[1])>100 || abs(s[2])>100) return false;
        }
        auto array = [&](size_t at,size_t n)->Array {
            return {n ? r.storage.data()+at : nullptr,uint32_t(n),0x80000000u|uint32_t(n)};
        };
        if (m.motion) {
            r.motion = {motionTable,0,{},m.duration,0,array(tail+2,m.motion)};
            memcpy(r.motion.axes,r.storage.data()+tail,32);
        }
        r.animation = {rawTable,0,1,m.duration,spec.tracks,spec.floats,m.motion ? &r.motion : nullptr,
                       {},array(0,count),array(count*3,floats)};
        return true;
    }

    bool load()
    {
        ifstream file(desktop::file("hle-reload.bin"),ios::binary);
        if (!file.read(reinterpret_cast<char*>(&spec),sizeof(spec)) ||
            spec.clip>=animation::editor.clips.size() || spec.binding>=65535 ||
            !spec.tracks || spec.tracks>1024 || spec.floats>128 || spec.marker>=spec.tracks ||
            (spec.mapped && spec.mapped!=spec.tracks) || (spec.floatMapped && spec.floatMapped!=spec.floats) ||
            !(spec.duration>0 && spec.duration<=600) || spec.blend>1 ||
            spec.skeleton[127] || spec.bone[127] || spec.asset[255] || spec.watch[255]) return false;
        mapping.resize(spec.mapped);
        floatMapping.resize(spec.floatMapped);
        for (auto p : {&mapping,&floatMapping})
            if (!p->empty() && !file.read(reinterpret_cast<char*>(p->data()),p->size()*2)) return false;
        return file.peek()==EOF;
    }

    const char* attack()
    {
        const char* project = animation::editor.project;
        const char* name = animation::editor.clips[spec.clip].name;
        if (!strcmp(project,"HorseProject")) {
            if (!strcmp(name,"Attack2")) return "attackStart_Attack2";
            if (!strcmp(name,"Attack1")) return "attackStart_Attack1";
        }
        if (!strcmp(project,"BearProject")) {
            if (!strcmp(name,"AttackLeft1")) return "attackStart_AttackLeft1";
            if (!strcmp(name,"AttackLeft1[Mirrored]")) return "attackStart_AttackRight1";
        }
        return nullptr;
    }

    bool canSave(const shared_ptr<const Revision>& edit)
    {
        return edit && edit->overridePose && !bypass && sampled==edit->serial &&
            atomic_ref(capture->sequence).load()==edit->serial && atomic_ref(capture->failed).load()!=edit->serial &&
            atomic_ref(capture->status).load()==1;
    }

    void save(const shared_ptr<const Revision>& edit)
    {
        if (!canSave(edit)) return;
        capture->requested = edit->serial;
        atomic_ref(capture->status).store(2);
    }

    void resetProof()
    {
        sampled = 0;
        atomic_ref(capture->updated).store(0);
        auto events = animation::editor.events;
        firstTag = events ? atomic_ref(events->events).load() : 0;
    }

    void receipt(uint32_t form,const Change& event)
    {
        auto& editor = animation::editor;
        const auto& clip = editor.clips[spec.clip];
        const auto cache = find_if(clip.events.begin(),clip.events.end(),[&](const auto& e) {
            return !strcmp(e.name,event.name);
        });
        if (cache!=clip.events.end() && none_of(cache+1,clip.events.end(),[&](const auto& e) {
                return !strcmp(e.name,event.name);
            })) {
            ImGui::SameLine();
            ImGui::TextDisabled("Cache %.4fs",cache->time);
        }
        if (!editor.events) return;
        auto& events = *editor.events;
        const auto& live = editor.capture->live;
        for (auto i=min<uint32_t>(atomic_ref(events.events).load(),size(events.tags)); i>firstTag; --i) {
            auto& tag = events.tags[i-1];
            if (!atomic_ref(tag.ready).load() || tag.slot>=size(live) || strcmp(tag.tag,event.name)) continue;
            const auto& f = live[tag.slot];
            if (!atomic_ref(f.ready).load() || f.actor!=form || f.clip!=spec.clip) continue;
            ImGui::Text("  Last received @ %.4fs (base clock)",f.local);
            return;
        }
        ImGui::TextDisabled("  No matching receipt yet");
    }
}

bool open(Capture& data)
{
    if (!load() || data.sequence || data.kind || data.consumed || data.count || data.updated || data.failed ||
        data.rejected || data.stop || data.presented || data.smoke>5 || data.status>1 ||
        data.requested || sets::enabled()) return false;
    capture = &data;
    animation::editor.watch = spec.clip;
    if (desktop::state()) enabled = true;
    return true;
}

bool install(Capture& data,uint32_t& draws,bool dormant)
{
    if (!dormant && !open(data)) return false;
    counter = &draws;
    splineTable = REL::ID(233278).address();
    rawTable = REL::ID(233268).address();
    bindingTable = REL::ID(232725).address();
    controlTable = REL::ID(232980).address();
    graphTable = REL::ID(232870).address();
    nodeTable = REL::ID(237098).address();
    motionTable = REL::ID(233315).address();
    update = reinterpret_cast<Update>(REL::ID(59253).address());
    generate = reinterpret_cast<Generate>(REL::ID(59257).address());
    spline = reinterpret_cast<Partial>(REL::ID(65539).address());
    interleaved = reinterpret_cast<Partial>(REL::ID(65509).address());
    const Generate hook = clipPose;
    const Partial redirect = sample;
    const auto slot = REL::ID(226785).address()+0x17*8;
    const auto clock = REL::ID(226785).address()+5*8;
    const Update step = advance;
    if (field<Partial>(reinterpret_cast<void*>(rawTable),0x20)!=interleaved ||
        !REL::safe_write(slot,&hook,8,&generate,8)) return false;
    if (!REL::safe_write(splineTable+0x20,&redirect,8,&spline,8)) {
        REL::safe_write(slot,&generate,8,&hook,8);
        return false;
    }
    if (!REL::safe_write(rawTable+0x20,&redirect,8,&interleaved,8) ||
        !REL::safe_write(clock,&step,8,&update,8)) {
        REL::safe_write(rawTable+0x20,&interleaved,8,&redirect,8);
        REL::safe_write(splineTable+0x20,&spline,8,&redirect,8);
        REL::safe_write(slot,&generate,8,&hook,8);
        return false;
    }
    if (!dormant) enabled = true;
    return true;
}

void select(uint32_t form) { target = form; resetProof(); }
void disable() { enabled = false; }
void clearHistory() { firstTag=0; }
void clearCapture()
{
    enabled=false;
    published.store(nullptr);
    capture=nullptr;
    target=sampled=0;
    bypass=false;
    firstTag=0;
    *rejection=0;
    mapping.clear();
    floatMapping.clear();
    spec={};
}
bool finished() { return atomic_ref(capture->stop).load()!=0; }

uint32_t frameBoundary()
{
    if (!enabled) return 0;
    auto i = atomic_ref(capture->presented).load();
    const auto n = min<uint32_t>(atomic_ref(capture->count).load(),size(capture->samples));
    while (i<n && atomic_ref(capture->samples[i].ready).load()) ++i;
    return i;
}

void presented(uint32_t boundary)
{
    if (boundary) atomic_ref(capture->presented).store(boundary);
}

bool screenshot(bool baseline)
{
    if (!enabled) return false;
    const auto serial = atomic_ref(capture->consumed).load();
    if (!serial || (baseline && capture->smoke!=1) || (capture->smoke==1 && serial!=(baseline ? 4u : 5u))) return false;
    const auto draw = atomic_ref(*counter).load();
    for (auto i=atomic_ref(capture->presented).load(); i; --i) {
        const auto& r = capture->samples[i-1];
        if (draw-r.draw>3) break;
        if (r.actor==target && r.revision==serial && r.applied==!baseline && r.partial &&
            (capture->smoke!=1 || abs(r.scene-r.generated)<1)) return true;
    }
    return false;
}

void receive()
{
    if (!enabled) return;
    const auto serial = atomic_ref(capture->sequence).load();
    if (serial==atomic_ref(capture->consumed).load()) return;
    auto next = make_shared<Revision>();
    next->serial = serial;
    next->overridePose = capture->kind==1;
    next->meta = capture->payload;
    if (capture->kind>1 || (next->overridePose && !prepare(*next))) {
        memcpy(rejection,next->meta.reason,sizeof(rejection)-1);
        atomic_ref(capture->rejected).store(serial);
    } else {
        resetProof();
        published.store(move(next));
    }
    atomic_ref(capture->consumed).store(serial);
}

void automate(uint32_t peer)
{
    if (!enabled || capture->smoke<2) return;
    const auto edit = published.load();
    const auto draw = atomic_ref(*counter).load();
    static unsigned fired;
    if (draw>=48 && !fired && (edit || capture->smoke==5) && attack()) {
        animation::replay(target,attack());
        animation::replay(peer,attack());
        fired = draw;
    }
    if (capture->smoke!=5 && draw>75 && canSave(edit)) save(edit);
    if (draw>=(attack() ? 260u : 380u) && atomic_ref(capture->status).load()!=2)
        atomic_ref(capture->stop).store(1);
}

void draw(uint32_t selected,bool eligible,bool toggle,bool replay)
{
    if (eligible && toggle) {
        if (selected!=target) { select(selected); bypass=false; }
        else if (published.load()) { bypass=!bypass; resetProof(); }
    }
    const auto form = target.load();
    const auto edit = published.load();
    animation::editor.watch = spec.clip;
    ImGui::TextColored({.32f,.91f,.76f,1},"LIVE HKX   /   %s   /   %s",animation::editor.project,
                        animation::editor.clips[spec.clip].name);
    ImGui::Text("Actor %08X  Binding %u  Tracks %u + %u  %.3fs",form,spec.binding,spec.tracks,spec.floats,spec.duration);
    ImGui::TextWrapped("%s",spec.asset);
    if (eligible && selected!=form && !capture->smoke && ImGui::Button("Preview on this actor [F8]")) {
        select(selected);
        bypass=false;
    }
    ImGui::SeparatorText(spec.bone);
    bool seen[2]{};
    for (auto i=min<uint32_t>(atomic_ref(capture->count).load(),size(capture->samples)); i; --i) {
        auto& r = capture->samples[i-1];
        if (!atomic_ref(r.ready).load()) continue;
        const auto peer = r.actor!=form;
        if (seen[peer]) continue;
        seen[peer] = true;
        ImGui::Text("%08X   %s   draw %u   %.3f s",r.actor,peer ? "Control" : "Target",r.draw,r.local);
        const auto age = atomic_ref(*counter).load()-r.draw;
        if (age>2) ImGui::TextDisabled("  Last seen %u draws ago",age);
        else if (!r.partial) ImGui::TextDisabled("  No compatible sample");
        else {
            ImGui::Text("  %s  %u tracks  %.3fs",r.applied ? "Preview" : "Original",r.partial,r.sampled);
            if (r.partial>spec.marker) ImGui::Text("  Local Z: sample %.3f  scene %.3f",r.generated,r.scene);
            if (edit && edit->meta.motion) ImGui::Text("  Extracted XYZ %.3f %.3f %.3f",r.motion[0],r.motion[1],r.motion[2]);
        }
        if (seen[0] && seen[1]) break;
    }
    ImGui::SeparatorText("Watcher");
    if (auto* ui=desktop::state()) {
        const auto* file=strrchr(spec.watch,'\\');
        ImGui::TextUnformatted("%LOCALAPPDATA%\\HavokLiveEditor\\Work");
        ImGui::TextWrapped("%s",file ? file+1 : spec.watch);
        const auto total=atomic_ref(ui->frames).load();
        if (atomic_ref(ui->state).load()==4) ImGui::TextWrapped("%s",ui->message);
        else if (total) ImGui::Text("Play the clip to export: %u / %u",atomic_ref(ui->filled).load(),total);
        else if (!edit) ImGui::TextDisabled("Edit the exported interleaved file and save it here.");
        const auto fbx=atomic_ref(ui->fbx).load();
        if (fbx==1 || fbx==4) {
            const auto state=atomic_ref(capture->status).load();
            if (state<=1 && ImGui::SmallButton(fbx==1 ? "Export pose FBX" : "Import pose FBX"))
                atomic_ref(ui->fbx).store(fbx==1 ? 2 : 3);
            else if (*ui->exchange) ImGui::TextWrapped("%s",ui->exchange);
        } else if (fbx) ImGui::TextDisabled("Converting pose...");
    } else ImGui::TextWrapped("%s",spec.watch);
    if (edit && edit->overridePose) {
        ImGui::Text("Revision %u  %s  %.3fs  %u frames",edit->serial,
                    edit->meta.codec==5 ? "Spline" : "Interleaved",edit->meta.duration,edit->meta.frames);
        ImGui::Text("%u retimed annotations  %u motion samples",edit->meta.changes,edit->meta.motion);
        for (unsigned i=0;i<min(edit->meta.changes,3u);++i) {
            const auto& e = edit->meta.events[i];
            ImGui::Text("%s: HKX %.4f -> %.4f s",e.name,e.oldTime,e.time);
            receipt(form,e);
        }
        if (atomic_ref(capture->failed).load()==edit->serial)
            ImGui::TextColored({1,.72f,.32f,1},"Incompatible live clock or trigger; save blocked");
        else if (sampled!=edit->serial) ImGui::TextDisabled("Waiting for matching clip sample");
        bool preview = !bypass;
        if (ImGui::Checkbox("Preview actor [F8]",&preview)) { bypass = !preview; resetProof(); }
    } else ImGui::TextDisabled("Original binding");
    const auto subject=desktop::editing() && eligible ? selected : form;
    if (subject && attack() && (ImGui::Button("Replay attack [F7]") || replay)) animation::replay(subject,attack());
    if (auto rejected = atomic_ref(capture->rejected).load(); rejected && (!edit || edit->serial<rejected))
        ImGui::TextWrapped("Rejected %u; kept last valid revision. %s",rejected,rejection);
    auto status = atomic_ref(capture->status);
    const auto state = status.load();
    if (state) {
        ImGui::SeparatorText("Shared file   /   restart to apply to all");
        ImGui::TextWrapped("HKX only, %u clip users. AnimationData travel and event cache are separate.",spec.owners);
        if (state==1) {
            const auto ui=desktop::state();
            const auto fbx=ui ? atomic_ref(ui->fbx).load() : 0;
            ImGui::BeginDisabled(!canSave(edit) || fbx==2 || fbx==3);
            if (ImGui::Button("Save shared HKX")) save(edit);
            ImGui::EndDisabled();
        } else if (state==2 || state==5) ImGui::TextDisabled("Writing...");
        else {
            ImGui::TextWrapped("%s",capture->result);
            if (state==3 && ImGui::Button("Roll back saved HKX")) status.store(5);
            if (state==4 && ImGui::Button("Dismiss")) status.store(1);
        }
    }
}
}
