#pragma once

#include "inspector.h"
#include "contact.h"
#include <atomic>
#include <vector>

namespace animation {
    using std::uint32_t;
    inline constexpr uint32_t combatTrial = 7;
    struct Delta {
        uint32_t ready, draw, actor, clip, step;
        float time, rate, weight, dt, scale, delta[3], position[3], yaw;
        uint32_t mirrored, contributors;
        float agent[3];
    };
    struct Source {
        uint32_t kind, id, flags;
        float time;
        char name[64];
    };
    struct Live {
        uint32_t ready, actor, clip, binding, count, truncated;
        float local, clock, duration, playback;
        Source sources[24];
    };
    static_assert(sizeof(Live) == 1960);
    struct Capture {
        uint32_t status, revision, clip, field, index;
        float old, value;
        char path[256], result[128];
        uint32_t count;
        Delta samples[8192];
        Live live[8192];
    };
    static_assert(sizeof(Delta) == 88 && offsetof(Capture, samples) == 416);
    struct Event { char name[128]; float time; uint32_t resolved; char source[384]; };
    static_assert(sizeof(Event) == 520);
    struct Translation { float time, xyz[3]; };
    struct Rotation { float time, xyzw[4]; };
    struct Clip {
        char name[128];
        std::int32_t key;
        float playback, start, end, duration;
        std::vector<Event> events;
        std::vector<Translation> translations;
        std::vector<Rotation> rotations;
    };
    struct Edit {
        uint32_t actor, clip;
        float scale;
        bool operator==(const Edit&) const = default;
    };
    struct Editor {
        char project[32];
        uint32_t trial;
        std::vector<Clip> clips;
        Capture* capture;
        contact::Capture* events;
        std::atomic_uint32_t watch{UINT32_MAX};
    };
    extern Editor editor;
    bool install(Capture& data, uint32_t& draws, bool dormant=false);
    bool open(Capture& data, uint32_t trial);
    void disable();
    void clearCapture();
    void clearDraft();
    void publish(Edit edit);
    void replay(uint32_t form, const char* event, uint32_t privateRequest=0);
    bool draw(const inspector::ActorRow& row, float scale, unsigned tick);
    void trajectory(uint32_t form, uint32_t clip, float scale, float width, float top);
}
