#pragma once
#include <atomic>
#include <cstdint>

namespace desktop {
    // Close admission without blocking Skyrim jobs. A render frame can recycle
    // the capture only once every previously admitted callback has returned.
    struct CaptureGate {
        static constexpr std::uint32_t closed = 1u << 31;
        static constexpr std::uint32_t rotating = 1u << 30;
        static constexpr std::uint32_t reset = 1u << 29;
        static constexpr std::uint32_t loading = 1u << 28;
        inline static std::atomic_uint32_t users{};
        inline static std::atomic_uint32_t generation{};
        bool entered = false;
        CaptureGate() {
            auto n=users.load();
            while (!(n & (closed | rotating | reset | loading))) {
                if (users.compare_exchange_weak(n,n+1)) { entered=true; break; }
            }
        }
        CaptureGate(const CaptureGate&) = delete;
        explicit operator bool() const { return entered; }
        ~CaptureGate() { if (entered) --users; }
        static void close() {
            if (!(users.fetch_or(closed)&closed)) ++generation;
        }
        static bool drained() { return users.load()==closed; }
        // A load can begin during a tool switch, even with admission already
        // closed. Only Present consumes the reset; resume must preserve it.
        static void invalidate(bool load) { users.fetch_or(reset | (load ? loading : 0)); }
        static void loaded() { users.fetch_and(~loading); }
        static bool changingWorld() { return users.load() & (reset | loading); }
        static void acknowledgeReset() { users.fetch_and(~reset); }
        static void resume() { users.fetch_and(~closed); }
        static bool tryRotate() {
            std::uint32_t idle=0;
            return users.compare_exchange_strong(idle,rotating);
        }
        static void endRotation() { users.fetch_and(~rotating); }
    };
}
