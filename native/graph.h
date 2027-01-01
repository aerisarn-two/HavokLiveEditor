#pragma once
#include <cstdint>

namespace RE { class Actor; class hkbBehaviorGraph; }

namespace graphtrace {
    using std::uint32_t;
    constexpr uint32_t trial=9;
    constexpr uint32_t lifetime=4;
    constexpr uint32_t transitionFixture=5;
    constexpr uint32_t privateEdge=6;
    constexpr uint32_t stageGraph=7, swapGraph=8, syncGraph=9, courseGraph=10, blendGraph=11, angleGraph=12;
    constexpr uint32_t cameraGraph=13, worldGraph=14, mountGraph=15, branchGraph=16;
    constexpr uint32_t referenceGraph=17;
    constexpr uint32_t crossSave=18, brakeGraph=19;
    constexpr uint32_t liveGraph=20;
    constexpr uint32_t streamGraph=21;
    constexpr bool isWorld(uint32_t mode) { return mode==worldGraph || mode==crossSave; }
    constexpr bool isCourse(uint32_t mode) { return mode==courseGraph || mode==angleGraph || mode==brakeGraph; }
    constexpr bool transfersBlend(uint32_t mode) { return mode==syncGraph || mode==blendGraph; }
    constexpr uint32_t discardAt=200, installAt=270, restoreAt=500, idleWindow=40;
    constexpr uint32_t courseRestore=945;
    constexpr bool longTrial(uint32_t mode) { return isCourse(mode) || mode==mountGraph; }
    struct Node {
        uint32_t source, original, clone, id, kind;
        int delta, value;
        float time;
    };
    struct Frame {
        uint32_t ready, actor, graph, step, draw, owner, count, words, omitted;
        Node nodes[128];
        uint32_t variables[256];
    };
    enum : uint32_t { event=1, condition, blend, control, tracepoint, retirement, revision,
                      variableLink, eventLink, channelLink, cacheLink, propertyLink, migration, auditHeader,
                      actorRead, cacheAfter, vectorRead, world, paired, mount, braking,
                      idleChoice, idleCheck, setChoice, command, randomState };
    struct Signal {
        uint32_t ready, actor, draw, kind, owner, clone;
        int key, before, after;
        float phase, weight;
        char name[100];
    };
    struct Capture {
        uint32_t smoke, clock, count, dropped;
        Frame frames[8192];
        Signal signals[16384];
    };
    static_assert(sizeof(Node)==32 && sizeof(Frame)==5156 && sizeof(Signal)==144);
    bool install(Capture&,uint32_t& draws,bool dormant=false);
    bool open(uint32_t form);
    void observeSet(uint32_t actor,const char* eventName,int selected);
    void clearHistory();
    void updatePreview();
    bool previewBusy();
    bool recoverPreview();
    void receipt(uint32_t slot,const char* tag);
    float timestep(const RE::hkbBehaviorGraph&,uint32_t graph,float dt);
    void target(uint32_t form);
    uint32_t watchedClip(uint32_t graph,uint32_t fallback);
    void replayPrivate(RE::Actor& actor,uint32_t serial);
    void rebuild(RE::Actor& actor,uint32_t draw,bool afterLoad=false);
    void audit(RE::Actor& actor);
#ifndef HLE_IN_PROCESS
    // Trial 9 and HKX reload are mutually exclusive. In stream mode the
    // reload block's sequence/consumed words fence this fixed-size message.
    enum class Action : uint32_t { notify=1, hold, step, resume };
    struct Input { uint32_t actor, graph, expires; Action action; uint32_t eventIndex; };
    static_assert(sizeof(Input)==20);
    void dispatchInput(RE::Actor*,uint32_t serial,const Input&);
    // Sandbox exercises run on the game task queue, not the render thread.
    // Return running until teardown completes. Manager replacement still
    // independently checks the original resting signature and controller.
    // finish closes an open series only on the baseline, after rollback.
    enum class Exercise { running, complete, failed, finish };
    using LiveExercise=Exercise (*)(bool start,uint32_t subject,uint32_t peer,
                                    uint32_t generation,uint32_t peerGeneration,uint32_t owner);
    void liveUpdate(uint32_t peer,LiveExercise exercise=nullptr);
    unsigned worldSample(RE::Actor& actor,int phase);
    void worldMessage(int message,bool ok);
    void activateMount(RE::Actor& horse,RE::Actor& rider,int draw);
#endif
    void resume();
    void observe(const RE::hkbBehaviorGraph&,uint32_t actor,uint32_t slot,uint32_t token,uint32_t step);
    void disable();
    void draw(uint32_t form,uint32_t slot);
    bool finished();
    bool followSwap();
    bool screenshot();
}
