#include <SKSE/Impl/PCH.h>
#include <RE/A/AIProcess.h>
#include <RE/A/Actor.h>
#include <RE/B/BGSMovementType.h>
#include <RE/H/HighProcessData.h>
#include <RE/T/TESDataHandler.h>
#include "movement.h"
#include "capture_gate.h"

namespace movement {
namespace {
    using namespace std;
    using Speeds = RE::Movement::MaxSpeeds;
    using Provider = bool (*)(void*, Speeds*);
    Provider original;
    uintptr_t characterTable, playerTable;
    Capture* capture;
    uint32_t *draws, *completed, *done;
    atomic_bool disabled;
    atomic<shared_ptr<const Edit>> active;
    struct Type {
        uint32_t id;
        char name[32];
        float base[8];
    };
    vector<Type> types;

    bool getSpeeds(void* provider, Speeds* output)
    {
        const bool ok = original(provider, output);
        desktop::CaptureGate gate;
        if (!gate || !ok || !output || disabled || atomic_ref(*completed).load() != 1 || atomic_ref(*done).load())
            return ok;
        auto* actor = reinterpret_cast<RE::Actor*>(static_cast<byte*>(provider) - 0xc0);
        const auto table = *reinterpret_cast<uintptr_t*>(actor);
        if (table != characterTable && table != playerTable) return ok;
        const auto process = actor->GetActorRuntimeData().currentProcess;
        if (!process || !process->high) return ok;
        const auto& cached = process->high->currentMovementType;
        // Only a named, matching copy is eligible. Never write into the process cache.
        if (output == &cached.defaultData || memcmp(output, &cached.defaultData, sizeof(Speeds))) return ok;
        const char* name = cached.typeName.c_str();
        if (!name || !*name) return ok;
        const auto type = find_if(types.begin(), types.end(), [&](const Type& t) { return !strcmp(t.name, name); });
        if (type == types.end()) return ok;
        for (unsigned i = 0; i < 4; ++i)
            for (float v : output->speeds[i])
                if (!(v >= 0 && v < 100000)) return ok;
        const auto slot = atomic_ref(capture->count).fetch_add(1);
        if (slot >= size(capture->reads)) {
            disabled = true;
            return ok;
        }
        auto& sample = capture->reads[slot];
        sample.actor = actor->GetFormID();
        sample.type = type->id;
        sample.draw = atomic_ref(*draws).load();
        memcpy(sample.stock, output->speeds, sizeof(sample.stock));
        if (auto edit = active.load()) {
            sample.edit = *edit;
            if (sample.actor == edit->actor && sample.type == edit->type) {
                for (unsigned i = 0; i < 4; ++i) {
                    auto& pair = output->speeds[i];
                    const float walk = pair[0] * (edit->scale[2*i] / 1000.f);
                    const float run = pair[1] * (edit->scale[2*i+1] / 1000.f);
                    if (walk > run) continue;
                    pair[0] = walk;
                    pair[1] = run;
                }
            }
        }
        memcpy(sample.effective, output->speeds, sizeof(sample.effective));
        atomic_ref(sample.ready).store(1);
        return ok;
    }
}

bool install(Capture& output, uint32_t& uiDraws, uint32_t& camera, uint32_t& finished)
{
    auto* data = RE::TESDataHandler::GetSingleton();
    if (!data || output.count) return false;
    using Lookup = const RE::BGSMovementType* (*)(const RE::BSFixedString*);
    const auto lookup = reinterpret_cast<Lookup>(REL::ID(23727).address());
    for (const auto* record : data->GetFormArray<RE::BGSMovementType>()) {
        if (!record || *reinterpret_cast<const uintptr_t*>(record) != REL::ID(195269).address()) continue;
        const auto& source = record->movementTypeData;
        const auto name = source.typeName.c_str();
        if (!name || !*name || strnlen(name, 32) == 32) continue;
        // DefaultSpider_MT occurs twice. Use the same MNAM winner as the graph resolver.
        if (lookup(&source.typeName) != record) continue;
        Type type{record->GetFormID()};
        strcpy_s(type.name, name);
        memcpy(type.base, source.defaultData.speeds, sizeof(type.base));
        types.push_back(type);
    }
    if (types.empty()) return false;
    capture = &output;
    draws = &uiDraws;
    completed = &camera;
    done = &finished;
    characterTable = REL::ID(207886).address();
    playerTable = REL::ID(208040).address();
    original = reinterpret_cast<Provider>(REL::ID(38029).address());
    const Provider hook = getSpeeds;
    for (auto id : {207898, 208052}) {
        if (!REL::safe_write(REL::ID(id).address() + 8*sizeof(Provider), &hook, sizeof(hook),
                             &original, sizeof(original))) {
            disable();
            return false;
        }
    }
    return true;
}

void disable() { disabled = true; }
void clearCapture() { active.store(nullptr); disabled=false; }

void publish(Edit edit)
{
    if (!edit.actor || !edit.type || any_of(begin(edit.scale), end(edit.scale),
            [](auto scale) { return scale < 250 || scale > 2000; }))
        active.store(nullptr);
    else active.store(make_shared<const Edit>(edit));
}

void snapshot(uint32_t actor, Limits& limits)
{
    if (!capture || disabled) return;
    const auto count = min<uint32_t>(atomic_ref(capture->count).load(), size(capture->reads));
    for (auto i = count; i; --i) {
        auto& sample = capture->reads[i-1];
        if (!atomic_ref(sample.ready).load() || sample.actor != actor) continue;
        limits.last = sample;
        for (const auto& type : types) {
            if (type.id != sample.type) continue;
            strcpy_s(limits.name, type.name);
            memcpy(limits.base, type.base, sizeof(type.base));
            break;
        }
        return;
    }
}
}
