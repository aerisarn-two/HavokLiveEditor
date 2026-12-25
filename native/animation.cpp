#include <SKSE/Impl/PCH.h>
#include <SKSE/Trampoline.h>
#include <RE/A/Actor.h>
#include <fstream>
#include "animation.h"
#include "sets.h"
#include "reload.h"
#include "graph.h"
#include "desktop.h"
#include "capture_gate.h"

namespace animation {
Editor editor{};
namespace {
    using namespace std;
    struct Movement {
        uintptr_t keys;
        uint32_t count;
        byte rest[28];
    };
    static_assert(sizeof(Movement) == 0x28);
    struct Match { const void* clip; const Movement* motion; };
    struct Playing {
        RE::BSFixedString name;
        float rate, unknown, weight, time;
        uint8_t mirrored;
        byte rest[7];
    };
    static_assert(sizeof(Playing) == 32 && offsetof(Playing, time) == 0x14 && offsetof(Playing, mirrored) == 0x18);
    using Lookup = bool (*)(void*, const RE::BSFixedString*, const Playing*, Match*);
    using Step = bool (*)(RE::Actor*, float, float*, float*, bool*);
    using Sample = void (*)(const Movement*, float, float*);
    Lookup lookup;
    Step step;
    Sample sample;
    float (*decodeHalf)(uint16_t);
    uintptr_t actorTable;
    uint32_t* draws;
    atomic_bool disabled, listening;
    atomic<shared_ptr<const Edit>> active;
    constexpr size_t maxKeys = 256;
    // Number agent calls, not render frames or clip lookups. A blend can
    // read several clips at the same position in one call to 32703.
    struct Counter { atomic_uint32_t form, sequence; };
    Counter counters[128]{};
    uint32_t nextStep(uint32_t form)
    {
        if (!form) return 0;
        for (auto& c : counters) {
            uint32_t empty = 0;
            if (c.form.load() == form || c.form.compare_exchange_strong(empty,form) || empty == form)
                return ++c.sequence;
        }
        return 0;
    }
    struct Scope {
        RE::Actor* actor;
        float dt;
        shared_ptr<const Edit> edit;
        uint32_t sequence;
        uint32_t last, count;
        Movement block;
        alignas(16) byte keys[maxKeys * 14];
    };
    thread_local Scope* current;

    bool delta(RE::Actor* actor, float dt, float* xyz, float* turn, bool* flag)
    {
        desktop::CaptureGate gate;
        if (!gate || !listening || disabled) return step(actor,dt,xyz,turn,flag);
        const bool eligible = actor && *reinterpret_cast<uintptr_t*>(actor) == actorTable;
        Scope scope{actor, dt, eligible ? active.load() : nullptr, eligible ? nextStep(actor->GetFormID()) : 0};
        const auto outer = exchange(current, eligible ? &scope : nullptr);
        const bool ok = step(actor, dt, xyz, turn, flag);
        current = outer;
        // The returned vector already includes rotation, mirror, blend
        // normalization and actor scale. Publish only after 32703 returns.
        while (scope.last) {
            auto& d = editor.capture->samples[scope.last-1];
            scope.last = d.contributors;
            d.contributors = ok ? scope.count : 0;
            if (ok) memcpy(d.agent,xyz,sizeof(d.agent));
            atomic_ref(d.ready).store(1);
        }
        return ok;
    }

    // The returned block lives through both translation and rotation samples in 32703.
    // Only the translation vector array is private; the original cache stays immutable.
    bool scaled(Scope& s, const Movement& m, const Clip& clip, float scale)
    {
        if (!(m.keys & 1) || m.keys == 1 || !m.count || m.count > maxKeys ||
            m.count != clip.translations.size()) return false;
        memcpy(s.keys, reinterpret_cast<const void*>(m.keys & ~uintptr_t(1)), m.count * 14);
        for (size_t i = 0; i < m.count; ++i) {
            const auto& key = clip.translations[i];
            uint16_t half;
            memcpy(&half, s.keys + 12*m.count + 2*i, 2);
            const auto time = decodeHalf(half);
            if (!isfinite(time) || abs(time-key.time) > .0005f * key.time) return false;
            for (size_t j = 0; j < 3; ++j) {
                auto p = s.keys + 12*i + 4*j;
                float v;
                memcpy(&v, p, 4);
                if (!isfinite(v) || abs(v - key.xyz[j]) > .0001f) return false;
                v *= scale;
                memcpy(p, &v, 4);
            }
        }
        s.block = m;
        s.block.keys = reinterpret_cast<uintptr_t>(s.keys) | 1;
        return true;
    }

    bool resolve(void* manager, const RE::BSFixedString* project, const Playing* playing, Match* result)
    {
        const bool ok = lookup(manager, project, playing, result);
        auto s = current;
        if (!ok || !s || !result->clip || !result->motion || !(playing->weight > 0) ||
            strcmp(project->c_str(), editor.project)) return ok;
        const auto it = find_if(editor.clips.begin(), editor.clips.end(), [&](const Clip& c) {
            return !strcmp(c.name, playing->name.c_str());
        });
        if (it == editor.clips.end()) return ok;
        auto& capture = *editor.capture;
        const auto slot = atomic_ref(capture.count).fetch_add(1);
        if (slot >= size(capture.samples)) {
            disabled = true;
            return ok;
        }
        auto& d = capture.samples[slot];
        d.draw = atomic_ref(*draws).load();
        d.actor = s->actor->GetFormID();
        d.step = s->sequence;
        d.clip = uint32_t(it-editor.clips.begin());
        d.scale = 1;
        if (s->edit && s->edit->actor == d.actor && s->edit->clip == d.clip &&
            scaled(*s, *result->motion, *it, s->edit->scale)) {
            result->motion = &s->block;
            d.scale = s->edit->scale;
        }
        d.time = playing->time;
        d.rate = playing->rate;
        d.weight = playing->weight;
        d.dt = s->dt;
        const auto position = s->actor->GetPosition();
        memcpy(d.position, &position, sizeof(d.position));
        d.yaw = s->actor->GetAngleZ();
        d.mirrored = playing->mirrored != 0;
        float a[3]{}, b[3]{};
        sample(result->motion, d.time-d.dt*d.rate, a);
        sample(result->motion, d.time, b);
        for (int i = 0; i < 3; ++i) d.delta[i] = (b[i]-a[i])*d.weight;
        d.contributors = exchange(s->last,slot+1); // Private chain until the step is complete.
        ++s->count;
        return ok;
    }

    bool load()
    {
        ifstream input(desktop::file("hle-animation.bin"), ios::binary);
        auto read = [&](auto& v) { return bool(input.read(reinterpret_cast<char*>(&v), sizeof(v))); };
        uint32_t n;
        if (!read(editor.project) || !*editor.project || editor.project[31] || !read(n) || !n || n > 8192 ||
            !read(editor.trial) || editor.trial > graphtrace::trial) return false;
        editor.clips.resize(n);
        for (auto& c : editor.clips) {
            uint32_t events, xyz, quat;
            if (!read(c.name) || !*c.name || c.name[127] || !read(c.key) ||
                !read(c.playback) || !read(c.start) || !read(c.end) || !read(c.duration) ||
                !isfinite(c.playback) || !isfinite(c.start) || !isfinite(c.end) || !isfinite(c.duration) ||
                !read(events) || !read(xyz) || !read(quat) || max({events, xyz, quat}) > 4096) return false;
            c.events.resize(events);
            c.translations.resize(xyz);
            c.rotations.resize(quat);
            for (auto& e : c.events)
                if (!read(e) || e.name[127] || !isfinite(e.time) || e.resolved > 2 || e.source[383]) return false;
            for (auto& t : c.translations) if (!read(t) || !isfinite(t.time)) return false;
            for (auto& r : c.rotations) if (!read(r) || !isfinite(r.time)) return false;
        }
        return input.peek() == EOF;
    }

    bool calls(uintptr_t at, uintptr_t target)
    {
        int32_t offset;
        memcpy(&offset, reinterpret_cast<const void*>(at+1), 4);
        return *reinterpret_cast<const uint8_t*>(at) == 0xe8 && at+5+offset == target;
    }
}

bool open(Capture& data, uint32_t trial)
{
    if (!load() || data.path[255] || data.count || data.status > 1 ||
        (trial!=UINT32_MAX && editor.trial!=trial)) return false;
    editor.capture = &data;
    listening = true;
    return true;
}

bool install(Capture& data, uint32_t& uiDraws, bool dormant)
{
    if (!dormant && !open(data,UINT32_MAX)) return false;
    draws = &uiDraws;
    actorTable = REL::ID(207886).address();
    const auto caller = REL::ID(42246).address()+0xff;
    const auto query = REL::ID(32703).address()+0x1e8;
    if (!calls(caller, REL::ID(32703).address()) || !calls(query, REL::ID(32573).address())) return false;
    lookup = reinterpret_cast<Lookup>(REL::ID(32573).address());
    step = reinterpret_cast<Step>(REL::ID(32703).address());
    sample = reinterpret_cast<Sample>(REL::ID(32578).address());
    decodeHalf = reinterpret_cast<decltype(decodeHalf)>(REL::ID(76218).address());
    auto& trampoline = SKSE::GetTrampoline();
    if (trampoline.free_size() < 32) return false;
    trampoline.write_call<5>(query, resolve);
    trampoline.write_call<5>(caller, delta);
    return sets::install(uiDraws,dormant);
}

void disable() { disabled = true; sets::disable(); reload::disable(); graphtrace::disable(); }

void clearCapture()
{
    listening=false;
    disabled=false;
    active.store(nullptr);
    editor.capture=nullptr;
    editor.clips.clear();
    editor.trial=0;
    editor.watch=UINT32_MAX;
    *editor.project=0;
    for (auto& c:counters) { c.form=0; c.sequence=0; }
    clearDraft();
    sets::clearCapture();
    reload::clearCapture();
}

void publish(Edit edit)
{
    auto old = active.load();
    if (old && *old == edit) return;
    if (edit.actor && edit.clip < editor.clips.size() && edit.scale >= .25f && edit.scale <= 2 && edit.scale != 1)
        active.store(std::make_shared<const Edit>(edit));
    else if (old) active.store(nullptr);
}
}
