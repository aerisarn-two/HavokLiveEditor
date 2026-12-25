#pragma once

#include "inspector.h"
#include <vector>

namespace RE { class Actor; class BShkbAnimationGraph; }

namespace sets {
    using std::uint32_t;
    struct Save {
        uint32_t status, revision, actor, hands, disk, loaded, attack, old, value, smoke;
        char project[32], file[128], event[128], ranges[512], path[256], result[128];
    };
    static_assert(sizeof(Save)==1224);
    struct Edit {
        uint32_t serial, actor, hands, disk, attack, value;
    };
    struct Attack {
        char event[128], first[128], clips[512];
        int clip;
        uint32_t moving;
        float time, travel;
    };
    struct Header {
        char name[128], swaps[1024], ranges[512];
        int loaded;
        uint32_t files, count;
    };
    struct Resource {
        uint32_t name, extension, folder;
        bool operator==(const Resource&) const = default;
    };
    struct Set : Header {
        std::vector<Resource> resources;
        std::vector<Attack> attacks;
    };
    struct Request {
        uint32_t actor, draw;
        int selected;
        char event[128], inputs[256];
    };
    struct Race {
        uint32_t actor, draw, key;
        int owner;
    };
    struct Prediction : Race {
        bool build;
        uint32_t samples, count, serial, forced;
        float factor, maximum;
        struct Candidate {
            char event[128];
            float source, time, reach, travel;
            bool sampled;
        } attacks[64];
    };
    struct View {
        bool loose;
        uint32_t loaded, fallback;
        Resource firstFallback;
        std::vector<Set> disk;
        std::vector<Request> requests;
        std::vector<Race> races;
        std::vector<Prediction> history;
        bool overflow;
    };
    extern Save* save;
    void publish(const Edit& edit);
    bool install(uint32_t& draws, bool dormant=false);
    bool open();
    void enable();
    bool enabled();
    void disable();
    void clearCapture();
    void clearDraft();
    void inspect(RE::Actor* actor);
    void publishFrame(const RE::BShkbAnimationGraph& graph, uint32_t slot);
    Resource resource(uint32_t slot);
    const View& snapshot();
    void finish();
    void draw(const inspector::ActorRow& row, float scale, float width, float top);
}
