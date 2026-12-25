#pragma once

#include <cstdint>

namespace movement {
    struct Edit {
        std::uint32_t actor, type;
        std::uint16_t scale[8];  // Thousandths of the actor's current walk/run limits.
        bool operator==(const Edit&) const = default;
    };
    struct Read {
        std::uint32_t ready, draw, actor, type;
        Edit edit;
        float stock[8], effective[8];
    };
    static_assert(sizeof(Read) == 104);
    struct Capture {
        std::uint32_t count;
        Read reads[131072];
    };
    struct Limits {
        char name[32];
        float base[8];
        Read last;
    };
    bool install(Capture& output, std::uint32_t& draws, std::uint32_t& completed, std::uint32_t& done);
    void disable();
    void clearCapture();
    void publish(Edit edit);
    void snapshot(std::uint32_t actor, Limits& limits);
}
