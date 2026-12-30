#include <SKSE/Impl/PCH.h>
#include <RE/A/AIProcess.h>
#include <RE/A/Actor.h>
#include <RE/B/BSAnimationGraphEvent.h>
#include <RE/B/BSFadeNode.h>
#include <RE/B/BShkbAnimationGraph.h>
#include <RE/H/HighProcessData.h>
#include <RE/H/hkbFootIkDriver.h>
#include <RE/N/NiNode.h>
#include <RE/P/PlayerControls.h>
#include "contact.h"
#include "graph.h"

#include "capture_gate.h"
namespace contact {
namespace {
    using namespace std;
    using Handler = void (*)(void*, void**);
    using Receiver = RE::BSEventNotifyControl (*)(void*, const RE::BSAnimationGraphEvent*, void*);
    Handler handle;
    Receiver receive;
    Capture* capture;
    Survey* survey;
    RE::Actor** player;
    RE::PlayerControls** controls;
    uintptr_t nodeTable, driverTable, controlsTable, providerTable, actorTable;
    uint32_t *phase, *camera, *completed;
    atomic_bool disabled;
    atomic_bool stopRequested;
    atomic<float> forwardInput;
    atomic_uint32_t latest{UINT32_MAX};
    atomic_uint32_t published{UINT32_MAX};
    struct ActorTrack {
        atomic_uint32_t form{}, latest{UINT32_MAX};
        uint32_t step{};
    };
    ActorTrack tracks[128];
    uint32_t previousSlot[8192];
    atomic<float> request, angle, walk, run;
    uint32_t token, lastStep;
    float elapsed, total;

    template <class T>
    T read(const void* ptr, ptrdiff_t offset = 0)
    {
        T value;
        memcpy(&value, static_cast<const byte*>(ptr) + offset, sizeof(value));
        return value;
    }

    void finish(uint32_t code)
    {
        if (capture->mode != 4) atomic_ref(*phase).store(2);
        atomic_ref(capture->done).store(code);
        atomic_ref(*camera).store(2);
    }

    void movement(void* agent, void** args)
    {
        if (disabled || !*player || !*controls || !args || !args[1] ||
            read<uintptr_t>(*player) != actorTable || read<uintptr_t>(*controls) != controlsTable ||
            read<uintptr_t>(agent, -8) != reinterpret_cast<uintptr_t>(*player) + 0xc0 ||
            read<uintptr_t>(*player, 0xc0) != providerTable || atomic_ref(*completed).load() != 1 ||
            atomic_ref(capture->done).load()) {
            handle(agent, args);
            return;
        }
        auto& data = (*controls)->data;
        const auto oldInput = data.moveInputVec;
        const auto oldRun = data.running;
        const auto forward = capture->mode == 1 ? capture->input : forwardInput.load();
        if (forward > 0) {
            data.moveInputVec = RE::NiPoint2(0, forward);
            data.running = false;
        }
        handle(agent, args);
        if (forward > 0) {
            data.moveInputVec = oldInput;
            data.running = oldRun;
        }
        angle = read<float>(args[1], 8);
        request = read<float>(args[1], 12);
        const auto process = (*player)->GetActorRuntimeData().currentProcess;
        if (process && process->high) {
            const auto& type = process->high->currentMovementType;
            if (strcmp(type.typeName.c_str(), "NPCDefault") == 0) {
                walk = type.defaultData.speeds[2][0];
                run = type.defaultData.speeds[2][1];
                return;
            }
        }
        walk = run = 0;
    }

    RE::BSEventNotifyControl event(void* sink, const RE::BSAnimationGraphEvent* e, void* source)
    {
        desktop::CaptureGate gate;
        if (!gate || disabled || !e || !e->holder ||
            reinterpret_cast<uintptr_t>(sink) != reinterpret_cast<uintptr_t>(e->holder) + 0x30)
            return receive(sink, e, source);
        auto slot = latest.load();
        if (capture->mode == 4 || capture->mode == 7) {
            slot = UINT32_MAX;
            const auto form = e->holder->GetFormID();
            for (auto& track : tracks) {
                if (!form || track.form != form) continue;
                if (slot != UINT32_MAX) return receive(sink, e, source);
                slot = track.latest;
            }
        }
        if (slot < size(capture->poses)) {
            const auto index = atomic_ref(capture->events).fetch_add(1);
            if (index < size(capture->tags)) {
                auto& tag = capture->tags[index];
                tag.slot = slot;
                strncpy_s(tag.tag, e->tag.c_str(), _TRUNCATE);
                graphtrace::receipt(slot,tag.tag);
                atomic_ref(tag.ready).store(1);
            }
        }
        return receive(sink, e, source);
    }

    const Rig* rigFor(const RE::BShkbAnimationGraph& wrapper)
    {
        for (const auto& rig : survey->rigs)
            if (*rig.project && !strncmp(wrapper.projectName.c_str(), rig.project, sizeof(rig.project))) return &rig;
        return nullptr;
    }

    void supports(const RE::BShkbAnimationGraph& wrapper, const Rig& rig, Support& result, Pose& pose)
    {
        if (capture->mode==7 && capture->key==2436) {
            // The linked bone table can alias distal nodes to NPC Root.
            // Resolve on this generation's bound model, never a cached node.
            if (!wrapper.rootNode) return;
            for (unsigned i=0;i<size(rig.markers);++i) {
                const auto& m=rig.markers[i];
                if (!*m.name || m.name[63]) break;
                auto n=wrapper.rootNode->GetObjectByName(RE::BSFixedString(m.name));
                if (!n || !n->name.c_str() || strcmp(n->name.c_str(),m.name)) continue;
                memcpy(result.xyz[i],&n->world.translate,sizeof(result.xyz[i]));
                result.direct|=1u<<i;
            }
            return;
        }
        const auto& nodes = wrapper.boneNodes;
        if (!nodes.data() || nodes.size() > 1024 || nodes.size() > nodes.capacity()) return;
        for (const auto& entry : nodes) {
            const auto node = entry.node;
            if (!node || read<uintptr_t>(node) != nodeTable) continue;
            const auto name = node->name.c_str();
            if (!name || !*name) continue;
            for (unsigned i = 0; i < size(rig.markers); ++i) {
                const auto& m = rig.markers[i];
                if (!*m.name) break;
                const unsigned bit = 1u << i;
                if (!strncmp(name, m.name, sizeof(m.name))) {
                    memcpy(result.xyz[i], &node->world.translate, sizeof(result.xyz[i]));
                    result.direct |= bit;
                    result.projected &= ~bit;
                } else if (!strncmp(name, m.parent, sizeof(m.parent))) {
                    if (capture->mode==4 && i<4) {
                        memcpy(result.xyz[4+i],&node->world.translate,sizeof(result.xyz[4+i]));
                        pose.flags|=bit;
                    }
                    if (result.direct & bit) continue;
                    const auto p = node->world * RE::NiPoint3(m.offset[0], m.offset[1], m.offset[2]);
                    memcpy(result.xyz[i], &p, sizeof(result.xyz[i]));
                    result.projected |= bit;
                }
            }
        }
        if (capture->mode!=4) return;
        auto driver=wrapper.characterInstance.footIkDriver.get();
        if (!driver || read<uintptr_t>(driver)!=driverTable || driver->disableFootIk ||
            !driver->internalLegData.data()) return;
        const auto count=driver->internalLegData.size();
        if (count<1 || count>8 || count>driver->internalLegData.capacity()) return;
        pose.flags|=unsigned(count)<<8;
        for (int i=0;i<count;++i)
            if (driver->internalLegData[i].isPlantedMS) pose.flags|=1u<<(16+i);
    }

    void bones(const RE::BShkbAnimationGraph& wrapper, Pose& pose)
    {
        const auto& nodes = wrapper.boneNodes;
        if (!nodes.data() || nodes.size() > 1024 || nodes.size() > nodes.capacity()) return;
        for (const auto& entry : nodes) {
            const auto node = entry.node;
            if (!node || read<uintptr_t>(node) != nodeTable) continue;
            const char* name = node->name.c_str();
            if (capture->mode == 7) {
                // Stock rig slots 35–38 alias NPC Root in boneNodes. Project
                // their rest offsets through the four live phalanx transforms.
                constexpr const char* parents[]{"HorseLPhalangesManus", "HorseFrontRLegPhalangesManus",
                                                "HorseLPhalanxPrima", "HorseRPhalanxPrima"};
                constexpr RE::NiPoint3 offsets[]{{.134776f,-1.155800f,13.489124f}, {-.134777f,-1.155800f,13.489129f},
                                                  {.086998f,.799698f,10.385780f}, {-.086996f,.799690f,10.385784f}};
                for (int i = 0; i < 4; ++i) {
                    if (strcmp(name, parents[i])) continue;
                    auto xyz = i < 2 ? pose.feet[i] : pose.ground[i-2];
                    const auto hoof = node->world * offsets[i];
                    memcpy(xyz, &hoof, sizeof(pose.feet[0]));
                    pose.flags |= 1u << i;
                }
                continue;
            }
            const int side = !strcmp(name, "NPC L Foot [Lft ]") ? 0 : !strcmp(name, "NPC R Foot [Rft ]") ? 1 : -1;
            if (side < 0) continue;
            memcpy(pose.feet[side], &node->world.translate, sizeof(pose.feet[side]));
            pose.flags |= 1u << side;
        }
        if (capture->mode == 7) return;
        const auto driver = wrapper.characterInstance.footIkDriver.get();
        if (!driver || read<uintptr_t>(driver) != driverTable || driver->disableFootIk ||
            !driver->internalLegData.data() || driver->internalLegData.size() != 2) return;
        pose.flags |= 4;
        static_assert(sizeof(RE::hkbFootIkDriver::InternalLegData) == 0x30);
        for (int i = 0; i < 2; ++i) {
            const auto& leg = driver->internalLegData[i];
            memcpy(pose.ground[i], leg.groundPosition, sizeof(pose.ground[i]));
            if (leg.hitSomething) pose.flags |= 8u << i;
            if (leg.isPlantedMS) pose.flags |= 32u << i;
        }
    }
}

void bind(Survey& value) { survey = &value; }

uint32_t retire(uint32_t graph)
{
    if (!graph || graph>size(tracks)) return 0;
    auto& track=tracks[graph-1];
    track.latest=UINT32_MAX;
    return track.form.exchange(0);
}

void observeActor(const RE::BShkbAnimationGraph& wrapper, uint32_t slot, uint32_t graph, uint32_t step)
{
    if (!capture || (capture->mode != 4 && capture->mode != 7) || disabled || atomic_ref(*completed).load() != 1 ||
        atomic_ref(capture->done).load() || !graph || graph > size(tracks) ||
        !strcmp(wrapper.projectName.c_str(), "FirstPerson")) return;
    const auto rig = survey && (capture->key==2435 || (capture->mode==7 && capture->key==2436))
        ? rigFor(wrapper) : nullptr;
    if (capture->mode==4 && capture->key==2435 && !rig) return;
    if (capture->mode == 7 && capture->key != 2436 && !rig &&
        (capture->key != 2434 || strcmp(wrapper.projectName.c_str(), "HorseProject"))) return;
    auto& track = tracks[graph-1];
    const auto form = wrapper.holder->GetFormID();
    const auto previous = track.latest.exchange(UINT32_MAX);
    if ((capture->key!=2436 || rig) && previous!=UINT32_MAX && track.form==form && step==track.step+1) {
        auto& pose = capture->poses[previous];
        if (rig) supports(wrapper, *rig, survey->frames[previous],pose);
        else bones(wrapper, pose);
        atomic_ref(pose.ready).store(1);
    }
    track.step = step;
    track.form = form;
    track.latest = slot;
    if (capture->mode==7 && capture->key!=2436 && wrapper.holder == *player && slot >= 7400) finish(1);
}

void observe(const RE::BShkbAnimationGraph& wrapper, uint32_t slot, uint32_t graph, uint32_t step,
             float dt, bool walking)
{
    if (!capture || capture->mode == 4 || capture->mode == 7 || disabled || atomic_ref(*completed).load() != 1 || atomic_ref(capture->done).load()) return;
    if (!graph || (token && (graph != token || step != lastStep + 1))) {
        finish(2);
        return;
    }
    token = graph;
    lastStep = step;
    // The update precedes generation and IK. The scene nodes still hold the previous pose.
    const auto previous = latest.exchange(slot);
    previousSlot[slot] = previous;
    if (previous != UINT32_MAX) {
        auto& pose = capture->poses[previous];
        bones(wrapper, pose);
        pose.angle = angle;
        pose.request = request;
        pose.walk = walk;
        pose.run = run;
        atomic_ref(pose.ready).store(1);
        published.store(previous);
    }
    total += dt;
    if (capture->mode == 1 && walking && request > 0) {
        elapsed += dt;
        if (elapsed >= 4.5f) {
            elapsed = 0;
            if (atomic_ref(*phase).load() == 2) finish(1);
            else atomic_ref(*phase).fetch_add(1);
        }
    }
    if (capture->mode == 1 && total > 20) finish(3);
    if (capture->mode >= 2 && (stopRequested || slot >= 8000 || total >= 90)) finish(1);
}

void disable() { disabled = true; }
void clearCapture()
{
    for (auto& track : tracks) {
        track.form=0;
        track.latest=UINT32_MAX;
        track.step=0;
    }
}
uint32_t lastPose() { return published.load(); }
uint32_t previousPose(uint32_t slot) { return previousSlot[slot]; }

void control(float forward, bool stop)
{
    forwardInput.store(forward == 0.74f || forward == 0.71f ? forward : 0);
    if (stop) stopRequested.store(true);
}

bool install(Capture& data, uint32_t& state, uint32_t& view, uint32_t& ack)
{
    if (!data.mode) return true;
    if (data.mode == 1 && data.input != 0.74f && data.input != 0.71f) return false;
    capture = &data;
    phase = &state;
    camera = &view;
    completed = &ack;
    player = reinterpret_cast<RE::Actor**>(REL::ID(403521).address());
    controls = reinterpret_cast<RE::PlayerControls**>(REL::ID(400864).address());
    controlsTable = REL::ID(208694).address();
    actorTable = REL::ID(208040).address();
    providerTable = REL::ID(208052).address();
    driverTable = REL::ID(220334).address();
    nodeTable = REL::ID(237098).address();
    handle = reinterpret_cast<Handler>(REL::ID(41996).address());
    receive = reinterpret_cast<Receiver>(REL::ID(37997).address());
    const Handler onMovement = movement;
    const Receiver onEvent = event;
    if (!REL::safe_write(REL::ID(208044).address() + 8, &onEvent, 8, &receive, 8)) return false;
    if (data.mode == 4 || data.mode == 7) {
        if (!REL::safe_write(REL::ID(207890).address() + 8, &onEvent, 8, &receive, 8)) return false;
    } else if (!REL::safe_write(REL::ID(208383).address() + 16, &onMovement, 8, &handle, 8)) return false;
    if (data.mode!=4 || data.key!=2436) atomic_ref(view).store(1);
    return true;
}
}
