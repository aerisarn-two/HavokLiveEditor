#pragma once
#include "live_inputs.h"
#include <istream>
#include <optional>
#include <ostream>
#include <string>

namespace calibration {
    // Private exercise adapter. The manifest is emitted from the validated
    // Replay preview receipt. Storage owns the names borrowed by LiveInputs.
    class TuningProfile {
        static constexpr std::size_t capacity=32;
        using Loop=LiveInputs<capacity>;
        std::optional<Loop> loop;
        std::array<std::string,capacity> names;
        std::array<Input,capacity> spec{};
        Loop::Values baseline{},target{},peer{};
        std::size_t count{};
        std::uint32_t control{};
        bool failed=false,started=false;
    public:
        TuningProfile()=default;
        TuningProfile(const TuningProfile&)=delete;
        TuningProfile& operator=(const TuningProfile&)=delete;

        bool load(std::istream& in,std::uint32_t actor,std::uint32_t other,std::uint32_t generation) {
            if(loop || !other || actor==other || !(in>>count) || !count || count>capacity) return false;
            for(std::size_t i=0;i<count;++i) {
                auto& s=spec[i];
                auto& n=names[i];
                if(!(in>>n>>baseline[i]>>s.low>>s.high>>s.step) || !n.starts_with("hleTune") ||
                   n.size()>63 || n.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")
                   !=std::string::npos || !(s.low<=baseline[i] && baseline[i]<=s.high)) return false;
                s.name=n.c_str();
            }
            if(!(in>>std::ws).eof()) return false;
            control=other;
            target=baseline;
            loop.emplace(actor,generation,spec,count);
            return true;
        }

        bool set(std::istream& in) {
            if(!loop || failed) return false;
            Loop::Values next{};
            for(std::size_t i=0;i<count;++i)
                if(!(in>>next[i]) || !(spec[i].low<=next[i] && next[i]<=spec[i].high)) return false;
            if(!(in>>std::ws).eof()) return false;
            target=next;
            return true;
        }
        void freeze() { if(started && !failed) target=loop->current(); else reset(); }
        void reset() { target=baseline; }

        template<class Read,class Write>
        bool tick(std::uint32_t actor,std::uint32_t other,std::uint32_t generation,
                  std::uint32_t draw,bool eligible,Read read,Write write) {
            if(!loop || failed) return false;
            failed=true;
            if(other!=control) return false;
            for(std::size_t i=0;i<count;++i)
                if(!read(other,spec[i].name,peer[i]) || peer[i]!=baseline[i]) return false;
            if(!started) {
                for(std::size_t i=0;i<count;++i) {
                    float v;
                    if(!read(actor,spec[i].name,v) || v!=baseline[i]) return false;
                }
                started=true;
            }
            auto get=[&](const char* n,float& v) { return read(actor,n,v); };
            if(loop->tick(actor,generation,draw,eligible,get,write,[&](auto){ return target; })!=Update::ok)
                return false;
            failed=loop->initial()!=baseline;
            return !failed;
        }
        void append(std::ostream& out) const {
            for(std::size_t i=0;i<count;++i) out<<" "<<loop->current()[i]<<" "<<peer[i];
        }
    };
}
