#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <string_view>

namespace calibration {
    struct Input {
        const char* name;
        float low,high,step;
    };
    enum class Update { ok, invalid, stale, rejected, rollbackFailed };

    // One instance per actor and graph lifetime. Call on the game thread
    // after measuring a pose. The exercise owns the sensor and eligibility
    // policy; only declared actor-local REAL inputs may be supplied here.
    template<std::size_t N>
    class LiveInputs {
        static_assert(N>0);
    public:
        using Values=std::array<float,N>;
        LiveInputs(std::uint32_t actor,std::uint32_t graph,std::array<Input,N> inputs,std::size_t count=N):
            subject(actor),generation(graph),spec(inputs),length(count) {}

        const Values& current() const { return last; }
        const Values& initial() const { return baseline; }

        // A rejected update invalidates this series. Never carry targets
        // or a rollback snapshot across a replacement or a load.
        template<class Read,class Write,class Policy>
        Update tick(std::uint32_t actor,std::uint32_t graph,std::uint32_t draw,
                    bool eligible,Read read,Write write,Policy policy) {
            if(failed || !actor || !graph || actor!=subject || graph!=generation ||
               (started && draw<=previous)) return fail(Update::stale);
            if(!length || length>N) return fail(Update::invalid);
            Values actual{};
            for(std::size_t i=0;i<length;++i) {
                const auto& s=spec[i];
                if(!started) {
                    if(!s.name || !*s.name || !std::isfinite(s.low) || !std::isfinite(s.high) ||
                       !(s.low<s.high) || !std::isfinite(s.step) || s.step<=0) return fail(Update::invalid);
                    for(std::size_t j=0;j<i;++j)
                        if(std::string_view(s.name)==spec[j].name) return fail(Update::invalid);
                }
                if(!read(s.name,actual[i]) || !(s.low<=actual[i] && actual[i]<=s.high))
                    return fail(Update::invalid);
                if(started && last[i]!=actual[i]) return fail(Update::stale);
            }
            if(!started) { baseline=last=actual; started=true; }
            previous=draw;
            if(!eligible) return Update::ok;
            Values target=policy(current());
            for(std::size_t i=0;i<length;++i) {
                const auto& s=spec[i];
                if(!(s.low<=target[i] && target[i]<=s.high)) return fail(Update::invalid);
                if(std::abs(target[i]-actual[i])>s.step)
                    target[i]=actual[i]+std::copysign(s.step,target[i]-actual[i]);
            }
            for(std::size_t i=0;i<length;++i) {
                if(target[i]==actual[i]) continue;
                float value{};
                if(write(spec[i].name,target[i]) && read(spec[i].name,value) && value==target[i]) continue;
                bool restored=true;
                for(std::size_t j=i+1;j>0;--j) {
                    auto k=j-1;
                    if(target[k]==actual[k]) continue;
                    auto name=spec[k].name;
                    if(read(name,value) && value==actual[k]) continue;
                    if(!write(name,actual[k]) || !read(name,value) || value!=actual[k]) restored=false;
                }
                return fail(restored ? Update::rejected : Update::rollbackFailed);
            }
            last=target;
            return Update::ok;
        }
    private:
        Update fail(Update why) { failed=true; return why; }
        const std::uint32_t subject,generation;
        const std::array<Input,N> spec;
        const std::size_t length;
        std::uint32_t previous{};
        bool started{},failed{};
        Values baseline{},last{};
    };
}
