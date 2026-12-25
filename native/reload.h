#pragma once
#include <cstdint>
#include <cstddef>

namespace reload {
    using std::uint32_t;
    constexpr uint32_t trial = 8, capacity = 32*1024*1024;
    struct Change { float oldTime, time; char name[96]; };
    struct Payload {
        uint32_t frames, motion, changes, codec;
        float duration;
        Change events[128];
        char reason[160];
    };
    struct Sample {
        uint32_t ready, actor, draw, revision, applied;
        float local, generated, scene;
        uint32_t partial, flags, binding;
        float sampled, rootZ, motion[3];
    };
    struct Capture {
        uint32_t sequence, consumed, kind, rejected, count, smoke, stop, presented;
        std::byte bytes[capacity];
        Sample samples[8192];
        Payload payload;
        uint32_t status, requested, updated, failed;
        char result[160];
    };
    static_assert(sizeof(Sample)==64 && sizeof(Capture)==32+capacity+8192*64+20+128*104+160+176);
    bool install(Capture& data, uint32_t& draws, bool dormant=false);
    bool open(Capture& data);
    void select(uint32_t form);
    void receive();
    void disable();
    void clearCapture();
    void clearHistory();
    bool finished();
    uint32_t frameBoundary();
    void presented(uint32_t boundary);
    bool screenshot(bool baseline = false);
    void draw(uint32_t form, bool eligible, bool toggle, bool replay);
    void automate(uint32_t peer);
}
