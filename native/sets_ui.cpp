#include "sets.h"
#include "animation.h"
#include <imgui.h>
#include <algorithm>
#include <cmath>
#include <cstring>

namespace sets {
namespace {
    using namespace std;
    constexpr ImVec4 mint{.32f,.91f,.76f,1}, amber{1,.72f,.32f,1}, muted{.64f,.71f,.80f,1};
    struct Selection {
        uint32_t form, graph, disk, attack;
        bool follow = true;
        int request = -1;
    };
    Selection choice;
    Edit draft{};
    uint32_t serial;

    bool targeted(const Race* race)
    {
        return draft.actor==choice.form && draft.disk==choice.disk && draft.attack==choice.attack &&
               race && draft.hands==race->key;
    }

    bool resampled(const View& v, const Attack& attack)
    {
        for (auto h=v.history.rbegin(); h!=v.history.rend(); ++h) {
            if (h->actor!=draft.actor) continue;
            if (h->serial!=draft.serial || h->owner!=v.disk[draft.disk].loaded || h->key!=draft.hands) break;
            for (uint32_t i=0; i<h->count; ++i) {
                const auto& c = h->attacks[i];
                if (c.sampled && !_stricmp(c.event,attack.event)) return (c.reach<0)==bool(draft.value);
            }
            if (h->build) break;
        }
        return false;
    }

    void controls(const View& v, const Race* race, const Set& set, const Attack& a)
    {
        const auto status = atomic_ref(save->status).load();
        if (!status) return;
        ImGui::SeparatorText("MovingAttack  /  actor preview");
        if (status==2) { ImGui::TextDisabled("Saving shared set..."); return; }
        if (status>=3) {
            ImGui::Text("%s   /   %s",save->file,save->event);
            ImGui::TextWrapped("%s",save->result);
            if (status==3) return;
        }
        const bool same = targeted(race);
        const auto p = find_if(v.history.rbegin(),v.history.rend(),[](auto& h){return h.actor==choice.form;});
        const bool mapping = !v.overflow && race && race->owner>=0 && race->owner==set.loaded &&
            set.count<=64 && a.clip>=0 && a.time>0 && p!=v.history.rend() && p->owner==set.loaded &&
            p->key==race->key && count_if(set.attacks.begin(),set.attacks.end(),[&](auto& b){
                return !_stricmp(a.event,b.event);
            })==1;
        const Prediction::Candidate* observed = nullptr;
        if (mapping) for (uint32_t i=0; i<p->count; ++i) {
            const auto& c = p->attacks[i];
            if (_stricmp(c.event,a.event)) continue;
            if (observed) { observed=nullptr; break; }
            if (c.source>0 && abs(c.source-c.time)<.00001f && isfinite(c.reach)) observed=&c;
        }
        const bool on = draft.actor && draft.value!=v.disk[draft.disk].attacks[draft.attack].moving;
        const bool effective = observed && same && p->serial==draft.serial &&
                               (observed->reach<0)==bool(draft.value) && (!on || resampled(v,a));
        const bool autoTest = save->smoke && !strcmp(a.first,"Attack2");
        if (on) {
            const auto& original = v.disk[draft.disk].attacks[draft.attack];
            ImGui::TextColored(effective ? mint : amber,"%08X   %s   %u -> %u   %s",draft.actor,original.event,
                original.moving,draft.value,effective ? "AI confirmed" : same ? "Pending AI check" : "Other selection");
            if (ImGui::Button("Undo preview") || (autoTest && draft.serial==1 && effective)) {
                draft.value=original.moving;
                draft.serial=++serial;
                publish(draft);
                return;
            }
            ImGui::SameLine();
            ImGui::BeginDisabled(!effective || status!=1);
            const bool commit = ImGui::Button("Save shared SetData");
            ImGui::EndDisabled();
            if (status==1 && effective && (commit || (autoTest && draft.serial==3))) {
                save->actor = draft.actor;
                save->hands = draft.hands;
                save->disk = draft.disk;
                save->loaded = set.loaded;
                save->attack = draft.attack;
                save->old = a.moving;
                save->value = draft.value;
                strcpy_s(save->project,animation::editor.project);
                strcpy_s(save->file,set.name);
                strcpy_s(save->event,a.event);
                strcpy_s(save->ranges,set.ranges);
                atomic_ref(save->status).store(2);
            }
        } else if (draft.actor && !effective && !resampled(v,v.disk[draft.disk].attacks[draft.attack])) {
            ImGui::TextColored(amber,"Undo pending  /  %08X   %s",draft.actor,
                               v.disk[draft.disk].attacks[draft.attack].event);
        } else if (status==1 && observed && (observed->reach<0)==bool(a.moving)) {
            if (ImGui::Button(a.moving ? "Preview hit translation" : "Preview attacker speed") ||
                (autoTest && serial<3)) {
                draft={++serial,choice.form,race->key,choice.disk,choice.attack,1-a.moving};
                publish(draft);
            }
            if (effective) { ImGui::SameLine(); ImGui::TextColored(mint,"Undo confirmed"); }
        } else ImGui::TextDisabled("Requires the race owner, matching hands and a live melee candidate.");
        ImGui::TextDisabled("Save affects all users of this mapping after restart.");
        if (ImGui::IsItemHovered()) ImGui::SetTooltip("%s",save->path);
    }

    const Set* loaded(const View& v, int index)
    {
        if (index >= 0) for (auto& s : v.disk) if (s.loaded == index) return &s;
        return nullptr;
    }

    void preload(const View& v, uint32_t actor, float width, float top)
    {
        ImGui::SetNextWindowPos({12,top});
        ImGui::SetNextWindowSize({width,0});
        ImGui::Begin("Set requests",nullptr,ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_AlwaysAutoResize |
                                          ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoMove);
        ImGui::TextColored(mint,"PRELOAD   /   last request per event");
        vector<int> events;
        int draw = -1;
        for (int i=0; i<int(v.requests.size()); ++i) {
            const auto& r = v.requests[i];
            if (r.actor && r.actor!=actor) continue;
            if (!_stricmp(r.event,"combatStanceStart") || !_stricmp(r.event,"WeapEquip")) draw=i;
            if (none_of(events.begin(),events.end(),[&](int j){ return !_stricmp(r.event,v.requests[j].event); }))
                events.push_back(i);
        }
        if (events.empty()) {
            ImGui::TextDisabled("No project or graph request observed");
            ImGui::End();
            return;
        }
        const auto label = [&](int i) { return *v.requests[i].event ? v.requests[i].event : "(base)"; };
        int selected = choice.request>=0 ? choice.request : draw>=0 ? draw : events.back();
        ImGui::SetNextItemWidth(-1);
        if (ImGui::BeginCombo("##request",label(selected))) {
            for (int i : events) if (ImGui::Selectable(label(i),!_stricmp(label(i),label(selected))))
                choice.request = selected = i;
            ImGui::EndCombo();
        }
        for (auto form : {0u,actor}) {
            const auto r = find_if(v.requests.rbegin(),v.requests.rend(),[&](auto& it){
                return it.actor==form && !_stricmp(it.event,v.requests[selected].event);
            });
            ImGui::TextColored(muted,"%s",form ? "Actor graph" : "Project queue");
            ImGui::SameLine();
            if (r==v.requests.rend()) {
                ImGui::TextDisabled("Not observed");
                continue;
            }
            if (auto set = loaded(v,r->selected))
                ImGui::Text("L%d   %s   /   %u file%s",set->loaded,set->name,set->files,set->files==1 ? "" : "s");
            else if (r->selected!=-1) ImGui::TextColored(amber,"Unrecognized result");
            else if (form && *r->event && v.loaded==1 && v.fallback) {
                ImGui::TextColored(amber,"Miss   /   global fallback (%u)",v.fallback);
                if (ImGui::IsItemHovered() && v.fallback)
                    ImGui::SetTooltip("First ID (name, extension, folder): %u / %u / %u",
                        v.firstFallback.name,v.firstFallback.extension,v.firstFallback.folder);
            }
            else ImGui::TextColored(amber,"Miss   /   no set");
            ImGui::TextWrapped("Draw %u   %s",r->draw,*r->inputs ? r->inputs : "No variable inputs");
        }
        ImGui::End();
    }

    void binding(const inspector::ActorRow& row, int clip, const Set& set)
    {
        const auto& editor = animation::editor;
        auto& m = *editor.capture;
        auto& events = *editor.events;
        const auto matches = [&](const animation::Live& f) {
            return atomic_ref(f.ready).load() && f.actor==row.form && f.clip==uint32_t(clip);
        };
        const animation::Live* live = nullptr;
        for (auto i=row.slot+1; i; --i) if (matches(m.live[i-1])) { live=&m.live[i-1]; break; }
        if (!live) { ImGui::TextDisabled("No binding observed for this clip"); return; }
        ImGui::Text("Last binding %u   /   %.4f s local",live->binding,live->local);
        auto id = resource(uint32_t(live-m.live));
        if (id!=Resource{}) {
            const auto match = find(set.resources.begin(),set.resources.end(),id);
            if (match==set.resources.end()) ImGui::TextColored(amber,"File ID absent from this set");
            else ImGui::TextColored(mint,"File ID matches entry %zu",size_t(match-set.resources.begin())+1);
            ImGui::SameLine();
            ImGui::TextDisabled("%u / %u / %u",id.name,id.extension,id.folder);
        }
        for (uint32_t i=0; i<live->count; ++i) {
            const auto& s = live->sources[i];
            if (s.kind==3 && !_stricmp(s.name,"HitFrame")) {
                ImGui::Text("HKX HitFrame  %.4f s",s.time);
                break;
            }
        }
        auto n = min<uint32_t>(atomic_ref(events.events).load(),size(events.tags));
        while (n) {
            auto& e = events.tags[--n];
            if (!atomic_ref(e.ready).load() || e.slot>row.slot || _stricmp(e.tag,"HitFrame") || !matches(m.live[e.slot])) continue;
            ImGui::TextColored(mint,"Last received HitFrame   %.4f s",m.live[e.slot].local);
            return;
        }
        ImGui::TextDisabled("HitFrame receipt not observed");
    }

    void prediction(const View& v, const Race* race, const Set& set, const Attack& a)
    {
        ImGui::SeparatorText("AI  /  last melee observation");
        auto it = find_if(v.history.rbegin(),v.history.rend(),[](auto& p){return p.actor==choice.form;});
        if (it==v.history.rend()) { ImGui::TextDisabled("No melee context observed for this actor"); return; }
        auto& p = *it;
        uint32_t builds=0;
        for (auto& h : v.history) if (h.actor==choice.form && h.build) ++builds;
        ImGui::Text("Build %u    Draw %u    L%d    Hands %u / %u",builds,p.draw,p.owner,p.key&65535,p.key>>16);
        if (!race || p.key!=race->key || p.owner!=race->owner) {
            ImGui::TextColored(amber,"Current owner or hands not confirmed for this observation");
            return;
        }
        if (p.owner<0 || p.owner!=set.loaded) {
            ImGui::TextDisabled("Selected set does not own this prediction");
            return;
        }
        auto c = find_if(p.attacks,p.attacks+p.count,[&](auto& x){return !_stricmp(x.event,a.event);});
        if (c==p.attacks+p.count) { ImGui::TextDisabled("No candidate for this event"); return; }
        if (c->source<0) ImGui::TextColored(amber,"No live cached HitFrame resolved");
        else {
            const bool preview = targeted(race);
            const bool stale = abs(c->source-c->time)>.00001f ||
                (c->reach<0)!=bool(preview ? draft.value : a.moving) || (preview && p.serial!=draft.serial);
            ImGui::TextColored(stale ? amber : mint,"Cache %.4f s   /   AI %.4f s   /   %s",c->source,c->time,
                stale ? "Refresh pending" : c->sampled ? "Resampled" : "Reused");
            for (auto h=it; h!=v.history.rend(); ++h) {
                if (h->actor!=p.actor) continue;
                if (h->owner!=p.owner || h->key!=p.key) break;
                if (any_of(h->attacks,h->attacks+h->count,[&](auto& x){
                    return x.sampled && !_stricmp(x.event,a.event);
                })) {
                    ImGui::TextDisabled("Last AI sample for this mapping: draw %u",h->draw);
                    break;
                }
                if (h->build) break;
            }
        }
        if (c->time<=0) { ImGui::TextDisabled("Nonpositive time: excluded"); return; }
        ImGui::Text("Impact %.4f s x %.3f = %.4f s",c->time,p.factor,c->time*p.factor);
        if (c->reach<0) ImGui::Text("Attacker speed x time   /   context max %.2f u",p.maximum);
        else ImGui::Text("Travel reach %.2f u   /   context max %.2f u",c->reach,p.maximum);
    }
}

void clearDraft() { choice={}; draft={}; serial=0; }

void draw(const inspector::ActorRow& row, float scale, float width, float top)
{
    const auto& v = snapshot();
    if (choice.form!=row.form || choice.graph!=row.graph) choice = {row.form,row.graph};
    auto it = find_if(v.races.rbegin(),v.races.rend(),[&](auto& r){ return r.actor==row.form; });
    const Race* race = it==v.races.rend() ? nullptr : &*it;
    const auto owner = race ? loaded(v,race->owner) : nullptr;
    if (choice.follow && owner) choice.disk = uint32_t(owner-v.disk.data());
    ImGui::TextColored(mint,"ANIMATION SET DATA   /   %s",row.project);
    ImGui::TextColored(muted,"%08X    %s    %zu disk   /   %u loaded",row.form,
                       v.loose ? "Loose" : "Archive",v.disk.size(),v.loaded);
    if (v.overflow) ImGui::TextColored(amber,"Partial observation history");
    if (race) {
        ImGui::Text("Hands L/R %u / %u    Race owner:",race->key&65535,race->key>>16);
        ImGui::SameLine();
        if (owner) ImGui::TextColored(mint,"L%d   %s",owner->loaded,owner->name);
        else ImGui::TextColored(amber,race->owner==-1 ? "None" : "Outside project");
        auto prior = find_if(next(it),v.races.rend(),[&](auto& r) {
            return r.actor==row.form && (r.key!=race->key || r.owner!=race->owner);
        });
        if (prior!=v.races.rend()) {
            ImGui::TextDisabled("Previous hands %u / %u at draw %u   /   %s",prior->key&65535,prior->key>>16,
                prior->draw,prior->owner==-1 ? "No owner" : prior->owner<0 ? "Outside project" :
                loaded(v,prior->owner)->name);
        }
    } else ImGui::TextDisabled("Waiting for equipped hands and race map");
    ImGui::Checkbox("Follow race owner",&choice.follow);
    ImGui::SameLine();
    ImGui::SetNextItemWidth(-1);
    if (ImGui::BeginCombo("##set",v.disk[choice.disk].name)) {
        for (uint32_t i=0; i<v.disk.size(); ++i) {
            auto& s = v.disk[i];
            char label[200];
            if (s.loaded<0) sprintf_s(label,"D%u   removed   %s",i,s.name);
            else sprintf_s(label,"D%u   L%d   %s",i,s.loaded,s.name);
            if (ImGui::Selectable(label,choice.disk==i)) { choice.disk=i; choice.follow=false; }
        }
        ImGui::EndCombo();
    }
    const auto& set = v.disk[choice.disk];
    if (set.loaded<0) ImGui::TextColored(amber,"Disk %u   /   removed: no usable file IDs",choice.disk);
    else {
        ImGui::Text("Disk %u   /   Loaded %d    %u attacks",choice.disk,set.loaded,set.count);
        ImGui::SameLine();
        if (ImGui::SmallButton("File IDs")) ImGui::OpenPopup("##files");
        ImGui::SameLine();
        ImGui::TextDisabled("(%u)",set.files);
        if (ImGui::BeginPopup("##files")) {
            ImGui::TextColored(mint,"Name CRC   /   Extension   /   Folder CRC");
            ImGui::BeginChild("##list",{370*scale,180*scale});
            for (size_t i=0; i<set.resources.size(); ++i) {
                auto id = set.resources[i];
                ImGui::Text("%3zu    %10u    %u    %10u",i+1,id.name,id.extension,id.folder);
            }
            ImGui::EndChild();
            ImGui::EndPopup();
        }
    }
    ImGui::TextWrapped("Swap: %s",set.swaps);
    ImGui::TextWrapped("Ranges: %s",set.ranges);
    static const Set* previous;
    static uint32_t previousForm;
    if (previous!=&set || previousForm!=row.form) {
        previous=&set;
        previousForm=row.form;
        choice.attack=0;
        for (uint32_t i=0; i<set.count; ++i)
            if (!strcmp(set.attacks[i].first,"Attack2")) choice.attack=i;
    }
    if (!set.count) {
        animation::editor.watch = UINT32_MAX;
        ImGui::TextDisabled("No attack mappings in this set");
    }
    else {
        ImGui::SetNextItemWidth(-1);
        if (ImGui::BeginCombo("##attack",set.attacks[choice.attack].event)) {
            for (uint32_t i=0; i<set.count; ++i) {
                ImGui::PushID(int(i));
                if (ImGui::Selectable(set.attacks[i].event,i==choice.attack)) choice.attack=i;
                ImGui::PopID();
            }
            ImGui::EndCombo();
        }
        const auto& a = set.attacks[choice.attack];
        animation::editor.watch = uint32_t(a.clip);
        ImGui::TextWrapped("Clips (first used by AI): %s",a.clips);
        ImGui::Text("Loaded MovingAttack %u   /   %s",a.moving,a.moving ? "Attacker speed" : "Hit translation");
        if (a.clip<0) ImGui::TextColored(amber,"First clip unresolved in AnimationData");
        else if (a.time<0) ImGui::TextDisabled("No cached HitFrame");
        else {
            ImGui::Text("File HitFrame %.4f s",a.time);
            if (a.travel>=0) { ImGui::SameLine(); ImGui::Text("  /   travel %.2f u at 1x",a.travel); }
        }
        prediction(v,race,set,a);
        controls(v,race,set,a);
        ImGui::SeparatorText("Graph  /  observed playback");
        if (a.clip>=0) binding(row,a.clip,set);
    }
    if (*row.clip) ImGui::TextColored(muted,"Live: %s   /   binding %u",row.clip,row.binding);
    else ImGui::TextDisabled("No live clip sampled");
    if (top+140*scale < ImGui::GetIO().DisplaySize.y) preload(v,row.form,width,top);
}
}
