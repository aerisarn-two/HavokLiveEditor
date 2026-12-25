#pragma once
#include <cstdint>
#include <filesystem>

namespace desktop {
    enum Mode : std::uint32_t { none, speed, animationData, setsData, hkx, restore, behavior };
    struct GraphCommand {
        std::uint32_t state, stock, kind;
        char action[64], message[256];
    };
    static_assert(sizeof(GraphCommand)==332);
    struct Control {
        std::uint32_t state, mode;
        char project[32], clip[128], message[512];
        std::uint32_t frames, filled;
        GraphCommand graph;
        std::uint32_t fbx;
        char exchange[256];
    };
    static_assert(offsetof(Control,fbx)==1020 && sizeof(Control)==1280);
    Control* state();
    void* session(std::uint32_t size);
    void releaseSession();
    bool bundled();
    void hooks(bool available);
    bool picker(bool start, bool stop);
    void choose(std::uint32_t actor,const char* project);
    void browse();
    std::uint32_t selected();
    void draw();
    bool editing();
    const char* project();
    std::filesystem::path file(const char* name);
    bool activate(Mode mode);
    void inspect(std::uint32_t form);
}
