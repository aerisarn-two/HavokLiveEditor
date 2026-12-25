#pragma once
#include <atomic>
#include <cstdint>

namespace desktop {
    // Close admission without blocking Skyrim jobs. A render frame can recycle
    // the capture only once every previously admitted callback has returned.
    struct CaptureGate {
        static constexpr std::uint32_t closed = 1u << 31;
        static constexpr std::uint32_t rotating = 1u << 30;
        inline static std::atomic_uint32_t users{};
        inline static std::atomic_uint32_t generation{};
        bool entered = false;
        CaptureGate() {
            auto n=users.load();
            while (!(n & (closed | rotating))) {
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
        static void resume() { users.store(0); }
        static bool tryRotate() {
            std::uint32_t idle=0;
            return users.compare_exchange_strong(idle,rotating);
        }
        static void endRotation() { users.fetch_and(~rotating); }
    };
}
