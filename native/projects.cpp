#include <SKSE/Impl/PCH.h>
#include <RE/B/BSFixedString.h>
#include <cmath>
#include <fstream>

namespace {
    // AE 63823 only follows this chain to the interned project name.
    // These are stack-local query inputs, never registered with Havok.
    struct Owner { std::byte pad[0x1f0]; RE::BSFixedString name; };
    struct Graph { std::byte pad[0x30]; const Owner* owner; };
    struct Character { std::byte pad[0x58]; const Graph* graph; };
    static_assert(offsetof(Owner, name) == 0x1f0 && offsetof(Graph, owner) == 0x30 &&
                  offsetof(Character, graph) == 0x58);
    struct Request { std::int32_t state; float direction, goal; };
    struct Movement { const void* clip; const void* block; };
    struct Sample { float xyz[3], rotation[4]; };
    static_assert(sizeof(Request) == 12 && sizeof(Sample) == 28);
    using Query = float (*)(void*, const Character* const*, std::int32_t, float, float);
    using Lookup = bool (*)(void*, const RE::BSFixedString*, const RE::BSFixedString*, Movement*);
    using Evaluate = void (*)(const void*, float, float*);
}

bool measureProjects()
{
    using namespace std;
    ifstream input("hle-projects.in", ios::binary);
    ofstream output("hle-projects.out", ios::binary);
    auto read = [&](auto& value) {
        return bool(input.read(reinterpret_cast<char*>(&value), sizeof(value)));
    };
    auto write = [&](const auto& value) {
        output.write(reinterpret_cast<const char*>(&value), sizeof(value));
    };
    const auto query = reinterpret_cast<Query>(REL::ID(63823).address());
    const auto lookup = reinterpret_cast<Lookup>(REL::ID(32573).address());
    const auto translate = reinterpret_cast<Evaluate>(REL::ID(32578).address());
    const auto rotate = reinterpret_cast<Evaluate>(REL::ID(32579).address());
    auto speed = reinterpret_cast<void*>(REL::ID(402602).address());
    auto animation = reinterpret_cast<void*>(REL::ID(402601).address());
    uint32_t version, projects;
    if (!output || !read(version) || version != 1 || !read(projects) || !projects || projects > 256)
        return false;
    for (uint32_t i = 0; i < projects; ++i) {
        char name[64];
        uint32_t queries, clips;
        if (!read(name) || !*name || name[63] || !read(queries) || queries > 100000 ||
            !read(clips) || clips > 20000) return false;
        Owner owner{{}, RE::BSFixedString(name)};
        Graph graph{{}, &owner};
        Character character{{}, &graph};
        const auto context = &character;
        for (uint32_t j = 0; j < queries; ++j) {
            Request r;
            if (!read(r) || !isfinite(r.direction) || !isfinite(r.goal)) return false;
            write(query(speed, &context, r.state, r.direction, r.goal));
        }
        for (uint32_t j = 0; j < clips; ++j) {
            char clip[128];
            uint32_t times;
            if (!read(clip) || !*clip || clip[127] || !read(times) || times > 8192) return false;
            RE::BSFixedString key(clip);
            Movement m{};
            const uint32_t found = lookup(animation, &owner.name, &key, &m) && m.clip && m.block;
            write(found);
            for (uint32_t k = 0; k < times; ++k) {
                float time;
                if (!read(time) || !isfinite(time)) return false;
                if (!found) continue;
                Sample s{};
                translate(m.block, time, s.xyz);
                rotate(m.block, time, s.rotation);
                write(s);
            }
        }
    }
    output.close();
    return output.good() && input.peek() == EOF;
}
