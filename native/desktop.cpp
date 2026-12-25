#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <imgui.h>
#include <atomic>
#include <fstream>
#include <thread>
#include <vector>
#include "desktop.h"
#include "inspector.h"
#include "capture_gate.h"
#include "reload.h"
#include "graph.h"
#include "idle.h"

#ifdef HLE_IN_PROCESS
extern "C" void HleRun(void*,const wchar_t*,const wchar_t*);
#endif

namespace desktop {
namespace {
    using namespace std;
    namespace fs = std::filesystem;
    vector<string> clips;
    Control* control;
    void* memory;
    fs::path workspace;
    atomic_bool active, running;
    bool available, visible;
    enum class Next { closed, actors, tools };
    Next next=Next::closed;
    string error, stem;
    unsigned actor, clip, mode = speed;

    void runEditor()
    {
        try {
            wchar_t base[32768];
            const auto length = GetEnvironmentVariableW(L"LOCALAPPDATA",base,DWORD(size(base)));
            if (!length || length>=size(base)) throw runtime_error("Local AppData unavailable");
            const auto home = fs::path(base)/"HavokLiveEditor";
            workspace = home/(L"Session-"+to_wstring(GetCurrentProcessId())+L"-"+to_wstring(GetTickCount64()));
            if (!fs::create_directories(workspace)) throw runtime_error("Cannot create workspace");
#ifdef HLE_IN_PROCESS
            wchar_t exe[32768];
            const auto used=GetModuleFileNameW(nullptr,exe,DWORD(size(exe)));
            if (!used || used>=size(exe)) throw runtime_error("Cannot locate Skyrim");
            idle::writeOrder(workspace);
            HleRun(memory,(fs::path(exe).parent_path()/"Data").c_str(),workspace.c_str());
            // Manifests may still be needed by Present after a successful save.
            while (!inspector::closing()) Sleep(40);
            for (const auto* name:{"catalog.txt","hle-curves.bin","hle-animation.bin","hle-sets.bin","hle-reload.bin",
                                   "hle-graph.bin","hle-private.bin","hle-markers.bin","hle-order.bin","hle-idle.bin"}) {
                error_code ec;
                fs::remove(workspace/name,ec);
            }
            error_code ec;
            fs::remove(workspace,ec);
#endif
        } catch (...) {
            atomic_ref(control->state).store(6);
        }
        running=false;
    }

    void request(unsigned operation)
    {
        if (operation==hkx) strcpy_s(control->clip,clips[clip].c_str());
        control->mode = operation;
        atomic_ref(control->state).store(2);
    }
}

void* session(uint32_t bytes)
{
    memory=VirtualAlloc(nullptr,bytes+sizeof(Control),MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    if (memory) control = reinterpret_cast<Control*>(static_cast<char*>(memory)+bytes);
    return memory;
}

void releaseSession()
{
    VirtualFree(memory,0,MEM_RELEASE);
    memory=nullptr;
    control=nullptr;
}

bool bundled() {
#ifdef HLE_IN_PROCESS
    return control!=nullptr;
#else
    return false;
#endif
}
void hooks(bool ok) { available=ok; }
Control* state() { return control; }
bool editing() { return active.load(); }
const char* project() { return editing() ? control->project : nullptr; }
fs::path file(const char* name) { return control ? workspace/name : fs::path(name); }

void choose(uint32_t form,const char* project)
{
    actor=form;
    stem=project;
    next=Next::tools;
    inspector::captureActive(false,true);
}
void browse()
{
    next=Next::actors;
    inspector::captureActive(false,true);
}
uint32_t selected() { return actor; }

bool picker(bool start,bool stop)
{
    if (!control) return false;
    if (CaptureGate::changingWorld()) {
        // A pending F6 switch and a picker still reading its catalog both
        // belong to the old world, even when control->state is zero.
        next=Next::closed;
        if (visible || editing() || inspector::captureActive(false,false)) inspector::captureActive(false,true);
        CaptureGate::acknowledgeReset();
    } else if ((stop && (visible || inspector::captureActive(false,false))) || (start && (visible || editing()))) {
        next=stop ? Next::closed : Next::actors;
        inspector::captureActive(false,true);
    } else if (start && inspector::closing()) next=Next::actors;
    if (inspector::closing()) {
        if (!CaptureGate::drained() || !graphtrace::recoverPreview()) return false;
        unsigned leased=7;
        atomic_ref(control->graph.state).compare_exchange_strong(leased,8);
        if (running) return false;
        active=visible=false;
        inspector::recycle();
        *control={};
        clips.clear();
        clip=0;
        error.clear();
        auto action=next;
        next=Next::closed;
        if (action==Next::tools) {
            visible=true;
            strcpy_s(control->project,stem.c_str());
            if (available) {
                running=true;
                try { thread(runEditor).detach(); }
                catch (...) { running=false; error="Cannot start the editor thread."; }
            } else error="Editing components unavailable. Press F10 for movement limits.";
        } else {
            actor=0;
            if (action==Next::actors) inspector::captureActive(true,false);
            CaptureGate::resume();
        }
    }
    if (!visible) return false;
    const auto state = atomic_ref(control->state).load();
    if (state==1 && clips.empty() && error.empty()) {
        ifstream input(workspace/"catalog.txt");
        string line;
        while (getline(input,line)) {
            const auto tab = line.find('\t');
            if (!tab || tab>=32 || line.size()-tab-1>=128) { error="Invalid catalog"; break; }
            if (line.substr(0,tab)==stem) clips.push_back(line.substr(tab+1));
        }
        if (clips.empty()) error="No editable creature clips for this actor. Press F10 to choose another.";
    }
    if (state==3 && error.empty()) {
        if (activate(Mode(control->mode))) {
            visible=false;
            active=true;
            if (control->mode==hkx) reload::select(actor);
            inspector::captureActive(true,false);
            CaptureGate::resume();
            return false;
        }
        error="The loaded game data does not match these files. Check your profile and restart Skyrim.";
    }
    if (state==6) error="Could not create the workspace. Check Local AppData access.";
    return true;
}

void draw()
{
    ImGui::SetNextWindowPos({24,24});
    ImGui::SetNextWindowSize({640,0});
    ImGui::Begin("Havok Live Editor",nullptr,ImGuiWindowFlags_AlwaysAutoResize|ImGuiWindowFlags_NoSavedSettings|
        ImGuiWindowFlags_NoDecoration);
    ImGui::TextColored({.32f,.91f,.76f,1},"CREATURE TOOLS   /   %s   /   %08X",stem.c_str(),actor);
    const auto state = atomic_ref(control->state).load();
    if (!error.empty()) ImGui::TextWrapped("%s",error.c_str());
    else if (state==4 || state==5) ImGui::TextWrapped("%s",control->message);
    else if (state==2 || state==3) ImGui::TextDisabled("Preparing project...");
    else if (!state || clips.empty()) ImGui::TextDisabled("Reading creature files...");
    else {
        const char* names[] = {"SpeedData","AnimationData","Attack sets","Live HKX","Behavior","IDLE"};
        constexpr Mode modes[] = {speed,animationData,setsData,hkx,behavior,idles};
        static bool held[256]{};
        auto press=[](int key) {
            bool down=ImGui::GetIO().MouseDrawCursor && (GetAsyncKeyState(key)&0x8000);
            bool trigger=down && !held[key];
            held[key]=down;
            return trigger;
        };
        auto cycle=[&](unsigned& value,size_t count,int prev,int next) {
            if (press(prev)) value=unsigned((value+count-1)%count);
            if (press(next)) value=unsigned((value+1)%count);
        };
        unsigned tab=mode>=behavior ? mode-2 : mode-1;
        cycle(tab,size(modes),VK_LEFT,VK_RIGHT);
        mode=modes[tab];
        for (unsigned i=0;i<size(modes);++i) {
            if (i) ImGui::SameLine();
            if (ImGui::RadioButton(names[i],mode==modes[i])) mode=modes[i];
        }
        if (mode==behavior)
            ImGui::TextWrapped("Inspect active states and bindings. Author new attacks on stock HorseProject.");
        if (mode==idles)
            ImGui::TextWrapped("Inspect winning IDLE records. Test conditions and export a separate ESP for restart.");
        if (mode==hkx) {
            cycle(clip,clips.size(),VK_PRIOR,VK_NEXT);
            if (ImGui::BeginCombo("Clip",clips[clip].c_str())) {
                for (unsigned i=0;i<clips.size();++i)
                    if (ImGui::Selectable(clips[i].c_str(),clip==i)) clip=i;
                ImGui::EndCombo();
            }
            ImGui::TextWrapped("Play the clip to export it to Local AppData / HavokLiveEditor / Work.");
        }
        ImGui::TextWrapped("Preview locally. Save writes shared loose files to Data.");
        ImGui::TextDisabled("Left/Right  Editor    PgUp/PgDn  Clip");
        if (ImGui::Button("Start editing [Enter]") || press(VK_RETURN)) request(mode);
    }
    if (state==1 && atomic_ref(control->state).load()==1 && *control->message) {
        ImGui::SeparatorText("Last shared save");
        ImGui::TextWrapped("%s",control->message);
        if (ImGui::Button("Restore last save...")) ImGui::OpenPopup("Restore");
        if (ImGui::BeginPopup("Restore")) {
            ImGui::Text("Restore the previous files and restart Skyrim?");
            if (ImGui::Button("Restore files")) request(restore);
            ImGui::EndPopup();
        }
    }
    if (ImGui::Button("Actors [F10]")) browse();
    ImGui::SameLine();
    ImGui::TextDisabled("End   Close editor");
    ImGui::End();
}
}
