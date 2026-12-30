#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <ScreenGrab.h>
#include <wrl/client.h>
#include <imgui.h>
#include <backends/imgui_impl_dx11.h>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include "inspector.h"
#include "animation.h"
#include "sets.h"
#include "reload.h"
#include "graph.h"
#include "desktop.h"

namespace inspector {
namespace {
    using Microsoft::WRL::ComPtr;
    using Present = HRESULT (STDMETHODCALLTYPE *)(IDXGISwapChain*, UINT, UINT);
    Present original;
    IDXGISwapChain* target;
    ImGuiContext* context;
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> immediate;
    HWND window;
    bool archive, baselineSaved;
    char lab[17]{};
    bool compact;
    constexpr ImVec4 mint{0.32f, 0.91f, 0.76f, 1};
    constexpr ImVec4 amber{1, 0.72f, 0.32f, 1};
    constexpr ImVec4 muted{0.64f, 0.71f, 0.80f, 1};

    bool initialize(IDXGISwapChain* chain)
    {
        DXGI_SWAP_CHAIN_DESC desc{};
        if (FAILED(chain->GetDesc(&desc)) || FAILED(chain->GetDevice(IID_PPV_ARGS(device.ReleaseAndGetAddressOf()))))
            return false;
        window = desc.OutputWindow;
        if (!isStandalone()) {
            char view[80]{};
            const auto length = GetEnvironmentVariableA("SKYRIM_SLOT", lab, sizeof lab);
            const auto size = GetEnvironmentVariableA("SKYRIM_VIEW", view, sizeof view);
            int x, y, w, h;
            if (length && length < sizeof lab && size && size < sizeof view &&
                sscanf_s(view, "%d %d %d %d", &x, &y, &w, &h) == 4 && w > 0 && h > 0) {
                compact = true;
                // Wine/KWin may override the INI location at map time. Move
                // only our own swap chain, without activation or restacking.
                SetWindowPos(window, nullptr, x, y, 0, 0,
                    SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS);
            } else lab[0] = 0;
        }
        archive = !isStandalone() && GetFileAttributesW(L"hle-shot.request") != INVALID_FILE_ATTRIBUTES;
        device->GetImmediateContext(immediate.ReleaseAndGetAddressOf());
        IMGUI_CHECKVERSION();
        context = ImGui::CreateContext();
        ImGui::SetCurrentContext(context);
        auto& io = ImGui::GetIO();
        io.IniFilename = io.LogFilename = nullptr;
        auto& style = ImGui::GetStyle();
        style.WindowPadding = {16, 14};
        style.WindowRounding = 10;
        style.ItemSpacing = {10, 7};
        style.Colors[ImGuiCol_WindowBg] = {0.042f, 0.064f, 0.10f, 0.97f};
        style.Colors[ImGuiCol_Border] = {0.23f, 0.32f, 0.40f, 1};
        style.Colors[ImGuiCol_Text] = {0.93f, 0.96f, 1, 1};
        if (ImGui_ImplDX11_Init(device.Get(), immediate.Get()) && ImGui_ImplDX11_CreateDeviceObjects())
            return true;
        if (io.BackendRendererUserData) ImGui_ImplDX11_Shutdown();
        ImGui::DestroyContext(context);
        context = nullptr;
        return false;
    }

    void input(const Snapshot& s, bool selected)
    {
        static bool held[256]{};
        const bool active = GetForegroundWindow() == window;
        static unsigned tick = 0;
        ++tick;
        auto down = [active, &s](int key) {
            if (!s.smoke) return active && (GetAsyncKeyState(key) & 0x8000);
            return key == VK_F7 || (key == VK_F8 && (tick == 125 || tick == 420)) ||
                   (key == VK_PRIOR && tick == 300) || (key == VK_NEXT && tick == 360) ||
                   (key == VK_HOME && tick == 490) || (key == VK_END && tick >= 540);
        };
        auto pressed = [&](int key) {
            const bool now = down(key);
            const bool trigger = now && !held[key];
            held[key] = now;
            return trigger;
        };
        static Controls control{s.editedX, 0, false, false};
        control.finish = control.finish || pressed(VK_END);
        control.forward = !selected ? 0.0f : down(VK_F6) ? 0.71f : down(VK_F7) ? 0.74f : 0.0f;
        if (!selected || editingLimits()) {
            control.preview = false;
            submit(control);
            return;
        }
        if (pressed(VK_PRIOR)) control.editedX += 0.5f;
        if (pressed(VK_NEXT)) control.editedX -= 0.5f;
        if (pressed(VK_F8)) control.preview = !control.preview;
        if (pressed(VK_HOME)) {
            control.editedX = s.segment[1].x;
            control.preview = false;
        }
        control.editedX = std::clamp(control.editedX, s.segment[0].x + 0.5f, s.segment[2].x - 0.5f);
        submit(control);
    }

    void curve(const Snapshot& s, float scale)
    {
        const ImVec2 origin = ImGui::GetCursorScreenPos();
        const float width = ImGui::GetContentRegionAvail().x, height = 86 * scale;
        auto* list = ImGui::GetWindowDrawList();
        const auto& [a, b, c] = s.segment;
        auto pos = [&](float x, float y) {
            return ImVec2(origin.x + 10 + (width - 20) * (y - a.y) / (c.y - a.y),
                          origin.y + height - 10 - (height - 20) * (x - a.x) / (c.x - a.x));
        };
        list->AddRectFilled(origin, {origin.x + width, origin.y + height}, IM_COL32(23, 36, 52, 255), 6);
        const auto stock = ImGui::GetColorU32(muted), edit = ImGui::GetColorU32(mint);
        for (auto end : {a, c}) {
            list->AddLine(pos(end.x, end.y), pos(b.x, b.y), stock, 2);
            list->AddLine(pos(end.x, end.y), pos(s.editedX, b.y), edit, 2);
        }
        list->AddCircleFilled(pos(b.x, b.y), 4, stock);
        list->AddCircleFilled(pos(s.editedX, b.y), 4, edit);
        if (s.forward && s.goal > a.y && s.goal <= c.y && s.effective >= a.x && s.effective <= c.x)
            list->AddCircle(pos(s.effective, s.goal), 6, ImGui::GetColorU32(amber), 16, 2);
        ImGui::Dummy({width, height});
    }

}

void tuning(const Snapshot& s, float scale)
{
        ImGui::TextColored(amber, "%s   #%u", s.phase == 1 ? "PREVIEW" : s.phase == 2 ? "UNDO" : "STOCK", s.step);
        ImGui::SameLine();
        ImGui::Text("Player 00000014    DefaultMale / 0 / forward");
        ImGui::TextColored(muted, "NPCDefault  %5.1f / %.1f    Cached  %.2f / %.2f", s.baseWalk, s.baseRun, s.walk, s.run);
        ImGui::Text("Request %6.2f    Goal %6.2f    Heading %.3f", s.request, s.goal, s.direction);
        ImGui::Separator();
        ImGui::TextColored(muted, "Point 3    X %.1f", s.segment[1].x);
        ImGui::SameLine();
        ImGui::TextColored(mint, "Edited %.1f", s.editedX);
        ImGui::SameLine();
        ImGui::Text("Y %.3f", s.segment[1].y);
        curve(s, scale);
        const char* status = !s.enabled ? "GATE OFF" : !s.forward ? "OTHER CURVE" :
            s.phase != 1 ? "STOCK" : s.effective != s.sampled ? "HIT" : "UNCHANGED";
        ImGui::Text("Sample %.3f    Effective %.3f", s.sampled, s.effective);
        ImGui::SameLine();
        ImGui::TextColored(amber, "%s", status);
        if (s.generated)
            ImGui::Text("MT_WalkForward    Weight %.4f    Time %.3f", s.weight, s.localTime);
        else ImGui::TextDisabled("Waiting for forward walk blend");
        if (s.moving)
            ImGui::Text("Clip %.3fx    Key %u: %.2f u/s    World %.2f", s.clipRate, s.key, s.authoredSpeed, s.worldSpeed);
        else ImGui::TextDisabled("Motion unavailable");
        if (s.drift >= 0)
            ImGui::TextColored(mint, "%s   Estimated stance drift %.2f u/s", s.foot, s.drift);
        else ImGui::TextDisabled("Waiting for a complete footfall");
        ImGui::Separator();
        if (s.manual) {
            ImGui::Text("PgUp/Dn  X +/- 0.5    F8  A/B    Home  Reset");
            ImGui::TextColored(muted, "Hold F6/F7  Walk    End  Exit    %u / 8000", s.slot);
        } else ImGui::TextColored(muted, "Controlled walk    /    Stock > Preview > Undo");
}

namespace {
    // Panel logic also drives scripted tests and graph handshakes. Run it
    // normally, but only submit this one non-interactive line in grid mode.
    ImDrawList* labStatus(const Snapshot& s)
    {
        char text[144];
        const ActorRow* actor = nullptr;
        for (unsigned i=0; i<s.count; ++i) {
            const auto& row = s.actors[i];
            if (row.graph && row.graph == s.tuningGraph) { actor = &row; break; }
            if (!actor && row.form != 0x14) actor = &row;
        }
        sprintf_s(text, "%s   |   %s   %s   |   %u   [F11]", lab,
            actor ? actor->project : "HLE", actor ? actor->clip : "", s.count ? s.updates : s.slot);
        auto* list = ImGui::GetForegroundDrawList();
        const auto size = ImGui::CalcTextSize(text);
        list->AddRectFilled({6,6}, {size.x+26,size.y+16}, IM_COL32(10,16,24,202), 5);
        list->AddText({16,11}, IM_COL32(168,246,226,255), text);
        return list;
    }

    void render(IDXGISwapChain* chain, const Snapshot& s, bool picking=false)
    {
        if (!context && !initialize(chain)) return;
        ImGui::SetCurrentContext(context);
        ComPtr<ID3D11Texture2D> buffer;
        ComPtr<ID3D11RenderTargetView> view, prior;
        ComPtr<ID3D11DepthStencilView> depth;
        if (FAILED(chain->GetBuffer(0, IID_PPV_ARGS(buffer.GetAddressOf()))) ||
            FAILED(device->CreateRenderTargetView(buffer.Get(), nullptr, &view))) return;
        D3D11_TEXTURE2D_DESC desc{};
        buffer->GetDesc(&desc);
        auto& io = ImGui::GetIO();
        io.DisplaySize = {float(desc.Width), float(desc.Height)};
        if (lab[0]) {
            static bool held;
            const bool down = GetForegroundWindow()==window && (GetAsyncKeyState(VK_F11) & 0x8000);
            if (down && !held) compact = !compact;
            held = down;
        }
        const bool minimal = compact && !s.manual && !picking;
        if (picking || (s.count && !s.smoke)) actorInput(minimal ? nullptr : window);
        using Clock = std::chrono::steady_clock;
        static auto last = Clock::now();
        const auto now = Clock::now();
        io.DeltaTime = std::max(0.001f, std::chrono::duration<float>(now - last).count());
        last = now;
        ImGui_ImplDX11_NewFrame();
        ImGui::NewFrame();
        if (picking) desktop::draw();
        else if (s.count) {
            const bool editing = actors(s);
            if (s.manual) input(s, editing);
        } else if (desktop::editing()) {
            ImGui::Begin("Havok Live Editor",nullptr,ImGuiWindowFlags_AlwaysAutoResize);
            ImGui::Text("Waiting for %s   /   End to stop",desktop::project());
            ImGui::End();
        } else {
            const float scale = std::clamp(io.DisplaySize.y / 760, 0.9f, 1.5f);
            ImGui::GetStyle().FontScaleMain = scale;
            ImGui::SetNextWindowPos({18, 18});
            ImGui::SetNextWindowSize({std::min(io.DisplaySize.x - 36, 470 * scale), 0});
            ImGui::Begin("Havok Live Editor", nullptr, ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoInputs |
                         ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings);
            ImGui::TextColored(mint, "HAVOK   /   LOCOMOTION");
            tuning(s, scale);
            ImGui::End();
        }
        auto* status = minimal ? labStatus(s) : nullptr;
        ImGui::Render();
        immediate->OMGetRenderTargets(1, &prior, &depth);
        immediate->OMSetRenderTargets(1, view.GetAddressOf(), nullptr);
        auto* data = ImGui::GetDrawData();
        if (status) {
            ImDrawData bar;
            bar.Valid = true;
            bar.DisplayPos = data->DisplayPos;
            bar.DisplaySize = data->DisplaySize;
            bar.FramebufferScale = data->FramebufferScale;
            bar.Textures = data->Textures;
            bar.OwnerViewport = data->OwnerViewport;
            bar.AddDrawList(status);
            ImGui_ImplDX11_RenderDrawData(&bar);
        } else ImGui_ImplDX11_RenderDrawData(data);
        immediate->OMSetRenderTargets(1, prior.GetAddressOf(), depth.Get());
        if (!picking && ImGui::GetDrawData()->TotalVtxCount > 0) {
            drawn();
#ifndef HLE_IN_PROCESS
            if (const auto graph = galleryFrame()) {
                wchar_t path[48];
                swprintf_s(path, L"hle-graph-%u.dds", graph);
                DirectX::SaveDDSTextureToFile(immediate.Get(), buffer.Get(), path);
            }
            const bool editShot = sets::enabled() && sets::save->smoke;
            const bool surveyShot = s.count && !s.manual &&
                (editShot ? std::atomic_ref(sets::save->status).load()>=2 : s.updates > 1000);
            const bool walkShot = s.moving && s.drift > 0 && s.phase == 1 && s.effective != s.sampled;
            if (archive && !baselineSaved && reload::screenshot(true)) {
                baselineSaved = SUCCEEDED(DirectX::SaveDDSTextureToFile(immediate.Get(), buffer.Get(), L"hle-baseline.dds"));
            }
            if (archive && (animation::editor.trial==graphtrace::trial ? graphtrace::screenshot() :
                animation::editor.trial==reload::trial ? reload::screenshot() : surveyShot || walkShot)) {
                archive = false;
                DirectX::SaveDDSTextureToFile(immediate.Get(), buffer.Get(), L"hle-frame.dds");
            }
#endif
        }
    }

    HRESULT STDMETHODCALLTYPE present(IDXGISwapChain* chain, UINT interval, UINT flags)
    {
        bool picking=false;
        if (isStandalone()) {
            if (chain != target || (flags & DXGI_PRESENT_TEST)) return original(chain, interval, flags);
            const bool focused = GetForegroundWindow() == window;
            static bool held;
            const bool down = focused && (GetAsyncKeyState(VK_F10) & 0x8000);
            const bool start = down && !held;
            held=down;
            const bool stop = focused && (GetAsyncKeyState(VK_END) & 0x8000);
            if (!captureAvailable() && !closing()) return original(chain, interval, flags);
            picking = desktop::picker(start,stop);
            if (!picking && !captureActive(start && !stop,false))
                return original(chain, interval, flags);
        }
        Snapshot data{};
        if (chain == target && !(flags & DXGI_PRESENT_TEST) && (picking || snapshot(data) || desktop::editing())) {
            auto* prior = ImGui::GetCurrentContext();
            render(chain, data, picking);
            ImGui::SetCurrentContext(prior);
        }
        const auto boundary = chain==target && !(flags & DXGI_PRESENT_TEST) ? reload::frameBoundary() : 0;
        const HRESULT result = original(chain, interval, flags);
        if (result==S_OK) reload::presented(boundary);
        return result;
    }
}

bool install(void* chain, bool survey)
{
    if (!chain || (survey && !loadActors())) return false;
    target = static_cast<IDXGISwapChain*>(chain);
    if (isStandalone()) {
        DXGI_SWAP_CHAIN_DESC desc{};
        if (FAILED(target->GetDesc(&desc)) || !desc.OutputWindow) return false;
        window = desc.OutputWindow;
    }
    auto* entry = *reinterpret_cast<Present**>(chain) + 8;
    original = *entry;
    DWORD old;
    if (!original || !VirtualProtect(entry, sizeof(Present), PAGE_READWRITE, &old)) return false;
    const auto previous = InterlockedCompareExchangePointer(reinterpret_cast<void**>(entry),
        reinterpret_cast<void*>(present), reinterpret_cast<void*>(original));
    DWORD unused;
    VirtualProtect(entry, sizeof(Present), old, &unused);
    return previous == reinterpret_cast<void*>(original);
}
}
