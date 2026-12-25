#include <SKSE/Impl/PCH.h>
#include <SKSE/API.h>
#include <RE/A/Actor.h>
#include <RE/B/BShkbAnimationGraph.h>
#include <RE/H/hkaAnimationBinding.h>
#include <RE/H/hkbBehaviorGraphData.h>
#include <RE/H/hkbClipGenerator.h>
#include <RE/H/hkbGeneratorOutput.h>
#include <RE/P/PlayerCamera.h>
#include "motion.h"
#include "animation.h"
#include "graph.h"
#include "sets.h"
#include "contact.h"

#include "capture_gate.h"
namespace motion {
namespace {
    using namespace std;
    using Graph = RE::hkbBehaviorGraph;
    using Update = void (*)(Graph*, const RE::hkbContext*, float);
    using Output = RE::hkbGeneratorOutput;
    using Generate = void (*)(RE::hkbNode*, const RE::hkbContext*, const Output**, Output*, float);
    Update update;
    Generate generate;
    Capture* capture;
    Unqueried recordUnqueried;
    atomic_bool disabled;
    bool inspectActors, surveyForward, waitForStart;
    bool inactive()
    {
        return disabled.load() || (waitForStart && !atomic_ref(capture->completed).load());
    }
    void (*spawnActors)();
    uintptr_t blenderTable, childTable, clipTable, controlTable, cameraTable, playerTable;
    RE::Actor** playerSingleton;
    using Rebuild = void (*)(RE::Actor*, bool);
    Rebuild queueUpdate;
    atomic_uint32_t queued;

    // Tombstones preserve old token numbers if Havok reuses an address.
    struct Link {
        atomic_uintptr_t key{};
        atomic_uint32_t step{}, pending{UINT32_MAX};
    };
    Link links[128];
    uintptr_t clones[extent_v<decltype(Capture::frames)>];

    Link* linkFor(const Graph* graph)
    {
        const auto key = reinterpret_cast<uintptr_t>(graph);
        for (auto& link : links) {
            auto prior = link.key.load();
            if (!prior && link.key.compare_exchange_strong(prior, key)) return &link;
            if (prior == key) return &link;
        }
        return nullptr;
    }

    // The query is nested in the graph update. Keep this link only for the
    // duration of that call; animation jobs on other threads have their own.
    struct Scope {
        const Graph* graph;
        uint32_t slot = UINT32_MAX;
        unsigned queries = 0;
    };
    thread_local Scope* current;

    template <class T>
    T field(const void* object, size_t offset)
    {
        T value;
        memcpy(&value, static_cast<const byte*>(object) + offset, sizeof(T));
        return value;
    }

    bool hasTable(const void* object, uintptr_t table)
    {
        return object && field<uintptr_t>(object, 0) == table;
    }

    uint32_t findVariable(const Graph& graph)
    {
        if (!graph.data || !graph.data->stringData || !graph.variableValueSet) return UINT32_MAX;
        const auto& names = graph.data->stringData->variableNames;
        const auto& values = graph.variableValueSet->m_wordVariableValues;
        if (!names.data() || !values.data() || names.size() != values.size() || names.size() > 4096)
            return UINT32_MAX;
        for (int i = 0; i < names.size(); ++i) {
            const auto name = names[i].data();
            if (name && (!strcmp(name, "SpeedSampled") || (recordUnqueried &&
                (!strcmp(name, "SampledSpeed") || !strcmp(name, "HorseSpeedSampled"))))) return i;
        }
        return UINT32_MAX;
    }

    float durations[8192];
    bool readClip(const RE::NodeList& nodes, const void* child, Clip& result, bool horse,float& duration)
    {
        if (!hasTable(child, childTable)) return false;
        auto generator = field<const RE::hkbNode*>(child, 0x30);
        result.knot = field<float>(child, 0x40);
        // The horse speed ladder contains three-way steering blends. Only
        // report the straight clip when its own clone is actually active.
        if (horse && hasTable(generator, blenderTable)) {
            const auto children = field<const void* const*>(generator, 0x60);
            if (!children || field<uint32_t>(generator, 0x68) != 3 ||
                !hasTable(children[1], childTable)) return false;
            generator = field<const RE::hkbNode*>(children[1], 0x30);
        }
        if (!hasTable(generator, clipTable)) return false;
        for (const auto& node : nodes) {
            if (node.nodeTemplate != generator || !hasTable(node.nodeClone, clipTable)) continue;
            const auto clip = static_cast<const RE::hkbClipGenerator*>(node.nodeClone);
            const auto control = clip->animationControl.get();
            const char* name = generator->name.data();
            if (!name || !hasTable(control, controlTable)) return false;
            const auto length = strnlen(name, sizeof(result.name));
            if (length == sizeof(result.name)) return false;
            memcpy(result.name, name, length + 1);
            result.binding = clip->animationBindingIndex;
            result.flags = clip->flags;
            const auto binding = control->binding;
            duration=binding && binding->animation ? binding->animation->duration : 0;
            result.referenceFrame = binding && binding->animation ?
                (binding->animation->extractedMotion ? 1 : 0) : UINT32_MAX;
            result.playback = clip->playbackSpeed;
            result.control = control->playbackSpeed;
            result.localTime = clip->localTime;
            memcpy(result.translation, &clip->extractedMotion.translation, sizeof(result.translation));
            return true;
        }
        return false;
    }

    void readLadder(const Graph& graph, Frame& frame, uint32_t slot)
    {
        const auto nodes = graph.activeNodes;
        if (!nodes || !nodes->data() || nodes->size() > 1024) return;
        for (const auto& node : *nodes) {
            const auto blender = node.nodeClone;
            if (!hasTable(blender, blenderTable) || !hasTable(node.nodeTemplate, blenderTable)) continue;
            const auto name = node.nodeTemplate->name.data();
            const bool horse = name && !strcmp(name, "ForwardLocomotionBlend_Horse");
            const bool candidate = surveyForward && name && strstr(name, "Forward") &&
                !strstr(name, "Right") && !strstr(name, "Left") && frame.before > 0 &&
                field<float>(blender, 0x4c) == frame.before;
            if (!name || (!candidate && !horse && strcmp(name, "MT_ForwardBlend") != 0) ||
                !(field<uint16_t>(blender, 0x5a) & 0x10)) continue;
            frame.parameter = field<float>(blender, 0x4c);
            frame.endWeight = field<float>(blender, 0x90);
            frame.active = field<uint32_t>(blender, 0x94);
            frame.ladder = 1;
            clones[slot] = reinterpret_cast<uintptr_t>(blender);
            const auto children = field<const void* const*>(blender, 0x60);
            const auto count = field<uint32_t>(blender, 0x68);
            const auto begin = field<uint16_t>(blender, 0x98);
            const auto end = field<uint16_t>(blender, 0x9a);
            float first,second;
            if (frame.active == 2 && children && count <= 64 && begin < count && end < count && begin != end &&
                readClip(*nodes, children[begin], frame.clips[0], horse || candidate,first) &&
                readClip(*nodes, children[end], frame.clips[1], horse || candidate,second)) {
                frame.ladder=2;
                durations[slot]=first==second ? first : 0;
            }
            return;
        }
    }

    void observeClip(const Graph& graph, const RE::BShkbAnimationGraph& wrapper, uint32_t slot)
    {
        auto& editor = animation::editor;
        auto index = editor.watch.load();
        if (editor.trial==graphtrace::trial)
            index=graphtrace::watchedClip(capture->frames[slot].graph,index);
        const auto nodes = graph.activeNodes;
        if (index >= editor.clips.size() || strcmp(editor.project,wrapper.projectName.c_str()) ||
            !nodes || !nodes->data() || nodes->size() > 1024) return;
        auto& live = editor.capture->live[slot];
        for (const auto& node : *nodes) {
            if (!hasTable(node.nodeTemplate,clipTable) || !hasTable(node.nodeClone,clipTable)) continue;
            const auto name = node.nodeTemplate->name.data();
            if (!name || strcmp(name,editor.clips[index].name)) continue;
            const auto clip = static_cast<const RE::hkbClipGenerator*>(node.nodeClone);
            const auto control = clip->animationControl.get();
            if (!hasTable(control,controlTable) || !control->binding || !control->binding->animation) continue;
            const auto anim = control->binding->animation.get();
            live.actor = wrapper.holder->GetFormID();
            live.clip = index;
            live.binding = clip->animationBindingIndex;
            live.local = clip->localTime;
            live.clock = clip->time;
            live.playback = clip->playbackSpeed;
            live.duration = anim->duration;
            auto append = [&](uint32_t kind, uint32_t id, uint32_t flags, float t, const char* text) {
                if (live.count >= size(live.sources) || !isfinite(t)) { live.truncated = 1; return; }
                auto& item = live.sources[live.count++];
                item.kind = kind;
                item.id = id;
                item.flags = flags;
                item.time = t;
                if (text && strnlen(text,sizeof(item.name)) < sizeof(item.name)) strcpy_s(item.name,text);
                else if (text) live.truncated = 1;
            };
            // Event IDs belong to the owning behavior. A root graph may use the same ID for another name.
            const auto owner = node.behavior;
            const auto strings = hasTable(owner,REL::ID(220287).address()) && owner->data ?
                owner->data->stringData.get() : nullptr;
            auto triggers = [&](const RE::hkbClipTriggerArray* array, uint32_t kind) {
                if (!array) return;
                const auto& list = array->triggers;
                if (list.size() > 1024 || (list.size() && !list.data())) { live.truncated = 1; return; }
                for (const auto& tr : list) {
                    const auto id = uint32_t(tr.event.id);
                    const char* label = nullptr;
                    if (strings && strings->eventNames.data() && strings->eventNames.size() <= 65536 &&
                        id < strings->eventNames.size()) label = strings->eventNames[id].data();
                    append(kind,id,uint32_t(tr.relativeToEndOfClip) | (tr.acyclic<<1) | (tr.isAnnotation<<2),tr.localTime,label);
                }
            };
            triggers(static_cast<const RE::hkbClipGenerator*>(node.nodeTemplate)->triggers.get(),1);
            triggers(clip->triggers.get(),2);
            const auto& tracks = anim->annotationTracks;
            if (tracks.data() && tracks.size() <= 1024) {
                for (uint32_t i=0; i<tracks.size(); ++i) {
                    const auto& list = tracks[i].annotations;
                    if (!list.data() || list.size() > 4096) continue;
                    for (const auto& a : list) append(3,i,0,a.time,a.text.data());
                }
            }
            sets::publishFrame(wrapper,slot);
            return;
        }
    }

    void graphUpdate(Graph* graph, const RE::hkbContext* context, float timestep)
    {
        desktop::CaptureGate gate;
        if (!gate || inactive() || !context || !context->character ||
            context->character->behaviorGraph.get() != graph) {
            update(graph, context, timestep);
            return;
        }
        const auto link = linkFor(graph);
        if (link) link->pending.store(UINT32_MAX);
        const auto step = link ? ++link->step : 0;
        Scope scope{graph};
        const auto outer = exchange(current, &scope);
        const auto index = findVariable(*graph);
        const auto values = graph->variableValueSet.get();
        const float before = index == UINT32_MAX ? 0 : values->m_wordVariableValues[index].f;
        if (link && animation::editor.trial==graphtrace::trial)
            timestep=graphtrace::timestep(*graph,uint32_t(link-links+1),timestep);
        update(graph, context, timestep);
        current = outer;
        if (recordUnqueried && !scope.queries && !disabled.load()) {
            scope.slot = recordUnqueried(graph);
            scope.queries = 1;
        }
        if (scope.queries != 1 || scope.slot >= size(capture->frames) || disabled.load()) return;
        const auto wrapper = reinterpret_cast<const RE::BShkbAnimationGraph*>(graph->userData);
        if (!wrapper || &wrapper->characterInstance != context->character ||
            wrapper->behaviorGraph != graph || !wrapper->holder) return;
        auto& frame = capture->frames[scope.slot];
        frame.graph = link ? static_cast<uint32_t>(link - links + 1) : 0;
        frame.step = step;
        frame.timestep = timestep;
        const auto pos = wrapper->holder->GetPosition();
        frame.position[0] = pos.x;
        frame.position[1] = pos.y;
        frame.position[2] = pos.z;
        frame.variable = UINT32_MAX;
        if (index != UINT32_MAX && values == graph->variableValueSet.get() &&
            index < values->m_wordVariableValues.size()) {
            frame.variable = index;
            frame.before = before;
            frame.after = values->m_wordVariableValues[index].f;
            if (!recordUnqueried || inspectActors) readLadder(*graph, frame, scope.slot);
        }
        if ((recordUnqueried || inspectActors) && frame.ladder != 2) {
            frame.clips[0] = {};
            const auto nodes = graph->activeNodes;
            if (nodes && nodes->data() && nodes->size() <= 1024) {
                for (const auto& node : *nodes) {
                    if (!hasTable(node.nodeTemplate, clipTable) || !hasTable(node.nodeClone, clipTable)) continue;
                    const auto clip = static_cast<const RE::hkbClipGenerator*>(node.nodeClone);
                    auto name = node.nodeTemplate->name.data();
                    if (!name || strnlen(name, sizeof(Clip::name)) == sizeof(Clip::name)) continue;
                    auto& active = frame.clips[0];
                    strcpy_s(active.name, name);
                    active.localTime = clip->localTime;
                    active.playback = clip->playbackSpeed;
                    active.binding = clip->animationBindingIndex;
                    break;
                }
            }
        }
        if (animation::editor.capture) observeClip(*graph,*wrapper,scope.slot);
        if (animation::editor.trial==graphtrace::trial)
            graphtrace::observe(*graph,wrapper->holder->GetFormID(),scope.slot,frame.graph,step);
        atomic_ref(frame.ready).store(1, memory_order_release);
        contact::observeActor(*wrapper, scope.slot, frame.graph, frame.step);
        if (wrapper->holder == *playerSingleton && strcmp(wrapper->projectName.c_str(), "DefaultMale") == 0)
            contact::observe(*wrapper, scope.slot, frame.graph, frame.step, timestep, frame.ladder == 2);
        if (link && frame.ladder == 2) link->pending.store(scope.slot, memory_order_release);
    }

    void blenderGenerate(RE::hkbNode* node, const RE::hkbContext* context,
                         const Output** children, Output* output, float offset)
    {
        generate(node, context, children, output, offset);
        desktop::CaptureGate gate;
        if (!gate || inactive() || offset != 0 || !context || !context->character ||
            !output || !output->tracks || !hasTable(node, blenderTable)) return;
        const auto graph = context->character->behaviorGraph.get();
        const auto link = graph ? linkFor(graph) : nullptr;
        if (!link) return;
        auto slot = link->pending.load(memory_order_acquire);
        if (slot >= size(capture->frames) || clones[slot] != reinterpret_cast<uintptr_t>(node) ||
            !link->pending.compare_exchange_strong(slot, UINT32_MAX)) return;
        const auto tracks = output->tracks;
        const auto& header = tracks->masterHeader;
        if (header.numTracks < 2 || header.numTracks > 128 || header.numBytes < 48) return;
        const auto track = field<Output::TrackHeader>(tracks, 0x20);
        if (track.type != Output::TrackType::kQsTransform || track.capacity != 1 || track.numData != 1 ||
            track.elementSizeBytes != 48 || track.dataOffset < 16 * (1 + header.numTracks) ||
            track.dataOffset > header.numBytes - 48 || !(track.onFraction > 0)) return;
        auto& result = capture->frames[slot].output;
        result.parameter = field<float>(node, 0x4c);
        result.weight = field<float>(node, 0x90);
        memcpy(result.root, reinterpret_cast<const byte*>(tracks) + track.dataOffset, sizeof(result.root));
        atomic_ref(result.ready).store(1, memory_order_release);
    }

    void runCommand(uint32_t request)
    {
        if (disabled.load()) return;
        auto* camera = RE::PlayerCamera::GetSingleton();
        if (!hasTable(camera, cameraTable) || !hasTable(*playerSingleton, playerTable)) return;
        if (request == 1) camera->ForceThirdPerson();
        if (request == 1 && spawnActors) spawnActors();
        if (request == 2) camera->ForceFirstPerson();
        if (request == 3) queueUpdate(*playerSingleton, false);
        atomic_ref(capture->completed).store(request, memory_order_release);
    }
}

uint32_t token(const RE::hkbBehaviorGraph* graph)
{
    const auto link = current && current->graph == graph ? linkFor(graph) : nullptr;
    return link ? static_cast<uint32_t>(link - links + 1) : 0;
}

uint32_t retire(const RE::hkbBehaviorGraph* graph)
{
    for (auto& link:links) {
        auto expected=reinterpret_cast<uintptr_t>(graph);
        if (link.key.compare_exchange_strong(expected,UINTPTR_MAX)) {
            link.pending=UINT32_MAX;
            return uint32_t(&link-links+1);
        }
    }
    return 0;
}

bool retired(uint32_t token)
{
    return token && token<=size(links) && links[token-1].key==UINTPTR_MAX;
}

bool matches(uint32_t token,const RE::hkbBehaviorGraph* graph)
{
    return graph && token && token<=size(links) && links[token-1].key==reinterpret_cast<uintptr_t>(graph);
}

void attach(const RE::hkbBehaviorGraph* graph, uint32_t slot, bool player)
{
    if (!current || current->graph != graph) return;
    current->slot = slot;
    ++current->queries;
    if (!player) return;
    const auto request = atomic_ref(capture->request).load(memory_order_acquire);
    auto previous = queued.load();
    if (request == previous + 1 && request <= 3 && queued.compare_exchange_strong(previous, request))
        SKSE::GetTaskInterface()->AddTask([request] { runCommand(request); });
}

void disable() { disabled.store(true); contact::disable(); animation::disable(); }

float loopDuration(uint32_t slot) { return slot<size(durations) ? durations[slot] : 0; }

void clearHistory()
{
    for (auto& link : links) link.pending=UINT32_MAX;
    contact::clearCapture();
}

void clearCapture()
{
    clearHistory();
    for (auto& link : links) {
        link.key=0;
        link.step=0;
    }
    fill_n(clones,size(clones),0);
    animation::clearCapture();
}

bool install(Capture* output, Unqueried unqueried, void (*spawn)(), bool inspect, bool surveyGaits, bool manualStart)
{
    if (!SKSE::GetTaskInterface()) return false;
    capture = output;
    waitForStart = manualStart;
    recordUnqueried = unqueried;
    inspectActors = inspect;
    surveyForward = surveyGaits;
    spawnActors = spawn;
    blenderTable = REL::ID(226277).address();
    childTable = REL::ID(226275).address();
    clipTable = REL::ID(226785).address();
    controlTable = REL::ID(232980).address();
    cameraTable = REL::ID(214859).address();
    playerTable = REL::ID(208040).address();
    playerSingleton = reinterpret_cast<RE::Actor**>(REL::ID(403521).address());
    queueUpdate = reinterpret_cast<Rebuild>(REL::ID(40255).address());
    const auto updateSlot = REL::ID(220287).address() + 5 * sizeof(uintptr_t);
    const auto generateSlot = blenderTable + 0x17 * sizeof(uintptr_t);
    update = reinterpret_cast<Update>(REL::ID(58329).address());
    generate = reinterpret_cast<Generate>(REL::ID(59528).address());
    const Update updateHook = graphUpdate;
    const Generate generateHook = blenderGenerate;
    if (!REL::safe_write(updateSlot, &updateHook, sizeof(updateHook), &update, sizeof(update))) return false;
    if (REL::safe_write(generateSlot, &generateHook, sizeof(generateHook), &generate, sizeof(generate))) return true;
    disable();
    return false;
}
}
