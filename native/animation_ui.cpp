#include "animation.h"
#include <imgui.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstring>

namespace animation {
namespace {
    using namespace std;
    constexpr ImVec4 mint{.32f,.91f,.76f,1}, amber{1,.72f,.32f,1}, muted{.64f,.71f,.80f,1};
    enum Field : uint32_t { Travel, Playback, EventTime, Duration, X, Y, Z, Yaw };
    const char* fields[] = {"Travel scale", "Cached playback", "Event time", "Motion duration",
                            "Translation X", "Translation Y", "Translation Z", "Rotation yaw delta"};
    struct Draft {
        uint32_t form, clip, field, index;
        float old, value;
        bool preview;
    };
    Draft draft{};
    int eventMode;

    void select(uint32_t form, uint32_t clip, uint32_t field, uint32_t index = 0)
    {
        const auto& c = editor.clips[clip];
        float v = 1;
        switch (field) {
            case Playback: v = c.playback; break;
            case EventTime: v = c.events[index].time; break;
            case Duration: v = c.duration; break;
            case X: case Y: case Z: v = c.translations[index].xyz[field-X]; break;
            case Yaw: v = 0; break;
        }
        draft = {form, clip, field, index, v, v, false};
        eventMode = 0;
    }

    bool canSave(const Clip& c)
    {
        if (!(c.duration > 0)) return false;
        if (draft.field == EventTime && eventMode != 2) {
            const auto state = c.events[draft.index].resolved;
            return state && (state == 2 || draft.old != draft.value);
        }
        return draft.old != draft.value;
    }

    void save()
    {
        auto& m = *editor.capture;
        if (atomic_ref(m.status).load() != 1 || !canSave(editor.clips[draft.clip])) return;
        m.clip = draft.clip;
        m.field = draft.field == EventTime && eventMode ? 7 + eventMode : draft.field;
        m.index = draft.index;
        m.old = draft.old;
        m.value = draft.value;
        atomic_ref(m.status).store(2);
    }

    void timeline(const Clip& c, float scale, float local)
    {
        const auto p = ImGui::GetCursorScreenPos();
        const float width = ImGui::GetContentRegionAvail().x, height = 88*scale;
        const float duration = max(c.duration, .001f);
        const auto x = [&](float t) { return p.x+6+(width-12)*clamp(t/duration, 0.f, 1.f); };
        auto list = ImGui::GetWindowDrawList();
        list->AddRectFilled(p, {p.x+width, p.y+height}, IM_COL32(23,36,52,255), 6);
        float extent = 1;
        for (const auto& k : c.translations) extent = max(extent, abs(k.xyz[1]));
        if (draft.field == Travel) extent *= max(1.f, draft.value);
        if (draft.field == Y) extent = max(extent, abs(draft.value));
        auto pos = [&](float t, float v) { return ImVec2{x(t), p.y+height*(.57f-.37f*v/extent)}; };
        list->AddLine(pos(0,0), pos(duration,0), IM_COL32(73,88,102,255));
        for (bool edited : {false,true}) {
            auto a = pos(0,0);
            for (size_t i = 0; i < c.translations.size(); ++i) {
                const auto& key = c.translations[i];
                float y = key.xyz[1];
                if (edited && draft.field == Travel) y *= draft.value;
                if (edited && draft.field == Y && i == draft.index) y = draft.value;
                const auto b = pos(key.time,y);
                list->AddLine(a,b,ImGui::GetColorU32(edited ? mint : muted),edited ? 2.f : 3.f);
                if (edited) list->AddCircleFilled(b,2,ImGui::GetColorU32(mint));
                a = b;
            }
        }
        if (local >= 0) list->AddLine({x(local),p.y},{x(local),p.y+height},IM_COL32_WHITE);
        for (uint32_t i = 0; i < c.events.size(); ++i) {
            const auto& e = c.events[i];
            const float t = draft.field == EventTime && i == draft.index ? draft.value : e.time;
            const float u = x(t*c.playback+c.start);
            list->AddTriangleFilled({u-4,p.y+2},{u+4,p.y+2},{u,p.y+10},ImGui::GetColorU32(amber));
        }
        ImGui::InvisibleButton("##timeline",{width,height});
        if (ImGui::IsItemActive() && c.playback > 0 && !c.events.empty()) {
            const float t = ((ImGui::GetIO().MousePos.x-p.x-6)*duration/(width-12)-c.start)/c.playback;
            if (ImGui::IsItemActivated()) {
                const auto nearest = min_element(c.events.begin(), c.events.end(), [&](auto& a, auto& b) {
                    return abs(t-a.time) < abs(t-b.time);
                });
                const auto index = uint32_t(nearest-c.events.begin());
                if (draft.field != EventTime || draft.index != index)
                    select(draft.form,draft.clip,EventTime,index);
            }
            if (ImGui::IsMouseDragging(0)) draft.value = t;
        }
    }

    void provenance(const inspector::ActorRow& row, const Clip& c)
    {
        const auto& m = *editor.capture;
        const Live* live = nullptr;
        for (auto i = row.slot+1; i; --i) {
            const auto& f = m.live[i-1];
            if (atomic_ref(f.ready).load() && f.actor == row.form && f.clip == draft.clip) { live = &f; break; }
        }
        if (!live) { ImGui::TextDisabled("Play this clip to inspect Havok events."); return; }
        const auto hit = find_if(c.events.begin(),c.events.end(),[](auto& e){ return !strcmp(e.name,"HitFrame"); });
        const auto event = draft.field == EventTime ? &c.events[draft.index] :
            hit != c.events.end() ? &*hit : c.events.empty() ? nullptr : &c.events[0];
        ImGui::TextColored(muted,"Last Havok clip   binding %u   %.3fs   %.2fx%s",live->binding,live->local,
                           live->playback,live->truncated ? "   partial" : "");
        if (event) {
            ImGui::Text("%s   Cache %.4fs",event->name,event->time);
            auto& events = *editor.events;
            const auto count = min<uint32_t>(atomic_ref(events.events).load(),size(events.tags));
            for (auto i=count;i;--i) {
                auto& tag = events.tags[i-1];
                if (!atomic_ref(tag.ready).load() || tag.slot >= size(m.live) || strcmp(tag.tag,event->name)) continue;
                const auto& f = m.live[tag.slot];
                if (!atomic_ref(f.ready).load() || f.actor != row.form || f.clip != draft.clip) continue;
                ImGui::SameLine();
                ImGui::TextColored(mint,"Last received @ %.4fs",f.local);
                break;
            }
        }
        if (ImGui::BeginChild("##sources",{0,ImGui::GetTextLineHeightWithSpacing()*3.2f})) {
            for (bool selected : {true,false}) for (unsigned i=0;i<live->count;++i) {
                const auto& s = live->sources[i];
                const auto n = event ? strlen(event->name) : 0;
                const bool match = n && !strncmp(s.name,event->name,n) &&
                                   (!s.name[n] || (s.kind == 3 && s.name[n] == '.'));
                if (selected != match) continue;
                ImGui::TextColored(match ? mint : muted,"%s  %s  %.4fs%s%s%s",
                    s.kind==1 ? "Behavior" : s.kind==2 ? "Clone" : "HKX track", *s.name ? s.name : "(unresolved)",
                    s.time,s.flags&1 ? " from end" : "",s.flags&2 ? " acyclic" : "",s.flags&4 ? " annotation" : "");
                if (ImGui::IsItemHovered()) ImGui::SetTooltip("%s %u",s.kind==3 ? "Track" : "Local event ID",s.id);
            }
            if (!live->count) ImGui::TextDisabled("No clip triggers or annotations observed");
        }
        ImGui::EndChild();
    }

    void controls(const Clip& c)
    {
        const auto field = draft.field;
        float lower = .25f, upper = 2;
        if (field == Playback) { lower = .01f; upper = 8; }
        if (field == Duration) { lower = .01f; upper = min(300.f,2*c.duration); }
        if (field == EventTime || field >= X) {
            const auto count = field == EventTime ? c.events.size() :
                field == Yaw ? c.rotations.size() : c.translations.size();
            if (ImGui::SmallButton("<") && draft.index) select(draft.form,draft.clip,field,draft.index-1);
            ImGui::SameLine();
            if (ImGui::SmallButton(">") && draft.index+1 < count) select(draft.form,draft.clip,field,draft.index+1);
            ImGui::SameLine();
            const auto i = draft.index;
            if (field == EventTime) {
                ImGui::Text("%u/%zu  %s", i+1, count, c.events[i].name);
                lower = i ? max(0.f,c.events[i-1].time) : 0;
                upper = (c.duration-c.start-c.end)/c.playback;
                if (i+1 < count) upper = min(upper,c.events[i+1].time);
            } else if (field == Yaw) {
                const auto& r = c.rotations[i];
                ImGui::Text("%u/%zu  %.3fs  q %.2f %.2f %.2f %.2f",i+1,count,r.time,
                            r.xyzw[0],r.xyzw[1],r.xyzw[2],r.xyzw[3]);
                lower = -180; upper = 180;
            } else {
                const auto& k = c.translations[i];
                ImGui::Text("%u/%zu  %.3fs  XYZ %.2f %.2f %.2f",i+1,count,k.time,k.xyz[0],k.xyz[1],k.xyz[2]);
                lower = draft.old-100; upper = draft.old+100;
            }
        }
        if (lower > upper) { ImGui::TextDisabled("Invalid time range"); draft.value = draft.old; return; }
        if (field == EventTime && draft.value != draft.old) draft.value = clamp(draft.value,lower,upper);
        ImGui::SetNextItemWidth(-1);
        ImGui::SliderFloat("##value",&draft.value,lower,upper,"%.5f",ImGuiSliderFlags_AlwaysClamp);
        ImGui::Text(field == EventTime ? "Cached %.5f" : "Original %.5f",draft.old);
        ImGui::SameLine();
        if (ImGui::SmallButton("Undo")) { draft.value = draft.old; draft.preview = false; }
        if (field == Travel) {
            ImGui::SameLine();
            ImGui::Checkbox("Preview actor",&draft.preview);
        } else if (field == EventTime) {
            const auto& e = c.events[draft.index];
            ImGui::SetNextItemWidth(-1);
            ImGui::Combo("##eventMode",&eventMode,"Synchronized: HKX + AnimationData\0HKX source only\0AnimationData only\0");
            ImGui::PushStyleColor(ImGuiCol_Text,e.resolved==1 ? muted : amber);
            ImGui::TextWrapped("%s%s",e.resolved==2 ? "Cache differs from HKX: " : "",e.source);
            ImGui::PopStyleColor();
            if (eventMode == 2) ImGui::TextDisabled("Only the selected cache entry will change.");
            else if (e.resolved == 2 && draft.old == draft.value)
                ImGui::TextColored(amber,"Save applies the cached time to HKX.");
        } else ImGui::TextDisabled("Cache only. Does not edit HKX or live triggers.");
    }
}

void clearDraft() { draft={}; eventMode=0; }

bool draw(const inspector::ActorRow& row, float scale, unsigned tick)
{
    auto& m = *editor.capture;
    const auto status = atomic_ref(m.status).load();
    auto findClip = [](const char* name) {
        const auto& clips = editor.clips;
        return uint32_t(find_if(clips.begin(), clips.end(), [&](const Clip& c) {
            return !strcmp(c.name,name);
        }) - clips.begin());
    };
    const auto live = findClip(row.clip);
    if (draft.form != row.form && status != 2 && status != 3) {
        const auto first = editor.trial == 5 || editor.trial == 6 ? findClip("AttackLeft1") :
                           editor.trial ? findClip("Attack2") : live;
        select(row.form,first < editor.clips.size() ? first : 0,Travel);
    }
    ImGui::TextColored(mint,"ANIMATION DATA    /    %s    %08X",row.project,row.form);
    ImGui::TextColored(muted,"Live: %s    %.3fs    Binding %u", *row.clip ? row.clip : "-",row.localTime,row.binding);
    ImGui::BeginDisabled(status == 2 || status == 3);
    ImGui::SetNextItemWidth(-85*scale);
    if (ImGui::BeginCombo("##clip",editor.clips[draft.clip].name)) {
        for (uint32_t i=0;i<editor.clips.size();++i) {
            if (ImGui::Selectable(editor.clips[i].name,draft.clip==i)) select(row.form,i,Travel);
            if (draft.clip==i) ImGui::SetItemDefaultFocus();
        }
        ImGui::EndCombo();
    }
    ImGui::SameLine();
    if (ImGui::Button("Use live") && live < editor.clips.size()) select(row.form,live,Travel);
    const auto& c = editor.clips[draft.clip];
    if ((editor.trial == 3 || editor.trial == 4) && tick == 30 && !strcmp(c.name,"Attack2") && c.events.size() == 5) {
        select(row.form,draft.clip,EventTime,editor.trial);
        draft.value = editor.trial == 3 ? .9f : 1.16f;
    }
    const auto users = count_if(editor.clips.begin(),editor.clips.end(),[&](auto& it) { return it.key==c.key; });
    ImGui::Text("Key %d   %zu users   %.4fs   %.3fx   Crop %.2f / %.2f",c.key,size_t(users),
                c.duration,c.playback,c.start,c.end);
    if (ImGui::IsItemHovered()) {
        ImGui::BeginTooltip();
        for (const auto& other : editor.clips) if (other.key==c.key) ImGui::TextUnformatted(other.name);
        ImGui::EndTooltip();
    }
    ImGui::TextColored(muted,"Forward Y / clip time     %zu keys    %zu events",c.translations.size(),c.events.size());
    timeline(c,scale,live == draft.clip ? row.localTime : -1);
    ImGui::SetNextItemWidth(-1);
    if (ImGui::BeginCombo("##field",fields[draft.field])) {
        for (uint32_t f=0;f<size(fields);++f) {
            if ((f == EventTime && (c.events.empty() || !(c.playback > 0))) ||
                (f == Yaw && c.rotations.empty()) || ((f == Travel || (f >= X && f <= Z)) && c.translations.empty())) continue;
            if (ImGui::Selectable(fields[f],f==draft.field)) select(row.form,draft.clip,f);
        }
        ImGui::EndCombo();
    }
    controls(c);
    ImGui::EndDisabled();
    editor.watch = draft.clip;
    provenance(row,c);
    const char* attack = nullptr;
    if (!strcmp(row.project,"HorseProject")) {
        if (!strcmp(c.name,"Attack1")) attack = "attackStart_Attack1";
        if (!strcmp(c.name,"Attack2")) attack = "attackStart_Attack2";
    } else if (!strcmp(row.project,"BearProject")) {
        if (!strcmp(c.name,"AttackLeft1")) attack = "attackStart_AttackLeft1";
        if (!strcmp(c.name,"AttackLeft1[Mirrored]")) attack = "attackStart_AttackRight1";
    }
    if (editor.trial == combatTrial) attack = nullptr;
    if (attack && ImGui::Button("Replay attack")) replay(row.form,attack);
    const auto n = min<uint32_t>(atomic_ref(m.count).load(),size(m.samples));
    const Delta* last = nullptr;
    for (auto i=n;i;--i) {
        auto& d = m.samples[i-1];
        if (atomic_ref(d.ready).load() && d.actor==row.form && d.clip==draft.clip) { last=&d; break; }
    }
    if (attack) ImGui::SameLine();
    if (last) ImGui::TextColored(mint,"Last agent read: %.3fs  x%.2f",last->time,last->scale);
    else ImGui::TextDisabled("No animation-driven read yet");
    if (editor.trial) {
        if ((tick == 30 && editor.trial == 1) || (tick <= 12 && editor.trial == 5)) {
            draft.value = .75f;
            draft.preview = true;
        }
        if (tick == 360 && editor.trial == 1) draft.preview = false;
        if (tick == 675 && editor.trial == 1) save();
        if (tick == 295 && (editor.trial == 3 || editor.trial == 4) && draft.field == EventTime) save();
        if (tick == 465 && editor.trial == 5 && draft.field == Travel && last && last->scale == .75f) save();
        if (tick >= (editor.trial == combatTrial ? 950u : editor.trial == 1 ? 850u : editor.trial >= 5 ? 525u : 365u) && status != 2)
            inspector::finishSurvey();
    }
    publish(draft.preview && draft.form == row.form && draft.field == Travel && status != 3 ?
            Edit{row.form,draft.clip,draft.value} : Edit{});
    if (status) {
        const bool event = draft.field == EventTime;
        ImGui::BeginDisabled(status != 1 || !canSave(c));
        const char* actions[] = {"Save synchronized","Save HKX only","Save cache time only"};
        if (ImGui::Button(event ? actions[eventMode] : "Save to AnimationData")) save();
        ImGui::EndDisabled();
        ImGui::SameLine();
        ImGui::TextColored(amber,event ? "Restart required" : draft.field == Playback ? "Clip only" : "Shared movement");
        if (status == 2) ImGui::TextDisabled("Saving...");
        else if (status >= 3) {
            ImGui::TextWrapped("%s",m.result);
            if (status == 4 && ImGui::SmallButton("Dismiss")) atomic_ref(m.status).store(1);
        } else if (!event || eventMode != 1) ImGui::TextWrapped("%s",m.path);
    }
    return true;
}
}
