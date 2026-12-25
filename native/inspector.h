#pragma once

#include <cstdint>
#include "movement.h"
namespace calibration { struct Frame; }

namespace inspector {
    struct Point { float x, y; };
    struct Applied {
        std::uint32_t form, graph, point;
        std::int32_t state;
        float heading, x;
    };
    static_assert(sizeof(Applied) == 24);
    struct Save {
        std::uint32_t status, revision;
        char project[32];
        std::int32_t state;
        std::uint32_t ordinal, point;
        float heading, oldX, y, x;
        char path[256], result[128];
    };
    static_assert(sizeof(Save) == 452);
    void bind(Save& save);
    float preview(std::uint32_t graph, std::uint32_t form, const char* project, std::int32_t state,
                  float direction, float goal, float baseline, Applied& applied, std::uint32_t& revision);
    struct ActorRow {
        std::uint32_t form, graph, step, slot, binding;
        std::int32_t state;
        char name[44], project[32], clip[48];
        bool queried, enabled, stored, jump, sameLoop;
        float goal, direction, sampled, effective, after, world, weight, localTime, playback, rate;
        movement::Limits limits;
    };
    struct Snapshot {
        std::uint32_t slot, phase, step, key;
        float baseWalk, baseRun, walk, run, request, goal, direction, sampled, effective;
        float weight, localTime, clipRate, worldSpeed, authoredSpeed, drift;
        bool enabled, forward, generated, moving, manual, smoke;
        char foot[12];
        Point segment[3];
        float editedX;
        std::uint32_t count, updates, tuningGraph;
        ActorRow actors[128];
    };
    struct Controls {
        float editedX, forward;
        bool preview, finish;
    };
    bool isStandalone();
    bool captureAvailable();
    bool closing();
    void recycle();
    void clearActors();
    bool captureActive(bool start, bool stop);
    bool snapshot(Snapshot& data);
    bool stride(const ActorRow& row,calibration::Frame& sample,unsigned& slot);
    bool hasMarkers();
    void submit(const Controls& controls);
    void drawn();
    void finishSurvey();
    bool loadActors();
    bool loadCurves();
    void actorInput(void* window);
    bool actors(const Snapshot& data);
    bool editingLimits();
    std::uint32_t galleryFrame();
    void tuning(const Snapshot& data, float scale);
    bool install(void* chain, bool survey = false);
}
