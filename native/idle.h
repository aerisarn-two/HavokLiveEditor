#pragma once
#include <filesystem>

namespace idle {
    void snapshot();
    void writeOrder(const std::filesystem::path& workspace);
    bool open();
    void describe(unsigned root,unsigned chosen);
    void draw(float width,float top,unsigned form);
}
