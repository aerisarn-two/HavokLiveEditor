#pragma once

#include <cstdint>
#include <cstddef>

namespace RE { class BShkbAnimationGraph; }

namespace contact {
    struct Marker {
        char name[64], parent[64];
        float offset[3];
    };
    struct Rig {
        char project[32];
        Marker markers[8];
    };
    struct Support {
        std::uint32_t direct, projected;
        float xyz[8][3];
    };
    struct Survey {
        Rig rigs[10];
        Support frames[8192];
    };
    static_assert(sizeof(Rig) == 1152 && sizeof(Support) == 104);
    void bind(Survey& survey);
    struct Pose {
        std::uint32_t ready, flags;
        float feet[2][3], ground[2][3], angle, request, walk, run;
    };
    struct Event {
        std::uint32_t ready, slot;
        char tag[56];
    };
    struct ActorName {
        std::uint32_t form;
        char name[44];
    };
    struct Capture {
        std::uint32_t mode, done, events, draws;
        float input, baseWalk, baseRun, duration, distance;
        std::uint32_t key;
        Pose poses[8192];
        Event tags[512];
    };
    static_assert(sizeof(Pose) == 72 && sizeof(Event) == 64 && offsetof(Capture, poses) == 40);

    bool install(Capture& data, std::uint32_t& phase, std::uint32_t& camera, std::uint32_t& completed);
    void disable();
    void clearCapture();
    void control(float forward, bool stop);
    std::uint32_t lastPose();
    std::uint32_t previousPose(std::uint32_t slot);
    std::uint32_t retire(std::uint32_t graph);
    void observeActor(const RE::BShkbAnimationGraph& wrapper, std::uint32_t slot,
                      std::uint32_t graph, std::uint32_t step);
    void observe(const RE::BShkbAnimationGraph& wrapper, std::uint32_t slot,
                 std::uint32_t graph, std::uint32_t step, float dt, bool walking);
}
