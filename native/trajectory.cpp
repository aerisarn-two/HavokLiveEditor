#include "animation.h"
#include <imgui.h>
#include <algorithm>
#include <cmath>
#include <cstring>

namespace animation {
namespace {
    using namespace std;
    constexpr ImVec4 cache{.32f,.91f,.76f,1}, world{1,.72f,.32f,1}, muted{.64f,.71f,.80f,1};
    constexpr auto grid = IM_COL32(66,86,105,255);
    struct Point {
        float x, y;
        float distance() const { return hypotf(x,y); }
    };
    struct Pair { float elapsed; Point predicted, measured; };

    // Both traces are in the first read's frame: +X right, +Y forward.
    // A position is observed BEFORE its delta. Leave the final delta out
    // until the next consecutive agent read supplies a matching observation.
    void project(vector<Pair>& path, const vector<const Delta*>& reads)
    {
        path.clear();
        if (reads.empty()) return;
        const auto& start = *reads.front();
        const float c = cosf(start.yaw), s = sinf(start.yaw);
        Pair p{};
        path.push_back(p);
        for (size_t i=1; i<reads.size(); ++i) {
            const auto& prev = *reads[i-1];
            const auto& next = *reads[i];
            const float dx = next.position[0]-start.position[0], dy = next.position[1]-start.position[1];
            p.measured = {c*dx-s*dy, s*dx+c*dy};
            const float a = prev.yaw-start.yaw;
            p.predicted.x += cosf(a)*prev.agent[0] + sinf(a)*prev.agent[1];
            p.predicted.y += cosf(a)*prev.agent[1] - sinf(a)*prev.agent[0];
            p.elapsed += prev.dt;
            path.push_back(p);
        }
    }

    void chart(const vector<Pair>& path, ImVec2 size, bool plan)
    {
        const auto origin = ImGui::GetCursorScreenPos();
        auto list = ImGui::GetWindowDrawList();
        list->AddRectFilled(origin,{origin.x+size.x,origin.y+size.y},IM_COL32(23,36,52,255),6);
        float left=0, right=0, low=0, high=0, peak=1;
        for (const auto& pair : path) for (auto v : {pair.predicted,pair.measured}) {
            left = min(left,v.x); right = max(right,v.x);
            low = min(low,v.y); high = max(high,v.y);
            peak = max(peak,v.distance());
        }
        const float w = size.x-24, h = size.y-24;
        const float units = min(w/max(right-left,1.f),h/max(high-low,1.f));
        const float elapsed = max(.001f,path.back().elapsed);
        auto pixel = [&](float t, Point v) -> ImVec2 {
            if (plan) return {origin.x+size.x/2+(v.x-(right+left)/2)*units,
                              origin.y+size.y/2-(v.y-(high+low)/2)*units};
            return {origin.x+12+w*t/elapsed,origin.y+12+h*(1-v.distance()/peak)};
        };
        const auto zero = pixel(0,{});
        list->AddLine({origin.x+6,zero.y},{origin.x+size.x-6,zero.y},grid);
        list->AddLine({zero.x,origin.y+6},{zero.x,origin.y+size.y-6},grid);
        ImGui::InvisibleButton(plan ? "##xy" : "##distance",size);
        const bool hover = !plan && ImGui::IsItemHovered();
        auto focus = &path.back();
        if (hover) {
            const float t = (ImGui::GetIO().MousePos.x-origin.x-12)*elapsed/w;
            for (const auto& p : path) if (abs(t-p.elapsed)<abs(t-focus->elapsed)) focus=&p;
            const float x = pixel(focus->elapsed,{}).x;
            list->AddLine({x,origin.y+5},{x,origin.y+size.y-5},IM_COL32_WHITE);
        }
        for (bool observed : {false,true}) {
            const auto color = ImGui::GetColorU32(observed ? world : cache);
            auto at = [&](const Pair& p){return pixel(p.elapsed,observed ? p.measured : p.predicted);};
            auto last = zero;
            for (const auto& p : path) {
                auto next = at(p);
                list->AddLine(last,next,color,observed ? 2.f : 4.f);
                last = next;
            }
            list->AddCircleFilled(at(*focus),4,color);
        }
        list->AddCircle(zero,4,IM_COL32_WHITE);
        if (hover) ImGui::SetTooltip("%.3f s\nAgent   X %+.2f  Y %+.2f\nWorld   X %+.2f  Y %+.2f",
            focus->elapsed,focus->predicted.x,focus->predicted.y,focus->measured.x,focus->measured.y);
    }
}

void trajectory(uint32_t form, uint32_t clip, float scale, float width, float top)
{
    if (clip >= editor.clips.size()) return;
    const auto& capture = *editor.capture;
    static vector<const Delta*> reads;
    static vector<Pair> path;
    reads.clear();
    const auto count = atomic_ref(capture.count).load();
    for (auto i=min<uint32_t>(count,size(capture.samples)); i; --i) {
        const auto& d = capture.samples[i-1];
        if (!atomic_ref(d.ready).load() || d.actor != form || d.clip != clip) continue;
        if (!d.step || !d.contributors || !(d.dt > 0 && d.dt < .25f) || !isfinite(d.yaw) || !isfinite(d.time) ||
            !isfinite(d.position[0]) || !isfinite(d.position[1]) || !isfinite(d.agent[0]) || !isfinite(d.agent[1])) break;
        if (!reads.empty()) {
            const auto& next = *reads.back();
            // End-of-clip holds report duration + dt*rate; dt jitter is not a loop.
            if (next.step != d.step+1 || next.draw > d.draw+2 || next.scale != d.scale ||
                next.time-next.dt*next.rate+.0001f < d.time-d.dt*d.rate ||
                hypotf(next.position[0]-d.position[0],next.position[1]-d.position[1]) > 256)
                break;
        }
        reads.push_back(&d);
    }
    reverse(reads.begin(),reads.end());
    project(path,reads);
    ImGui::SetNextWindowPos({12,top});
    ImGui::SetNextWindowSize({width,0});
    ImGui::Begin("Trajectory",nullptr,ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_AlwaysAutoResize |
                                      ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoMove);
    ImGui::TextColored(muted,"LAST TRAVEL   /   %08X   %s",form,editor.clips[clip].name);
    if (count > size(capture.samples)) ImGui::TextColored(world,"Capture full");
    if (path.size() < 2) {
        ImGui::TextDisabled("Waiting for consecutive animation-driven reads.");
    } else {
        const auto& end = path.back();
        ImGui::TextColored(cache,"Predicted   %.2f u",end.predicted.distance());
        ImGui::SameLine();
        ImGui::TextColored(world,"  World   %.2f u",end.measured.distance());
        ImGui::SameLine();
        ImGui::Text("  Gap   %.2f u",hypotf(end.measured.x-end.predicted.x,end.measured.y-end.predicted.y));
        const float half = (ImGui::GetContentRegionAvail().x-ImGui::GetStyle().ItemSpacing.x)/2;
        const float height = min(half,174*scale);
        for (bool plan : {true,false}) {
            if (!plan) ImGui::SameLine();
            ImGui::BeginGroup();
            ImGui::TextColored(muted,"%s",plan ? "XY  /  forward up" : "Distance from start");
            chart(path,{half,height},plan);
            if (plan) ImGui::TextDisabled("Start: ring   End: dots");
            else ImGui::TextDisabled("0 - %.3f s   %zu steps",end.elapsed,path.size()-1);
            ImGui::EndGroup();
        }
        const auto mixed = any_of(reads.begin(),reads.end(),[](auto d){ return d->contributors > 1; });
        ImGui::TextDisabled("Agent XY / observed yaw   Clip x%.2f%s%s",reads.front()->scale,
                            reads.front()->mirrored ? "  mirrored" : "",mixed ? "  blended" : "");
    }
    ImGui::End();
}
}
