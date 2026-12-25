#include <SKSE/Impl/PCH.h>
#include <SKSE/Trampoline.h>
#include <RE/A/Actor.h>
#include <RE/B/BShkbAnimationGraph.h>
#include <fstream>
#include <mutex>
#include "animation.h"
#include "sets.h"
#include "graph.h"
#include "desktop.h"
#include "capture_gate.h"

namespace sets {
Save* save;
namespace {
    using namespace std;
    using Ptr = const byte*;
    template<class T> T get(Ptr p, size_t offset = 0)
    {
        T value;
        memcpy(&value, p+offset, sizeof(value));
        return value;
    }
    const char* name(Ptr p) { return p && get<Ptr>(p) ? get<const char*>(p) : ""; }
    template<size_t N> void copyName(char (&out)[N], Ptr p)
    {
        strncpy_s(out,name(p),_TRUNCATE);
    }
    struct Project { Ptr name, sets, next; };
    struct Inputs { RE::BShkbAnimationGraph* graph; Ptr supplied; };
    using Select = uint32_t (*)(Ptr,Ptr,uint32_t,Inputs*);
    using Queue = Ptr (*)(Ptr,Ptr,Ptr,Ptr,Ptr,uint32_t*);
    using Read = bool (*)(RE::BShkbAnimationGraph*,Ptr,int*);
    using Refresh = void (*)(Ptr);
    using Key = uint32_t (*)(RE::Actor*);
    using Array = Ptr (*)(RE::Actor*,uint32_t);
    using Lookup = bool (*)(Ptr,Ptr,Ptr,Ptr*);
    using EventTime = bool (*)(Ptr,Ptr,float*);
    Select selectSet;
    Queue queue;
    Read readVariable;
    Refresh refresh;
    Key key;
    Array attacks;
    Lookup lookup;
    EventTime eventTime;
    Ptr actorTable, graphTable, manager, hitFrame;
    Project project{};
    Ptr base;
    uint32_t* draws;
    atomic_bool active;
    atomic<shared_ptr<const Edit>> requested;
    View view{};
    Resource bindings[std::extent_v<decltype(animation::Capture::live)>]{};
    // Engine workers publish value copies. Only the render thread reads the history.
    mutex lock;
    View pending{};
    template<class T> void post(vector<T>& batch, const T& value, size_t limit)
    {
        lock_guard guard(lock);
        if (batch.size() < limit) batch.push_back(value);
        else pending.overflow = true;
    }
    uint32_t now() { return atomic_ref(*draws).load(); }
    int index(Ptr address, uintptr_t offset = 0)
    {
        if (!address) return -1;
        const auto d = uintptr_t(address)-uintptr_t(base)-offset;
        return d%0x88 || d/0x88 >= view.loaded ? -2 : int(d/0x88);
    }
    Ptr firstClip(Ptr entry)
    {
        auto list = get<Ptr>(entry,8);
        if (!list || !get<uint32_t>(list,16)) return nullptr;
        return get<int>(list) < 0 ? list+8 : get<Ptr>(list,8);
    }
    bool bind()
    {
        const auto map = reinterpret_cast<Ptr>(REL::ID(402600).address())+8;
        const auto count = get<uint32_t>(map,12);
        const auto entries = get<const Project*>(map,0x28);
        if (!entries || count > 8192) return false;
        for (uint32_t i=0; i<count; ++i) {
            const auto& p = entries[i];
            if (p.next && p.name && !_stricmp(reinterpret_cast<const char*>(p.name),animation::editor.project)) {
                if (project.sets || !p.sets) return false;
                project = p;
            }
        }
        if (!project.sets || get<uint32_t>(project.sets,16) != view.loaded) return false;
        base = get<Ptr>(project.sets);
        if (!base && view.loaded) return false;
        for (auto& s : view.disk) {
            if (s.loaded < 0) continue;
            const auto array = base + 0x88*s.loaded + 0x70;
            if (get<uint32_t>(array,16) != s.count || (s.count && !get<Ptr>(array))) return false;
            for (uint32_t i=0; i<s.count; ++i) {
                const auto e = get<Ptr>(array)+24*i;
                const auto& a = s.attacks[i];
                if (_stricmp(a.event,name(e)) || _stricmp(a.first,name(firstClip(e))) ||
                    bool(a.moving) != bool(get<uint8_t>(e,16))) return false;
            }
        }
        return true;
    }
    bool load(ifstream& in)
    {
        static_assert(sizeof(Header)==1676 && sizeof(Attack)==784);
        auto read = [&](auto& v) { return bool(in.read(reinterpret_cast<char*>(&v),sizeof(v))); };
        uint32_t magic, loose, count, total=0, files=0;
        char stem[32];
        if (!read(magic) || magic != 0x32544553 || !read(stem) || stem[31] || strcmp(stem,animation::editor.project) ||
            !read(loose) || loose > 1 || !read(count) || !count || count > 1024) return false;
        view.loose = loose != 0;
        view.disk.resize(count);
        for (auto& s : view.disk) {
            if (!read(static_cast<Header&>(s)) || s.name[127] || s.swaps[1023] || s.ranges[511] ||
                s.loaded != (s.files ? int(view.loaded) : -1) || s.count > 512 || (total+=s.count)>8192) return false;
            if (s.files) ++view.loaded;
            if (s.files>65536 || (files+=s.files)>262144) return false;
            s.resources.resize(s.files);
            for (auto& f : s.resources) if (!read(f)) return false;
            s.attacks.resize(s.count);
            for (auto& a : s.attacks) {
                if (!read(a) || a.event[127] || a.first[127] || a.clips[511] || a.moving>1 ||
                    !isfinite(a.time) || !isfinite(a.travel) || a.clip < -1 ||
                    (a.clip>=0 && (size_t(a.clip)>=animation::editor.clips.size() ||
                    _stricmp(a.first,animation::editor.clips[a.clip].name)))) return false;
            }
        }
        return in.peek() == EOF && bind();
    }

    void input(Request& r, Ptr variable, const int* value, bool supplied)
    {
        char part[96];
        if (value) _snprintf_s(part,_TRUNCATE,"%s%s=%d",supplied ? "" : "graph:",name(variable),*value);
        else _snprintf_s(part,_TRUNCATE,"graph:%s=unreadable",name(variable));
        if (*r.inputs) strncat_s(r.inputs,", ",_TRUNCATE);
        strncat_s(r.inputs,part,_TRUNCATE);
    }
    void supplied(Request& r, Ptr variables)
    {
        if (!variables) return;
        const auto n = get<uint32_t>(variables,24);
        auto p = get<Ptr>(variables,8);
        if (!n) return;
        if (!p || n>16) {
            strcpy_s(r.inputs,"Unavailable variable list");
            return;
        }
        for (uint32_t i=0; i<n; ++i,p+=16) {
            const auto value = get<int>(p,8);
            input(r,p,&value,true);
        }
    }
    Ptr queued(Ptr stem, Ptr event, Ptr map, Ptr vars, Ptr graph, uint32_t* count)
    {
        const auto result = queue(stem,event,map,vars,graph,count);
        desktop::CaptureGate gate;
        if (gate && active && stem && get<Ptr>(stem)==project.name) {
            Request r{0,now(),index(result)};
            copyName(r.event,event);
            supplied(r,vars);
            post(pending.requests,r,1024);
        }
        return result;
    }
    thread_local Request* reading;
    bool variable(RE::BShkbAnimationGraph* graph, Ptr field, int* value)
    {
        const auto ok = readVariable(graph,field,value);
        if (reading) input(*reading,field,ok ? value : nullptr,false);
        return ok;
    }
    uint32_t graphSet(Ptr sets, Ptr event, uint32_t start, Inputs* inputs)
    {
        desktop::CaptureGate gate;
        if (!gate) return selectSet(sets,event,start,inputs);
        auto g = inputs ? inputs->graph : nullptr;
        const bool trace=desktop::editing() && desktop::state()->mode==desktop::idles;
        if ((!trace && (!active || sets!=project.sets)) || !g || get<Ptr>(reinterpret_cast<Ptr>(g))!=graphTable ||
            !g->holder || get<Ptr>(reinterpret_cast<Ptr>(g->holder))!=actorTable)
            return selectSet(sets,event,start,inputs);
        Request r{g->holder->GetFormID(),now()};
        copyName(r.event,event);
        if (trace) {
            const auto result=selectSet(sets,event,start,inputs);
            graphtrace::observeSet(r.actor,r.event,int(result));
            return result;
        }
        supplied(r,inputs->supplied);
        auto outer = exchange(reading,&r);
        const auto result = selectSet(sets,event,start,inputs);
        reading = outer;
        r.selected = int(result);
        if (r.actor) post(pending.requests,r,1024);
        return result;
    }

    // Clip handles here are addresses in this call's attack list. Do not retain
    // them (or the context) after returning to the engine.
    struct Sampling {
        uint32_t actor{}, count{};
        Ptr clips[64]{};
        shared_ptr<const Edit> edit;
        byte* context{};
        Ptr original{};
        bool forced{};
        // 49177 only borrows these records. The clip lists stay engine-owned.
        alignas(8) byte array[24], entries[64*24];
    };
    thread_local Sampling* predicting;
    Ptr mapping(const Edit& edit)
    {
        const auto& s = view.disk[edit.disk];
        return base+0x88*s.loaded+0x70;
    }

    // At 49177+A9 the actor and context are both live. Re-open the nested
    // key/array checks only for a candidate whose effective mode must change.
    uint32_t equipped(RE::Actor* actor)
    {
        auto result = key(actor);
        if (!predicting || !actor || get<Ptr>(reinterpret_cast<Ptr>(actor))!=actorTable) return result;
        auto& r = *predicting;
        r.actor = actor->GetFormID();
        if (!r.edit || r.edit->actor!=r.actor || get<uint32_t>(r.context,4)!=0) {
            r.edit.reset();
            return result;
        }
        auto& edit = *r.edit;
        auto array = mapping(edit);
        if (get<Ptr>(r.context,16)!=array) return result; // New context or another set.
        auto entry = get<Ptr>(array)+24*edit.attack;
        const bool moving = result==edit.hands ? bool(edit.value) : bool(get<uint8_t>(entry,16));
        auto candidates = get<Ptr>(r.context,0x18);
        auto n = get<uint32_t>(r.context,0x28);
        if (!candidates || n>64) return result;
        for (uint32_t i=0; i<n; ++i) {
            auto c = candidates+48*i;
            if (!get<Ptr>(c) || get<Ptr>(get<Ptr>(c),16)!=get<Ptr>(entry)) continue;
            if ((get<float>(c,0x20)<0)!=moving && result!=UINT32_MAX) {
                uint32_t invalid = UINT32_MAX;
                memcpy(r.context+12,&invalid,4);
                r.forced = true;
            }
            break;
        }
        return result;
    }
    Ptr localArray(RE::Actor* actor, uint32_t hands)
    {
        auto array = attacks(actor,hands);
        if (!predicting || !predicting->edit || !array || !actor) return array;
        auto& r = *predicting;
        auto& edit = *r.edit;
        if (actor->GetFormID()!=edit.actor || array!=mapping(edit)) return array;
        // On undo the canonical pointer would otherwise compare equal.
        if (r.forced) memset(r.context+16,0,sizeof(Ptr));
        const auto& s = view.disk[edit.disk];
        if (hands!=edit.hands || edit.value==s.attacks[edit.attack].moving ||
            get<uint32_t>(array,16)!=s.count || !get<Ptr>(array)) return array;
        memcpy(r.entries,get<Ptr>(array),24*s.count);
        r.entries[24*edit.attack+16] = byte(edit.value);
        memcpy(r.array,array,sizeof(r.array));
        Ptr data = r.entries;
        memcpy(r.array,&data,sizeof(data));
        r.original = array;
        return r.array;
    }
    bool sampled(Ptr db, Ptr stem, Ptr clip, Ptr* match)
    {
        if (predicting && get<Ptr>(stem)==project.name && predicting->count<size(predicting->clips))
            predicting->clips[predicting->count++] = clip;
        return lookup(db,stem,clip,match);
    }
    template<bool build> void observe(Ptr ctx)
    {
        desktop::CaptureGate gate;
        if (!gate || !active) return refresh(ctx);
        Sampling reads;
        reads.context = const_cast<byte*>(ctx);
        reads.edit = requested.load();
        auto outer = exchange(predicting,&reads);
        refresh(ctx);
        predicting = outer;
        // The private header must never escape 49177, even during shutdown.
        if (reads.original && get<Ptr>(ctx,16)==reads.array)
            memcpy(reads.context+16,&reads.original,sizeof(Ptr));
        if (!active || !reads.actor || get<uint32_t>(ctx,4)!=0) return;
        Prediction p{};
        p.actor = reads.actor;
        p.samples = reads.count;
        p.serial = reads.edit ? reads.edit->serial : 0;
        p.forced = reads.forced;
        const auto array = get<Ptr>(ctx,0x10);
        p.owner = index(array,0x70);
        if (p.owner == -2) return;
        p.draw = now();
        p.key = get<uint32_t>(ctx,12);
        p.build = build;
        p.factor = get<float>(ctx,0x34);
        p.maximum = get<float>(ctx,0x30);
        p.count = get<uint32_t>(ctx,0x28);
        const auto data = get<Ptr>(ctx,0x18);
        if (p.count>size(p.attacks) || (p.count && !data)) {
            lock_guard guard(lock);
            pending.overflow = true;
            return;
        }
        for (uint32_t i=0; i<p.count; ++i) {
            auto c = data+48*i;
            auto& a = p.attacks[i];
            if (!get<Ptr>(c)) return;
            const auto event = get<Ptr>(c)+16;
            copyName(a.event,event);
            a.time = get<float>(c,0x24);
            a.reach = get<float>(c,0x20);
            a.travel = hypot(get<float>(c,8),get<float>(c,12),get<float>(c,16));
            a.source = -1;
            // Re-read the live cache independently of the context's derived copy.
            if (array) for (uint32_t j=0; j<get<uint32_t>(array,16); ++j) {
                auto e = get<Ptr>(array)+24*j;
                if (get<Ptr>(e)!=get<Ptr>(event)) continue;
                Ptr match[2]{};
                auto clip = firstClip(e);
                a.sampled = find(reads.clips,reads.clips+reads.count,clip)!=reads.clips+reads.count;
                if (clip && lookup(manager,reinterpret_cast<Ptr>(&project.name),clip,match) &&
                    !eventTime(match[0],hitFrame,&a.source)) a.source = -1;
                break;
            }
        }
        post(pending.history,p,512);
    }
}

bool open()
{
    ifstream in(desktop::file("hle-sets.bin"),ios::binary);
    if (save->status>1 || save->revision || save->path[255] || save->smoke>1 ||
        (save->status && (!*save->path || animation::editor.trial!=animation::combatTrial))) return false;
    return load(in);
}
void enable() { active=true; }

bool install(uint32_t& counter, bool dormant)
{
    if (!dormant) {
        if (!ifstream("hle-sets.bin",ios::binary)) return !save->status;
        if (!open()) return false;
    }
    draws = &counter;
    actorTable = reinterpret_cast<Ptr>(REL::ID(207886).address());
    graphTable = reinterpret_cast<Ptr>(REL::ID(232870).address());
    manager = reinterpret_cast<Ptr>(REL::ID(402601).address());
    hitFrame = reinterpret_cast<Ptr>(REL::ID(400294).address());
    view.fallback = *reinterpret_cast<uint32_t*>(REL::ID(402580).address());
    const auto files = *reinterpret_cast<Ptr*>(REL::ID(402578).address());
    if (files && view.fallback) view.firstFallback = get<Resource>(files);
    queue = reinterpret_cast<Queue>(REL::ID(32665).address());
    selectSet = reinterpret_cast<Select>(REL::ID(32633).address());
    readVariable = reinterpret_cast<Read>(REL::ID(63615).address());
    key = reinterpret_cast<Key>(REL::ID(38579).address());
    attacks = reinterpret_cast<Array>(REL::ID(38580).address());
    refresh = reinterpret_cast<Refresh>(REL::ID(49177).address());
    lookup = reinterpret_cast<Lookup>(REL::ID(32573).address());
    eventTime = reinterpret_cast<EventTime>(REL::ID(32577).address());
    struct Call { uintptr_t at, target, replacement; };
    auto call = [](uint64_t id, size_t offset, auto target, auto replacement) {
        static_assert(is_same_v<decltype(target),decltype(replacement)>);
        return Call{REL::ID(id).address()+offset,uintptr_t(target),uintptr_t(replacement)};
    };
    const Call probes[] = {
        call(32628,0x29,queue,queued), call(32652,0x158,selectSet,graphSet),
        call(32633,0x188,readVariable,variable), call(49177,0xa9,key,equipped),
        call(49176,0x343,refresh,observe<true>), call(49170,0x156,refresh,observe<false>),
        call(27400,0x35,lookup,sampled), call(49177,0xbf,attacks,localArray)
    };
    auto& trampoline = SKSE::GetTrampoline();
    if (trampoline.free_size() < 16*size(probes)) return false;
    for (auto p : probes) {
        auto code = reinterpret_cast<Ptr>(p.at);
        if (get<uint8_t>(code)!=0xe8 || p.at+5+get<int32_t>(code,1)!=p.target) return false;
    }
    for (auto p : probes) trampoline.write_call<5>(p.at,p.replacement);
    active = !dormant;
    return true;
}

bool enabled() { return active.load(); }
void disable() { active = false; }
void clearCapture()
{
    active=false;
    requested.store(nullptr);
    clearDraft();
    project={};
    base=nullptr;
    pending={};
    const auto count=view.fallback;
    const auto first=view.firstFallback;
    view={};
    view.fallback=count;
    view.firstFallback=first;
    fill_n(bindings,size(bindings),Resource{});
}

void publish(const Edit& edit)
{
    if (!active || !edit.actor || edit.disk>=view.disk.size() || edit.value>1) return;
    const auto& s = view.disk[edit.disk];
    if (s.loaded<0 || s.count>64 || edit.attack>=s.count) return;
    requested.store(make_shared<const Edit>(edit));
}

void publishFrame(const RE::BShkbAnimationGraph& graph, uint32_t slot)
{
    if (slot>=size(bindings)) return;
    auto& live = animation::editor.capture->live[slot];
    if (!draws || (inspector::isStandalone() && !active)) { // AnimationData without a set manifest.
        atomic_ref(live.ready).store(1);
        return;
    }
    // finish() closes admission before taking the same lock in snapshot().
    // A worker finishing a graph update cannot publish a frame after the TSV cutoff.
    lock_guard guard(lock);
    if (!active) return;
    const auto table = get<Ptr>(reinterpret_cast<Ptr>(&graph),0x200);
    bindings[slot]={};
    if (table) {
        const auto count = get<uint32_t>(table,0x50);
        auto entries = get<Ptr>(table,0x40);
        if (entries && live.binding<count && count<=65536)
            bindings[slot] = get<Resource>(entries+live.binding*32);
    }
    atomic_ref(live.ready).store(1);
}
Resource resource(uint32_t slot) { return slot<size(bindings) ? bindings[slot] : Resource{}; }

void inspect(RE::Actor* actor)
{
    if (!active || !actor || get<Ptr>(reinterpret_cast<Ptr>(actor))!=actorTable ||
        !actor->GetActorRuntimeData().currentProcess) return;
    auto race = get<Ptr>(reinterpret_cast<Ptr>(actor),0x1f8);
    if (!race || get<Ptr>(race)!=reinterpret_cast<Ptr>(REL::ID(195941).address()) ||
        (get<Ptr>(race,0x248)!=project.name && get<Ptr>(race,0x250)!=project.name)) return;
    auto k = key(actor);
    post(pending.races,Race{actor->GetFormID(),now(),k,index(attacks(actor,k),0x70)},512);
}

const View& snapshot()
{
    lock_guard guard(lock);
    auto merge = [](auto& batch, auto& history, size_t limit) {
        if (history.size()+batch.size()>limit) {
            view.overflow = true;
            if (inspector::isStandalone())
                history.erase(history.begin(),history.begin()+(history.size()+batch.size()-limit));
        }
        if (history.size()+batch.size()<=limit) history.insert(history.end(),batch.begin(),batch.end());
        batch.clear();
    };
    merge(pending.requests,view.requests,1024);
    merge(pending.races,view.races,512);
    merge(pending.history,view.history,512);
    view.overflow |= pending.overflow;
    return view;
}

void finish()
{
    if (!active.exchange(false)) return;
    auto& v = snapshot();
    ofstream out("hle-sets.tsv");
    out.precision(9);
    out << "project\t" << animation::editor.project << '\t' << v.disk.size() << '\t' << v.loaded << '\t'
        << v.fallback << '\t' << v.overflow << '\n';
    if (v.fallback)
        out << "fallback\t" << v.firstFallback.name << '\t' << v.firstFallback.extension << '\t'
            << v.firstFallback.folder << '\n';
    for (auto& r : v.requests)
        out << "request\t" << r.actor << '\t' << r.draw << '\t' << r.selected << '\t' << r.event << '\t' << r.inputs << '\n';
    for (auto& r : v.races)
        out << "race\t" << r.actor << '\t' << r.draw << '\t' << r.key << '\t' << r.owner << '\n';
    for (uint32_t i=0; i<size(bindings); ++i) {
        auto& f = animation::editor.capture->live[i];
        if (!atomic_ref(f.ready).load() || bindings[i]==Resource{}) continue;
        auto id = bindings[i];
        out << "binding\t" << f.actor << '\t' << i << '\t' << f.binding << '\t' << id.name << '\t'
            << id.extension << '\t' << id.folder << '\n';
    }
    for (auto& p : v.history) {
        out << "ai\t" << p.actor << '\t' << p.draw << '\t' << p.key << '\t' << p.owner << '\t' << p.build
            << '\t' << p.samples << '\t' << p.factor << '\t' << p.maximum << '\t' << p.serial << '\t' << p.forced << '\n';
        for (uint32_t i=0; i<p.count; ++i) {
            auto& a = p.attacks[i];
            out << "candidate\t" << p.actor << '\t' << p.draw << '\t' << a.event << '\t' << a.source
                << '\t' << a.time << '\t' << a.reach << '\t' << a.travel << '\t' << a.sampled << '\n';
        }
    }
}
}
