#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <imgui.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstring>
#include <fstream>
#include <limits>
#include <memory>
#include <thread>
#include <vector>
#include "calibration.h"
#include "inspector.h"
#include "animation.h"
#include "sets.h"
#include "reload.h"
#include "graph.h"
#include "desktop.h"
#include "idle.h"

namespace inspector {
namespace {
    using namespace std;
    constexpr ImVec4 mint{0.32f, 0.91f, 0.76f, 1};
    constexpr ImVec4 amber{1, 0.72f, 0.32f, 1};
    constexpr ImVec4 muted{0.64f, 0.71f, 0.80f, 1};
    constexpr auto flags = ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_AlwaysAutoResize |
                           ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoMove;
    struct Curve {
        char project[32], axis[32];
        int32_t state;
        uint32_t ordinal{};
        float heading, previous;
        vector<Point> points;
        bool matches(int32_t key, float direction) const
        {
            return key == state && (heading == 0 ? direction <= 0 || direction > previous :
                previous < direction && direction <= heading);
        }
        int segment(float goal) const
        {
            int lo = 0, hi = int(points.size()) - 1;
            while (lo <= hi) {
                const int mid = lo + (hi-lo)/2;
                if (goal < points[mid].y) hi = mid-1;
                else if (goal > points[mid].y) lo = mid+1;
                else return mid;
            }
            return lo;
        }
    };
    vector<Curve> curves;
    struct Fit {
        char project[32];
        int32_t state;
        uint32_t point;
        float y, oldX, x, before, after;
        char clip[48];
    };
    static_assert(sizeof(Fit) == 108);
    vector<Fit> fits;
    struct Stance {
        char project[32];
        uint32_t binding, limbs;
        float duration;
        uint8_t phase[128];
    };
    static_assert(sizeof(Stance) == 172);
    vector<Stance> stances;
    uint32_t fitPoint;
    int32_t fitState;
    struct Edit {
        const Curve* curve;
        Applied change;
    };
    struct Layer {
        uint32_t revision{};
        vector<Edit> saved;
        Edit local{};
    };
    Layer layer;
    atomic<shared_ptr<const Layer>> published;
    Edit staged{};
    bool previewing;
    Save* mailbox;
    Edit pending{};
    char saveResult[128]{};
    bool saveFailed;
    vector<Edit> undo, redo;
    bool dragging;
    Edit dragStart{}, beforeDrag{};
    float dragY, dragMax;
    bool dragPreview;

    void publish()
    {
        layer.local = previewing ? staged : Edit{};
        published.store(make_shared<const Layer>(layer));
    }

    float savedX(const Curve* curve, uint32_t point)
    {
        for (const auto& e : layer.saved)
            if (curve == e.curve && e.change.point == point) return e.change.x;
        return curve->points[point].x;
    }

    void receiveSave()
    {
        if (!pending.curve) return;
        const auto status = atomic_ref(mailbox->status).load();
        if (status != 3 && status != 4) return;
        strncpy_s(saveResult, mailbox->result, _TRUNCATE);
        saveFailed = status == 4;
        if (status == 3) {
            ++layer.revision;
            erase_if(layer.saved, [](const Edit& e) {
                return e.curve == pending.curve && e.change.point == pending.change.point;
            });
            layer.saved.push_back(pending);
            if (staged.curve == pending.curve && staged.change.point == pending.change.point &&
                staged.change.x == pending.change.x) previewing = false;
            publish();
        }
        pending = {};
        atomic_ref(mailbox->status).store(1);
    }

    void savePoint()
    {
        if (!mailbox || atomic_ref(mailbox->status).load() != 1 || !staged.curve) return;
        const auto& c = *staged.curve;
        const auto& e = staged.change;
        mailbox->revision = layer.revision;
        strcpy_s(mailbox->project, c.project);
        mailbox->state = c.state;
        mailbox->ordinal = c.ordinal;
        mailbox->point = e.point;
        mailbox->heading = c.heading;
        mailbox->oldX = savedX(&c, e.point);
        mailbox->y = c.points[e.point].y;
        mailbox->x = e.x;
        pending = staged;
        atomic_ref(mailbox->status).store(2);
    }

    void reset()
    {
        const bool changed = previewing;
        previewing = false;
        staged = {};
        dragging = false;
        undo.clear();
        redo.clear();
        if (changed) publish();
    }

    const Curve* lookup(const ActorRow& row)
    {
        for (const auto& c : curves)
            if (c.matches(row.state, row.direction) && !strcmp(row.project, c.project)) return &c;
        return nullptr;
    }

    struct Selection {
        uint32_t form{}, graph{};
        char project[32]{};
        bool matches(const ActorRow& row) const
        {
            return graph == row.graph && form == row.form && !strcmp(project, row.project);
        }
        void set(const ActorRow& row)
        {
            graph = row.graph;
            form = row.form;
            strcpy_s(project, row.project);
        }
    };
    Selection cursor, pin;
    struct ReferenceClip {
        char project[32], name[48];
        float speed;
    };
    vector<ReferenceClip> clips;
    struct Reference {
        Selection owner;
        const ReferenceClip* clip{};
        float speed{};
        bool fixed{};
    };
    Reference references[128];
    bool opened, smoke, focused, testLimits, editLimits;
    bool autoOpen;
    movement::Edit limitEdit{};
    unsigned direction = 4, gait = 2;
    bool limitPreview;
    unsigned trialFrame;
    bool testingWalk;
    bool gallery;
    bool curveTest, coldTest, gaitTest, stockGait;
    unsigned curveFrame;
    ImVec2 handlePos, savePos, undoPos, redoPos;
    bool fineDrag;
    unsigned shot, quality[129];

    void resetLimits()
    {
        if (limitPreview) movement::publish({});
        limitPreview = false;
        limitEdit = {};
        direction = 4;
        gait = 2;
    }
    unsigned tick;
    ImVec2 clickTarget;
    ofstream trace;

    bool press(int key)
    {
        if (curveTest || coldTest)
            return curveTest && !gaitTest && key == VK_ESCAPE && curveFrame && tick-curveFrame == 45;
        if (testLimits) return false;
        if (smoke) {
            if (key == VK_DOWN) return tick == 30 || (tick >= 80 && tick <= 220 && tick % 20 == 0);
            if (key == VK_RETURN) return tick == 40;
            if (key == 'P') return tick == 60;
            if (key == VK_BACK) return tick == 250;
            return key == VK_END && tick == 540;
        }
        static bool held[256]{};
        const auto down = focused && (GetAsyncKeyState(key) & 0x8000);
        const bool pressed = down && !held[key];
        held[key] = down;
        return pressed;
    }

    void value(float number)
    {
        if (number < 0 || !isfinite(number)) ImGui::TextDisabled("--");
        else ImGui::Text("%.2f", number);
    }

    void movementEditor(const ActorRow& row)
    {
        const auto& limits = row.limits;
        const auto& last = limits.last;
        ImGui::TextColored(mint, "MOVT   /   Actor-local movement limits");
        if (!last.ready) {
            ImGui::TextDisabled("Waiting for a named controller read");
            resetLimits();
            return;
        }
        if (limitEdit.actor != row.form || limitEdit.type != last.type) {
            resetLimits();
            limitEdit = {row.form, last.type};
            fill_n(limitEdit.scale, 8, 1000);
        }
        ImGui::Text("%08X   %s", last.type, limits.name);
        constexpr const char* labels[]{"Left", "Right", "Forward", "Back", "All"};
        constexpr const char* gaits[]{"Walk", "Run", "Both"};
        const auto prior = limitEdit;
        const bool showing = limitPreview;
        const bool cycle = ImGui::SmallButton(labels[direction]);
        if (press(VK_LEFT)) direction = (direction+4)%5;
        if (press(VK_RIGHT) || cycle) direction = (direction+1)%5;
        ImGui::SameLine();
        if (ImGui::SmallButton(gaits[gait]) || press('G')) gait = (gait+1)%3;
        ImGui::SameLine();
        const bool down = ImGui::SmallButton("-") || press(VK_NEXT);
        ImGui::SameLine();
        const bool up = ImGui::SmallButton("+") || press(VK_PRIOR);
        const int step = focused && !testLimits && (GetAsyncKeyState(VK_SHIFT) & 0x8000) ? 1 : 50;
        if (up || down) {
            for (unsigned j = 0; j < 8; ++j) {
                if ((direction != 4 && direction != j/2) || (gait != 2 && gait != j%2)) continue;
                auto& scale = limitEdit.scale[j];
                scale = uint16_t(clamp(scale + (up ? step : -step), 250, 2000));
            }
        }
        ImGui::SameLine();
        if (ImGui::SmallButton(limitPreview ? "Undo [F8]" : "Preview [F8]") || press(VK_F8))
            limitPreview = !limitPreview;
        ImGui::SameLine();
        if (ImGui::SmallButton("Reset") || press(VK_HOME)) {
            limitPreview = false;
            fill_n(limitEdit.scale, 8, 1000);
            direction = 4;
            gait = 2;
        }
        if (testLimits) {
            limitPreview = testingWalk ? tick >= 140 && tick < 360 : trialFrame < 6;
            const bool single = !testingWalk && trialFrame >= 3 && trialFrame < 6;
            fill_n(limitEdit.scale, 8, single ? 1000 : 750);
            if (single) limitEdit.scale[4] = 749;
            direction = single ? 2 : 4;
            gait = single ? 0 : 2;
        }
        if (showing != limitPreview || (limitPreview && prior != limitEdit))
            movement::publish(limitPreview ? limitEdit : movement::Edit{});
        const bool applied = last.edit.actor == row.form && last.edit.type == last.type;
        const bool pending = limitPreview ? last.edit != limitEdit : applied;
        ImGui::TextColored(pending ? amber : mint, "%s    Last read: draw %u",
                           pending ? "Pending read" : applied ? "Preview read" : "Stock read", last.draw);
        bool blocked = false;
        if (ImGui::BeginTable("limits", 5, ImGuiTableFlags_RowBg | ImGuiTableFlags_SizingStretchSame)) {
            for (auto title : {"Walk/run", "MOVT", "Actor", "Scale %", "Returned"}) ImGui::TableSetupColumn(title);
            ImGui::TableHeadersRow();
            for (unsigned i = 0; i < 4; ++i) {
                ImGui::TableNextColumn();
                ImGui::TextColored(direction == 4 || i == direction ? mint : muted, "%s", labels[i]);
                for (auto values : {limits.base, last.stock}) {
                    ImGui::TableNextColumn();
                    ImGui::Text("%.1f/%.1f", values[2*i], values[2*i+1]);
                }
                ImGui::TableNextColumn();
                const auto* scale = limitEdit.scale + 2*i;
                const bool invalid = last.stock[2*i]*(scale[0]/1000.f) > last.stock[2*i+1]*(scale[1]/1000.f);
                blocked |= invalid;
                ImGui::TextColored(invalid ? amber : mint, "%.1f/%.1f", scale[0]/10.f, scale[1]/10.f);
                ImGui::TableNextColumn();
                ImGui::Text("%.1f/%.1f", last.effective[2*i], last.effective[2*i+1]);
            }
            ImGui::EndTable();
        }
        if (blocked) ImGui::TextColored(amber, "Walk exceeds run: highlighted pairs stay stock");
        if (direction < 4 && gait < 2) {
            const auto j = direction*2 + gait;
            ImGui::Text("Staged %.3f    Returned %.3f u/s",
                        last.stock[j]*(limitEdit.scale[j]/1000.f), last.effective[j]);
        }
        ImGui::TextDisabled("Left/Right  Direction   G  Gait   Home  Reset");
        ImGui::TextDisabled("PgUp/Dn  5%%    Shift + PgUp/Dn  0.1%%");
    }

    void referenceSpeed(const ActorRow& row)
    {
        auto& ref = references[row.graph-1];
        if (!ref.owner.matches(row)) {
            ref = {};
            ref.owner.set(row);
        }
        const auto first = lower_bound(clips.begin(), clips.end(), row.project,
            [](const ReferenceClip& c, const char* project) { return strcmp(c.project, project) < 0; });
        const auto end = find_if(first, clips.end(), [&](const auto& c) { return strcmp(c.project, row.project); });
        if (first == end) {
            ImGui::TextDisabled("Waiting for a speed query");
            return;
        }
        ImGui::TextColored(amber, "No speed sampler  /  comparison only");
        const bool left = press(VK_LEFT), right = press(VK_RIGHT) || (smoke && tick == 470);
        const bool up = press(VK_PRIOR) || (smoke && tick == 490), down = press(VK_NEXT);
        if (press(VK_HOME) || (smoke && tick == 520)) ref.fixed = false;
        if (!ref.fixed) {
            const auto match = find_if(first, end, [&](const auto& c) { return !strcmp(c.name, row.clip); });
            ref.clip = match == end ? nullptr : &*match;
            ref.speed = ref.clip ? ref.clip->speed : -1;
        }
        if (left || right) {
            const auto* begin = &*first;
            const auto* last = begin + (end-first) - 1;
            if (left) ref.clip = !ref.clip || ref.clip == begin ? last : ref.clip-1;
            else ref.clip = !ref.clip || ref.clip == last ? begin : ref.clip+1;
            ref.speed = ref.clip->speed;
            ref.fixed = true;
        }
        if (up || down) {
            ref.speed = max(0.f, max(0.f, ref.speed) + (up ? 0.5f : -0.5f));
            ref.fixed = true;
        }
        ImGui::TextWrapped("%s: %s", ref.fixed ? "Reference" : "Following",
                           ref.clip ? ref.clip->name : ref.fixed ? "Manual" : "Unknown clip");
        ImGui::Text("Reference XY (u/s)"); ImGui::SameLine(); value(ref.speed);
        if (row.world >= 0 && ref.speed >= 0) {
            ImGui::SameLine();
            ImGui::TextColored(mint, "World - ref %+.2f", row.world-ref.speed);
        }
        ImGui::TextDisabled("Left/Right  Clip   PgUp/Dn  Speed   Home  Follow");
    }

    const Curve* chooseCurve(const ActorRow& row, const Curve* live, float scale)
    {
        const Curve* selected = staged.curve ? staged.curve : live;
        if (!selected) {
            for (const auto& c : curves) {
                if (*c.axis && !strcmp(row.project, c.project)) { selected = &c; break; }
            }
        }
        if (!selected) return nullptr;
        auto choose = [&](const Curve& c) {
            if (c.points.empty()) return;
            reset();
            const auto point = min(uint32_t(c.points.size()-1), uint32_t(c.segment(row.goal)));
            staged = {&c, {row.form, row.graph, point, c.state, c.heading, savedX(&c, point)}};
            selected = &c;
        };
        char text[48];
        ImGui::BeginDisabled(dragging);
        ImGui::SetNextItemWidth(108*scale);
        sprintf_s(text, "State %d", selected->state);
        if (ImGui::BeginCombo("##state", text, ImGuiComboFlags_HeightLargest)) {
            for (const auto& c : curves) {
                if (c.ordinal || strcmp(c.project, row.project)) continue;
                sprintf_s(text, "State %d", c.state);
                if (ImGui::Selectable(text, c.state == selected->state)) choose(c);
            }
            ImGui::EndCombo();
        }
        ImGui::SameLine();
        ImGui::SetNextItemWidth(158*scale);
        sprintf_s(text, "Heading %.4f", selected->heading);
        if (ImGui::BeginCombo("##heading", text, ImGuiComboFlags_HeightLargest)) {
            for (const auto& c : curves) {
                if (c.state != selected->state || strcmp(c.project, row.project)) continue;
                sprintf_s(text, "#%u  %.6f", c.ordinal, c.heading);
                if (ImGui::Selectable(text, &c == selected)) choose(c);
            }
            ImGui::EndCombo();
        }
        ImGui::SameLine();
        if (ImGui::SmallButton("Follow")) { reset(); selected = live; }
        ImGui::EndDisabled();
        if (selected) {
            ImGui::SameLine();
            ImGui::TextColored(muted, "%s", *selected->axis ? selected->axis : "none");
        }
        return selected;
    }

    struct Strides {
        vector<calibration::Frame> frames;
        calibration::Result result;
        atomic_bool done{};
        int cursor{};
        unsigned graph{},point{},revision{};
        const Curve* curve{};
        float old{};
    };
    shared_ptr<Strides> strides;
    float strideTop;

    void gaitPanel(const ActorRow& row,const Curve* c,unsigned point)
    {
        if (!hasMarkers() || row.form!=desktop::selected()) return;
        const auto width=ImGui::GetWindowPos().x-24;
        const auto height=ImGui::GetIO().DisplaySize.y;
        ImGui::SetNextWindowPos({12,min(strideTop,height-320)});
        ImGui::SetNextWindowSize({width,0});
        ImGui::Begin("Strides",nullptr,flags);
        struct ClosePanel { ~ClosePanel() { ImGui::End(); } } panel;
        if (!ImGui::CollapsingHeader("Stride calibration")) return;
        if (strides && strides->graph!=row.graph) strides.reset();
        if (strides && !strides->done) { ImGui::TextDisabled("Measuring strides..."); return; }
        bool interior=!c->ordinal && c->heading==0 && point && point+1<c->points.size();
        ImGui::BeginDisabled(!interior || dragging || pending.curve);
        if (ImGui::SmallButton("Measure recent strides")) {
            auto job=make_shared<Strides>();
            job->curve=c; job->graph=row.graph; job->revision=layer.revision;
            job->point=point; job->old=savedX(c,point);
            const float y=c->points[point].y,left=savedX(c,point-1),right=savedX(c,point+1);
            unsigned slot=row.slot;
            vector<calibration::Frame> current;
            // Choose the longest continuous interval without ranking its slip.
            auto collect=[&] {
                if (current.size()>job->frames.size()) job->frames.swap(current);
                current.clear();
            };
            for (calibration::Frame f{};slot;) {
                if (!stride(row,f,slot) || f.state!=c->state || !(y>10 && abs(f.goal/y-1)<.02f &&
                    abs(f.x-job->old)<.1f && f.dt>0 && f.dt<=.035f)) { collect(); continue; }
                if (!current.empty() && !calibration::contiguous(f,current.back())) collect();
                current.push_back(f);
            }
            collect();
            reverse(job->frames.begin(),job->frames.end());
            strides=job;
            try {
                thread([job,y,left,right] {
                    try { job->result=calibration::fit(job->frames,job->old,y,left,right); }
                    catch (...) { job->result.error="Could not measure recording."; }
                    job->done=true;
                }).detach();
            } catch (...) { job->result.error="Could not start fitter."; job->done=true; }
        }
        ImGui::EndDisabled();
        ImGui::SameLine();
        if (interior) ImGui::TextDisabled("Hold near Y %.2f for three loops",c->points[point].y);
        else ImGui::TextDisabled("Select an interior forward point");
        if (!strides || !strides->done) return;
        auto& job=*strides;
        const auto& r=job.result;
        if (r.error) { ImGui::TextWrapped("%s",r.error); return; }
        ImGui::Text("State %d / point %u   Goal %.2f   World %.2f u/s   Clock %.3fx",
                    job.curve->state,job.point,r.goal,r.world,r.clock);
        ImGui::SliderInt("Update",&job.cursor,0,int(job.frames.size()-1));
        const auto& f=job.frames[job.cursor];
        ImGui::TextDisabled("Slot %u   %.3f s   Step %u   IK legs %u   planted mask %02X",
                            f.binding,f.time,f.step,f.ik,f.planted);
        auto draw=ImGui::GetWindowDrawList();
        auto origin=ImGui::GetCursorScreenPos();
        float chart=ImGui::GetContentRegionAvail().x;
        ImGui::Dummy({chart,72});
        for (int i=0;i<4;i++) {
            auto x=origin.x+(i+.5f)*chart/4;
            const auto color=r.contact[job.cursor]&(1<<i) ? IM_COL32(75,232,185,255) : IM_COL32(149,170,191,255);
            const auto& foot=f.feet[i];
            ImVec2 end{x,origin.y+45-std::clamp((foot.z-f.root.z)*1.5f,-5.f,34.f)};
            if (f.joints&(1<<i)) {
                auto& p=f.parents[i];
                draw->AddLine({x+std::clamp(p.y-foot.y,-33.f,33.f),
                    end.y-std::clamp(p.z-foot.z,-8.f,30.f)},end,color,2);
            }
            draw->AddCircleFilled(end,4,color);
            const char* labels[]{"Front L","Front R","Rear L","Rear R"};
            auto half=ImGui::CalcTextSize(labels[i]).x*.5f;
            draw->AddText({x-half,origin.y+53},color,labels[i]);
            if (!(f.direct&(1<<i))) draw->AddText({x+half+2,origin.y+53},color,"*");
        }
        ImGui::TextDisabled("Green: contact estimate   * projected   IK: driver order");
        ImGui::Text("Contact      12%%       18%%       24%%     u/s");
        ImGui::Text("Measured   %6.2f    %6.2f    %6.2f",r.measured[0],r.measured[1],r.measured[2]);
        ImGui::Text("Predicted  %6.2f    %6.2f    %6.2f",r.predicted[0],r.predicted[1],r.predicted[2]);
        ImGui::Text("X %.2f > %.2f    Estimated clock %.3fx",job.old,r.x,r.estimatedRate);
        const bool clean=!pending.curve && !dragging && job.curve==c && job.point==point &&
            job.revision==layer.revision && job.old==savedX(c,point) &&
            (!staged.curve || (staged.curve==c && staged.change.point==point && staged.change.x==job.old));
        if (r.x==job.old) ImGui::TextDisabled("No consistent gain across the three contact thresholds.");
        else if (!clean) ImGui::TextDisabled("Keep current draft. Reselect the measured point or measure again.");
        else if (ImGui::SmallButton("Preview measured fit")) {
            Applied change{row.form,row.graph,point,c->state,c->heading,job.old};
            undo.push_back({c,change});
            redo.clear();
            change.x=r.x;
            staged={c,change};
            previewing=true;
            publish();
        }
    }

    void curveEditor(const ActorRow& row, float scale)
    {
        const auto live = row.queried ? lookup(row) : nullptr;
        if (curveTest && !curveFrame && !strcmp(row.project, "HorseProject")) {
            for (const auto& c : curves) {
                if (!strcmp(c.project, row.project) && c.state == 60 && c.ordinal == 0 && c.points.size() > 12) {
                    staged = {&c, {row.form, row.graph, 12, 60, 0, c.points[12].x}};
                    curveFrame = tick;
                    break;
                }
            }
        }
        const auto selected = chooseCurve(row, live, scale);
        if (!selected || selected->points.empty()) {
            if (row.queried) ImGui::TextColored(amber, "No state curve  /  goal passes through");
            else referenceSpeed(row);
            return;
        }
        const auto& points = selected->points;
        const auto last = uint32_t(points.size()-1);
        uint32_t point = staged.curve ? staged.change.point : min(last, uint32_t(selected->segment(row.goal)));
        float x = staged.curve ? staged.change.x : savedX(selected, point);
        const bool left = !dragging && press(VK_LEFT), right = !dragging && press(VK_RIGHT);
        if (left || right) {
            point = left ? (point ? point-1 : last) : (point == last ? 0 : point+1);
            x = savedX(selected, point);
            previewing = false;
        }
        auto bounded = [&](float value) {
            return clamp(value, point ? savedX(selected, point-1) : 0.f,
                         point < last ? savedX(selected, point+1) : 9999.f);
        };
        auto edit = [&](float value) {
            return Edit{selected, {row.form, row.graph, point, selected->state, selected->heading, value}};
        };
        const bool autoEdit = smoke && tick >= 300 && tick < 450 && !staged.curve &&
                              row.form != 0x14 && row.goal > 1 && row.enabled;
        const bool up = press(VK_PRIOR) || (autoEdit && bounded(x+0.5f) > x);
        const bool down = press(VK_NEXT) || (autoEdit && !up);
        const bool toggle = press(VK_F8) || autoEdit;
        if (press(VK_HOME) || (smoke && tick == 450)) {
            reset();
            return;
        } else if (!dragging && (left || right || up || down || toggle)) {
            if (up || down) {
                undo.push_back(edit(x));
                redo.clear();
                const float step = !smoke && (GetAsyncKeyState(VK_SHIFT) & 0x8000) ? 0.1f : 0.5f;
                x = bounded(x + (up ? step : -step));
            }
            staged = edit(x);
            if (toggle) previewing = !previewing;
            publish();
        }
        const Fit* suggestion = nullptr;
        if (!selected->ordinal && layer.revision == 0) {
            for (const auto& fit : fits) {
                if (fit.state != selected->state || strcmp(fit.project, selected->project) ||
                    !fit.point || fit.point >= last || points[fit.point].x != fit.oldX ||
                    points[fit.point].y != fit.y || !(points[fit.point-1].x < fit.x && fit.x < points[fit.point+1].x))
                    continue;
                if (fitPoint && fit.state == fitState && fit.point == fitPoint && !staged.curve) {
                    point = fit.point;
                    x = fit.oldX;
                }
                if (fit.point == point && (!fitPoint || fitPoint == point)) { suggestion = &fit; break; }
            }
        }
        const float disk = savedX(selected, point);
        ImGui::Text("Point %u   X %.3f > %.3f   Y %.3f", point, disk, x, points[point].y);
        ImGui::SameLine();
        const auto segment = uint32_t(selected->segment(row.goal));
        const bool eligible = row.enabled && live == selected && segment <= last &&
                              (segment == point || segment == point+1);
        ImGui::TextColored(amber, "%s", x == disk ? "DISK" : !previewing ? "STAGED" :
                           !eligible ? "PENDING" : "PREVIEW");
        ImGui::TextDisabled("Drag X vertically (Shift: 0.1/px)    Horizontal: goal Y (u/s)");
        float maxX = max(1.f, savedX(selected, last)), maxY = 1.f;
        for (auto p : points) maxY = max(maxY, p.y);
        maxX = dragging ? dragMax : max(maxX, x);
        const auto origin = ImGui::GetCursorScreenPos();
        const float width = ImGui::GetContentRegionAvail().x, height = 155 * scale;
        auto pos = [&](Point p) {
            return ImVec2(origin.x + 7 + (width-14)*clamp(p.y/maxY, 0.f, 1.f),
                          origin.y + height - 7 - (height-14)*clamp(p.x/maxX, 0.f, 1.f));
        };
        auto* draw = ImGui::GetWindowDrawList();
        draw->AddRectFilled(origin, {origin.x+width, origin.y+height}, IM_COL32(23, 36, 52, 255), 6);
        ImGui::InvisibleButton("SpeedData", {width, height});
        const auto mouse = ImGui::GetIO().MousePos;
        if (ImGui::IsItemHovered() && !dragging) {
            float nearest = 12 * scale;
            unsigned hit = UINT32_MAX;
            for (unsigned i = 0; i <= last; ++i) {
                const auto p = pos({i == point ? x : savedX(selected, i), points[i].y});
                const auto distance = hypotf(p.x-mouse.x, p.y-mouse.y);
                if (distance < nearest) { hit = i; nearest = distance; }
            }
            if (hit != UINT32_MAX) {
                ImGui::SetTooltip("#%u   Y %.5f\nLoaded X %.5f   Disk %.5f   Draft %.5f", hit, points[hit].y,
                                  points[hit].x, savedX(selected, hit), hit == point ? x : savedX(selected, hit));
                if (ImGui::IsItemActivated()) {
                    beforeDrag = staged;
                    dragPreview = previewing;
                    if (point != hit) {
                        point = hit;
                        x = savedX(selected, point);
                        previewing = false;
                    }
                    staged = dragStart = edit(x);
                    dragY = mouse.y;
                    dragMax = maxX;
                    fineDrag = curveTest || (GetAsyncKeyState(VK_SHIFT) & 0x8000);
                    dragging = true;
                    publish();
                }
            }
        }
        if (dragging) {
            if (!focused || press(VK_ESCAPE)) {
                staged = beforeDrag;
                previewing = dragPreview;
                dragging = false;
                publish();
                return;
            } else {
                const float delta = fineDrag ? roundf(dragY-mouse.y)*0.1f : (dragY-mouse.y)*dragMax/(height-14);
                x = bounded(dragStart.change.x + delta);
                if (x != staged.change.x) {
                    staged = edit(x);
                    previewing = true;
                    publish();
                }
                if (!ImGui::IsMouseDown(0)) {
                    if (x != dragStart.change.x) {
                        undo.push_back(dragStart);
                        redo.clear();
                    }
                    dragging = false;
                }
            }
        }
        auto prior = pos({}), edited = prior, loaded = prior;
        for (uint32_t i = 0; i <= last; ++i) {
            const auto next = pos({savedX(selected, i), points[i].y});
            const auto changed = i == point ? pos({x, points[i].y}) : next;
            draw->AddLine(loaded, pos(points[i]), IM_COL32(148, 166, 192, 160), 1);
            loaded = pos(points[i]);
            draw->AddLine(prior, next, ImGui::GetColorU32(muted), 2);
            const bool active = row.enabled && live == selected && segment == i;
            draw->AddLine(edited, changed, ImGui::GetColorU32(active ? amber : mint), active ? 3 : 2);
            draw->AddCircleFilled(changed, 3, ImGui::GetColorU32(mint));
            prior = next;
            edited = changed;
        }
        draw->AddCircle(pos({x, points[point].y}), 5, ImGui::GetColorU32(mint), 16, 2);
        if (!selected->ordinal && !layer.revision) {
            for (const auto& fit : fits)
                if (fit.state == selected->state && !strcmp(fit.project, selected->project) && fit.point < last)
                    draw->AddCircle(pos({fit.x, fit.y}), 6, IM_COL32(171, 146, 255, 255), 16, 2);
        }
        if (live == selected && row.goal <= maxY)
            draw->AddCircleFilled(pos({row.effective, row.goal}), 4, ImGui::GetColorU32(amber));
        if (curveTest && curveFrame && tick-curveFrame < 6) {
            handlePos = pos({x, points[point].y});
        }
        auto history = [&](const char* title, auto& from, auto& to) {
            ImGui::BeginDisabled(from.empty() || dragging);
            if (ImGui::SmallButton(title)) {
                to.push_back(edit(x));
                staged = from.back();
                from.pop_back();
                point = staged.change.point;
                staged.change.x = x = bounded(staged.change.x);
                previewing = true;
                publish();
            }
            ImGui::EndDisabled();
            const auto a = ImGui::GetItemRectMin(), b = ImGui::GetItemRectMax();
            return ImVec2{(a.x+b.x)*0.5f, (a.y+b.y)*0.5f};
        };
        undoPos = history("Undo", undo, redo);
        ImGui::SameLine();
        redoPos = history("Redo", redo, undo);
        if (suggestion && suggestion->point == point) {
            const auto& fit = *suggestion;
            ImGui::SameLine();
            ImGui::BeginDisabled(dragging || pending.curve || x == fit.x);
            const bool trial = fitPoint == point && fitState == fit.state && !staged.curve;
            if (ImGui::SmallButton("Try stance fit") || trial) {
                undo.push_back(edit(x));
                redo.clear();
                staged = edit(fit.x);
                previewing = true;
                publish();
            }
            ImGui::EndDisabled();
            if (ImGui::IsItemHovered(ImGuiHoveredFlags_AllowWhenDisabled))
                ImGui::SetTooltip("Stock clip model: %s\nX %.2f > %.2f at goal %.2f\nPredicted slip %.2f > %.2f u/s\nCheck live before saving.",
                                  fit.clip, fit.oldX, fit.x, fit.y, fit.before, fit.after);
        }
        if (mailbox) {
            ImGui::SameLine();
            ImGui::BeginDisabled(dragging || pending.curve || !staged.curve || x == savedX(selected, point));
            if (ImGui::SmallButton("Save to SpeedData")) savePoint();
            const auto a = ImGui::GetItemRectMin(), b = ImGui::GetItemRectMax();
            savePos = {(a.x+b.x)*0.5f, (a.y+b.y)*0.5f};
            ImGui::EndDisabled();
            ImGui::SameLine();
            const bool showResult = *saveResult && (saveFailed || x == savedX(selected, point));
            ImGui::TextColored(amber, "%s", pending.curve ? "Saving..." : showResult ? saveResult : "Shared on save");
            ImGui::TextWrapped("%s", mailbox->path);
        }
        gaitPanel(row,selected,point);
        ImGui::TextDisabled("Left/Right  Point   PgUp/Dn  X   F8  A/B   Home  Reset");
    }

    void readings(const ActorRow& row, float scale)
    {
        ImGui::Text("%s   %08X", *row.name ? row.name : "Actor", row.form);
        ImGui::TextColored(muted, "%s   /   graph %u   #%u", row.project, row.graph, row.step);
        ImGui::Separator();
        if (row.queried) {
            ImGui::Text("State %d    Heading %.3f    Goal %.2f", row.state, row.direction, row.goal);
            ImGui::Text("Sample %.3f    Effective %.3f", row.sampled, row.effective);
            if (row.stored) {
                ImGui::SameLine();
                ImGui::TextColored(row.after == row.effective ? mint : amber,
                                   row.after == row.effective ? "MATCH" : "DIFF");
            }
            if (!row.enabled) ImGui::TextDisabled("Sampler gate off");
        } else ImGui::TextDisabled("No speed query on this update");
        if (editLimits) movementEditor(row);
        else curveEditor(row, scale);
        ImGui::Separator();
        if (*row.clip) {
            ImGui::TextUnformatted(row.clip);
            ImGui::TextColored(muted, "Binding %u    Time %.3f s    Playback %.2fx",
                               row.binding, row.localTime, row.playback);
        } else ImGui::TextDisabled("No active clip captured");
        ImGui::Text("Clip rate"); ImGui::SameLine(); value(row.rate);
        ImGui::SameLine(); ImGui::Text("Blend weight"); ImGui::SameLine(); value(row.weight);
        ImGui::TextColored(mint, "World XY (u/s)"); ImGui::SameLine();
        if (row.jump) ImGui::TextColored(amber, "Position jump");
        else value(row.world);
        if (row.sameLoop && row.queried && row.enabled && row.weight >= 0 && row.goal > 0 &&
            (row.direction == 0 || (row.direction >= .9999f && row.direction < 1))) {
            for (const auto& stance : stances) {
                if (row.binding != stance.binding || strcmp(row.project, stance.project) ||
                    !(row.localTime >= 0 && row.localTime < stance.duration)) continue;
                const auto mask = stance.phase[min(127u, unsigned(128*row.localTime/stance.duration))];
                ImGui::TextDisabled("Stance model");
                for (uint32_t limb = 0; limb < stance.limbs; ++limb) {
                    ImGui::SameLine();
                    ImGui::TextColored((mask & (1u << limb)) ? mint : muted, "%c%u",
                                       limb%2 ? 'R' : 'L', limb/2 + 1);
                }
                break;
            }
        }
    }

    void locomotion(const Snapshot& s, const ActorRow& row, const ActorRow* pinned, float scale)
    {
        ImGui::TextColored(mint, "LOCOMOTION INSPECTOR");
        ImGui::SameLine();
        if (ImGui::SmallButton(pin.matches(row) ? "Unpin [P]" : "Pin [P]")) {
            if (pin.matches(row)) pin = {};
            else pin.set(row);
        }
        ImGui::SameLine();
        if (ImGui::SmallButton("Close")) opened = false;
        ImGui::SameLine();
        if (isStandalone() && !mailbox) ImGui::TextDisabled("MOVT only");
        else if (ImGui::SmallButton(editLimits ? "Graph [Ins]" : "MOVT [Ins]") || press(VK_INSERT)) {
            reset();
            resetLimits();
            editLimits = !editLimits;
        }
        if (!editLimits && s.manual && row.graph == s.tuningGraph) tuning(s, scale);
        else {
            readings(row, scale);
            if (s.manual && row.graph == s.tuningGraph)
                ImGui::TextColored(muted, "Hold F6/F7  Walk    Request %.2f", s.request);
        }
        if (pinned && pin.matches(*pinned) && !pin.matches(row)) {
            ImGui::Separator();
            ImGui::TextColored(amber, "PINNED   %08X   %s", pinned->form, pinned->project);
            ImGui::Text("Goal"); ImGui::SameLine(); value(pinned->queried ? pinned->goal : -1);
            ImGui::SameLine(); ImGui::Text("Sample"); ImGui::SameLine(); value(pinned->queried ? pinned->sampled : -1);
            ImGui::SameLine(); ImGui::Text("World"); ImGui::SameLine(); value(pinned->world);
            if (row.world >= 0 && pinned->world >= 0)
                ImGui::Text("World - pinned %+.2f u/s", row.world-pinned->world);
        }
    }
}

void clearActors()
{
    strides.reset();
    resetLimits();
    staged={};
    previewing=dragging=false;
    undo.clear();
    redo.clear();
    published.store(nullptr);
    layer={};
    pending={};
    mailbox=nullptr;
    *saveResult=0;
    saveFailed=false;
    cursor=pin={};
    opened=false;
    autoOpen=true;
    editLimits=true;
    curves.clear();
    clips.clear();
    for (auto& ref:references) ref={};
}

void bind(Save& save)
{
    if (atomic_ref(save.status).load() == 1 && !save.path[255]) mailbox = &save;
}

float preview(uint32_t graph, uint32_t form, const char* project, int32_t state,
              float direction, float goal, float baseline, Applied& applied, uint32_t& revision)
{
    const auto edits = published.load();
    if (!edits) return baseline;
    revision = edits->revision;
    auto matches = [&](const Edit& e) {
        return e.curve && e.curve->matches(state, direction) && !strcmp(project, e.curve->project);
    };
    const auto& local = edits->local;
    applied = local.change;
    const bool target = graph && form == applied.form && graph == applied.graph && matches(local);
    const auto first = find_if(edits->saved.begin(), edits->saved.end(), matches);
    if (!target && first == edits->saved.end()) return baseline;
    const auto& curve = *(target ? local.curve : first->curve);
    const auto i = uint32_t(curve.segment(goal));
    if (i >= curve.points.size()) return baseline;
    auto a = i ? curve.points[i-1] : Point{};
    auto b = curve.points[i];
    const float span = b.y-a.y;
    const float t = abs(span) > numeric_limits<float>::epsilon() ? (b.y-goal)/span : 1;
    if ((1-t)*b.x + t*a.x != baseline) return baseline;
    auto apply = [&](const Edit& e) {
        if (e.curve != &curve) return;
        if (i == e.change.point) b.x = e.change.x;
        if (i == e.change.point+1) a.x = e.change.x;
    };
    for (const auto& e : edits->saved) apply(e);
    if (target) apply(local);
    return (1-t)*b.x + t*a.x;
}

bool loadActors()
{
    if (isStandalone()) {
        editLimits = true;
        return true;
    }
    smoke = GetFileAttributesW(L"hle-actors-smoke.request") != INVALID_FILE_ATTRIBUTES;
    curveTest = GetFileAttributesW(L"hle-curve-smoke.request") != INVALID_FILE_ATTRIBUTES;
    gaitTest = GetFileAttributesW(L"hle-gait.request") != INVALID_FILE_ATTRIBUTES;
    stockGait = GetFileAttributesW(L"hle-gait-stock.request") != INVALID_FILE_ATTRIBUTES;
    gaitTest |= stockGait;
    if (stockGait) {
        ifstream request("hle-fit.request");
        if (request && !(request >> fitState >> fitPoint)) return false;
    }
    ifstream hints("hle-stance.bin", ios::binary);
    Fit fit;
    while (hints.read(reinterpret_cast<char*>(&fit), sizeof(fit))) {
        if (fit.project[31] || fit.clip[47] || fits.size() >= 4096 ||
            !(fit.before > fit.after && fit.after >= 0)) return false;
        fits.push_back(fit);
    }
    ifstream phases("hle-phases.bin", ios::binary);
    Stance stance;
    while (phases.read(reinterpret_cast<char*>(&stance), sizeof(stance))) {
        if (stance.project[31] || !stance.limbs || stance.limbs > 8 ||
            !(stance.duration > 0 && stance.duration < 300) || stances.size() >= 4096) return false;
        stances.push_back(stance);
    }
    curveTest |= gaitTest;
    coldTest = GetFileAttributesW(L"hle-curve-cold.request") != INVALID_FILE_ATTRIBUTES;
    testLimits = GetFileAttributesW(L"hle-movt-smoke.request") != INVALID_FILE_ATTRIBUTES;
    gallery = testLimits && GetFileAttributesW(L"hle-gallery.request") != INVALID_FILE_ATTRIBUTES;
    if (gallery) trace.open("hle-gallery.log");
    if (smoke) trace.open("hle-actors.log");
    return loadCurves();
}

bool loadCurves()
{
    editLimits = false;
    ifstream in(desktop::file("hle-curves.bin"), ios::binary);
    auto read = [&](auto& value) { return bool(in.read(reinterpret_cast<char*>(&value), sizeof(value))); };
    uint32_t count;
    if (!read(count) || count > 4096) return false;
    curves.resize(count);
    for (auto& curve : curves) {
        uint32_t points;
        if (!read(curve.project) || curve.project[31] || !read(curve.axis) || curve.axis[31] || !read(curve.state) ||
            !read(curve.heading) || !(curve.heading >= 0 && curve.heading < 1) || !read(points) || points > 512) return false;
        curve.points.resize(points);
        float last = 0;
        for (auto& p : curve.points) {
            if (!read(p) || !(p.x >= last && p.x < 10000) || !isfinite(p.y)) return false;
            last = p.x;
        }
    }
    Curve* first = nullptr;
    for (auto& c : curves) {
        if (c.heading == 0) first = &c;
        else {
            if (!first || first->state != c.state || strcmp(first->project, c.project) ||
                c.heading <= first->previous) return false;
            c.previous = first->previous;
            c.ordinal = uint32_t(&c-first);
            first->previous = c.heading;
        }
    }
    if (!read(count) || count > 16384) return false;
    clips.resize(count);
    for (auto& c : clips) {
        if (!read(c.project) || c.project[31] || !read(c.name) || c.name[47] ||
            !read(c.speed) || !isfinite(c.speed) || c.speed < 0) return false;
    }
    return in.peek() == EOF && is_sorted(clips.begin(), clips.end(), [](const auto& a, const auto& b) {
        return strcmp(a.project, b.project) < 0;
    });
}

void actorInput(void* handle)
{
    ++tick;
    const auto window = static_cast<HWND>(handle);
    auto& io = ImGui::GetIO();
    const bool active = smoke || testLimits || curveTest || GetForegroundWindow() == window;
    if (active != focused) io.AddFocusEvent(active);
    focused = active;
    POINT mouse{};
    RECT rect{};
    if (gaitTest) {
        const auto step = curveFrame ? tick-curveFrame : 0;
        io.AddMousePosEvent(handlePos.x, handlePos.y + (step >= 8 ? 55.f : 0.f));
        io.AddMouseButtonEvent(0, !stockGait && step >= 6 && step < 12);
    } else if (coldTest) {
        io.AddMouseButtonEvent(0, false);
    } else if (curveTest) {
        const auto step = curveFrame ? tick-curveFrame : 0;
        auto target = step >= 320 ? savePos : step >= 240 ? redoPos : step >= 160 ? undoPos : handlePos;
        if (step >= 8 && step < 50) target.y += 25;
        if (step >= 82 && step < 160) target.y += 55;
        io.AddMousePosEvent(target.x, target.y);
        io.AddMouseButtonEvent(0, (step >= 6 && step < 50) || (step >= 80 && step < 86) ||
                              step == 165 || step == 245 || step == 325);
    } else if (smoke || testLimits) {
        io.AddMousePosEvent(clickTarget.x, clickTarget.y);
        io.AddMouseButtonEvent(0, smoke && tick == 280);
    } else if (active && GetCursorPos(&mouse) && ScreenToClient(window, &mouse) &&
               GetClientRect(window, &rect) && rect.right && rect.bottom) {
        io.AddMousePosEvent(mouse.x * io.DisplaySize.x / rect.right, mouse.y * io.DisplaySize.y / rect.bottom);
        io.AddMouseButtonEvent(0, (GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0);
    }
    io.MouseDrawCursor = active && !smoke && !testLimits && !curveTest;
}

bool actors(const Snapshot& s)
{
    receiveSave();
    unsigned index = 0;
    const ActorRow* pinned = nullptr;
    bool found = false;
    for (unsigned i = 0; i < s.count; ++i) {
        if (cursor.matches(s.actors[i])) { index = i; found = true; }
        if (pin.matches(s.actors[i])) pinned = &s.actors[i];
    }
    // Both swaps retire the selected graph. The file worker may already
    // have finished cleanup when the first restored sample arrives.
    if (!found && opened && animation::editor.trial==graphtrace::trial &&
        desktop::editing() && cursor.form==desktop::selected()) autoOpen=true;
    if (!found) opened = false;
    if (autoOpen && desktop::editing()) {
        for (unsigned i=0;i<s.count;++i) {
            if (s.actors[i].form!=desktop::selected()) continue;
            index=i;
            opened=found=true;
            autoOpen=false;
            break;
        }
    }
    if (!pinned) pin = {};
    if (press(VK_UP)) index = (index+s.count-1)%s.count;
    if (press(VK_DOWN)) index = (index+1)%s.count;
    if (press(VK_RETURN)) opened = true;
    if (press(VK_BACK)) opened = false;
    if (!isStandalone() && !s.manual && press(VK_END)) { finishSurvey(); return false; }
    if (coldTest && tick >= 250) finishSurvey();
    if (curveTest) {
        if (fitPoint && s.tuningGraph) {
            for (unsigned i = 0; i < s.count; ++i)
                if (s.actors[i].graph == s.tuningGraph) { index = i; opened = true; break; }
        }
        if (!curveFrame && tick > (gaitTest ? 1u : 24u)) {
            for (unsigned i = 0; i < s.count; ++i)
                if (!strcmp(s.actors[i].project, "HorseProject")) { index = i; opened = true; break; }
        }
        if (tick >= (gaitTest ? 680u : 1100u)) finishSurvey();
    }
    const bool debugGraph = animation::editor.trial==graphtrace::trial;
    if (!isStandalone() && (sets::enabled() || animation::editor.trial==reload::trial || debugGraph)) {
        static bool selected;
        if ((!selected || (debugGraph && graphtrace::followSwap())) && s.tuningGraph) {
            for (unsigned i=0; i<s.count; ++i) if (s.actors[i].graph==s.tuningGraph) {
                index=i; opened=selected=true; break;
            }
        }
        if (s.updates>=6500 || (debugGraph ? graphtrace::finished() : animation::editor.trial==reload::trial ? reload::finished() :
            animation::editor.trial && (!atomic_ref(sets::save->status).load() || sets::save->smoke) &&
            tick >= (animation::editor.trial==animation::combatTrial ? 950u : 365u))) {
            finishSurvey();
            return false;
        }
    } else if (!isStandalone() && animation::editor.trial) {
        for (unsigned i = 0; i < s.count; ++i)
            if (s.actors[i].graph == s.tuningGraph) { index = i; opened = true; break; }
        if (tick >= 1000) finishSurvey();
    }
    if (s.smoke) {
        for (unsigned i = 0; i < s.count; ++i)
            if (s.actors[i].graph == s.tuningGraph) index = i;
        opened = true;
    }
    if (smoke && tick >= 300 && tick < 450 && !staged.curve) {
        for (unsigned i = 0; i < s.count; ++i) {
            const auto& row = s.actors[i];
            if (row.form != 0x14 && row.queried && row.goal > 1 && lookup(row)) {
                index = i;
                break;
            }
        }
    }
    if (smoke && tick == 460) {
        for (unsigned i = 0; i < s.count; ++i) {
            const auto& row = s.actors[i];
            if (any_of(clips.begin(), clips.end(), [&](const auto& c) { return !strcmp(c.project, row.project); })) {
                index = i;
                break;
            }
        }
    }
    if (testLimits && s.smoke) {
        ++tick;
        testingWalk = editLimits = true;
    } else if (testLimits && tick >= 20) {
        opened = editLimits = true;
        trialFrame = (tick-20) % 10;
        index = ((tick-20) / 10) % s.count;
        if (tick >= 320) finishSurvey();
    }
    cursor.set(s.actors[index]);
    if (press('P') && opened) {
        if (pin.matches(s.actors[index])) pin = {};
        else pin.set(s.actors[index]);
    }
    const auto display = ImGui::GetIO().DisplaySize;
    const float scale = clamp(min(display.y/760, display.x/1040), 0.9f, 1.5f);
    ImGui::GetStyle().FontScaleMain = scale;
    const bool split = opened;
    const float width = min(display.x-36, (split ? 1240 : 930)*scale);
    const float left = split ? width*0.50f : width;
    ImGui::SetNextWindowPos({12, 12});
    ImGui::SetNextWindowSize({left, 0});
    ImGui::Begin("Actors", nullptr, flags);
    ImGui::TextColored(mint, "HAVOK   /   ACTORS     %u graphs", s.count);
    ImGui::TextColored(muted, "Up/Down  Select    Enter  Inspect    End  Exit");
    const unsigned perPage = clamp(unsigned(display.y/(28*scale)), 6u, 12u);
    const unsigned page = index/perPage;
    if (ImGui::BeginTable(split ? "compact" : "readings", split ? 4 : 7,
                          ImGuiTableFlags_RowBg | ImGuiTableFlags_SizingStretchSame)) {
        ImGui::TableSetupColumn("Actor", 0, 1.55f);
        ImGui::TableSetupColumn("Ref", 0, 1.f);
        ImGui::TableSetupColumn("Project", 0, 2.65f);
        if (!split) for (auto title : {"Goal", "Sample", "Weight"}) ImGui::TableSetupColumn(title, 0, 0.85f);
        ImGui::TableSetupColumn("World", 0, 0.85f);
        ImGui::TableHeadersRow();
        for (unsigned i = page*perPage; i < min(s.count, (page+1)*perPage); ++i) {
            const auto& a = s.actors[i];
            ImGui::TableNextColumn();
            ImGui::PushID(int(a.graph));
            const bool marked = pin.matches(a);
            if (marked) ImGui::PushStyleColor(ImGuiCol_Text, amber);
            if (ImGui::Selectable(*a.name ? a.name : "Unknown", index == i, ImGuiSelectableFlags_SpanAllColumns)) {
                index = i;
                cursor.set(a);
                opened = true;
            }
            if (marked) ImGui::PopStyleColor();
            if (smoke && tick > 260 && i == 2) {
                const auto lo = ImGui::GetItemRectMin(), hi = ImGui::GetItemRectMax();
                clickTarget = {lo.x+30, (lo.y+hi.y)/2};
            }
            ImGui::PopID();
            ImGui::TableNextColumn(); ImGui::Text("%08X", a.form);
            ImGui::TableNextColumn(); ImGui::TextUnformatted(a.project);
            if (!split) {
                ImGui::TableNextColumn(); value(a.queried ? a.goal : -1);
                ImGui::TableNextColumn(); value(a.queried ? a.sampled : -1);
                ImGui::TableNextColumn(); value(a.weight);
            }
            ImGui::TableNextColumn(); value(a.world);
        }
        ImGui::EndTable();
    }
    if (isStandalone()) {
        ImGui::TextDisabled("World: XY u/s    End  Close editor");
        if (desktop::bundled()) {
            if (ImGui::Button("Creature tools [F6]") || press(VK_F6))
                desktop::choose(cursor.form,cursor.project);
            if (desktop::editing()) {
                ImGui::SameLine();
                if (ImGui::Button("All actors [F10]")) desktop::browse();
            }
        }
    }
    else ImGui::TextDisabled("World: XY u/s over ~0.5 s    %u updates", s.updates);
    if (opened) ImGui::TextDisabled("P  Pin comparison    Backspace  Close");
    const float chartTop = ImGui::GetWindowPos().y + ImGui::GetCursorPosY() + 16;
    strideTop=chartTop;
    ImGui::End();
    if (!opened || (staged.curve && (staged.change.graph != cursor.graph ||
        staged.change.form != cursor.form || strcmp(staged.curve->project, cursor.project)))) reset();
    if (!opened || !found || (limitEdit.actor && limitEdit.actor != cursor.form)) resetLimits();
    const bool animationPanel = animation::editor.capture && split &&
        !strcmp(cursor.project, animation::editor.project);
    if (debugGraph && !animationPanel) graphtrace::resume();
    if (animation::editor.capture && !animationPanel && !debugGraph) {
        animation::publish({});
        animation::editor.watch = UINT32_MAX;
        if (isStandalone() && animation::editor.trial==reload::trial) reload::select(0);
    }
    if (split) {
        ImGui::SetNextWindowPos({left+24, 12});
        ImGui::SetNextWindowSize({width-left, 0});
        ImGui::Begin("Locomotion Inspector", nullptr, flags);
        if (debugGraph) {
            if (desktop::editing() && desktop::state()->mode==desktop::idles)
                idle::draw(left,chartTop,cursor.form);
            if (animationPanel) graphtrace::draw(cursor.form,s.actors[index].slot);
            else ImGui::TextDisabled("Select a %s actor.",animation::editor.project);
        } else if (animation::editor.trial==reload::trial) {
            reload::draw(cursor.form,animationPanel,isStandalone() && press(VK_F8),isStandalone() && press(VK_F7));
        } else if (sets::enabled()) {
            if (isStandalone() && animationPanel) desktop::inspect(cursor.form);
            if (animationPanel) sets::draw(s.actors[index],scale,left,chartTop);
            else ImGui::TextDisabled("Select a %s actor to inspect its sets.",animation::editor.project);
        } else if (animationPanel) {
            if (!animation::draw(s.actors[index], scale, tick)) {
                animation::publish({});
                opened = false;
            }
            if (opened) animation::trajectory(cursor.form, animation::editor.watch.load(), scale, left, chartTop);
        } else locomotion(s, s.actors[index], pinned, scale);
        ImGui::End();
        if (!opened) {
            reset();
            resetLimits();
        }
    }
    if (smoke && trace && (tick % 10 == 5)) {
        const auto& row = s.actors[index];
        const auto& ref = references[row.graph-1];
        trace.precision(9);
        trace << tick << ' ' << opened << ' ' << row.slot << ' ' << row.form << ' ' << row.graph
              << ' ' << row.project << ' ' << row.queried << ' ' << pin.graph << ' ' << ref.fixed
              << ' ' << ref.speed << ' ' << (ref.clip ? ref.clip->name : "-") << endl;
    }
    shot = 0;
    if (gallery && split && (trialFrame == 2 || trialFrame == 5)) {
        const auto& row = s.actors[index];
        const auto& read = row.limits.last;
        const bool changed = read.ready && read.edit == limitEdit &&
            !equal(begin(read.stock), end(read.stock), begin(read.effective));
        const unsigned score = changed ? (trialFrame == 5 ? 4 : 3) : read.ready ? 2 : 1;
        if (score > quality[row.graph]) {
            shot = row.graph;
            quality[shot] = score;
            trace << shot << ' ' << row.form << ' ' << row.project << ' ' << row.slot << ' '
                  << tick << ' ' << score << ' ' << read.draw << ' ' << read.type << endl;
        }
    }
    return opened && split && s.actors[index].graph == s.tuningGraph;
}

bool editingLimits() { return editLimits; }
uint32_t galleryFrame() { return shot; }
}
