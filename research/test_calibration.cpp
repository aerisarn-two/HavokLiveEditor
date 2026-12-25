// Feed the same immutable motion samples used by the in-process fitter.
#include "../native/calibration.h"
#include <iostream>
#include <stdexcept>

int main()
{
    using namespace calibration;
    std::vector<Frame> run;
    Frame f{};
    f.duration=1.2f; // Recorded WalkForward, slot 63.
    while (std::cin>>f.graph>>f.step>>f.binding>>f.direct>>f.state>>f.goal>>f.x>>f.parameter
                  >>f.time>>f.dt>>f.low>>f.high>>f.slow>>f.fast>>f.root.x>>f.root.y>>f.root.z) {
        for (auto& p:f.feet) if (!(std::cin>>p.x>>p.y>>p.z)) throw std::runtime_error("Partial marker");
        run.push_back(f);
    }
    auto measure=[&] { return fit(run,71.5f,55.48225f,68.5f,73.f); };
    auto result=measure();
    if (result.error) { std::cerr<<result.error<<'\n'; return 9; }
    std::cout<<run.size()<<" updates; "<<result.world<<" u/s, "<<result.clock<<"x; X "<<result.x
             <<", estimated stance drift "<<result.measured[1]<<" -> "<<result.predicted[1]<<std::endl;
    if (std::abs(result.world-55.46f)>.56f || std::abs(result.clock-.748f)>.003f ||
        !(result.x>68.5f && result.x<71.5f)) return 1;
    for (int k=0;k<3;++k) if (!(result.predicted[k]<.99f*result.measured[k])) return 2;
    auto original=run[5];
    run[5].step++;
    if (!measure().error) return 3;
    run[5]=original; run[5].graph++;
    if (!measure().error) return 4;
    run[5]=original; run[5].root.x+=100;
    if (!measure().error) return 5;
    run[5]=original; run[5].binding++;
    if (!measure().error) return 6;
    run[5]=original; run[5].time+=.2f;
    if (!measure().error) return 7;
    run[5]=original;
    for (auto& row:run) row.duration=1.3f;
    if (!measure().error) return 10;
    for (auto& row:run) row.duration=1.2f;
    run[5]=original;
    for (auto& row:run) row.feet[2].z=row.root.z;
    if (!measure().error) return 8;
}
