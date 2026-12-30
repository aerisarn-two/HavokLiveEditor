// Standalone C++20. No Skyrim headers or game session required.
#include "../native/tuning_profile.h"
#include <cassert>
#include <sstream>

int main() {
    using namespace calibration;
    using Loop=LiveInputs<2>;
    constexpr std::array<Input,2> spec{{{"rate",.5f,2,.25f},{"angle",-20,20,2}}};
    Loop::Values values{1,0};
    auto read=[&](std::string_view k,float& v) { v=values[k=="angle"]; return true; };
    auto write=[&](std::string_view k,float v) { values[k=="angle"]=v; return true; };
    auto adjust=[](auto) { return Loop::Values{1.5f,-3}; };
    Loop loop(1,7,spec);
    assert(loop.tick(1,7,10,true,read,write,adjust)==Update::ok);
    assert(values[0]==1.25f && values[1]==-2);
    assert(loop.tick(1,7,11,false,read,write,adjust)==Update::ok);
    assert(values[0]==1.25f && values[1]==-2);
    assert(loop.tick(1,7,12,true,read,write,adjust)==Update::ok);
    assert(values[0]==1.5f && values[1]==-3);
    assert(loop.tick(1,7,13,true,read,write,[&](auto){ return loop.initial(); })==Update::ok);
    assert(values[0]==1.25f && values[1]==-1);
    for(auto invalid:{Loop::Values{1,NAN},Loop::Values{1,21}}) {
        Loop copy=loop;
        assert(copy.tick(1,7,14,true,read,write,[&](auto){ return invalid; })==Update::invalid);
        assert(values==loop.current());
    }
    for(auto [a,g,t]: {std::array{2,7,14},std::array{1,8,14},std::array{1,7,13}}) {
        Loop copy=loop;
        assert(copy.tick(a,g,t,true,read,write,adjust)==Update::stale);
        assert(values==loop.current());
    }
    auto partial=[&](std::string_view k,float v){ return k!="angle" && write(k,v); };
    Loop copy=loop;
    assert(copy.tick(1,7,14,true,read,partial,adjust)==Update::rejected);
    assert(values==loop.current());
    values[0]=1;
    assert(loop.tick(1,7,14,true,read,write,adjust)==Update::stale);
    assert(values[0]==1);

    TuningProfile lab;
    std::istringstream manifest("1\nhleTuneBrake 0.25 0.1 0.35 0.025\n");
    assert(lab.load(manifest,1,2,7));
    std::istringstream rejected("0.15 0.2"), goal("0.15");
    assert(!lab.set(rejected) && lab.set(goal));
    float a=.25f,b=.25f;
    auto sample=[&](unsigned draw,bool eligible=true){
        return lab.tick(1,2,7,draw,eligible,
            [&](unsigned id,std::string_view key,float& v){
                v=id==1?a:b; return key=="hleTuneBrake";
            },[&](const char*,float v){ a=v; return true; });
    };
    assert(sample(1,false) && a==.25f);
    assert(sample(2) && a==.225f);
    lab.freeze();
    assert(sample(3) && a==.225f);
    lab.reset();
    assert(sample(4) && a==.25f);
    b=.2f;
    assert(!sample(5));
    b=.25f;
    assert(!sample(6));
    TuningProfile invalid;
    std::istringstream unsafe("1 Speed 1 0 2 0.1");
    assert(!invalid.load(unsafe,1,2,7));
}
