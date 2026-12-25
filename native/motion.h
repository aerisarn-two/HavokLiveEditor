#pragma once

#include <RE/H/hkbBehaviorGraph.h>

namespace motion {
    struct Clip {
        char name[48];
        std::uint32_t binding, flags, referenceFrame;
        float knot, playback, control, localTime, translation[3];
    };

    struct Generated {
        std::uint32_t ready;
        float parameter, weight, root[3];
    };

    struct Frame {
        std::uint32_t ready, variable, ladder, active;
        std::uint32_t graph, step;
        float timestep, before, after, position[3], parameter, endWeight;
        Clip clips[2];
        Generated output;
    };
    static_assert(sizeof(Clip) == 88 && sizeof(Frame) == 256);

    struct Capture {
        std::uint32_t request, completed;
        Frame frames[8192];
    };

    using Unqueried = std::uint32_t (*)(const RE::hkbBehaviorGraph*);
    bool install(Capture* capture, Unqueried unqueried = nullptr, void (*spawn)() = nullptr,
                 bool inspect = false, bool surveyGaits = false, bool waitForStart = false);
    void attach(const RE::hkbBehaviorGraph* graph, std::uint32_t slot, bool player);
    std::uint32_t token(const RE::hkbBehaviorGraph* graph);
    std::uint32_t retire(const RE::hkbBehaviorGraph* graph);
    bool retired(std::uint32_t token);
    bool matches(std::uint32_t token,const RE::hkbBehaviorGraph* graph);
    float loopDuration(std::uint32_t slot);
    void disable();
    void clearCapture();
    void clearHistory();
}
