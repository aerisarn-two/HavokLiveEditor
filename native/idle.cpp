#include <SKSE/Impl/PCH.h>
#include <RE/T/TESDataHandler.h>
#include <RE/T/TESIdleForm.h>
#include <RE/T/TESFile.h>
#include <fstream>
#include <imgui.h>
#include "idle.h"
#include "desktop.h"

namespace idle {
namespace {
    using namespace std;
    struct Plugin { unsigned prefix; char name[260]; };
    struct Winner { unsigned id,plugin; };
    vector<Plugin> plugins;
    vector<Winner> winners;
    struct Entry {
        desktop::IdleEdit edit;
        char name[128],origin[260],winner[260];
    };
    static_assert(sizeof(Entry)==1324);
    vector<Entry> entries;
    unsigned selected;
    bool dirty;

    void reset(unsigned i)
    {
        selected=i;
        auto& box=desktop::state()->idle;
        box.edit=entries[i].edit;
        *box.message=0;
        dirty=false;
    }

    void link(const char* label,unsigned& id,bool parent)
    {
        auto it=ranges::find_if(entries,[&](auto& e){return e.edit.id==id;});
        char name[160];
        sprintf_s(name,"%08X  %s",id,it==entries.end() ? (id ? "External" : "First") : it->name);
        if (!ImGui::BeginCombo(label,name)) return;
        if (!parent && ImGui::Selectable("First")) id=0;
        for (auto& e:entries) {
            if (e.edit.id==entries[selected].edit.id || (!parent && e.edit.parent!=desktop::state()->idle.edit.parent))
                continue;
            ImGui::PushID(int(e.edit.id));
            if (ImGui::Selectable(e.name,id==e.edit.id)) {
                if (parent && id!=e.edit.id) desktop::state()->idle.edit.previous=0;
                id=e.edit.id;
            }
            ImGui::PopID();
        }
        ImGui::EndCombo();
    }

    void scenario(const char* label,unsigned& bits)
    {
        ImGui::PushID(label);
        ImGui::TextUnformatted(label);
        const char* names[]{"Moving","Pathing","In combat","Ridden","On mount","Child"};
        for (unsigned i=0;i<size(names);i++) {
            if (i%3) ImGui::SameLine();
            ImGui::CheckboxFlags(names[i],&bits,1u<<i);
        }
        ImGui::PopID();
    }
}

// Copy identities once on DataLoaded. File parsing stays on the editor worker.
void snapshot()
{
    auto data=RE::TESDataHandler::GetSingleton();
    if (!data) return;
    auto add=[](const RE::TESFile* file) {
        if (!file || strnlen(file->fileName,260)>=260) return;
        Plugin p{unsigned(file->compileIndex)<<24};
        if (file->compileIndex==0xfe) p.prefix|=unsigned(file->smallFileCompileIndex)<<12;
        strcpy_s(p.name,file->fileName);
        plugins.push_back(p);
    };
    for (unsigned i=0;i<data->GetLoadedModCount();++i) add(data->GetLoadedMods()[i]);
    for (unsigned i=0;i<data->GetLoadedLightModCount();++i) add(data->GetLoadedLightMods()[i]);
    // The per-type IDLE array was empty at DataLoaded on 1.7.104.
    const auto& [forms,lock]=RE::TESForm::GetAllForms();
    const RE::BSReadLockGuard guard{lock};
    if (!forms) return;
    for (const auto& [id,form]:*forms) {
        if (!form || form->GetFormType()!=RE::FormType::Idle || form->IsDynamicForm() || form->IsDeleted()) continue;
        auto file=form->GetFile();
        if (!file) continue;
        auto it=ranges::find_if(plugins,[&](auto& p){return file->GetFilename()==p.name;});
        if (it!=plugins.end()) winners.push_back({id,it->prefix});
    }
}

void writeOrder(const filesystem::path& workspace)
{
    ofstream output(workspace/"hle-order.bin",ios::binary);
    auto write=[&](auto& v) {
        unsigned count=unsigned(v.size());
        output.write(reinterpret_cast<char*>(&count),4);
        output.write(reinterpret_cast<const char*>(v.data()),count*sizeof(v[0]));
    };
    write(plugins);
    write(winners);
    output.close();
    if (!output) throw runtime_error("Could not save IDLE identities");
}

bool open()
{
    ifstream input(desktop::file("hle-idle.bin"),ios::binary);
    unsigned count=0;
    if (!input.read(reinterpret_cast<char*>(&count),4) || !count || count>16384) return false;
    entries.resize(count);
    if (!input.read(reinterpret_cast<char*>(entries.data()),count*sizeof(Entry))) return false;
    for (auto& e:entries)
        if (e.name[127] || e.origin[259] || e.winner[259] || e.edit.count>16 ||
            e.edit.event[127] || e.edit.path[259]) return false;
    auto first=ranges::find_if(entries,[](auto& e){return e.edit.count>=0 && *e.edit.event;});
    reset(first==entries.end() ? 0 : unsigned(first-entries.begin()));
    desktop::state()->idle.roll=50;
    return true;
}

void describe(unsigned root,unsigned chosen)
{
    for (const auto& e:entries) {
        if (e.edit.id==root) ImGui::Text("Root %s   Parent %08X",e.name,e.edit.parent);
        if (e.edit.id==chosen) {
            const auto mask=chosen>>24==0xfe ? 0xfffu : 0xffffffu;
            ImGui::Text("%s   %06X:%s",e.name,chosen&mask,e.origin);
            ImGui::Text("Winner: %s",e.winner);
        }
    }
}

void draw(float width,float top,unsigned form)
{
    auto& box=desktop::state()->idle;
    auto state=atomic_ref(box.state);
    const unsigned status=state.load();
    const float h=ImGui::GetIO().DisplaySize.y;
    top=min(top,h*.5f);
    ImGui::SetNextWindowPos({12,top});
    ImGui::SetNextWindowSize({width-12,h-top-12});
    ImGui::Begin("IDLE",nullptr,ImGuiWindowFlags_NoTitleBar|ImGuiWindowFlags_NoSavedSettings);
    struct End { ~End(){ImGui::End();} } end;
    if (form!=desktop::selected()) { ImGui::TextDisabled("Select %08X to edit IDLE.",desktop::selected()); return; }
    if (status==2 || status==3) { ImGui::TextDisabled("Checking IDLE hierarchy..."); return; }
    ImGui::Text("IDLE   /   %08X    %zu records",form,entries.size());
    if (*box.message) ImGui::TextWrapped("%s",box.message);
    if (status==4) return;
    auto& edit=box.edit;
    ImGui::BeginDisabled(dirty);
    if (ImGui::BeginCombo("Record",entries[selected].name)) {
        for (unsigned i=0;i<entries.size();i++) {
            ImGui::PushID(int(i));
            if (ImGui::Selectable(entries[i].name,i==selected)) reset(i);
            ImGui::PopID();
        }
        ImGui::EndCombo();
    }
    ImGui::EndDisabled();
    auto& source=entries[selected];
    ImGui::TextWrapped("%08X  %s   /   Winner: %s",edit.id,source.origin,source.winner);
    if (edit.count<0) {
        ImGui::TextDisabled("Unsupported condition or record format. Read only.");
        ImGui::Text("Parent %08X   Previous %08X",edit.parent,edit.previous);
        ImGui::TextWrapped("%s   %s",edit.event,edit.path);
        return;
    }
    const auto before=edit;
    const unsigned actor=box.scenario,target=box.target,rollBefore=box.roll;
    if (ImGui::SmallButton("Revert draft")) reset(selected);
    ImGui::SameLine();
    ImGui::TextDisabled("Shared patch   /   restart required");
    link("Parent",edit.parent,true);
    link("Previous",edit.previous,false);
    for (bool event:{true,false}) {
        auto text=event ? edit.event : edit.path;
        auto length=event ? sizeof(edit.event) : sizeof(edit.path);
        if (ImGui::SmallButton(event ? "Paste event" : "Paste behavior")) {
            const char* data=ImGui::GetClipboardText();
            if (data && strlen(data)<length) strcpy_s(text,length,data);
        }
        ImGui::SameLine();
        if (ImGui::SmallButton(event ? "Clear event" : "Inherit path")) *text=0;
        ImGui::SameLine(); ImGui::TextWrapped("%s",text);
    }
    ImGui::SliderInt("Loop min",&edit.lower,0,127);
    ImGui::SliderInt("Loop max",&edit.upper,0,127);
    ImGui::DragInt("Delay",&edit.delay,1,0,65535);
    ImGui::CheckboxFlags("Parent flag",&edit.flags,1);
    ImGui::SameLine(); ImGui::CheckboxFlags("Sequence",&edit.flags,2);
    ImGui::SameLine(); ImGui::CheckboxFlags("No attacking",&edit.flags,4);
    ImGui::SameLine(); ImGui::CheckboxFlags("Blocking",&edit.flags,8);
    ImGui::SeparatorText("Conditions");
    for (int i=0;i<edit.count;++i) {
        auto& c=edit.conditions[i];
        ImGui::PushID(i);
        int functions[]{25,704,289,714,327,365,77};
        int index=int(ranges::find(functions,c.function)-begin(functions));
        ImGui::SetNextItemWidth(195);
        if (ImGui::Combo("##test",&index,"IsMoving\0IsPathing\0IsInCombat\0IsBeingRidden\0IsRidingMount\0IsChild\0GetRandomPercent\0"))
            c.function=functions[index];
        ImGui::SameLine(); ImGui::SetNextItemWidth(60);
        if (ImGui::Combo("##op",&c.comparison,"==\0!=\0>\0>=\0<\0<=\0")) c.comparison=clamp(c.comparison,0,5);
        ImGui::SameLine(); ImGui::SetNextItemWidth(85);
        ImGui::DragFloat("##value",&c.value,.1f,0,100,"%.2f");
        ImGui::SameLine(); ImGui::CheckboxFlags("Target",&c.target,1);
        ImGui::SameLine();
        if (ImGui::SmallButton("Remove")) {
            for (int j=i+1;j<edit.count;j++) edit.conditions[j-1]=edit.conditions[j];
            edit.conditions[--edit.count]={};
            --i;
        }
        ImGui::PopID();
    }
    if (edit.count<16 && ImGui::SmallButton("Add condition")) edit.conditions[edit.count++]={25};
    dirty=memcmp(&edit,&source.edit,sizeof(edit))!=0;
    if (ImGui::CollapsingHeader("Selection model / simulated inputs")) {
        scenario("Actor",box.scenario);
        ImGui::CheckboxFlags("Target present",&box.target,64u);
        if (box.target&64) scenario("Target",box.target);
        int roll=int(box.roll);
        if (ImGui::SliderInt("Fixed roll",&roll,0,99)) box.roll=unsigned(roll);
        ImGui::TextWrapped("Tests the selected branch with one fixed roll. Check actual choices and dispatched events under Signals.");
    }
    if (memcmp(&before,&edit,sizeof(edit)) || actor!=box.scenario || target!=box.target || rollBefore!=box.roll)
        *box.message=0;
    unsigned request=0;
    if (ImGui::Button("Test selection")) request=2;
    ImGui::SameLine();
    ImGui::BeginDisabled(!dirty);
    if (ImGui::Button("Export HLE-Idles.esp")) request=3;
    ImGui::EndDisabled();
    if (request) state.store(request);
}
}
