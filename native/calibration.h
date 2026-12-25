#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <span>
#include <vector>

namespace calibration {
    struct Point { float x,y,z; };
    struct Frame {
        unsigned graph,step,binding,direct;
        int state;
        float goal,x,parameter,time,dt,low,high,slow,fast,duration;
        Point root,feet[4],parents[4];
        unsigned joints,ik,planted;
    };
    struct Result {
        const char* error=nullptr;
        float x{},world{},clock{},estimatedRate{},goal{};
        std::array<float,3> measured{},predicted{};
        std::vector<unsigned> contact;
    };
    inline float rate(const Frame& f,float x) {
        const float w=(x-f.low)/(f.high-f.low);
        return 1.f/((1-w)/f.slow+w/f.fast);
    }

    inline float advance(const Frame& a,const Frame& b) {
        return b.time-a.time+(b.time<a.time ? a.duration : 0.f);
    }

    inline bool contiguous(const Frame& a,const Frame& b) {
        return a.step+1==b.step && a.binding==b.binding && a.duration==b.duration &&
               a.low==b.low && a.high==b.high && a.slow==b.slow && a.fast==b.fast &&
               a.direct==b.direct && a.x==b.parameter && std::abs(a.root.z-b.root.z)<=.25f &&
               std::abs(advance(a,b)/b.dt-rate(a,a.parameter))<.002f;
    }

    // Work on a copy. Model the change of limb velocity relative to the
    // moving root, keeping the controller's actual velocity fixed.
    inline Result fit(std::span<const Frame> run,float old,float y,float left,float right) {
        if (run.size()<40) return {"Record at least two full strides."};
        const auto& a=run.front();
        const auto& b=run.back();
        if (!(left<old && old<right && y>10 && a.low<old && old<a.high && a.slow>0 && a.fast>a.slow))
            return {"Select an interior point on a rising speed ladder."};
        Result out;
        float length=0,elapsed=0,progress=0,peak=0;
        unsigned wraps=0;
        std::vector<float> heights[4];
        for (size_t j=0;j<run.size();++j) {
            const auto& f=run[j];
            if (f.graph!=a.graph || f.state!=a.state ||
                !(std::abs(f.goal/y-1)<.02f && std::abs(f.x-old)<.1f && f.dt>0 && f.dt<=.035f &&
                  f.time>=0 && f.time<=f.duration && f.duration<300 && std::abs(f.root.z-a.root.z)<2))
                return {"Keep the same forward gait, point and level ground."};
            out.goal+=f.goal;
            for (int i=0;i<4;i++) {
                const float h=f.feet[i].z-f.root.z;
                if (!std::isfinite(h) || !std::isfinite(f.feet[i].x) || !std::isfinite(f.feet[i].y))
                    return {"Invalid limb position."};
                heights[i].push_back(h);
            }
            if (!j) continue;
            auto& prev=run[j-1];
            if (!contiguous(prev,f)) return {"Missing update, uneven ground or changed clip clock."};
            const float distance=std::hypot(f.root.x-prev.root.x,f.root.y-prev.root.y);
            length+=distance;
            peak=std::max(peak,distance/f.dt);
            if (prev.time>f.time) ++wraps;
            elapsed+=f.dt;
            progress+=advance(prev,f);
        }
        const float dx=b.root.x-a.root.x,dy=b.root.y-a.root.y;
        if (!(wraps>=2 && progress>=1.5f*a.duration && length>0 && elapsed>0 &&
              std::hypot(dx,dy)>=.995f*length && peak<=1.3f*length/elapsed))
            return {"Need two loop boundaries on a straight, even path."};
        out.world=length/elapsed;
        out.goal/=float(run.size());
        out.clock=progress/elapsed;
        out.x=old;
        out.estimatedRate=rate(a,old);
        out.contact.resize(run.size());
        struct Velocity { float x,y,u,v; };
        std::vector<Velocity> intervals[3][4];
        for (int i=0;i<4;++i) {
            // A single late IK correction must not define the floor or lift.
            auto& z=heights[i];
            std::sort(z.begin(),z.end());
            const auto trim=std::max<size_t>(1,z.size()/50);
            const float floor=z[trim],lift=z[z.size()-1-trim]-floor;
            if (!(lift>.1f)) return {"No distinct limb lift."};
            for (size_t j=1;j<run.size();++j) {
                auto& f=run[j]; auto& p=run[j-1];
                const float x=(f.root.x-p.root.x)/f.dt, yv=(f.root.y-p.root.y)/f.dt;
                const float u=(f.feet[i].x-p.feet[i].x)/f.dt-x, v=(f.feet[i].y-p.feet[i].y)/f.dt-yv;
                if (!(u*dx+v*dy<0)) continue;
                const float h=f.feet[i].z-f.root.z, prior=p.feet[i].z-p.root.z;
                if (std::min(h,prior)<floor-.1f*lift) continue;
                for (int k=0;k<3;++k) if (std::max(h,prior)<=floor+(.12f+.06f*k)*lift) {
                    intervals[k][i].push_back({x,yv,u,v});
                    if (k==1) out.contact[j]|=1u<<i;
                }
            }
        }
        auto slip=[&](int k,float scale) {
            float total=0;
            for (auto& limb:intervals[k]) {
                float sum=0;
                for (auto s:limb) sum+=std::hypot(s.x+scale*s.u,s.y+scale*s.v);
                total+=sum/float(limb.size());
            }
            return total/4;
        };
        for (int k=0;k<3;++k) {
            for (auto& limb:intervals[k])
                if (limb.size()<4 || limb.size()>.8f*run.size()) return {"Incomplete or ambiguous stance."};
            out.measured[k]=out.predicted[k]=slip(k,1);
        }
        float best=0;
        for (int n=-100;n<=100;++n) {
            const float x=old+.1f*n;
            if (!(left<x && x<right && a.low<x && x<a.high && std::abs(x-old)<=.08f*old)) continue;
            const float scale=rate(a,x)/rate(a,old);
            if (!(std::abs(1/scale-1)<=.06f)) continue;
            std::array<float,3> predicted;
            float gain=1e6f;
            for (int k=0;k<3;++k) {
                predicted[k]=slip(k,scale);
                const float diff=out.measured[k]-predicted[k];
                if (!(diff>std::max(.01f*out.measured[k],.001f*y))) { gain=0; break; }
                gain=std::min(gain,diff);
            }
            if (gain>best) {
                best=gain;
                out.x=x;
                out.estimatedRate=rate(a,x);
                out.predicted=predicted;
            }
        }
        return out;
    }
}
