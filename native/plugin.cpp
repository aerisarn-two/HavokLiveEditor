#include <SKSE/Impl/PCH.h>
#include <SKSE/API.h>
#include <RE/A/Actor.h>
#include <RE/B/BShkbAnimationGraph.h>
#include <RE/H/hkbBehaviorGraph.h>
#include <RE/H/hkbContext.h>
#include <RE/P/PlayerCamera.h>
#ifndef HLE_IN_PROCESS
#include <RE/B/BGSSaveLoadManager.h>
#include <fstream>
#endif
#include <RE/T/TESDataHandler.h>
#include <REX/W32/KERNEL32.h>
#include <atomic>
#include <cmath>
#include <cstring>
#include "motion.h"
#include "contact.h"
#include "inspector.h"
#include "animation.h"
#include "sets.h"
#include "reload.h"
#include "graph.h"
#include "desktop.h"
#include "capture_gate.h"
#include "calibration.h"
#include "idle.h"
#include <fstream>

bool measureProjects();

SKSE_PLUGIN_VERSION = [] {
    SKSE::PluginVersionData data;
    data.PluginName("HavokLiveEditor");
    data.PluginVersion({0, 2, 0, 0});
    data.CompatibleVersions({SKSE::RUNTIME_SSE_1_7_104});
    return data;
}();

namespace {
using namespace std;
using Query = float (*)(void*, const RE::hkbContext*, int32_t, float, float);
Query original;
uintptr_t manager, graphTable, wrapperTable, actorTable, playerTable;
const uint8_t* enabled;

using inspector::Point;

// One immutable point edit per disposable session. Publish only after the
// entire payload is visible; undo switches the phase without reusing storage.
struct Edit {
    uint32_t form;
    int32_t state;
    char project[32];
    float previous, heading;
    uint32_t count, index;
    float newX;
    Point points[32];

    float evaluate(float direction, float goal, float baseline) const
    {
        if (!(direction >= 0 && direction < 1 && goal > 0) ||
            !(previous >= 0 && previous < 1 && heading >= 0 && heading < 1) ||
            !(heading == 0 ? direction == 0 || direction > previous :
              previous < direction && direction <= heading)) return baseline;
        if (count < 3 || count > size(points) || index == 0 || index >= count - 1) return baseline;
        for (uint32_t i = 0; i < count; ++i) {
            const auto [x, y] = points[i];
            if (!(x >= 0 && x < 10000 && y >= 0 && y < 10000)) return baseline;
            // Stock curves can repeat the last point. Only edit a strictly increasing segment.
            if (i && (x < points[i-1].x || y < points[i-1].y)) return baseline;
        }
        const auto left = points[index-1], right = points[index+1];
        if (!(left.x < newX && newX < right.x && left.y < points[index].y && points[index].y < right.y &&
              left.y < goal && goal <= right.y)) return baseline;
        const bool upper = goal > points[index].y;
        const auto lo = upper ? points[index] : left;
        const auto hi = upper ? right : points[index];
        if (hi.y - lo.y <= numeric_limits<float>::epsilon()) return baseline;
        const float t = (hi.y - goal) / (hi.y - lo.y);
        if ((1 - t) * hi.x + t * lo.x != baseline) return baseline;
        return upper ? (1 - t) * hi.x + t * newX : (1 - t) * newX + t * lo.x;
    }
};

struct Sample {
    uint32_t ready, phase, form, gate;
    int32_t state;
    float direction, goal, baseline, effective;
    char project[32];
};
struct Session {
    uint32_t magic, phase, reserved, dropped, status;
    Edit edit;
    Sample samples[8192];
    motion::Capture motion;
    contact::Capture contact;
    float appliedX[8192];
    contact::ActorName roster[128];
    inspector::Applied applied[8192];
    movement::Capture limits;
    uint32_t revisions[8192];
    inspector::Save save;
    contact::Survey supports;
    animation::Capture animation;
    sets::Save sets;
    reload::Capture reload;
    graphtrace::Capture debug;
};
static_assert(offsetof(Session,debug)==34819760+sizeof(reload::Capture));
static_assert(offsetof(Session,reload)==34819760);
static_assert(sizeof(Session)==113509444);
static_assert(offsetof(Session,sets)==34818536);
static_assert(offsetof(Session,contact)+offsetof(contact::Capture,done)==2654556);
static_assert(offsetof(Session,save)==17176964 && offsetof(Session,animation)==18040904);
static_assert(offsetof(Session,reload)+offsetof(reload::Capture,payload)==68898512);
static_assert(offsetof(Session,reload)+offsetof(reload::Capture,status)==68912004);
static_assert(sizeof(Edit) == 316 && offsetof(Session, samples) == 336 && sizeof(Sample) == 68);
static_assert(atomic_ref<uint32_t>::is_always_lock_free);
Session* session;
atomic_bool expired;
bool standalone;
atomic_bool ready;

void stopCapture()
{
    if (standalone) {
        desktop::CaptureGate::close();
        atomic_ref(session->contact.done).store(1);
    } else {
        movement::disable();
        motion::disable();
    }
    expired.store(true);
}
struct Revision {
    float x;
    uint32_t phase;
};
atomic<Revision> revision;
static_assert(atomic<Revision>::is_always_lock_free);

Session* openSession()
{
    namespace win = REX::W32;
#ifdef HLE_IN_PROCESS
    standalone = true;
#else
    auto file = win::CreateFileW(L"hle-session.bin", win::GENERIC_READ | win::GENERIC_WRITE,
        win::FILE_SHARE_READ | win::FILE_SHARE_WRITE, nullptr, win::OPEN_EXISTING, 0, nullptr);
    standalone = file == win::INVALID_HANDLE_VALUE;
    if (standalone) {
        constexpr uint32_t fileNotFound = 2;
        if (win::GetLastError() != fileNotFound) return nullptr;
#endif
        auto view = static_cast<Session*>(desktop::session(sizeof(Session)));
        if (view) {
            view->magic = 0x4A454C48;
            view->contact.mode = 4;
            view->contact.key = 2436; // Event receipts only. No camera or input requests.
        }
        return view;
#ifndef HLE_IN_PROCESS
    } else {
        win::LARGE_INTEGER length{};
        if (!win::GetFileSizeEx(file, &length) || length.value != sizeof(Session)) {
            win::CloseHandle(file);
            return nullptr;
        }
    }
    auto mapping = win::CreateFileMappingW(file, nullptr, win::PAGE_READWRITE, 0, sizeof(Session), nullptr);
    win::CloseHandle(file);
    if (!mapping) return nullptr;
    auto view = static_cast<Session*>(win::MapViewOfFile(mapping, win::FILE_MAP_WRITE, 0, 0, sizeof(Session)));
    win::CloseHandle(mapping);
    if (view && (view->magic != 0x4A454C48 || view->phase || view->reserved || view->status ||
                 view->motion.request || view->motion.completed || view->contact.mode > 7 ||
                 view->contact.done || view->contact.events || view->contact.draws)) {
        win::UnmapViewOfFile(view);
        return nullptr;
    }
    return view;
#endif
}

uintptr_t address(uint64_t id) { return REL::ID(id).address(); }
uintptr_t firstWord(const void* object)
{
    uintptr_t result;
    memcpy(&result, object, sizeof(result));
    return result;
}

RE::ObjectRefHandle course[10];
unsigned courseSize;

bool animating() { return session->contact.mode == 7 && session->contact.key == 2436; }

bool paced()
{
    return session->contact.mode == 7 && (session->contact.key == 2434 || session->contact.key == 2435);
}

void startCourse()
{
    if (expired || courseSize < 2 || atomic_ref(session->contact.done).load()) return;
    const auto last = courseSize - 1;
    const auto target = course[last].get();
    if (!target || firstWord(target.get()) != actorTable || target->GetFormID() != session->roster[last].form) return;
    const float fraction = session->contact.input;
    if (!(fraction > 0 && fraction <= 1)) return;
    const auto scale = session->contact.baseWalk;
    if (!(scale >= 1000 && scale <= 2000)) return;
    for (unsigned i = 0; i < last; ++i) {
        const auto subject = course[i].get();
        if (!subject || firstWord(subject.get()) != actorTable || subject->GetFormID() != session->roster[i].form ||
            subject->GetParentCell() != target->GetParentCell()) continue;
        auto actor = static_cast<RE::Actor*>(subject.get());
        if (session->contact.key == 2435 && last == 1 && session->contact.baseRun > 0) {
            movement::Limits limits{};
            movement::snapshot(actor->GetFormID(), limits);
            const auto& read = limits.last;
            if (!read.ready || !(read.stock[4] > 0)) continue;
            const float units = roundf(1000 * session->contact.baseRun / read.stock[4]);
            if (!(units >= 250 && units <= 2000)) continue;
            movement::publish({actor->GetFormID(), read.type,
                              {1000,1000,1000,1000,static_cast<uint16_t>(units),1000,1000,1000}});
        }
        if (scale != 1000 && session->contact.key == 2434) {
            movement::publish({actor->GetFormID(), 0x1cf24,
                              {1000,1000,1000,1000,static_cast<uint16_t>(scale),1000,1000,1000}});
        }
        session->contact.distance = float(actor->StartPathToReference(target.get(), fraction));
    }
}

RE::NiPoint3 idlePosition(const RE::Actor& player, unsigned i)
{
    auto position = player.GetPosition();
    const float yaw = player.GetAngleZ(), side = i ? -90.f : 135.f;
    position.x += sinf(yaw)*320 + cosf(yaw)*side;
    position.y += cosf(yaw)*320 - sinf(yaw)*side;
    return position;
}

void stageIdlePair()
{
    if (expired || atomic_ref(session->contact.done).load()) return;
    auto player = *reinterpret_cast<RE::Actor**>(address(403521));
    if (!player || firstWord(player)!=playerTable || !player->GetParentCell()) return;
    for (unsigned i=0; i<2; ++i) {
        const auto ref = course[i].get();
        if (!ref || firstWord(ref.get())!=actorTable || ref->GetFormID()!=session->roster[i].form ||
            ref->GetParentCell()!=player->GetParentCell()) continue;
        // QASmoke can relocate a new reference to a distant navmesh vertex.
        const auto p = idlePosition(*player,i);
        if (ref->GetPosition().GetDistance(p)>180 && reinterpret_cast<const uintptr_t*>(actorTable)[0xa9]==address(37309))
            static_cast<RE::Actor*>(ref.get())->SetPosition(p,true);
    }
}

// Separate targets so that the control does not have to follow the subject.
void graphCourse(unsigned draw)
{
    if (expired || atomic_ref(session->contact.done).load()) return;
    for (unsigned i=0; i<2; ++i) {
        const auto ref=course[i].get();
        if (!ref || firstWord(ref.get())!=actorTable || ref->GetFormID()!=session->roster[i].form ||
            ref->GetFormID()>>24!=0xff) continue;
        auto actor=static_cast<RE::Actor*>(ref.get());
        const bool brake=session->debug.smoke==graphtrace::brakeGraph;
        const unsigned second=brake ? 475 : 410;
        if (draw!=second) graphtrace::audit(*actor);
        if (draw!=(i ? second : 320)) continue;
        const auto target=course[i+2].get();
        if (!target || firstWord(target.get())!=actorTable || target->GetFormID()!=session->roster[i+2].form ||
            target->GetFormID()>>24!=0xff || target->GetParentCell()!=actor->GetParentCell()) continue;
        if (brake || session->debug.smoke==graphtrace::angleGraph) {
            // A spawned target can snap to a distant vertex and then wander.
            // Brake also resets both actors to the same walkable start.
            if (reinterpret_cast<const uintptr_t*>(actorTable)[0xa9]!=address(37309)) continue;
            auto p=actor->GetPosition();
            if (brake) {
                p.x=-1710.f;
                p.y=1327.f;
                actor->SetPosition(p,true);
                p=actor->GetPosition();
            }
            p.x+=175.f;
            p.y+=550.f;
            static_cast<RE::Actor*>(target.get())->SetPosition(p,true);
        }
        actor->StartPathToReference(target.get(),.6f);
    }
}

void cycleHorse(uint32_t draw)
{
    const auto ref=course[0].get();
    if (expired || atomic_ref(session->contact.done).load() || !ref || firstWord(ref.get())!=actorTable ||
        ref->GetFormID()!=session->roster[0].form || ref->GetFormID()>>24!=0xff) return;
    auto actor=static_cast<RE::Actor*>(ref.get());
    if (draw==236) {
        if (actor->IsDisabled()) actor->Enable(false);
    } else if (actor->GetActorRuntimeData().currentProcess && !actor->IsDisabled()) {
        if (draw==180) actor->DoReset3D(false);
        if (draw==216 && reinterpret_cast<const uintptr_t*>(actorTable)[0x89]==address(37267))
            actor->Disable();
    }
}

void spawnCreatures()
{
    auto player = *reinterpret_cast<RE::Actor**>(address(403521));
    auto data = RE::TESDataHandler::GetSingleton();
    if (!data || !player || !player->GetParentCell()) return;
    if (paced())
        while (courseSize < size(course) && session->roster[courseSize].form) ++courseSize;
    for (unsigned i = 0; i < 10; ++i) {
        auto& spec = session->roster[i];
        if (!spec.form || spec.form > 0xffffff || spec.name[43]) break;
        const auto id = data->LookupFormID(spec.form, spec.name);
        spec.form = 0;
        for (auto npc : data->GetFormArray<RE::TESNPC>()) {
            if (!npc || !id || npc->GetFormID() != id || firstWord(npc) != address(195816)) continue;
            auto position = player->GetPosition();
            const float angle = 2.399963f * i;
            if (animation::editor.trial==graphtrace::trial &&
                (graphtrace::isCourse(session->debug.smoke) || session->debug.smoke==graphtrace::liveGraph)) {
                // QASmoke snaps adjacent starts to overlapping positions.
                // Put A ahead on the known walkable strip and let B follow.
                position.x = -1700.f;
                position.y = i==0 ? 1320.f : i==1 ? 1110.f : i==2 ? 1975.f : 1800.f;
            } else if (animation::editor.trial==reload::trial || animation::editor.trial==graphtrace::trial) {
                position = idlePosition(*player,i);
            } else if (animating() && animation::editor.trial == animation::combatTrial) {
                position.x = -1825.f;
                position.y = 1410.f + 205.f*i;
            } else if (animating() && animation::editor.trial >= 5) {
                position.x = -1825.f;
                position.y = 1200.f + 500.f*i;
            } else if (paced()) {
                const bool target = i+1 == courseSize;
                position.x = -1825.f + (target ? 0.f : 200.f * i);
                position.y = target ? 2275.f : 1110.f;
            } else {
                position.x += cosf(angle) * (200 + 24*i);
                position.y += sinf(angle) * (200 + 24*i);
            }
            const auto handle = data->CreateReferenceAtLocation(npc, position, RE::NiPoint3{},
                player->GetParentCell(), nullptr, nullptr, nullptr, {}, false, true);
            const auto ref = handle.get();
            if (ref && ref->GetObjectReference() == npc) {
                if (paced() || animating()) course[i] = handle;
                spec.form = ref->GetFormID();
                if (!i && animation::editor.trial==reload::trial) reload::select(spec.form);
                if (!i && animation::editor.trial==graphtrace::trial) graphtrace::target(spec.form);
                if (session->contact.mode == 7) strncpy_s(spec.name, npc->fullName.c_str(), _TRUNCATE);
            }
            break;
        }
    }
}

uint32_t record(const RE::BShkbAnimationGraph* wrapper, uint32_t gate, int32_t state,
                float direction, float goal, float baseline)
{
    const char* project = wrapper->projectName.c_str();
    const auto length = strnlen(project, sizeof(Sample::project));
    if (!length || length == sizeof(Sample::project)) return UINT32_MAX;
    if (const auto focus=desktop::project(); focus && strcmp(project,focus)) return UINT32_MAX;
    const auto slot = atomic_ref(session->reserved).fetch_add(1, memory_order_relaxed);
    if (slot >= size(session->samples)) {
        atomic_ref(session->dropped).fetch_add(1, memory_order_relaxed);
        stopCapture();
        return UINT32_MAX;
    }
    auto& sample = session->samples[slot];
    const bool manual = session->contact.mode == 2 || session->contact.mode == 3;
    const auto command = revision.load();
    sample.phase = manual ? command.phase : atomic_ref(session->phase).load(memory_order_acquire);
    if (manual) session->appliedX[slot] = command.x;
    sample.form = wrapper->holder->GetFormID();
    sample.gate = gate;
    sample.state = state;
    sample.direction = direction;
    sample.goal = goal;
    sample.baseline = sample.effective = baseline;
    memcpy(sample.project, project, length + 1);
    if (session->contact.mode >= 6 && slot >= 7000 && sample.form == 0x14 &&
        atomic_ref(session->motion.completed).load() == 1) {
        atomic_ref(session->contact.done).store(1);
        atomic_ref(session->motion.request).store(2);
    }
    return slot;
}

uint32_t unqueried(const RE::hkbBehaviorGraph* graph)
{
    const auto wrapper = reinterpret_cast<const RE::BShkbAnimationGraph*>(graph->userData);
    if (expired || firstWord(graph) != graphTable || !wrapper || firstWord(wrapper) != wrapperTable ||
        wrapper->behaviorGraph != graph || !wrapper->holder || firstWord(wrapper->holder) != actorTable)
        return UINT32_MAX;
    const auto slot = record(wrapper, 2, 0, 0, 0, 0);
    if (slot != UINT32_MAX) atomic_ref(session->samples[slot].ready).store(1);
    return slot;
}

float query(void* db, const RE::hkbContext* context, int32_t state, float direction, float goal)
{
    float baseline = original(db, context, state, direction, goal);
    desktop::CaptureGate gate;
    if (!gate) return baseline;
    if (standalone && !atomic_ref(session->motion.completed).load()) return baseline;
    if (reinterpret_cast<uintptr_t>(db) != manager || !context || !context->character ||
        expired.load() || !isfinite(direction) || !isfinite(goal) || !isfinite(baseline)) return baseline;
    const auto graph = context->character->behaviorGraph.get();
    if (!graph || firstWord(graph) != graphTable) return baseline;
    const auto wrapper = reinterpret_cast<const RE::BShkbAnimationGraph*>(graph->userData);
    if (!wrapper || firstWord(wrapper) != wrapperTable || &wrapper->characterInstance != context->character ||
        wrapper->behaviorGraph != graph || !wrapper->holder) return baseline;
    const auto table = firstWord(wrapper->holder);
    if (table != actorTable && table != playerTable) return baseline;
    // Controlled two-horse test only: repeat the same observed input (group 5,
    // seq 2433) through Skyrim's sampler for both graphs, including cold runs.
    if (session->contact.mode == 7 && session->contact.key == 2433 && state == 60 &&
        !strcmp(wrapper->projectName.c_str(), "HorseProject")) {
        direction = 0;
        goal = 277.073914f;
        baseline = original(db, context, state, direction, goal);
    }
    const auto slot = record(wrapper, *enabled != 0, state, direction, goal, baseline);
    if (slot == UINT32_MAX) return baseline;
    auto& sample = session->samples[slot];
    const auto project = sample.project;
    const bool playerTrial = table == playerTable && sample.form == 0x14 && strcmp(project, "DefaultMale") == 0;
    const auto mode = session->contact.mode;
    if ((!standalone || desktop::editing()) && sample.gate && (mode == 4 || mode == 7 || (mode == 2 && !playerTrial))) {
        sample.effective = inspector::preview(motion::token(graph), sample.form, project, state,
                                              direction, goal, baseline, session->applied[slot], session->revisions[slot]);
    }
    if (session->contact.mode < 4 && sample.phase == 1 && sample.gate &&
        (table == actorTable || playerTrial) && sample.form >> 24 == 0) {
        auto edit = session->edit;
        if (session->contact.mode >= 2) edit.newX = session->appliedX[slot];
        if (edit.form == sample.form && edit.state == state && !strncmp(edit.project, project, sizeof(edit.project)))
            sample.effective = edit.evaluate(direction, goal, baseline);
    }
    motion::attach(graph, slot, table == playerTable);
    atomic_ref(sample.ready).store(1, memory_order_release);
    return sample.effective;
}

#ifndef HLE_IN_PROCESS
// Only the mapped-session laboratory has a disposable save directory.
namespace worldTrial {
    atomic_uint loadedFrame;
    string name;
    bool prepare()
    {
        if (standalone || !graphtrace::isWorld(session->debug.smoke)) return true;
        ifstream("hle-graph-save.txt") >> name;
        return name.size()==24 && name.starts_with("HLEGraph") &&
               name.find_first_not_of("0123456789abcdef",8)==string::npos;
    }
    bool enabled() {
        return !standalone && graphtrace::isWorld(session->debug.smoke) &&
               animation::editor.trial==graphtrace::trial && ready;
    }
    void run(unsigned phase)
    {
        if (!enabled() || atomic_ref(session->contact.done).load()) return;
        const bool after=phase!=179 && phase!=315 && phase!=480;
        if (expired.load()!=after) return;
        if (phase==380) {
            auto camera=RE::PlayerCamera::GetSingleton();
            if (camera && firstWord(camera)==address(214859)) {
                atomic_ref(session->contact.done).store(1);
                camera->ForceFirstPerson();
            }
            return;
        }
        bool valid=true;
        for (unsigned i=0;i<2;++i) {
            const auto form=session->roster[i].form;
            auto ref=RE::TESForm::LookupByID(form);
            if (form>>24!=0xff || !ref || firstWord(ref)!=actorTable || ref->GetFormID()!=form) return;
            auto& actor=*static_cast<RE::Actor*>(ref);
            if (phase>=180 && phase<220) {
                if (!i) graphtrace::rebuild(actor,graphtrace::restoreAt,true);
                return;
            }
            const auto file=graphtrace::worldSample(actor,phase);
            valid &= file==(!after && phase!=179 && !i ? 2u : 1u);
            if ((phase==60 && file) || (phase==240 && file==1))
                actor.NotifyAnimationGraph(RE::BSFixedString("attackStart_Attack2"));
        }
        if (!valid || after) return;
        if (auto mgr=RE::BGSSaveLoadManager::GetSingleton()) {
            if (phase==179) mgr->Save(name.c_str());
            if (phase==315) mgr->Save(session->debug.smoke==graphtrace::crossSave ?
                (name+"Private").c_str() : name.c_str());
            if (phase==480) mgr->Load(name.c_str());
        }
    }
    void tick()
    {
        if (!loadedFrame.load()) return;
        const auto phase=loadedFrame.fetch_add(1);
        if (phase==60 || phase==80 || phase==110 || phase==170 || (phase>=180 && phase<220) ||
            phase==240 || phase==260 || phase==290 || phase==360 || phase==380)
            SKSE::GetTaskInterface()->AddTask([phase]{ run(phase); });
        if (phase==380) loadedFrame.store(0);
    }
}
#endif

void onMessage(SKSE::MessagingInterface::Message* message)
{
    using Messages = SKSE::MessagingInterface;
#ifndef HLE_IN_PROCESS
    if (worldTrial::enabled() && (message->type==Messages::kPreLoadGame || message->type==Messages::kPostLoadGame)) {
        graphtrace::worldMessage(message->type,message->data!=nullptr);
        if (message->type==Messages::kPostLoadGame && message->data && expired)
            worldTrial::loadedFrame.store(1);
    }
#endif
    if (message->type == Messages::kPreLoadGame || message->type == Messages::kNewGame) {
        if (standalone) desktop::CaptureGate::invalidate(message->type == Messages::kPreLoadGame);
        else stopCapture();
        return;
    }
    if (standalone && message->type == Messages::kPostLoadGame) {
        desktop::CaptureGate::loaded();
        return;
    }
    if (message->type != Messages::kDataLoaded || original) return;
    manager = address(402602);
    const auto table = address(232884);
    const auto slot = table + sizeof(uintptr_t);
    const auto expected = address(63823);
    auto pointer = [](uint64_t id) { return *reinterpret_cast<const uintptr_t*>(address(id)); };
    if (pointer(401553) != address(402601) || pointer(401554) != address(402600) ||
        pointer(402596) != manager || pointer(409304) != manager || pointer(402602) != table ||
        *reinterpret_cast<const uintptr_t*>(slot) != expected) {
        session->status = 2;
        return;
    }
    graphTable = address(220287);
    wrapperTable = address(232870);
    actorTable = address(207886);
    playerTable = address(208040);
    enabled = reinterpret_cast<const uint8_t*>(address(385983));
    if (session->contact.mode == 5) {
        session->status = *enabled && measureProjects() ? 1 : 6;
        return;
    }
    const bool creatures = session->contact.mode >= 6;
    const bool survey = session->contact.mode == 4 || session->contact.mode == 7;
    const bool browser = survey || session->contact.mode == 2 || session->contact.mode == 3;
    if (survey) inspector::bind(session->save);
    if (paced() || (animating() && session->debug.smoke==graphtrace::liveGraph))
        contact::bind(session->supports);
    if (animating() || desktop::bundled()) {
        animation::editor.events = &session->contact;
        sets::save = &session->sets;
    }
    if (creatures) session->motion.request = 1;
    if (survey || (session->contact.mode && !creatures)) {
        const auto& edit = session->edit;
        const auto window = pointer(411349);
        if ((!survey && (edit.form != 0x14 || edit.state != 0 || edit.heading != 0 || edit.index != 3 ||
            edit.count < 5 || edit.count > size(edit.points) || memcmp(edit.project, "DefaultMale", 12) ||
            !(edit.points[2].x == 67.5f && edit.points[3].x == 76 && edit.points[4].x == 80.5f &&
              edit.points[2].y < edit.points[3].y && edit.points[3].y < edit.points[4].y &&
              edit.newX == 70 && session->contact.duration > 0))) || !window ||
            !inspector::install(*reinterpret_cast<void**>(window + 0x18), browser)) {
            session->status = 5;
            return;
        }
        revision.store({edit.newX, 0});
    }
    if ((animating() && !animation::install(session->animation, session->contact.draws)) ||
#ifndef HLE_IN_PROCESS
        (animation::editor.trial==graphtrace::trial && !worldTrial::prepare()) ||
#endif
        (animation::editor.trial==reload::trial && !reload::install(session->reload,session->contact.draws)) ||
        (animation::editor.trial==graphtrace::trial && !graphtrace::install(session->debug,session->contact.draws)) ||
        (browser && !movement::install(session->limits, session->contact.draws, session->motion.completed,
                                       session->contact.done)) ||
        !motion::install(&session->motion, creatures || survey ? unqueried : nullptr,
                         creatures ? spawnCreatures : nullptr, browser, survey && session->contact.key != 2434, standalone) ||
        (!standalone && (!creatures || paced() || animating()) &&
         !contact::install(session->contact, session->phase, session->motion.request, session->motion.completed))) {
        movement::disable();
        motion::disable();
        session->status = 4;
        return;
    }
    // Install validated call sites once, before gameplay. Editor hooks pass through
    // until the user has selected a project and its immutable manifests are ready.
    if (desktop::bundled()) {
        idle::snapshot();
        graphtrace::install(session->debug,session->contact.draws,true);
        desktop::hooks(animation::install(session->animation,session->contact.draws,true) &&
            reload::install(session->reload,session->contact.draws,true) &&
            contact::install(session->contact,session->phase,session->motion.request,session->motion.completed));
    }
    original = reinterpret_cast<Query>(expected);
    const auto replacement = reinterpret_cast<uintptr_t>(&query);
    session->status = REL::safe_write(slot, &replacement, sizeof(replacement), &expected, sizeof(expected)) ? 1 : 3;
    ready = session->status == 1;
    if (!ready) {
        movement::disable();
        motion::disable();
    }
}
}

bool desktop::activate(Mode mode)
{
    if (expired || !ready || !standalone || atomic_ref(::session->motion.completed).load()) return false;
    if (mode==speed) {
        inspector::bind(::session->save);
        std::ifstream input(file("hle-markers.bin"),std::ios::binary);
        auto& rig=::session->supports.rigs[0];
        if (input.read(reinterpret_cast<char*>(&rig),offsetof(contact::Rig,markers)+4*sizeof(contact::Marker))) {
            if (rig.project[31] || strcmp(rig.project,state()->project)) return false;
            for (auto& m:rig.markers) {
                if (m.name[63] || m.parent[63]) return false;
                for (auto n:m.offset) if (!std::isfinite(n) || std::abs(n)>1000) return false;
            }
            contact::bind(::session->supports);
            ::session->contact.key=2435;
        }
        return inspector::loadCurves();
    }
    if (!animation::open(::session->animation,mode==behavior || mode==idles ? graphtrace::trial : mode==hkx ? reload::trial :
                         mode==setsData ? animation::combatTrial : 0)) return false;
    if (mode==behavior) return graphtrace::open(selected());
    if (mode==idles) return idle::open() && graphtrace::open(selected());
    if (mode==hkx) return reload::open(::session->reload);
    if (mode==setsData) {
        if (!sets::open()) return false;
        sets::enable();
    }
    return true;
}

void desktop::inspect(uint32_t form)
{
    if (!sets::enabled() || atomic_ref(::session->contact.draws).load()%30!=5) return;
    SKSE::GetTaskInterface()->AddTask([form,epoch=CaptureGate::generation.load()] {
        CaptureGate gate;
        if (!gate || epoch!=CaptureGate::generation || expired || !sets::enabled()) return;
        auto ref = RE::TESForm::LookupByID(form);
        if (ref && firstWord(ref)==actorTable) sets::inspect(static_cast<RE::Actor*>(ref));
    });
}

void animation::replay(uint32_t form, const char* event, uint32_t privateRequest)
{
    if ((!animating() && !desktop::editing()) || expired || !form) return;
    SKSE::GetTaskInterface()->AddTask([form, name = std::string(event), privateRequest,epoch=desktop::CaptureGate::generation.load()] {
        desktop::CaptureGate gate;
        if (!gate || epoch!=desktop::CaptureGate::generation || expired || atomic_ref(session->contact.done).load()) return;
        if (desktop::editing()) {
            auto ref = RE::TESForm::LookupByID(form);
            if (ref && firstWord(ref)==actorTable && ref->GetFormID()==form &&
                firstWord(reinterpret_cast<const byte*>(ref)+0x38)==address(207892)) {
                if (privateRequest) graphtrace::replayPrivate(*static_cast<RE::Actor*>(ref),privateRequest);
                else static_cast<RE::Actor*>(ref)->NotifyAnimationGraph(RE::BSFixedString(name.c_str()));
            }
            return;
        }
        for (unsigned i = 0; i < 2; ++i) {
            if (session->roster[i].form != form) continue;
            auto ref = course[i].get();
            if (!ref || firstWord(ref.get()) != actorTable || ref->GetFormID() != form ||
                firstWord(reinterpret_cast<const byte*>(ref.get())+0x38) != address(207892)) continue;
            auto actor=static_cast<RE::Actor*>(ref.get());
            if (animation::editor.trial==graphtrace::trial && graphtrace::transfersBlend(session->debug.smoke))
                graphtrace::audit(*actor);
            if (privateRequest) graphtrace::replayPrivate(*actor,privateRequest);
            else actor->NotifyAnimationGraph(RE::BSFixedString(name.c_str()));
        }
    });
}

namespace inspector {
namespace {
    // Resolve display names on Skyrim's main thread. The renderer only retains
    // the copied name and form ID, never a borrowed TESForm pointer.
    struct Names { contact::ActorName rows[128]{}; };
    atomic<shared_ptr<const Names>> displayNames;
    atomic_bool resolving;
    void nameActors(Snapshot& data)
    {
        auto known=displayNames.load();
        bool missing=false;
        for (unsigned i=0;i<data.count;++i) {
            auto& row=data.actors[i];
            if (*row.name) continue;
            if (known) for (const auto& entry:known->rows) {
                if (entry.form!=row.form) continue;
                strcpy_s(row.name,entry.name);
                break;
            }
            if (!*row.name) missing=true;
        }
        if (!missing || resolving.exchange(true)) return;
        auto names=make_shared<Names>();
        for (unsigned i=0;i<data.count;++i) names->rows[i].form=data.actors[i].form;
        SKSE::GetTaskInterface()->AddTask([names,epoch=desktop::CaptureGate::generation.load()] {
            desktop::CaptureGate gate;
            if (!gate || epoch!=desktop::CaptureGate::generation) {
                resolving=false;
                return;
            }
            for (auto& entry:names->rows) {
                if (!entry.form) break;
                auto ref=RE::TESForm::LookupByID(entry.form);
                const char* name=ref && firstWord(ref)==actorTable ? static_cast<RE::Actor*>(ref)->GetName() : nullptr;
                strncpy_s(entry.name,name && *name ? name : "Unknown",_TRUNCATE);
            }
            displayNames.store(names);
            resolving=false;
        });
    }

    bool survey(Snapshot& data)
    {
        if (atomic_ref(session->motion.completed).load() != 1) return false;
        const auto count = min<uint32_t>(atomic_ref(session->reserved).load(), size(session->samples));
        uint32_t recent[129]{};
        uint32_t later[129]{};
        float elapsed[129]{}, distance[129]{};
        for (auto i = count; i > 0; --i) {
            auto& frame = session->motion.frames[i-1];
            if (!atomic_ref(frame.ready).load() || !frame.graph || frame.graph > 128 || motion::retired(frame.graph)) continue;
            auto& index = recent[frame.graph];
            const auto& sample = session->samples[i-1];
            if (!index) {
                index = ++data.count;
                later[frame.graph] = i;
                auto& row = data.actors[index-1];
                row.form = sample.form;
                if ((animating() || (paced() && session->contact.key == 2435)) && sample.form == session->roster[0].form)
                    data.tuningGraph = frame.graph;
                movement::snapshot(row.form, row.limits);
                row.graph = frame.graph;
                row.step = frame.step;
                row.slot = i-1;
                row.queried = sample.gate != 2;
                row.enabled = sample.gate == 1;
                row.state = sample.state;
                row.direction = sample.direction;
                row.goal = sample.goal;
                row.sampled = sample.baseline;
                row.effective = sample.effective;
                row.stored = frame.variable != UINT32_MAX;
                row.after = frame.after;
                row.world = row.rate = -1;
                row.weight = atomic_ref(frame.output.ready).load() ? frame.output.weight : -1;
                row.sameLoop = frame.ladder == 2 && frame.before == frame.parameter &&
                    frame.clips[0].binding == frame.clips[1].binding &&
                    fabsf(frame.clips[0].localTime-frame.clips[1].localTime) < .001f;
                const auto& clip = frame.clips[frame.ladder == 2 ? 1 : 0];
                strcpy_s(row.clip, clip.name);
                row.localTime = clip.localTime;
                row.playback = clip.playback;
                row.binding = clip.binding;
                strcpy_s(row.project, sample.project);
                if (sample.form == 0x14) strcpy_s(row.name, "Player");
                if (!standalone) for (const auto& actor : session->roster) {
                    if (actor.form == sample.form) strncpy_s(row.name, actor.name, sizeof(actor.name)-1);
                }
            } else {
                auto& row = data.actors[index-1];
                auto& last = later[frame.graph];
                if (!last) continue;
                const auto& next = session->motion.frames[last-1];
                if (row.form != sample.form || strcmp(row.project, sample.project) || frame.step + 1 != next.step ||
                    !(next.timestep > 0 && next.timestep <= 0.3f)) {
                    last = 0;
                    continue;
                }
                const auto& clip = frame.clips[frame.ladder == 2 ? 1 : 0];
                if (last == row.slot + 1 && *row.clip && row.binding == clip.binding &&
                    !strcmp(row.clip, clip.name) && row.localTime >= clip.localTime)
                    row.rate = (row.localTime - clip.localTime) / next.timestep;
                auto& t = elapsed[frame.graph];
                auto& travel = distance[frame.graph];
                t += next.timestep;
                const auto step = hypotf(next.position[0] - frame.position[0], next.position[1] - frame.position[1]);
                if (step > max(128.f, 1500 * next.timestep)) {
                    row.jump = true;
                    last = 0;
                    continue;
                }
                travel += step;
                last = i;
                if (t >= 0.5f) {
                    row.world = travel / t;
                    last = 0;
                }
            }
        }
        data.updates = count;
        if (standalone) nameActors(data);
        sort(data.actors, data.actors + data.count, [](const auto& a, const auto& b) {
            return a.form != b.form ? a.form < b.form : a.graph < b.graph;
        });
        return data.count > 0;
    }

    // At a footfall, discard the first 150 ms, then use the median horizontal
    // speed over the following 300 ms. A partial window is never displayed.
    void stance(Snapshot& data)
    {
        const auto& capture = session->contact;
        const auto& appliedX = session->appliedX;
        auto count = atomic_ref(session->contact.events).load();
        if (count > size(capture.tags)) return;
        while (count) {
            auto& event = session->contact.tags[--count];
            if (!atomic_ref(event.ready).load() || event.slot > data.slot) continue;
            const int side = !strcmp(event.tag, "FootLeft") ? 0 : !strcmp(event.tag, "FootRight") ? 1 : -1;
            if (side < 0) continue;
            uint32_t slots[512], n = 0, index = data.slot;
            while (index != event.slot && index < size(capture.poses) && n < size(slots)) {
                if (session->samples[index].phase != data.phase || appliedX[index] != appliedX[data.slot]) return;
                slots[n++] = index;
                index = contact::previousPose(index);
            }
            if (index != event.slot || session->samples[index].phase != data.phase ||
                appliedX[index] != appliedX[data.slot]) return;
            float speeds[512], elapsed = 0;
            unsigned used = 0;
            while (n && elapsed < 0.45f) {
                const auto next = slots[--n];
                const auto& frame = session->motion.frames[next];
                const auto& a = capture.poses[index];
                const auto& b = capture.poses[next];
                const auto dt = frame.timestep;
                if (!(dt > 0 && dt < 0.1f) || (a.flags & b.flags & 3) != 3 || frame.ladder != 2) return;
                if (elapsed >= 0.15f && elapsed + dt <= 0.45f) {
                    if (b.feet[side][2] - frame.position[2] >= 8) return;
                    speeds[used++] = hypotf(b.feet[side][0] - a.feet[side][0], b.feet[side][1] - a.feet[side][1]) / dt;
                }
                elapsed += dt;
                index = next;
            }
            if (elapsed < 0.45f) continue;
            if (used < 6) return;
            sort(speeds, speeds + used);
            data.drift = (speeds[used / 2] + speeds[(used - 1) / 2]) * 0.5f;
            strcpy_s(data.foot, event.tag);
            return;
        }
    }
}

bool isStandalone() { return standalone; }
bool captureAvailable() { return ready && !expired; }
bool closing() { return expired; }

bool hasMarkers() { return standalone && session->contact.key==2435; }

bool stride(const ActorRow& row,calibration::Frame& sample,unsigned& slot)
{
    if (!hasMarkers() || row.form!=desktop::selected()) return false;
    // At graph update N the scene still contains pose N-1. Read the
    // latest complete pair, never combine a new clock with an old foot.
    while (slot) {
        const auto j=slot--;
        auto& m=session->motion.frames[j-1];
        if (!atomic_ref(m.ready).load() || m.graph!=row.graph) continue;
        const auto& q=session->samples[j-1];
        if (q.form!=row.form || q.gate!=1 || q.goal<10 ||
            !(q.direction==0 || (q.direction>=.9999f && q.direction<1)) ||
            m.ladder!=2 || m.before!=m.parameter || m.after!=q.effective ||
            !atomic_ref(m.output.ready).load() || m.endWeight!=m.output.weight ||
            !atomic_ref(session->contact.poses[j-1].ready).load()) return false;
        const auto& a=m.clips[0]; const auto& b=m.clips[1];
        const auto& pose=session->supports.frames[j-1];
        if (a.binding!=b.binding || !(a.knot<b.knot && std::abs(a.localTime-b.localTime)<.0001f &&
            std::abs((m.parameter-a.knot)/(b.knot-a.knot)-m.endWeight)<.00001f) ||
            (pose.direct|pose.projected)!=15 || (pose.direct&pose.projected)) return false;
        sample={m.graph,m.step,b.binding,pose.direct,q.state,q.goal,q.effective,m.parameter,b.localTime,
                m.timestep,a.knot,b.knot,a.playback,b.playback,motion::loopDuration(j-1)};
        memcpy(&sample.root,m.position,sizeof(sample.root));
        memcpy(sample.feet,pose.xyz,sizeof(sample.feet));
        memcpy(sample.parents,pose.xyz+4,sizeof(sample.parents));
        const unsigned flags=session->contact.poses[j-1].flags;
        sample.joints=flags&15;
        sample.ik=(flags>>8)&255;
        sample.planted=flags>>16;
        return true;
    }
    return false;
}

void recycle()
{
    // Called on Present with admission closed, callbacks drained and the
    // file thread finished. All installed hook pointers remain stable.
    clearActors();
    displayNames.store(nullptr);
    movement::clearCapture();
    graphtrace::disable();
    motion::clearCapture();
    memset(session,0,offsetof(Session,debug));
    session->magic=0x4A454C48;
    session->status=1;
    session->contact.mode=4;
    session->contact.key=2436;
    expired=false;
}

bool captureActive(bool start, bool stop)
{
    if (!ready || expired || (start && desktop::CaptureGate::changingWorld())) return false;
    auto completed = atomic_ref(session->motion.completed);
    if (start) completed.store(1);
    if (stop) stopCapture();
    return !expired && completed.load()!=0;
}

bool snapshot(Snapshot& data)
{
#ifndef HLE_IN_PROCESS
    if (expired && worldTrial::enabled()) worldTrial::tick();
#endif
    if (session->contact.mode == 4 || session->contact.mode == 7) return !expired && survey(data);
    const auto slot = contact::lastPose();
    if (expired || slot >= size(session->samples)) return false;
    const auto& sample = session->samples[slot];
    auto& frame = session->motion.frames[slot];
    const auto& capture = session->contact;
    const auto& pose = capture.poses[slot];
    data.slot = slot;
    data.phase = sample.phase;
    data.step = frame.step;
    data.manual = capture.mode >= 2;
    data.smoke = capture.mode == 3;
    if (data.manual) {
        if (!survey(data)) return false;
        data.tuningGraph = frame.graph;
    }
    data.baseWalk = capture.baseWalk;
    data.baseRun = capture.baseRun;
    data.walk = pose.walk;
    data.run = pose.run;
    data.request = pose.request;
    data.goal = sample.goal;
    data.direction = sample.direction;
    data.sampled = sample.baseline;
    data.effective = sample.effective;
    data.enabled = sample.gate != 0;
    data.forward = sample.state == 0 && (sample.direction == 0 || (sample.direction > session->edit.previous && sample.direction < 1));
    copy_n(session->edit.points + 2, 3, data.segment);
    data.editedX = data.manual ? session->appliedX[slot] : session->edit.newX;
    data.generated = frame.ladder == 2 && atomic_ref(frame.output.ready).load() &&
                     !strcmp(frame.clips[0].name, "MT_WalkForwardSlow") && !strcmp(frame.clips[1].name, "MT_WalkForward");
    data.drift = -1;
    if (!data.generated) return true;
    data.weight = frame.output.weight;
    data.localTime = frame.clips[1].localTime;
    data.key = capture.key;
    const auto prev = contact::previousPose(slot);
    if (prev >= size(session->samples)) return true;
    const auto& prior = session->motion.frames[prev];
    if (prior.ladder != 2 || strcmp(prior.clips[1].name, frame.clips[1].name) ||
        prior.clips[1].binding != frame.clips[1].binding || !(frame.timestep > 0 && frame.timestep < 0.1f)) return true;
    auto advance = data.localTime - prior.clips[1].localTime;
    if (advance < 0) advance += capture.duration;
    if (!(advance > 0 && advance < capture.duration / 2)) return true;
    data.moving = true;
    data.clipRate = advance / frame.timestep;
    data.authoredSpeed = data.clipRate * capture.distance / capture.duration;
    data.worldSpeed = hypotf(frame.position[0] - prior.position[0], frame.position[1] - prior.position[1]) / frame.timestep;
    stance(data);
    return true;
}

void submit(const Controls& controls)
{
    if (controls.editedX > session->edit.points[2].x && controls.editedX < session->edit.points[4].x)
        revision.store({controls.editedX, controls.preview && !controls.finish ? 1u : revision.load().phase ? 2u : 0u});
    contact::control(controls.forward, controls.finish);
}

void drawn()
{
    const auto draw = atomic_ref(session->contact.draws).fetch_add(1);
    if (standalone) {
        if (animation::editor.trial==reload::trial) reload::receive();
        if (animation::editor.trial==graphtrace::trial) graphtrace::updatePreview();
        // Keep the draft, graph tokens, file exchange and published previews.
        // Only recent measurements refer to these slots. Never wait for jobs.
        auto& s=*session;
        auto full=[](uint32_t& n,const auto& slots) {
            return atomic_ref(n).load()>=size(slots)*3/4;
        };
        if ((full(s.reserved,s.samples) || full(s.contact.events,s.contact.tags) ||
             full(s.limits.count,s.limits.reads) || full(s.animation.count,s.animation.samples) ||
             full(s.reload.count,s.reload.samples) ||
             (animation::editor.trial==graphtrace::trial && full(s.debug.count,s.debug.signals))) &&
            desktop::CaptureGate::tryRotate()) {
            motion::clearHistory();
            if (animation::editor.trial==graphtrace::trial) graphtrace::clearHistory();
            reload::clearHistory();
            auto clear=[](auto& data, uint32_t count) {
                memset(data,0,min<size_t>(count,size(data))*sizeof(data[0]));
            };
            clear(s.samples,s.reserved);
            clear(s.motion.frames,s.reserved);
            if (s.contact.key==2435) {
                clear(s.contact.poses,s.reserved);
                clear(s.supports.frames,s.reserved);
            }
            clear(s.applied,s.reserved);
            clear(s.revisions,s.reserved);
            if (animation::editor.capture) clear(s.animation.live,s.reserved);
            clear(s.contact.tags,s.contact.events);
            clear(s.limits.reads,s.limits.count);
            clear(s.animation.samples,s.animation.count);
            clear(s.reload.samples,s.reload.count);
            s.reserved=s.contact.events=s.limits.count=s.animation.count=0;
            s.reload.count=s.reload.presented=0;
            desktop::CaptureGate::endRotation();
        }
        return;
    }
    if (animation::editor.trial==graphtrace::trial) {
        const bool courseTest=graphtrace::isCourse(session->debug.smoke);
        if (!courseTest && session->debug.smoke!=graphtrace::liveGraph && draw==12)
            SKSE::GetTaskInterface()->AddTask(stageIdlePair);
#ifndef HLE_IN_PROCESS
        if (session->debug.smoke==graphtrace::streamGraph) {
            auto& box=session->reload;
            const auto serial=atomic_ref(box.sequence).load(memory_order_acquire);
            static uint32_t scheduled;
            if (serial==scheduled || serial!=scheduled+1 || atomic_ref(box.consumed).load()!=scheduled) return;
            graphtrace::Input input;
            memcpy(&input,box.bytes,sizeof(input));
            scheduled=serial;
            SKSE::GetTaskInterface()->AddTask([serial,input] {
                if (expired || atomic_ref(session->contact.done).load()) return;
                auto ref=course[0].get();
                auto actor=ref && firstWord(ref.get())==actorTable ? static_cast<RE::Actor*>(ref.get()) : nullptr;
                graphtrace::dispatchInput(actor,serial,input);
                atomic_ref(session->reload.consumed).store(serial,memory_order_release);
            });
            return;
        }
        if (session->debug.smoke==graphtrace::liveGraph) {
            graphtrace::liveUpdate(session->roster[1].form);
            return;
        }
#endif
        if (session->debug.smoke>=graphtrace::stageGraph) {
#ifndef HLE_IN_PROCESS
            if (worldTrial::enabled()) {
                if (session->debug.smoke==graphtrace::crossSave && draw==179)
                    SKSE::GetTaskInterface()->AddTask([]{ worldTrial::run(179); });
                if (draw==315 || draw==480) SKSE::GetTaskInterface()->AddTask([draw]{ worldTrial::run(draw); });
                if (draw>=480) return;
            }
#endif
            const bool swap=session->debug.smoke>=graphtrace::swapGraph;
            // Idle head/tail blends can straddle the requested draw. Give
            // each request a bounded window to reach a quiet update.
            const auto restore=graphtrace::longTrial(session->debug.smoke) ? graphtrace::courseRestore : graphtrace::restoreAt;
            const auto start=draw>=restore ? restore :
                             draw>=graphtrace::installAt ? graphtrace::installAt : graphtrace::discardAt;
            if ((swap || start==graphtrace::discardAt) && draw>=start && draw<=start+graphtrace::idleWindow) {
                SKSE::GetTaskInterface()->AddTask([start] {
                    const auto ref=course[0].get();
                    if (expired || atomic_ref(session->contact.done).load() || !ref || firstWord(ref.get())!=actorTable ||
                        ref->GetFormID()!=session->roster[0].form || ref->GetFormID()>>24!=0xff) return;
                    graphtrace::rebuild(*static_cast<RE::Actor*>(ref.get()),start);
                });
            }
            if (courseTest) {
                const unsigned second=session->debug.smoke==graphtrace::brakeGraph ? 475 : 410;
                if (draw==160 || draw==320 || draw==400 || draw==second || draw==500 || draw==640 || draw==780 || draw==1040)
                    SKSE::GetTaskInterface()->AddTask([draw] { graphCourse(draw); });
                return;
            }
#ifndef HLE_IN_PROCESS
            if (session->debug.smoke==graphtrace::mountGraph) {
                if (draw==340 || draw==380 || draw==560 || draw==620 || draw==680 || draw==900)
                    SKSE::GetTaskInterface()->AddTask([draw] {
                        if (expired || atomic_ref(session->contact.done).load()) return;
                        const auto ref=course[0].get();
                        const auto player=*reinterpret_cast<RE::Actor**>(address(403521));
                        if (player && firstWord(player)==playerTable && ref && firstWord(ref.get())==actorTable &&
                            ref->GetFormID()==session->roster[0].form && ref->GetFormID()>>24==0xff &&
                            player->GetParentCell()==ref->GetParentCell())
                            graphtrace::activateMount(*static_cast<RE::Actor*>(ref.get()),*player,draw);
                    });
                return;
            }
#endif
            const unsigned attack=swap ? 340 : 290;
            if (session->debug.smoke==graphtrace::cameraGraph && (draw==350 || draw==396))
                SKSE::GetTaskInterface()->AddTask([draw] {
                    if (expired || atomic_ref(session->contact.done).load()) return;
                    auto camera=RE::PlayerCamera::GetSingleton();
                    if (!camera || firstWord(camera)!=address(214859)) return;
                    if (draw==350) camera->ForceFirstPerson();
                    else camera->ForceThirdPerson();
                });
            if (draw==attack || draw==attack+30 || (swap && (draw==570 || draw==600)))
                animation::replay(session->roster[draw==attack+30 || draw==600].form,
                    swap && draw==attack && session->debug.smoke!=graphtrace::blendGraph ?
                        "IdleChairSitting" : "attackStart_Attack2");
        }
        if (session->debug.smoke==graphtrace::privateEdge) {
            if (draw==78 || draw==320) animation::replay(session->roster[1].form,"attackStart_Attack2");
            return; // Subject uses the same panel request as an interactive preview.
        }
        if (session->debug.smoke==graphtrace::lifetime) {
            if (draw==180 || draw==216 || draw==236)
                SKSE::GetTaskInterface()->AddTask([draw] { cycleHorse(draw); });
            if (draw==290 || draw==320)
                animation::replay(session->roster[draw==320].form,"attackStart_Attack2");
        }
        const bool bear=session->debug.smoke==2;
        const unsigned first=bear ? 8 : 48, second=bear ? 11 : 78;
        if (session->debug.smoke && (draw==first || draw==second))
            animation::replay(session->roster[draw==second].form,
                session->debug.smoke==graphtrace::transitionFixture && draw==first ? "HLE_Attack2" : "attackStart_Attack2");
        return;
    }
    if (animation::editor.trial==reload::trial) {
        if (draw==12) SKSE::GetTaskInterface()->AddTask(stageIdlePair);
        reload::automate(session->roster[1].form);
        return reload::receive();
    }
    if (sets::enabled() && draw%30 == 5) SKSE::GetTaskInterface()->AddTask([] {
        if (expired || !sets::enabled()) return;
        for (unsigned i=0; i<(session->sets.smoke ? 4u : 2u); ++i) {
            const auto ref = course[i].get();
            if (ref && firstWord(ref.get()) == actorTable && ref->GetFormID() == session->roster[i].form)
                sets::inspect(static_cast<RE::Actor*>(ref.get()));
        }
    });
    if (paced() && draw == 150)
        SKSE::GetTaskInterface()->AddTask(startCourse);
    if (animating() && animation::editor.trial == animation::combatTrial) {
        // Let the combat tree choose the event. Never replay a clip in this trial.
        const unsigned first = draw==70 ? 0u : 2u;
        if (!first || (session->sets.smoke && draw==150)) SKSE::GetTaskInterface()->AddTask([first] {
            if (expired || atomic_ref(session->contact.done).load()) return;
            auto ref = course[first].get();
            auto target = course[first+1].get();
            if (!ref || firstWord(ref.get()) != actorTable || ref->GetFormID() != session->roster[first].form ||
                !target || firstWord(target.get()) != actorTable || target->GetFormID() != session->roster[first+1].form ||
                ref->GetParentCell() != target->GetParentCell()) return;
            auto actor = static_cast<RE::Actor*>(ref.get());
            auto prey = static_cast<RE::Actor*>(target.get());
            if (!actor->GetActorRuntimeData().currentProcess || !prey->GetActorRuntimeData().currentProcess) return;
            auto values = actor->AsActorValueOwner();
            if (!values || firstWord(values) != address(207896)) return;
            values->SetBaseActorValue(RE::ActorValue::kConfidence, 4.f);
            values->SetBaseActorValue(RE::ActorValue::kAggression, 3.f);
            if (values->GetActorValue(RE::ActorValue::kConfidence) == 4.f &&
                values->GetActorValue(RE::ActorValue::kAggression) == 3.f) actor->StartCombat(prey);
        });
        return;
    }
    if (animating() && animation::editor.trial >= 5) {
        // A bear already entering LayDown can ignore an attack. Retry only
        // if its movement agent never read the requested clip.
        if (draw != 5 && draw != 90 && draw != 225 && draw != 370) return;
        auto& m = session->animation;
        const auto n = min<uint32_t>(atomic_ref(m.count).load(), size(m.samples));
        for (unsigned i=0; i<2; ++i) {
            const auto form = session->roster[i].form;
            const char* clip = i ? "AttackLeft1[Mirrored]" : "AttackLeft1";
            if (none_of(m.samples,m.samples+n,[&](auto& d) {
                return atomic_ref(d.ready).load() && d.actor == form && !strcmp(animation::editor.clips[d.clip].name,clip);
            })) animation::replay(form,draw == 90 ? "idleLayExit" :
                                      i ? "attackStart_AttackRight1" : "attackStart_AttackLeft1");
        }
    } else if (animating() && animation::editor.trial && (draw == 70 || (draw == 400 && animation::editor.trial == 1)))
        for (unsigned i = 0; i < 2; ++i)
            animation::replay(session->roster[i].form, "attackStart_Attack2");
}

void finishSurvey()
{
    sets::finish();
    animation::disable();
    atomic_ref(session->contact.done).store(1);
    atomic_ref(session->motion.request).store(2);
}
}

SKSE_PLUGIN_LOAD(const SKSE::LoadInterface* skse)
{
    if (skse->RuntimeVersion() != SKSE::RUNTIME_SSE_1_7_104) return false;
    session = openSession();
    if (!session) return false;
    SKSE::Init(skse, {.log = false, .trampoline = animating() || desktop::bundled(), .trampolineSize = 256});
    const auto messages = SKSE::GetMessagingInterface();
    if (messages && messages->RegisterListener(onMessage)) return true;
    if (standalone) desktop::releaseSession();
    else REX::W32::UnmapViewOfFile(session);
    return false;
}
