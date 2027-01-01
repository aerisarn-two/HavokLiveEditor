#include <SKSE/Impl/PCH.h>
#include <SKSE/Trampoline.h>
#include <SKSE/API.h>
#include <RE/A/Actor.h>
#include <RE/T/TESIdleForm.h>
#include <RE/B/BShkbAnimationGraph.h>
#include <RE/B/BSAnimationGraphManager.h>
#include <RE/B/BSAnimationGraphChannel.h>
#include <RE/B/BSSynchronizedClipGenerator.h>
#include <RE/H/hkbBehaviorGraph.h>
#include <RE/H/hkbBehaviorGraphData.h>
#include <RE/H/hkbClipGenerator.h>
#include <RE/H/hkbStateMachine.h>
#include <RE/H/hkbGeneratorOutput.h>
#include <fstream>
#include <future>
#include <imgui.h>
#include "animation.h"
#include "graph.h"
#include "motion.h"
#include "contact.h"
#include "desktop.h"
#include "idle.h"
#include "capture_gate.h"

namespace graphtrace {
namespace {
    using namespace std;
    using Graph = RE::hkbBehaviorGraph;
    using Wrapper = RE::BShkbAnimationGraph;
    using Manager = RE::BSTSmartPointer<RE::BSAnimationGraphManager>;
    using Build = bool (*)(Wrapper*,const char*,bool);
    Build build;
    struct Stage {
        Wrapper* old;
        const char* path;
        unsigned expected;
        bool reject,validated;
        bool mismatch{};
    };
    thread_local Stage* staging;
    using Machine = RE::hkbStateMachine;
    using Context = const RE::hkbContext*;
    using Output = RE::hkbGeneratorOutput;
    using Handle = void (*)(Machine*,Context,const void*);
    using Test = bool (*)(const void*,Context);
    using Generate = void (*)(RE::hkbNode*,Context,const Output**,Output*,float);
    using Curve = float (*)(int,float);
    using Deactivate = void (*)(Graph*,Context);
    // 59386 builds a temporary list; 59382 consumes two local edge references per choice.
    struct EdgeRef { int16_t state,index,machine; };
    struct Choice { EdgeRef transition,effect; int target; };
    static_assert(sizeof(Choice)==16);
    using Choices = RE::hkArray<Choice>;
    using Apply = void (*)(Machine*,Context,Choices*,int,bool,bool);
    Apply apply;
    struct Request { uint32_t serial,graph,clone,expires; int destination; };
    atomic<shared_ptr<const Request>> request;
    thread_local const Request* dispatch;
    atomic_uint32_t attackOneGraph;
    unsigned attackOne=UINT32_MAX;
    Deactivate deactivate;
    Handle handle;
    Test test;
    Generate generate;
    Curve curve;
    uintptr_t graphTable, wrapperTable, pairedTable, sceneTable;
    uintptr_t tables[7];
    Capture* capture;
    uint32_t* draws;
    atomic_bool enabled;
    atomic_uint32_t subject;
    struct StreamGate { uint32_t graph, expires; bool step; };
    atomic<shared_ptr<const StreamGate>> streamGate;
    bool clockAvailable;
    bool installed;
    unsigned history;
    // The worker owns temporary loose files until the task returns the
    // mailbox. Only the main thread touches the live graph manager.
    enum class Preview { idle, waiting, playing, restored, rejected, timeout, lost, failed };
    atomic<Preview> preview;
    enum Evidence : unsigned { entered=1, played=2, hit=4, marker=8, returned=16, duplicate=32 };
    atomic_uint evidence;
    atomic_bool queued;
    // Equality cookie only. Never dereference a remembered pointer. The
    // deactivation hook invalidates it even when a load has closed admission.
    atomic_uintptr_t privateClone;
    atomic_bool recovering;
    atomic_bool recoveryFailed;
    uint32_t previewGraph, previewStart, privateNodes;
    size_t stockSources;
    atomic_bool cancelStop;
    struct Gate {
        uint32_t graph, clip, expires;
        bool step;
    };
    atomic<shared_ptr<const Gate>> gate;

    struct File {
        string path,root;
        vector<string> events,vars;
        vector<int> types;
        unordered_map<int,unsigned> offsets;
    };
    struct Source {
        unsigned file;
        int offset;
        string name,type,detail;
        vector<pair<int,string>> states;
    };
    vector<File> files(1);
    vector<Source> sources(1);
    // Sandbox-only. Append a fresh owner for each revision; recorded source
    // indices and old generations must remain valid until the trace closes.
    struct Live {
        string project,rest,input,path;
        unordered_map<string,int> locals;
        unsigned rounds{},span{},revision{},next{},deadline{},generation{},peerGeneration{};
        int binding=-1;
        bool sync{},byState{},exercising{};
        using Pose=vector<tuple<unsigned,string,int>>;
        Pose quiet;
        enum Phase { baseline, waiting, discard, install, play, restore, replay, done, failed };
        atomic<Phase> phase{baseline};
    } live;
    atomic_uintptr_t addresses[16384];

    template<class T> T field(const void* p,size_t offset=0)
    {
        T t;
        memcpy(&t,static_cast<const byte*>(p)+offset,sizeof(t));
        return t;
    }

    bool load(const char* manifest="hle-graph.bin",vector<File>& index=files,vector<Source>& nodes=sources)
    {
        ifstream input(desktop::file(manifest),ios::binary);
        auto number = [&] {
            int n=0;
            input.read(reinterpret_cast<char*>(&n),4);
            return n;
        };
        auto count = [&] {
            int n=number();
            if (n<0 || n>16384) { input.setstate(ios::failbit); return 0; }
            return n;
        };
        auto text = [&] {
            string s(count(),'\0');
            input.read(s.data(),s.size());
            return s;
        };
        const auto n=count();
        if (!n || n>128) return false;
        for (int i=0;i<n;++i) {
            auto& f=index.emplace_back();
            f.path=text();
            f.root=text();
            for (int j=count();j>0;--j) f.events.push_back(text());
            for (int j=count();j>0;--j) {
                f.vars.push_back(text());
                f.types.push_back(number());
            }
            for (int j=count();j>0;--j) {
                const int offset=number(),delta=number();
                if (!f.offsets.emplace(delta,unsigned(nodes.size())).second) return false;
                auto& s=nodes.emplace_back();
                s.file=unsigned(index.size()-1);
                s.offset=offset;
                s.name=text();
                s.type=text();
                s.detail=text();
                for (int k=count();k>0;--k) {
                    int id=number();
                    s.states.emplace_back(id,text());
                }
            }
            if (!input || f.path.empty() || f.root.empty()) return false;
        }
        return input.peek()==EOF;
    }

    // Each private DB is linked independently. Preserve the baseline as an
    // ordered subsequence; only explicitly declared scalar locals can intervene.
    bool liveVariables(const File& file)
    {
        const auto& base=files[1];
        if (file.vars.size()>256 || file.vars.size()!=file.types.size()) return false;
        size_t j=0;
        for (size_t i=0;i<file.vars.size();++i) {
            const auto& name=file.vars[i];
            if (j<base.vars.size() && name==base.vars[j]) {
                if (file.types[i]!=base.types[j++]) return false;
            } else {
                auto it=live.locals.find(name);
                if (it==live.locals.end() || file.types[i]!=it->second || ranges::count(file.vars,name)!=1)
                    return false;
            }
        }
        return j==base.vars.size();
    }

    bool liveLayout(const File& file,const vector<Source>& nodes)
    {
        if (file.offsets.size()<2 || file.events!=files[1].events || !liveVariables(file)) return false;
        unsigned quiet=0;
        for (auto& [delta,id]:file.offsets) {
            const auto& node=nodes[id];
            if (node.type=="hkbBehaviorReferenceGenerator") return false;
            if (node.name==live.rest && node.type==(live.byState ? "hkbStateMachine" : "hkbClipGenerator")) {
                if (live.byState && ranges::count_if(node.states,[](auto& s){return s.first==live.binding;})!=1)
                    return false;
                ++quiet;
            }
        }
        return quiet==1;
    }

    bool liveConfig()
    {
        ifstream input("hle-live.txt");
        if (files.size()!=2 || !getline(input,live.project) || !getline(input,live.rest) ||
            !getline(input,live.input) || !(input>>live.binding>>live.rounds>>live.span>>live.byState)) return false;
        auto& f=files[1];
        string name;
        while (input>>name) {
            int type;
            if (!(input>>type) || (type!=0 && type!=4) || name.size()>63 || live.locals.size()>=32 ||
                ranges::any_of(f.vars,[&](auto& v){ return !_stricmp(v.c_str(),name.c_str()); }) ||
                !live.locals.emplace(name,type).second) return false;
        }
        if (!input.eof()) return false;
        live.sync=ranges::find(f.vars,"bIsSynced")!=f.vars.end();
        return live.project.starts_with("actors\\") && live.project.ends_with(".hkx") &&
            live.project.find_first_of(":/")==string::npos && live.project.find("..")==string::npos &&
            live.project.size()<180 && !live.rest.empty() && live.binding>=0 && live.rounds>=1 && live.rounds<=6 &&
            live.span>=60 && live.span<=400 && ranges::count(f.events,live.input)==1 &&
            ranges::count(f.vars,"Speed")==1 && liveLayout(f,sources);
    }

    unsigned token(const void* p)
    {
        if (!p) return 0;
        const auto key=reinterpret_cast<uintptr_t>(p);
        for (unsigned j=0;j<size(addresses);++j) {
            const auto i=((key>>4)+j)%size(addresses);
            uintptr_t empty=0;
            if (addresses[i].compare_exchange_strong(empty,key) || empty==key) return unsigned(i+1);
        }
        atomic_ref(capture->dropped).fetch_add(1);
        return 0;
    }

    unsigned owner(const Graph* graph)
    {
        if (!graph || field<uintptr_t>(graph)!=graphTable || !graph->rootGenerator || !graph->data ||
            !graph->data->stringData) return 0;
        auto name=graph->rootGenerator->name.data();
        if (!name) return 0;
        auto strings=graph->data->stringData.get();
        unsigned result=0;
        for (unsigned i=1;i<files.size();++i) {
            const auto& file=files[i];
            // Linking referenced graphs can append symbols to the root tables.
            if (file.root!=name || strings->eventNames.size()<0 || strings->variableNames.size()<0 ||
                file.events.size()>strings->eventNames.size() || file.vars.size()>strings->variableNames.size()) continue;
            if (result) return 0;
            result=i;
        }
        return result;
    }

    unsigned actor(Context c)
    {
        if (!enabled || !c || !c->character) return 0;
        auto g=c->character->behaviorGraph.get();
        if (!g) return 0;
        auto w=reinterpret_cast<const RE::BShkbAnimationGraph*>(g->userData);
        if (!w || field<uintptr_t>(w)!=wrapperTable || !w->holder || w->behaviorGraph!=g ||
            &w->characterInstance!=c->character || !w->projectName.c_str() ||
            strcmp(w->projectName.c_str(),animation::editor.project)) return 0;
        return w->holder->GetFormID();
    }

    uint32_t stamp() { return atomic_ref(capture->clock).fetch_add(1)+1; }
    uint32_t drawID() { return atomic_ref(*draws).load(); }

    void post(Signal& s,const char* name)
    {
        const auto i=atomic_ref(capture->count).fetch_add(1);
        if (i>=size(capture->signals)) {
            atomic_ref(capture->dropped).fetch_add(1);
            return;
        }
        if (name) strncpy_s(s.name,name,_TRUNCATE);
        auto& dst=capture->signals[i];
        memcpy(&dst.actor,&s.actor,sizeof(Signal)-4);
        atomic_ref(dst.ready).store(stamp(),memory_order_release);
    }

    using ChooseIdle=RE::TESIdleForm* (*)(RE::TESIdleForm*,RE::TESObjectREFR* const*,void*);
    ChooseIdle chooseIdle;
    using CheckIdle=bool (*)(RE::TESCondition*,RE::TESObjectREFR* const*);
    CheckIdle checkIdle;
    thread_local RE::TESObjectREFR* const* selecting;

    bool onCheckIdle(RE::TESCondition* conditions,RE::TESObjectREFR* const* context)
    {
        const bool ok=checkIdle(conditions,context);
        // Only record the recursive tests inside our admitted selector call.
        if (selecting && selecting==context) {
            auto record=reinterpret_cast<RE::TESIdleForm*>(reinterpret_cast<uintptr_t>(conditions)-
                                                           offsetof(RE::TESIdleForm,conditions));
            Signal s{0,context[0]->GetFormID(),drawID(),idleCheck,0,0,int(record->GetFormID()),0,int(ok)};
            post(s,record->formEditorID.c_str());
        }
        return ok;
    }

    // 24602+BF passes a condition context (29871: subject +0, target +8).
    // The returned record is a selection, independent of graph dispatch.
    RE::TESIdleForm* onChooseIdle(RE::TESIdleForm* root,RE::TESObjectREFR* const* context,void* exclusions)
    {
        desktop::CaptureGate admission;
        const bool trace=admission && enabled && root && context && context[0] && context[0]->GetFormID()==subject;
        auto outer=exchange(selecting,trace && desktop::state()->mode==desktop::idles ? context : nullptr);
        auto result=chooseIdle(root,context,exclusions);
        selecting=outer;
        if (trace) {
            Signal s{0,context[0]->GetFormID(),drawID(),idleChoice,0,0,
                     int(root->GetFormID()),context[1] ? int(context[1]->GetFormID()) : 0,
                     result ? int(result->GetFormID()) : 0};
            post(s,result ? result->animEventName.c_str() : nullptr);
        }
        return result;
    }

    void onDeactivate(Graph* graph,Context c)
    {
        auto cookie=reinterpret_cast<uintptr_t>(graph);
        privateClone.compare_exchange_strong(cookie,0);
        desktop::CaptureGate admission;
        if (admission && enabled) {
            const auto id=motion::retire(graph);
            if (const auto form=contact::retire(id)) {
                if (form==subject) resume();
                Signal s{0,form,drawID(),retirement,0,0,int(id)};
                post(s,"Deactivate");
            }
        }
        deactivate(graph,c);
    }

    bool validate(Wrapper* wrapper,const Stage& stage)
    {
        const auto old=stage.old;
        const auto g=wrapper->behaviorGraph, previous=old->behaviorGraph;
        const auto count=[](unsigned file) {
            if (capture->smoke==liveGraph) return int(files[file].offsets.size())-1; // exclude hkbBehaviorGraph
            if (desktop::bundled() && file==2) return int(privateNodes);
            if (file==2 && capture->smoke==referenceGraph) return 182;
            return capture->smoke==branchGraph && file==2 ? 179 : 177;
        };
        if (!g || g==previous || owner(g)!=stage.expected || g->isActive ||
            wrapper->characterInstance.behaviorGraph.get()!=g || !wrapper->projectDBData ||
            wrapper->projectDBData==old->projectDBData || field<int>(wrapper->projectDBData,0x168)!=4 ||
            g->rootGenerator.get()==previous->rootGenerator.get() || g->data.get()==previous->data.get() ||
            g->numStaticNodes!=count(stage.expected) || previous->numStaticNodes!=count(owner(previous))) return false;
        for (auto offset:{0xb8,0xc8})
            if (!field<uintptr_t>(g,offset) || field<uintptr_t>(g,offset)==field<uintptr_t>(previous,offset)) return false;
        const auto& file=files[stage.expected];
        auto strings=g->data->stringData.get();
        auto matches=[](const auto& live,const auto& names) {
            if (live.size()!=names.size() || !live.data()) return false;
            for (int i=0;i<live.size();++i)
                if (!live[i].data() || names[i]!=live[i].data()) return false;
            return true;
        };
        const auto data=g->data.get(), prior=previous->data.get();
        const auto& outgoing=capture->smoke==liveGraph ? files[owner(previous)] : file;
        if (!matches(strings->eventNames,file.events) || !matches(strings->variableNames,file.vars) ||
            !matches(prior->stringData->eventNames,file.events) || !matches(prior->stringData->variableNames,outgoing.vars) ||
            data->variableInfos.size()!=file.types.size() || prior->variableInfos.size()!=outgoing.types.size() ||
            data->eventInfos.size()!=file.events.size() || prior->eventInfos.size()!=file.events.size() ||
            data->characterPropertyInfos.size()!=prior->characterPropertyInfos.size() ||
            strings->characterPropertyNames.size()!=data->characterPropertyInfos.size() ||
            prior->stringData->characterPropertyNames.size()!=data->characterPropertyInfos.size()) return false;
        auto validTypes=[](const auto* d,const File& f) {
            for (int i=0;i<d->variableInfos.size();++i) {
                const auto& v=d->variableInfos[i];
                if (v.m_type.get()!=f.types[i]) return false;
                if (live.locals.contains(f.vars[i]) && (v.m_role.m_role.get() || v.m_role.m_flags.get()))
                    return false;
            }
            return true;
        };
        if (!validTypes(data,file) || !validTypes(prior,outgoing)) return false;
        // Same indices on the normal path. In the opt-in lab check metadata by
        // name on both install and rollback. Never transfer words or quad slots.
        for (int i=0;i<data->variableInfos.size();++i) {
            if (live.locals.contains(file.vars[i])) continue;
            const auto j=live.locals.empty() ? i : int(ranges::find(outgoing.vars,file.vars[i])-outgoing.vars.begin());
            if (j>=prior->variableInfos.size() || memcmp(&data->variableInfos[i],&prior->variableInfos[j],5))
                return false;
        }
        for (int i=0;i<data->eventInfos.size();++i)
            if (data->eventInfos[i].m_flags.get()!=prior->eventInfos[i].m_flags.get()) return false;
        for (int i=0;i<data->characterPropertyInfos.size();++i) {
            const auto a=strings->characterPropertyNames[i].data(), b=prior->stringData->characterPropertyNames[i].data();
            if (!a || !b || strcmp(a,b) || memcmp(&data->characterPropertyInfos[i],&prior->characterPropertyInfos[i],5))
                return false;
        }
        return true;
    }

    // The test allows just one authored real. Never copy a value set, a
    // channel, an output flag or a reference across graph generations.
    bool transferBlend(Stage& stage,Wrapper* dest)
    {
        constexpr int real=RE::hkbVariableInfo::VARIABLE_TYPE_REAL;
        const RE::BSFixedString name("blendFast");
        auto source=stage.old;
        const auto& file=files[1];
        auto it=ranges::find(file.vars,"blendFast");
        if (it==file.vars.end() || ranges::count(file.vars,"blendFast")!=1) return false;
        int i=int(it-file.vars.begin());
        const auto& info=source->behaviorGraph->data->variableInfos[i];
        if (info.m_type.get()!=real || info.m_role.m_flags.get() || file.types[i]!=real) return false;
        auto read=[&](Wrapper* w,float& out) {
            if (!w->GetGraphVariableFloat(name,out) || !isfinite(out) || !w->behaviorGraph->variableValueSet) return false;
            auto& words=w->behaviorGraph->variableValueSet->m_wordVariableValues;
            return words.data() && i<words.size() && field<float>(&words[i])==out;
        };
        float current,initial;
        if (!read(source,current) || !read(dest,initial) || initial!=.1f) return false;
        // The rejected request deliberately declares INT32 for a REAL.
        const int requested=stage.reject ? RE::hkbVariableInfo::VARIABLE_TYPE_INT32 : real;
        stage.mismatch=requested!=dest->behaviorGraph->data->variableInfos[i].m_type.get();
        Signal s{0,subject,drawID(),migration,stage.expected,token(dest),i,requested,real,current,initial};
        if (stage.mismatch) {
            post(s,"Rejected type: blendFast");
            return false;
        }
        if (current!=.2f || !dest->SetGraphVariableFloat(name,current) || !read(dest,s.weight) || s.weight!=current)
            return false;
        post(s,"Migrated blendFast");
        return true;
    }

    // Called only at 32893's wrapper-build site. A false result lets Skyrim
    // release the temporary wrapper before it creates or attaches a manager.
    bool onBuild(Wrapper* wrapper,const char* path,bool lazy)
    {
        auto stage=staging;
        if (!stage || path!=stage->path) return build(wrapper,path,lazy);
        staging=nullptr;
        const auto old=stage->old;
        if (!wrapper || wrapper->holder!=old->holder || field<uintptr_t>(wrapper)!=wrapperTable ||
            !build(wrapper,path,lazy)) return false;
        stage->validated=validate(wrapper,*stage);
        const bool migrate=transfersBlend(capture->smoke) && stage->expected==2;
        if (!stage->validated || (migrate && !transferBlend(*stage,wrapper)) || stage->reject) {
            // Deactivate assumes an active node list. Drop both pre-activation
            // references as in 63585's failure tail, before wrapper destruction.
            if (auto g=wrapper->behaviorGraph; g && !g->isActive) {
                auto assign=reinterpret_cast<void (*)(RE::hkbCharacter*,Graph*)>(REL::ID(58464).address());
                assign(&wrapper->characterInstance,nullptr);
                auto release=reinterpret_cast<void (*)(Graph*)>(REL::ID(57011).address());
                release(exchange(wrapper->behaviorGraph,nullptr));
            }
            return false;
        }
        // Keep gameplay cache lookups on the original project after linking.
        wrapper->projectName=old->projectName;
        return true;
    }

    // This bounded preview borrows the other unconditional FastReset edge.
    // No writes to the shared machine, state array, symbol maps or caller's list.
    bool compatible(Machine* m,const Choices* list,int destination)
    {
        if (destination!=0 || !m->isActive || m->currentStateID || m->activeTransitions.size() ||
            m->delayedTransitions.size() || m->states.size()!=9 || !m->states.data() || !m->states[0] ||
            !list || list->size()!=1 || !list->data()) return false;
        const auto& choice=list->front();
        for (auto ref:{choice.transition,choice.effect})
            if (ref.state!=0 || ref.index!=4 || ref.machine!=-1) return false;
        if (choice.target!=21) return false;
        auto table=field<const void*>(m->states[0],0x50);
        if (!table || field<int>(table,0x18)!=6) return false;
        auto first=field<const byte*>(table,0x10);
        if (!first) return false;
        auto second=first+4*0x48;
        return field<int>(first,0x30)==41 && field<int>(second,0x30)==129 &&
               field<int>(first,0x34)==21 && field<int>(second,0x34)==21 &&
               field<int>(first,0x3c)==0 && field<int>(second,0x3c)==1 &&
               field<int>(first,0x40)==0x21000000 && field<int>(second,0x40)==0x21000000 &&
               field<uintptr_t>(first,0x20) && field<uintptr_t>(first,0x20)==field<uintptr_t>(second,0x20) &&
               !field<uintptr_t>(first,0x28) && !field<uintptr_t>(second,0x28);
    }

    void onApply(Machine* m,Context c,Choices* list,int key,bool a,bool b)
    {
        desktop::CaptureGate admission;
        if (!admission || key!=129 || !enabled) return apply(m,c,list,key,a,b);
        const auto form=actor(c);
        if (!form || form!=subject || !c->behavior || c->behavior!=c->character->behaviorGraph.get() ||
            !m->name.data() || strcmp(m->name.data(),"RootBehavior")) return apply(m,c,list,key,a,b);
        attackOneGraph=0;
        const auto edit=exchange(dispatch,nullptr);
        if (!edit || edit->clone!=token(m) || !motion::matches(edit->graph,c->behavior))
            return apply(m,c,list,key,a,b);
        const auto now=drawID();
        bool ok=now<edit->expires && !a && !b && compatible(m,list,edit->destination);
        Signal s{0,form,now,revision,owner(c->behavior),edit->clone,key,1,ok?0:1};
        post(s,ok?"Private Attack1":"Rejected: stock Attack2");
        if (!ok) return apply(m,c,list,key,a,b);
        Choice copy=list->front();
        copy.transition.index=copy.effect.index=0;
        Choices local{};
        local._data=&copy;
        local._size=1;
        local._capacityAndFlags=int(Choices::kDontDeallocFlag|1);
        attackOneGraph=edit->graph;
        apply(m,c,&local,key,a,b);
    }

    void onEvent(Machine* m,Context c,const void* e)
    {
        desktop::CaptureGate admission;
        if (!admission) return handle(m,c,e);
        auto form=actor(c);
        if (!form || !e) return handle(m,c,e);
        Signal s{0,form,drawID(),event,owner(c->behavior),token(m),field<int>(e),m->currentStateID};
        handle(m,c,e);
        s.after=m->currentStateID;
        const auto& names=files[s.owner].events;
        const char* name=nullptr;
        if (unsigned(s.key)<names.size()) {
            const auto& runtime=c->behavior->data->stringData->eventNames;
            if (runtime.data() && runtime[s.key].data() && names[s.key]==runtime[s.key].data())
                name=names[s.key].c_str();
        }
        if (form==subject && s.owner==2 && preview==Preview::playing && m->name.data() &&
            !strcmp(m->name.data(),"RootBehavior")) {
            if (s.key==132 && s.before==0 && s.after==21) evidence|=entered;
            if (s.key==18 && s.before==21 && s.after==0) evidence|=returned;
        }
        post(s,name);
    }

    bool onTest(const void* expr,Context c)
    {
        const bool ok=test(expr,c);
        desktop::CaptureGate admission;
        if (!admission) return ok;
        if (auto form=actor(c)) {
            Signal s{0,form,drawID(),condition,owner(c->behavior),token(expr),int(ok)};
            post(s,reinterpret_cast<const char*>(field<uintptr_t>(expr,0x10)&~uintptr_t(1)));
        }
        return ok;
    }

    thread_local Signal* generating;
    float onCurve(int kind,float phase)
    {
        const float result=curve(kind,phase);
        if (generating) {
            generating->key=kind;
            generating->phase=phase;
            generating->weight=result;
            post(*generating,nullptr);
        }
        return result;
    }

    void onGenerate(RE::hkbNode* node,Context c,const Output** inputs,Output* out,float offset)
    {
        desktop::CaptureGate admission;
        Signal s{};
        if (admission && !offset && (s.actor=actor(c))) {
            s.kind=blend;
            s.draw=drawID();
            s.owner=owner(c->behavior);
            s.clone=token(node);
            s.before=token(field<const void*>(node,0x60));
            s.after=token(field<const void*>(node,0x68));
        }
        auto outer=exchange(generating,s.actor ? &s : nullptr);
        generate(node,c,inputs,out,offset);
        generating=outer;
    }
}

bool install(Capture& data,uint32_t& counter,bool dormant)
{
    if (data.smoke>streamGraph || data.clock || data.count || data.dropped || (!dormant && !load())) return false;
    if (data.smoke==streamGraph) {
        if (dormant || desktop::bundled()) return false;
    } else if (data.smoke==liveGraph) {
        if (dormant || desktop::bundled() || !liveConfig()) return false;
    } else if (data.smoke>=lifetime && strcmp(animation::editor.project,"HorseProject")) return false;
    capture=&data;
    draws=&counter;
    clockAvailable=!dormant && !strcmp(animation::editor.project,"HorseProject") &&
        (data.smoke==3 || (!data.smoke && ifstream("hle-graph-clock.request").good()));
    graphTable=REL::ID(220287).address();
    wrapperTable=REL::ID(232870).address();
    unsigned k=0;
    for (auto id : {226812,226785,226738,226430,226271,226277}) tables[++k]=REL::ID(id).address();
    handle=reinterpret_cast<Handle>(REL::ID(59336).address());
    test=reinterpret_cast<Test>(REL::ID(59510).address());
    generate=reinterpret_cast<Generate>(REL::ID(59952).address());
    curve=reinterpret_cast<Curve>(REL::ID(58448).address());
    auto site=REL::ID(60076).address()+0x144;
    auto& trampoline=SKSE::GetTrampoline();
    const auto& clips=animation::editor.clips;
    for (unsigned i=0;i<clips.size();++i) {
        if (!strcmp(clips[i].name,"Attack2")) animation::editor.watch=i;
        if (!strcmp(clips[i].name,"Attack1")) attackOne=i;
    }
    const auto choiceSite=REL::ID(59386).address()+0x114;
    const auto buildSite=REL::ID(32893).address()+0x11c;
    if (dormant || (data.smoke>=stageGraph && data.smoke!=streamGraph)) {
        pairedTable=REL::ID(232610).address();
        sceneTable=REL::ID(205145).address();
        if (field<uintptr_t>(reinterpret_cast<void*>(pairedTable),4*8)!=REL::ID(63048).address()) return false;
        build=reinterpret_cast<Build>(REL::ID(63585).address());
        const bool reference=data.smoke==referenceGraph;
        if (!dormant && data.smoke!=liveGraph && (files.size()!=(reference?4:3) || files[1].root!="HorseRootBehavior" || files[2].root!="HLE01RootBehavior" ||
            files[1].events!=files[2].events || files[1].vars!=files[2].vars || files[1].types!=files[2].types)) return false;
        if (trampoline.free_size()<48 || *reinterpret_cast<const uint8_t*>(buildSite)!=0xe8 ||
            buildSite+5+field<int>(reinterpret_cast<void*>(buildSite),1)!=reinterpret_cast<uintptr_t>(build)) return false;
        if (reference) {
            auto names=files[2].events;
            if (names.size()!=141 || names[46]!="cannedTurnStrafeLeft90" || names[0]!="moveStart") return false;
            swap(names[0],names[46]);
            if (files[3].root!="HLE_ProbeMG" || files[3].events!=names || files[3].vars!=files[2].vars ||
                files[3].types!=files[2].types || files[3].offsets.size()!=4) return false;
        }
    }
    if (dormant || data.smoke==privateEdge || (!data.smoke && clockAvailable)) {
        apply=reinterpret_cast<Apply>(REL::ID(59382).address());
        if ((!dormant && (attackOne==UINT32_MAX || files.size()!=2 || files[1].events.size()!=141 ||
            files[1].events[129]!="attackStart_Attack2" || files[1].events[41]!="attackStart_Attack1")) ||
            trampoline.free_size()<32 || *reinterpret_cast<const uint8_t*>(choiceSite)!=0xe8 ||
            choiceSite+5+field<int>(reinterpret_cast<void*>(choiceSite),1)!=reinterpret_cast<uintptr_t>(apply))
            return false;
    }
    if (trampoline.free_size()<16 || *reinterpret_cast<const uint8_t*>(site)!=0xe8 ||
        site+5+field<int>(reinterpret_cast<void*>(site),1)!=reinterpret_cast<uintptr_t>(curve)) return false;
    const Handle h=onEvent;
    const Test t=onTest;
    const Generate g=onGenerate;
    deactivate=reinterpret_cast<Deactivate>(REL::ID(58331).address());
    const Deactivate end=onDeactivate;
    const auto a=tables[1]+6*8,b=REL::ID(226226).address()+3*8,d=tables[3]+23*8;
    if (!REL::safe_write(a,&h,8,&handle,8)) return false;
    if (!REL::safe_write(b,&t,8,&test,8) || !REL::safe_write(d,&g,8,&generate,8) ||
        !REL::safe_write(graphTable+7*8,&end,8,&deactivate,8)) {
        REL::safe_write(d,&generate,8,&g,8);
        REL::safe_write(b,&test,8,&t,8);
        REL::safe_write(a,&handle,8,&h,8);
        return false;
    }
    trampoline.write_call<5>(site,onCurve);
    if (apply) trampoline.write_call<5>(choiceSite,onApply);
    if (build) trampoline.write_call<5>(buildSite,onBuild);
    if (dormant) {
        const auto call=REL::ID(24602).address()+0xbf;
        const auto target=REL::ID(24570).address();
        if (trampoline.free_size()>=16 && field<uint8_t>(reinterpret_cast<void*>(call))==0xe8 &&
            call+5+field<int>(reinterpret_cast<void*>(call),1)==target) {
            chooseIdle=reinterpret_cast<ChooseIdle>(target);
            trampoline.write_call<5>(call,onChooseIdle);
            const auto check=target+0x37;
            const auto evaluate=REL::ID(29889).address();
            if (trampoline.free_size()>=16 && field<uint8_t>(reinterpret_cast<void*>(check))==0xe8 &&
                check+5+field<int>(reinterpret_cast<void*>(check),1)==evaluate) {
                checkIdle=reinterpret_cast<CheckIdle>(evaluate);
                trampoline.write_call<5>(check,onCheckIdle);
            }
        }
    }
    installed=true;
    enabled=!dormant;
    return true;
}

void observeSet(uint32_t form,const char* eventName,int selected)
{
    if (!enabled || form!=subject) return;
    Signal s{0,form,drawID(),setChoice,0,0,selected};
    post(s,eventName);
}

void clearHistory()
{
    if (!capture) return;
    resume();
    ++history;
    // Admission is closed or rotating. A slot not published this epoch
    // must not appear in a different actor's timeline.
    for (auto& f:capture->frames) f.ready=0;
    for (auto& s:capture->signals) s.ready=0;
    capture->clock=capture->count=capture->dropped=0;
}

bool open(uint32_t form)
{
    if (!installed || !form || !desktop::CaptureGate::drained()) return false;
    files.resize(1);
    sources.resize(1);
    for (auto& address:addresses) address=0;
    clearHistory();
    if (!load()) return false;
    stockSources=sources.size();
    preview=recoveryFailed ? Preview::failed : Preview::idle;
    queued=false;
    subject=form;
    attackOneGraph=0;
    attackOne=UINT32_MAX;
    const auto& clips=animation::editor.clips;
    for (unsigned i=0;i<clips.size();++i) {
        if (!strcmp(clips[i].name,"Attack2")) animation::editor.watch=i;
        if (!strcmp(clips[i].name,"Attack1")) attackOne=i;
    }
    clockAvailable=!recoveryFailed && desktop::state()->graph.stock && files.size()==2 &&
        files[1].root=="HorseRootBehavior" && files[1].events.size()==141 &&
        files[1].events[129]=="attackStart_Attack2" && files[1].events[41]=="attackStart_Attack1" &&
        attackOne!=UINT32_MAX && animation::editor.watch!=UINT32_MAX;
    enabled=true;
    return true;
}

void observe(const Graph& graph,uint32_t form,uint32_t slot,uint32_t graphID,uint32_t step)
{
    if (!enabled || slot>=size(capture->frames)) return;
    auto w=reinterpret_cast<const RE::BShkbAnimationGraph*>(graph.userData);
    if (!w || field<uintptr_t>(w)!=wrapperTable || !w->projectName.c_str()) return;
#ifndef HLE_IN_PROCESS
    if (capture->smoke==mountGraph && graph.activeNodes && graph.activeNodes->data() &&
        graph.activeNodes->size()<=1024) {
        for (auto& info:*graph.activeNodes) {
            if (!info.nodeClone || field<uintptr_t>(info.nodeClone)!=pairedTable ||
                !info.nodeTemplate || field<uintptr_t>(info.nodeTemplate)!=pairedTable) continue;
            auto sync=static_cast<RE::BSSynchronizedClipGenerator*>(info.nodeClone);
            auto clip=sync->clipGenerator;
            if (!clip || field<uintptr_t>(clip)!=tables[2]) continue;
            auto scene=sync->synchronizedScene;
            const auto shared=scene && field<uintptr_t>(scene)==sceneTable ? token(scene) : 0u;
            Signal s{0,form,drawID(),paired,owner(&graph),shared,int(graphID),
                     int(sync->synchronizedAnimationBindingIndex),int(clip->animationBindingIndex),
                     clip->localTime,sync->leadCharacter ? 1.f : 0.f};
            post(s,info.nodeTemplate->name.data());
        }
    }
#endif
    if (strcmp(w->projectName.c_str(),animation::editor.project)) return;
    auto& f=capture->frames[slot];
    f.count=f.words=f.omitted=0;
    f.actor=form;
    f.graph=graphID;
    f.step=step;
    f.draw=drawID();
    f.owner=owner(&graph);
#ifndef HLE_IN_PROCESS
    // AF91B9 reads the graph's generator; AF91D1 replaces its current
    // word. Observe it at the same pre-pump boundary as the active list.
    if (capture->smoke==streamGraph && f.owner) {
        static_assert(offsetof(Graph,pseudoRandomGenerator)==0x78);
        if (auto rng=field<const void*>(&graph.pseudoRandomGenerator)) {
            Signal s{0,form,f.draw,randomState,f.owner,graphID,int(step),field<int>(rng),field<int>(rng,4)};
            post(s,"Graph RNG");
        }
    }
#endif
    if (f.owner && graph.variableValueSet) {
        const auto& names=graph.data->stringData->variableNames;
        const auto& words=graph.variableValueSet->m_wordVariableValues;
        if (words.data() && names.data() && words.size()>0) {
            while (f.words<size(f.variables) && f.words<words.size() && f.words<files[f.owner].vars.size()) {
                auto name=names[f.words].data();
                if (!name || files[f.owner].vars[f.words]!=name) break;
                f.variables[f.words]=field<uint32_t>(&words[f.words]);
                ++f.words;
            }
        }
    }
    auto list=graph.activeNodes;
    if (list && list->data() && list->size()>=0 && list->size()<=1024) for (auto& info:*list) {
        auto orig=info.nodeTemplate, clone=info.nodeClone;
        if (!orig || !clone || f.count>=size(f.nodes)) { ++f.omitted; continue; }
        auto& n=f.nodes[f.count++];
        n={};
        n.original=token(orig);
        n.clone=token(clone);
        n.id=orig->id;
        const auto table=field<uintptr_t>(clone);
        for (unsigned i=1;i<size(tables);++i) if (table==tables[i]) n.kind=i;
        if (const auto file=owner(info.behavior)) {
            const auto& index=files[file].offsets;
            const auto delta=reinterpret_cast<intptr_t>(orig)-reinterpret_cast<intptr_t>(info.behavior->data.get());
            if (delta>=INT_MIN && delta<=INT_MAX) {
                auto it=index.find(int(delta));
                if (it!=index.end() && orig->name.data() && sources[it->second].name==orig->name.data()) {
                    n.delta=int(delta);
                    n.source=it->second;
                }
            }
        }
        if (n.kind==1) {
            auto m=static_cast<Machine*>(clone);
            n.value=m->currentStateID;
            n.time=m->timeInState;
        } else if (n.kind==2) {
            auto clip=static_cast<RE::hkbClipGenerator*>(clone);
            n.value=clip->animationBindingIndex;
            n.time=clip->localTime;
        }
    }
    if (f.owner==2 && form==subject && preview==Preview::playing) {
        bool state=false,clip=false;
        for (unsigned i=0;i<f.count;++i) {
            const auto& n=f.nodes[i];
            const auto& node=sources[n.source];
            if (n.kind==1 && node.name=="Attack1Behavior" && n.value==(privateNodes==177 ? 1 : 2)) state=true;
            if (n.kind==2 && node.name=="Attack2" && n.value==1 && node.file==(privateNodes==182 ? 3 : 2)) clip=true;
        }
        if (state && clip) evidence|=played;
    }
    atomic_ref(f.ready).store(stamp(),memory_order_release);
#ifndef HLE_IN_PROCESS
    if (capture->smoke==brakeGraph && f.words==76 && f.draw>=(form==subject ? 320u : 475u)) {
        static atomic_bool probed[2];
        const auto direction=bit_cast<float>(f.variables[45]);
        if (direction>.001f && direction<.999f && !probed[form!=subject].exchange(true)) {
            SKSE::GetTaskInterface()->AddTask([form,step,graphID,direction] {
                if (!enabled) return;
                auto ref=RE::TESForm::LookupByID(form);
                if (!ref || field<uintptr_t>(ref)!=REL::ID(207886).address()) return;
                auto actor=static_cast<RE::Actor*>(ref);
                Manager m;
                if (!actor->GetAnimationGraphManagerImpl(m) || !m) return;
                RE::BSSpinLockGuard lock(m->GetRuntimeData().updateLock);
                if (m->graphs.size()!=1) return;
                auto w=m->graphs[0].get();
                if (!w || w->holder!=actor || !motion::matches(graphID,w->behaviorGraph)) return;
                for (auto& ch:m->boundChannels) {
                    if (!ch || field<uintptr_t>(ch.get())!=REL::ID(207557).address()) continue;
                    float value;
                    if (!actor->GetGraphVariableFloat(ch->channelName,value)) return;
                    Signal s{0,form,drawID(),braking,owner(w->behaviorGraph),graphID,int(step),
                             int(ch->value),bit_cast<int>(value),direction};
                    post(s,ch->channelName.c_str());
                }
            });
        }
    }
#endif
}

void receipt(uint32_t slot,const char* tag)
{
    if (!enabled || preview!=Preview::playing || slot>=size(capture->frames)) return;
    auto& frame=capture->frames[slot];
    if (!atomic_ref(frame.ready).load() || frame.actor!=subject || frame.owner!=2) return;
    const unsigned flag=!_stricmp(tag,"HitFrame") ? hit : !_stricmp(tag,"cannedTurnStrafeLeft90") ? marker : 0;
    if (flag && (evidence.fetch_or(flag)&flag)) evidence|=duplicate;
}

void target(uint32_t form) { subject=form; }

namespace {
    enum Block : unsigned { pairedNode=1, syncedFlag=2, mountedActor=4, blending=8, busy=16, invalid=32 };

    // Called under the manager update lock. PairEnd can precede the
    // synchronized generator's deactivation, and mounted idle has neither.
    unsigned blockers(RE::Actor& actor,Wrapper& wrapper)
    {
        auto nodes=wrapper.behaviorGraph->activeNodes;
        if (!nodes || !nodes->data() || nodes->size()<1 || nodes->size()>128) return invalid;
        unsigned result=busy;
        const bool generic=capture->smoke==liveGraph;
        Live::Pose pose;
        for (auto& info:*nodes) {
            if (!info.nodeClone) return invalid;
            const auto table=field<uintptr_t>(info.nodeClone);
            if (table==tables[3]) result|=blending;
            if (table==pairedTable) result|=pairedNode;
            if (generic) {
                if (table==tables[1] || table==tables[2]) {
                    if (!info.nodeTemplate || !info.nodeTemplate->name.data()) return invalid;
                    string name=info.nodeTemplate->name.data();
                    if (table==tables[1]) {
                        auto m=static_cast<Machine*>(info.nodeClone);
                        if (m->activeTransitions.size()) result|=blending;
                        if (name==files[owner(wrapper.behaviorGraph)].root) name=files[1].root;
                        if (!live.byState || live.rest==name) pose.emplace_back(1,name,m->currentStateID);
                        if (live.byState && live.rest==name && m->currentStateID==live.binding) result&=~busy;
                    } else {
                        int slot=static_cast<RE::hkbClipGenerator*>(info.nodeClone)->animationBindingIndex;
                        if (!live.byState) {
                            pose.emplace_back(2,name,slot);
                            if (live.rest==name && slot==live.binding) result&=~busy;
                        }
                    }
                }
            } else if (table==tables[1] && info.nodeTemplate && info.nodeTemplate->name.data() &&
                !strcmp(info.nodeTemplate->name.data(),"RootBehavior") &&
                static_cast<Machine*>(info.nodeClone)->currentStateID==0) result&=~busy;
        }
        if (generic) {
            ranges::sort(pose);
            if (pose!=live.quiet) result|=busy;
        }
        bool synced=false;
        if ((!generic || live.sync) && !wrapper.GetGraphVariableBool(RE::BSFixedString("bIsSynced"),synced)) return invalid;
        if (synced) result|=syncedFlag;
        if (actor.IsBeingRidden() || actor.IsOnMount()) result|=mountedActor;
        return result;
    }
}

#ifndef HLE_IN_PROCESS
void activateMount(RE::Actor& horse,RE::Actor& rider,int draw)
{
    if (!enabled || capture->smoke!=mountGraph || horse.GetFormID()!=subject || rider.GetFormID()!=0x14) return;
    Manager manager;
    if (!horse.GetAnimationGraphManagerImpl(manager) || !manager) return;
    unsigned blocked;
    {
        RE::BSSpinLockGuard lock(manager->GetRuntimeData().updateLock);
        if (manager->graphs.size()!=1 || manager->GetRuntimeData().activeGraph) return;
        auto w=manager->graphs[0].get();
        if (!w || w->holder!=&horse || owner(w->behaviorGraph)!=2 || !w->behaviorGraph->isActive) return;
        blocked=blockers(horse,*w);
    }
    const bool mounted=horse.IsBeingRidden();
    const bool riding=rider.IsOnMount();
    Signal s{0,subject,drawID(),mount,2,0,draw,int(mounted),int(riding),0,float(blocked)};
    if (!(blocked&(invalid|pairedNode|syncedFlag)) &&
        ((draw==340 && !mounted && !riding) || (draw==620 && mounted && riding)))
        s.phase=horse.ActivateRef(&rider,0,nullptr,1,false) ? 1.f : -1.f;
    post(s,"Horse activation");
}

void worldMessage(int message,bool ok)
{
    Signal s{0,0,drawID(),world,0,0,message,int(enabled.load()),int(ok)};
    post(s,"SKSE");
}

unsigned worldSample(RE::Actor& actor,int phase)
{
    Manager manager;
    if (!actor.GetAnimationGraphManagerImpl(manager) || !manager) return 0;
    RE::BSSpinLockGuard lock(manager->GetRuntimeData().updateLock);
    if (manager->graphs.size()!=1) return 0;
    auto w=manager->graphs[0].get();
    if (!w || w->holder!=&actor || !w->rootNode || !w->projectName.c_str() ||
        strcmp(w->projectName.c_str(),"HorseProject")) return 0;
    const auto g=w->behaviorGraph;
    const auto file=owner(g);
    if (!file || !g->isActive || !g->activeNodes || !g->activeNodes->data()) return 0;
    Signal s{0,actor.GetFormID(),drawID(),world,file,0,phase,-1,-1};
    for (auto& info:*g->activeNodes) {
        if (!info.nodeTemplate || !info.nodeClone || !info.nodeTemplate->name.data()) continue;
        const auto name=info.nodeTemplate->name.data();
        const auto table=field<uintptr_t>(info.nodeClone);
        if (table==tables[1] && !strcmp(name,"RootBehavior"))
            s.before=static_cast<Machine*>(info.nodeClone)->currentStateID;
        if (table==tables[2] && !strcmp(name,"Attack2")) {
            auto clip=static_cast<RE::hkbClipGenerator*>(info.nodeClone);
            s.after=clip->animationBindingIndex;
            s.phase=clip->localTime;
        }
    }
    post(s,"World sample");
    return file;
}
#endif

void audit(RE::Actor& actor)
{
    Manager manager;
    if (!enabled) return;
    const bool extended=capture->smoke==liveGraph && !live.locals.empty();
    if ((!extended && !transfersBlend(capture->smoke) && !isCourse(capture->smoke)) ||
        !actor.GetAnimationGraphManagerImpl(manager) || !manager) return;
    RE::BSSpinLockGuard lock(manager->GetRuntimeData().updateLock);
    if (manager->graphs.size()!=1) return;
    auto w=manager->graphs[0].get();
    if (!w || w->holder!=&actor || !w->projectDBData) return;
    const auto g=w->behaviorGraph;
    const auto id=owner(g);
    if (!id || !g->variableValueSet) return;
    const auto form=actor.GetFormID(),draw=drawID(),wrapper=token(w);
    auto emit=[&](unsigned kind,const char* name,int key,int before,int after,float phase=0,float weight=0) {
        Signal s{0,form,draw,kind,id,wrapper,key,before,after,phase,weight};
        post(s,name);
    };
    const auto& words=g->variableValueSet->m_wordVariableValues;
    const auto& data=*g->data;
    const auto db=w->projectDBData;
    const int count=extended ? int(files[id].vars.size()) : 76;
    if (words.size()!=count || !words.data() || data.variableInfos.size()!=count ||
        data.stringData->variableNames.size()!=count || data.eventInfos.size()!=(extended ? int(files[id].events.size()) : 141) ||
        data.characterPropertyInfos.size()!=data.stringData->characterPropertyNames.size()) return;
    auto index=[&](const RE::hkbVariableValue* value) {
        if (!value) return -1;
        for (int i=0;i<words.size();++i) if (&words[i]==value) return i;
        return -2;
    };
    auto address=reinterpret_cast<RE::hkbVariableValue* (*)(Wrapper*,const RE::BSFixedString&)>(REL::ID(63557).address());
    for (const auto& entry:db->unk70) {
        auto i=entry.second;
        if (!entry.first || i<0 || i>=data.variableInfos.size()) return;
        const auto& info=data.variableInfos[i];
        emit(variableLink,entry.first,i,info.m_type.get(),index(address(w,RE::BSFixedString(entry.first))),
             info.m_role.m_role.get(),info.m_role.m_flags.get());
    }
    for (const auto& entry:db->unkA0) {
        auto i=entry.second;
        if (!entry.first || i<0 || i>=data.eventInfos.size() || i>=db->unkD0.size()) return;
        emit(eventLink,entry.first,i,data.eventInfos[i].m_flags.get(),db->unkD0[i]==entry.first);
    }
    for (int i=0;i<data.characterPropertyInfos.size();++i) {
        const auto& info=data.characterPropertyInfos[i];
        emit(propertyLink,data.stringData->characterPropertyNames[i].data(),i,info.m_type.get(),
             info.m_role.m_flags.get(),info.m_role.m_role.get());
    }
    auto channels=[&](const auto& list,int bumped) {
        for (auto& ch:list) if (ch) {
            int table=0;
            for (int i=207549;i<=207571;i+=2)
                if (field<uintptr_t>(ch.get())==REL::ID(i).address()) table=i;
            const auto i=index(address(w,ch->channelName));
            emit(channelLink,ch->channelName.c_str(),table,bumped,int(ch->value),float(i),
                 i>=0 && field<uint32_t>(&words[i])==ch->value);
        }
    };
    channels(manager->boundChannels,0);
    channels(manager->bumpedChannels,1);
    auto& cache=manager->variableCache;
    auto snapshot=[&](unsigned kind) {
        RE::BSSpinLockGuard guard(*cache.GetGraphLock());
        for (auto& entry:cache.variableCache)
            emit(kind,entry.variableName.c_str(),index(entry.variable),0,0);
        if (kind==cacheLink)
            emit(auditHeader,"Manager bindings",int(cache.variableCache.size()),cache.GetAnimationGraph().get()==w,
                 int(words.size()),float(db->unkD0.size()),float(manager->boundChannels.size()));
    };
    snapshot(cacheLink);
    // Holder getters may populate the bounded cache. Exercise a lazy lookup
    // before the sweep, and compare the returned scalar to this clone's word.
    auto probe=[&](int i) {
        const RE::BSFixedString name(data.stringData->variableNames[i].data());
        const int type=data.variableInfos[i].m_type.get();
        int value=0;
        bool ok=false;
        if (type==RE::hkbVariableInfo::VARIABLE_TYPE_BOOL) {
            bool b=false;
            ok=actor.GetGraphVariableBool(name,b);
            value=b;
        } else if (type==RE::hkbVariableInfo::VARIABLE_TYPE_INT32) {
            ok=actor.GetGraphVariableInt(name,value);
        } else if (type==RE::hkbVariableInfo::VARIABLE_TYPE_REAL) {
            float f=0;
            ok=actor.GetGraphVariableFloat(name,f);
            value=bit_cast<int>(f);
        } else if (type==RE::hkbVariableInfo::VARIABLE_TYPE_VECTOR4) {
            // The word is an index, not a component. AE 32884 exposes xyz only.
            const auto& quads=g->variableValueSet->m_quadVariableValues;
            const int slot=field<int>(&words[i]);
            if (slot<0 || slot>=quads.size() || !quads.data()) return;
            RE::NiPoint3 point{};
            ok=actor.GetGraphVariableNiPoint3(name,point);
            for (int axis=0;axis<3;++axis)
                emit(vectorRead,name.c_str(),i,field<int>(&quads[slot],axis*4),field<int>(&point,axis*4),
                     float(axis),ok);
            return;
        } else return;
        emit(actorRead,name.c_str(),i,field<int>(&words[i]),value,float(type),ok);
    };
    const int jump=extended ? -1 : index(address(w,RE::BSFixedString("bInJumpState")));
    if (jump>=0) probe(jump);
    for (int i=0;i<words.size();++i) if (i!=jump) probe(i);
    snapshot(cacheAfter);
}

namespace {
enum class Swap { busy, unchanged, attached, unknown };

Swap replaceManager(RE::Actor& actor,uint32_t draw,bool afterLoad,uint32_t& pending)
{
    if (!build || actor.GetFormID()!=subject || actor.IsDisabled() || staging ||
        !actor.GetActorRuntimeData().currentProcess) return Swap::busy;
    auto holder=static_cast<RE::IAnimationGraphManagerHolder*>(&actor);
    if (field<uintptr_t>(holder)!=REL::ID(207892).address()) return Swap::busy;
    Manager before,after;
    if (!holder->GetAnimationGraphManagerImpl(before) || !before) return Swap::busy;
    // AE 1.7.104 initializes the update lock at +A0 but not the word at +B4.
    RE::BSSpinLockGuard lock(before->GetRuntimeData().updateLock);
    if (before->graphs.size()!=1 || before->GetRuntimeData().activeGraph) return Swap::busy;
    auto old=before->graphs[0].get();
    const auto restoreDraw=longTrial(capture->smoke) ? courseRestore : restoreAt;
    const bool restore=draw==restoreDraw;
    const bool generic=capture->smoke==liveGraph;
    const unsigned candidate=generic ? live.revision+1 : 2;
    if (!old || old->holder!=&actor || !old->rootNode || !old->projectName.c_str() ||
        owner(old->behaviorGraph)!=(restore?candidate:1) ||
        !old->behaviorGraph->isActive || strcmp(old->projectName.c_str(),generic ? animation::editor.project : "HorseProject")) return Swap::busy;
    if (generic && (!motion::matches(live.generation,old->behaviorGraph) || actor.IsDead() ||
        actor.IsInCombat() || actor.IsInKillMove() || actor.AsActorState()->IsSwimming())) return Swap::busy;
    if (desktop::bundled() && !restore && !motion::matches(previewGraph,old->behaviorGraph)) return Swap::unchanged;
    if (desktop::bundled() && restore && privateClone!=reinterpret_cast<uintptr_t>(old->behaviorGraph))
        return Swap::unchanged;
    if (blockers(actor,*old)) return Swap::busy;
    if (generic || longTrial(capture->smoke) || afterLoad || desktop::bundled()) {
        float speed;
        if (!old->GetGraphVariableFloat(RE::BSFixedString("Speed"),speed) || speed!=0) return Swap::busy;
    }
    if (transfersBlend(capture->smoke) && draw==discardAt) {
        const RE::BSFixedString name("blendFast");
        float baseline;
        if (files[1].vars.size()!=76 || files[1].vars[26]!="blendFast" ||
            old->behaviorGraph->data->variableInfos.size()!=76 ||
            old->behaviorGraph->data->variableInfos[26].m_type.get()!=RE::hkbVariableInfo::VARIABLE_TYPE_REAL ||
            !old->GetGraphVariableFloat(name,baseline) || baseline!=.1f || !old->SetGraphVariableFloat(name,.2f))
            return Swap::busy;
    }
    // Read-only single-path view consumed by AE 32893 (+108 path, stride 118).
    struct Path { byte pad[0x108]; const char* path; uint64_t tail; };
    struct Paths { uint64_t pad; Path* items; uint64_t capacity; uint32_t count,pad2; };
    static_assert(sizeof(Path)==0x118 && offsetof(Paths,count)==0x18);
    Path entry{{},restore?"Actors\\Horse\\HorseProject.hkx":"Actors\\Horse\\HLE01Project.hkx",0};
    if (generic) entry.path=restore ? live.project.c_str() : live.path.c_str();
    Paths paths{0,&entry,1,1,0};
    Stage stage{old,entry.path,restore?1u:candidate,draw==discardAt,false};
    pending=0; // Only the preflight may retry, never a build or attachment.
    staging=&stage;
    auto create=reinterpret_cast<bool (*)(RE::IAnimationGraphManagerHolder*,Paths*)>(REL::ID(32893).address());
    bool built=create(holder,&paths);
    staging=nullptr;
    if (!holder->GetAnimationGraphManagerImpl(after) || !after || after->graphs.size()!=1) return Swap::unknown;
    auto next=after->graphs[0].get();
    if (!next) return Swap::unknown;
    if (built && next!=old && !next->rootNode) {
        auto bind=reinterpret_cast<void (*)(Wrapper*,RE::BSFadeNode*)>(REL::ID(63596).address());
        bind(next,old->rootNode);
    }
    const bool attached=built && next!=old && next->rootNode==old->rootNode &&
                        next->behaviorGraph && next->behaviorGraph->isActive;
    if (stage.validated && followSwap()) {
        if (stage.reject && !built && next==old && (!transfersBlend(capture->smoke) || stage.mismatch)) pending=installAt;
        if (!stage.reject && attached && !restore) pending=restoreDraw;
    }
    Signal s{0,subject,drawID(),afterLoad?world:revision,owner(next->behaviorGraph),afterLoad?0u:token(next),int(draw),
             int(stage.validated),int(attached)};
    post(s,stage.reject?"Discard staged graph":restore?"Restore stock graph":"Install private graph");
    if (generic && !stage.validated) return Swap::unknown;
    if (stage.validated && attached && s.owner==stage.expected) {
        if (desktop::bundled()) privateClone=restore ? 0 : reinterpret_cast<uintptr_t>(next->behaviorGraph);
        return Swap::attached;
    }
    return next==old && !built ? Swap::unchanged : Swap::unknown;
}
}

void rebuild(RE::Actor& actor,uint32_t draw,bool afterLoad)
{
    static uint32_t pending=discardAt;
    const auto now=drawID();
    if (draw!=pending) return;
    if (afterLoad) {
        if (enabled || !isWorld(capture->smoke) || draw!=restoreAt) return;
    } else if (!enabled || now<=draw || now>draw+idleWindow+1) return;
    replaceManager(actor,draw,afterLoad,pending);
}

#ifndef HLE_IN_PROCESS
// One command at a time, addressed to the two spawned references. The
// controller can author the next HKX from the previous measurement while
// Skyrim keeps running. Each publication uses a never-before-linked path.
void liveUpdate(uint32_t peer,LiveExercise exercise)
{
    const unsigned now=drawID();
    if (!enabled || queued || now<48 || now<live.next || live.phase>=Live::done) return;
    auto fail=[](const char* reason) {
        Signal s{0,subject,drawID(),revision,0,0,int(live.phase.load())};
        post(s,reason);
        live.phase=Live::failed;
    };
    if (subject>>24!=0xff || peer>>24!=0xff || peer==subject) return fail("Missing pair");
    if (live.phase==Live::waiting) {
        struct Index { vector<File> files; vector<Source> nodes; };
        static future<Index> reading;
        const auto stem="hlelive"+to_string(live.revision+1);
        const auto manifest=stem+".bin";
        if (!reading.valid()) {
            if (now%5 || !ifstream(manifest,ios::binary).good()) return;
            reading=async(launch::async,[manifest] {
                Index result;
                if (!load(manifest.c_str(),result.files,result.nodes)) result.files.clear();
                return result;
            });
            return;
        }
        if (reading.wait_for(chrono::seconds(0))!=future_status::ready || !desktop::CaptureGate::tryRotate()) return;
        struct End { ~End() { desktop::CaptureGate::endRotation(); } } end;
        auto index=reading.get();
        if (index.files.size()!=1 || index.files[0].root!=stem+"Root" ||
            !liveLayout(index.files[0],index.nodes) ||
            ranges::any_of(files,[&](auto& f){return f.root==index.files[0].root;}))
            return fail("Incompatible live index");
        auto& file=index.files[0];
        for (auto& [delta,id]:file.offsets) id+=unsigned(sources.size());
        for (auto& n:index.nodes) {
            n.file=unsigned(files.size());
            sources.push_back(move(n));
        }
        files.push_back(move(file));
        live.path=live.project.substr(0,live.project.rfind('\\')+1)+stem+"project.hkx";
        ++live.revision;
        live.phase=Live::discard;
        live.deadline=now+180;
    }
    if (live.phase==Live::baseline && !live.deadline) live.deadline=now+180;
    if (now>live.deadline) return fail("No quiescent generation");
    queued=true;
    SKSE::GetTaskInterface()->AddTask([peer,fail,exercise] {
        struct Release { ~Release() { queued=false; } } release;
        desktop::CaptureGate gate;
        if (!gate || !enabled) return;
        const unsigned tick=drawID();
        auto latest=[&](unsigned form,unsigned file) {
            for (auto& f:views::reverse(capture->frames))
                if (atomic_ref(f.ready).load() && f.actor==form)
                    return f.owner==file && f.draw+5>=tick && !f.omitted ? f.graph : 0u;
            return 0u;
        };
        const auto phase=live.phase.load();
        const bool active=phase==Live::play || phase==Live::restore;
        auto a=latest(subject,active ? live.revision+1 : 1), b=latest(peer,1);
        if (!a || !b) return;
        if (phase==Live::baseline && !live.exercising) {
            // A rest pose may include auxiliary clips on the same slot.
            // Compare the full pose signature unless an explicit rest
            // machine accounts for independent random head/tail layers.
            Live::Pose quiet;
            for (auto id:{a,b}) {
                unsigned hits=0;
                for (auto& f:views::reverse(capture->frames)) {
                    if (!atomic_ref(f.ready).load() || f.graph!=id) continue;
                    Live::Pose pose;
                    if (f.omitted || f.owner!=1 || f.draw+7<tick) return;
                    for (unsigned i=0;i<f.count;++i) {
                        auto& n=f.nodes[i];
                        if (n.kind==3) return;
                        if (n.kind!=1 && n.kind!=2) continue;
                        if (!n.source) return;
                        auto& name=sources[n.source].name;
                        if (!live.byState || (n.kind==1 && name==live.rest)) pose.emplace_back(n.kind,name,n.value);
                    }
                    ranges::sort(pose);
                    if (ranges::count(pose,tuple{live.byState ? 1u : 2u,live.rest,live.binding})!=1) return;
                    if (quiet.empty()) quiet=pose;
                    if (quiet!=pose) return;
                    if (++hits==3) break;
                }
                if (hits!=3) return;
            }
            live.quiet=move(quiet);
        }
        if (!live.peerGeneration) live.peerGeneration=b;
        if (live.peerGeneration!=b || motion::retired(b)) return fail("Peer generation changed");
        if (live.generation!=a && live.generation &&
            (!(phase==Live::play || phase==Live::replay) || !motion::retired(live.generation)))
            return fail("Unexpected generation");
        live.generation=a;
        const auto ref=RE::TESForm::LookupByID(subject.load());
        if (!ref || field<uintptr_t>(ref)!=REL::ID(207886).address()) return fail("Subject lost");
        if (phase==Live::baseline || phase==Live::play || phase==Live::replay) {
            if (!live.exercising && !live.locals.empty()) {
                auto other=RE::TESForm::LookupByID(peer);
                if (!other || field<uintptr_t>(other)!=REL::ID(207886).address()) return fail("Peer lost");
                audit(*static_cast<RE::Actor*>(ref));
                audit(*static_cast<RE::Actor*>(other));
            }
            if (exercise) {
                const auto status=exercise(!live.exercising,subject,peer,a,b,active ? live.revision+1 : 1);
                if (status==Exercise::failed) return fail("Live exercise rejected");
                if (status==Exercise::finish && active) return fail("Restore before finishing");
                live.exercising=status==Exercise::running;
                if (live.exercising) {
                    live.deadline=tick+180;
                    return;
                }
                live.next=tick+5;
                if (status==Exercise::finish) {
                    live.phase=Live::done;
                    return;
                }
            } else {
                animation::replay(subject,live.input.c_str());
                animation::replay(peer,live.input.c_str());
                live.next=tick+live.span;
            }
            live.deadline=live.next+180;
            live.phase=active ? Live::restore : live.revision==live.rounds ? Live::done : Live::waiting;
            return;
        }
        unsigned pending=0;
        const auto action=phase==Live::discard ? discardAt : active ? restoreAt : installAt;
        const auto result=replaceManager(*static_cast<RE::Actor*>(ref),action,false,pending);
        if (result==Swap::busy) return;
        if (phase==Live::discard ? result!=Swap::unchanged || pending!=installAt : result!=Swap::attached)
            return fail("Live build rejected");
        live.next=tick+25;
        live.deadline=live.next+180;
        live.phase=phase==Live::discard ? Live::install : active ? Live::replay : Live::play;
    });
}
#endif

bool previewBusy()
{
    if (!desktop::bundled() || !enabled) return false;
    auto state=atomic_ref(desktop::state()->graph.state).load();
    return state>=5 && state<=8;
}

// Present keeps the old manifest alive until this task has released it.
// The game may keep exactly this clone across a load, even when the save
// predates the preview. Neither FormID nor a HorseProject name proves it.
bool recoverPreview()
{
    if (recovering) return false;
    if (preview==Preview::failed) recoveryFailed=true;
    if (!privateClone || recoveryFailed) return true;
    recovering=true;
    SKSE::GetTaskInterface()->AddTask([] {
        struct Reset { ~Reset() { recovering=false; } } reset;
        if (!desktop::CaptureGate::drained() || !privateClone) return;
        auto ref=RE::TESForm::LookupByID(subject.load());
        if (!ref || field<uintptr_t>(ref)!=REL::ID(207886).address()) return;
        uint32_t pending=0;
        auto result=replaceManager(*static_cast<RE::Actor*>(ref),restoreAt,true,pending);
        if (result==Swap::attached) preview=Preview::restored;
        else if (result!=Swap::busy && privateClone) preview=Preview::failed;
    });
    return false;
}

void updatePreview()
{
    if (!previewBusy()) return;
    auto& box=desktop::state()->graph;
    auto state=atomic_ref(box.state);
    if (state.load()==6 && desktop::CaptureGate::tryRotate()) {
        unsigned staged=6;
        if (!state.compare_exchange_strong(staged,7)) {
            desktop::CaptureGate::endRotation();
            return;
        }
        clearHistory();
        files.resize(2);
        sources.resize(stockSources);
        const auto kind=box.kind;
        bool ok=clockAvailable && kind<=2 && load("hle-private.bin") && files.size()==(kind==2 ? 4 : 3) &&
            files[2].root=="HLE01RootBehavior" && files[1].events==files[2].events &&
            files[1].vars==files[2].vars && files[1].types==files[2].types;
        if (ok && kind==2) {
            auto names=files[1].events;
            swap(names[0],names[46]);
            ok=files[3].root=="HLE_ProbeMG" && files[3].events==names &&
                files[3].vars==files[1].vars && files[3].types==files[1].types && files[3].offsets.size()==4;
        }
        if (!ok) {
            files.resize(2);
            sources.resize(stockSources);
        }
        privateNodes=kind==2 ? 182 : kind==1 ? 179 : 177;
        previewStart=drawID();
        preview=ok ? Preview::waiting : Preview::rejected;
        state.store(ok ? 7 : 8);
        desktop::CaptureGate::endRotation();
    }
    if (state.load()!=7 || queued.exchange(true)) return;
    SKSE::GetTaskInterface()->AddTask([epoch=desktop::CaptureGate::generation.load()] {
        desktop::CaptureGate admission;
        if (epoch!=desktop::CaptureGate::generation) return;
        struct Reset { ~Reset() { queued=false; } } reset;
        if (!admission || !enabled) return;
        auto mailbox=atomic_ref(desktop::state()->graph.state);
        if (mailbox.load()!=7) return;
        auto finish=[&](Preview result) { preview=result; mailbox.store(8); };
        auto ref=RE::TESForm::LookupByID(subject.load());
        if (!ref || field<uintptr_t>(ref)!=REL::ID(207886).address()) {
            // A missing form during a world change does not retire a clone.
            if (privateClone) return;
            return finish(Preview::lost);
        }
        auto actor=static_cast<RE::Actor*>(ref);
        const bool restore=preview==Preview::playing;
        if (restore && !privateClone) return finish(Preview::lost);
        const auto age=drawID()-previewStart;
        if (!restore && age>idleWindow) return finish(Preview::timeout);
        if (restore && age<12) return;
        uint32_t pending=0;
        const auto result=replaceManager(*actor,restore ? restoreAt : installAt,false,pending);
        if (result==Swap::busy) return;
        if (result!=Swap::attached) return finish(!restore && result==Swap::unchanged ?
                                                  Preview::rejected : Preview::failed);
        if (restore) return finish(Preview::restored);
        previewStart=drawID();
        evidence=0;
        preview=Preview::playing;
        actor->NotifyAnimationGraph(RE::BSFixedString("IdleChairSitting"));
    });
}
void replayPrivate(RE::Actor& actor,uint32_t serial)
{
    auto edit=request.load();
    if (!enabled || !edit || edit->serial!=serial || actor.GetFormID()!=subject ||
        drawID()>=edit->expires || !request.compare_exchange_strong(edit,nullptr)) return;
    // Only the synchronous notification in this task may consume this choice.
    auto prior=exchange(dispatch,edit.get());
    actor.NotifyAnimationGraph(RE::BSFixedString("attackStart_Attack2"));
    dispatch=prior;
}

uint32_t watchedClip(uint32_t graph,uint32_t fallback)
{
    return graph && graph==attackOneGraph ? attackOne : fallback;
}

#ifndef HLE_IN_PROCESS
void dispatchInput(RE::Actor* actor,uint32_t serial,const Input& input)
{
    auto applyInput=[&]() -> bool {
        if (!actor || !enabled || capture->smoke!=streamGraph || !subject || input.actor!=subject ||
            actor->GetFormID()!=input.actor || actor->IsDead() || drawID()>input.expires) return false;
        Manager manager;
        if (!actor->GetAnimationGraphManagerImpl(manager) || !manager) return false;
        const char* eventName=nullptr;
        {
            RE::BSSpinLockGuard lock(manager->GetRuntimeData().updateLock);
            if (manager->graphs.size()!=1 || manager->GetRuntimeData().activeGraph) return false;
            auto w=manager->graphs[0].get();
            if (!w || w->holder!=actor || !w->projectName.c_str() ||
                strcmp(w->projectName.c_str(),animation::editor.project)) return false;
            auto g=w->behaviorGraph;
            if (!motion::matches(input.graph,g) || owner(g)!=1 || !g->isActive) return false;
            switch (input.action) {
            case Action::notify: {
                const auto& names=files[1].events;
                const auto& actual=g->data->stringData->eventNames;
                auto i=input.eventIndex;
                if (i>=names.size() || names[i].empty() || !actual.data() || !actual[i].data() ||
                    names[i]!=actual[i].data()) return false;
                eventName=names[i].c_str();
                break;
            }
            case Action::hold:
                streamGate.store(make_shared<StreamGate>(input.graph,drawID()+120,false));
                return true;
            case Action::step: {
                auto old=streamGate.load();
                return old && old->graph==input.graph && !old->step && drawID()<old->expires &&
                    streamGate.compare_exchange_strong(old,make_shared<StreamGate>(input.graph,drawID()+120,true));
            }
            case Action::resume:
                streamGate.store(nullptr);
                return true;
            default: return false;
            }
        }
        // Notify can synchronously re-enter the manager.
        return actor->NotifyAnimationGraph(RE::BSFixedString(eventName));
    };
    const bool ok=applyInput();
    Signal s{0,input.actor,drawID(),command,1,input.graph,int(serial),int(input.action),int(ok)};
    post(s,"Stream");
}
#endif

float timestep(const Graph& graph,uint32_t graphID,float dt)
{
    if (!enabled) return dt;
    if (capture->smoke==streamGraph) {
        auto held=streamGate.load();
        if (!held || graphID!=held->graph || !(dt>0)) return dt;
        if (drawID()>=held->expires || !motion::matches(graphID,&graph)) {
            streamGate.compare_exchange_strong(held,nullptr);
            return dt;
        }
        const bool step=held->step;
        if (step && !streamGate.compare_exchange_strong(held,
                make_shared<StreamGate>(graphID,held->expires,false))) return dt;
        Signal s{0,subject.load(),drawID(),control,owner(&graph),graphID,int(step),0,0,dt,step ? dt : 0.f};
        post(s,step ? "Step" : "Hold");
        return s.weight;
    }
    auto active=gate.load();
    if (!active || active->graph!=graphID) return dt;
    const auto now=drawID();
    const auto wrapper=reinterpret_cast<const RE::BShkbAnimationGraph*>(graph.userData);
    const auto nodes=graph.activeNodes;
    bool found=false;
    if (now<active->expires && abs(dt-1.f/60)<.00001f && wrapper && field<uintptr_t>(wrapper)==wrapperTable &&
        wrapper->behaviorGraph==&graph && wrapper->holder && wrapper->holder->GetFormID()==subject &&
        wrapper->projectName.c_str() && !strcmp(wrapper->projectName.c_str(),"HorseProject") &&
        nodes && nodes->data() && nodes->size()>0 && nodes->size()<=128) {
        for (const auto& info:*nodes) {
            if (!info.nodeClone || field<uintptr_t>(info.nodeClone)==tables[3]) { found=false; break; }
            if (field<uintptr_t>(info.nodeClone)==tables[2] && token(info.nodeClone)==active->clip &&
                info.nodeTemplate && field<uintptr_t>(info.nodeTemplate)==tables[2] &&
                info.nodeTemplate->name.data() && !strcmp(info.nodeTemplate->name.data(),"Attack2")) {
                auto clip=static_cast<const RE::hkbClipGenerator*>(info.nodeClone);
                found=clip->animationBindingIndex==1 && clip->localTime>=.56666f && clip->localTime<1.2f;
            }
        }
    }
    if (!found) {
        gate.compare_exchange_strong(active,nullptr);
        return dt;
    }
    const bool step=active->step;
    const auto clip=active->clip;
    if (step && !gate.compare_exchange_strong(active,make_shared<Gate>(graphID,clip,active->expires,false))) return dt;
    Signal s{0,subject.load(),now,control,owner(&graph),clip,int(step),0,0,dt,step ? dt : 0.f};
    post(s,step ? "Step" : "Hold");
    return s.weight;
}

void resume() { gate.store(nullptr); request.store(nullptr); cancelStop=true; }
void disable() { enabled=false; resume(); }
bool followSwap() { return enabled && capture->smoke>=swapGraph && capture->smoke!=streamGraph; }
bool finished()
{
    if (capture->smoke==streamGraph) return drawID()>=2400;
    if (capture->smoke==liveGraph) return live.phase==Live::failed ||
        (live.phase==Live::done && drawID()>=live.next) || drawID()>=2900;
    if (longTrial(capture->smoke)) return drawID()>=1090;
    return capture->smoke && drawID()>=(followSwap() ? 750u :
        capture->smoke==lifetime || capture->smoke==privateEdge || capture->smoke==stageGraph ? 460u : 220u);
}
bool screenshot() { return enabled && drawID()>=(followSwap() ? 390u : capture->smoke==3 ? 96u : 170u); }

namespace {
    const ImVec4 mint{.41f,.93f,.81f,1}, amber{1,.76f,.37f,1};

    void showNode(const Node& n)
    {
        const auto& src=sources[n.source];
        const char* name=n.source ? src.name.c_str() : n.kind==3 ? "[runtime blend]" : "[unresolved]";
        ImGui::PushID(int(n.clone));
        if (n.kind==1) {
            const char* state="?";
            for (auto& [id,s]:src.states) if (id==n.value) state=s.c_str();
            ImGui::Text("%s  >  %s [%d]   %.3fs",name,state,n.value,n.time);
        } else if (n.kind==2) {
            ImGui::TextColored(mint,"%s   binding %d   %.3fs",name,n.value,n.time);
        } else ImGui::Text("%s   C%u",name,n.clone);
        if (ImGui::IsItemHovered()) {
            ImGui::BeginTooltip();
            ImGui::Text("Template T%u   Clone C%u   ID %u",n.original,n.clone,n.id);
            if (n.source) {
                ImGui::Text("%s   __data__ + 0x%X",src.type.c_str(),src.offset);
                ImGui::TextUnformatted(files[src.file].path.c_str());
            }
            ImGui::EndTooltip();
        }
        ImGui::PopID();
    }

    void showSignals(const Frame& f,bool summary)
    {
        unsigned rows=0;
        const unsigned total=min<unsigned>(atomic_ref(capture->count).load(),size(capture->signals));
        for (auto i=total;i>0;--i) {
            auto& s=capture->signals[i-1];
            const auto stamp=atomic_ref(s.ready).load();
            if (!stamp || stamp>atomic_ref(f.ready).load() || s.actor!=f.actor) continue;
            if (s.kind>revision && s.kind<idleChoice) continue;
            if (s.kind==retirement) break;
            if (s.kind==idleCheck) {
                if (summary) continue;
                ImGui::TextColored(s.after ? mint : amber,"%u   %s %08X   %s",s.draw,
                                   s.after ? "PASS" : "FAIL",s.key,s.name);
            } else if (s.kind==setChoice) {
                if (summary) continue;
                if (s.key<0) ImGui::TextDisabled("%u   Set miss   %s",s.draw,s.name);
                else ImGui::Text("%u   Loaded set %d   %s",s.draw,s.key,s.name);
            } else if (s.kind==idleChoice) {
                if (summary && !s.after && rows) continue;
                ImGui::TextColored(mint,"%u   IDLE %08X > %08X   %s",s.draw,s.key,s.after,
                                   s.after ? s.name : "No match");
                if (ImGui::IsItemHovered()) {
                    ImGui::BeginTooltip();
                    ImGui::Text("Actor %08X   Target %08X",s.actor,s.before);
                    if (desktop::state()->mode==desktop::idles) idle::describe(s.key,s.after);
                    ImGui::EndTooltip();
                }
            } else if (s.kind==event) {
                if (summary && s.before==s.after) continue;
                ImGui::TextColored(s.before==s.after ? ImVec4(.7f,.73f,.78f,1) : amber,
                    "%u   %s #%d    %d > %d   C%u",s.draw,*s.name ? s.name : "?",s.key,s.before,s.after,s.clone);
                if (ImGui::IsItemHovered()) ImGui::SetTooltip("%s",s.owner ? files[s.owner].path.c_str() : "Unresolved");
            } else if (s.kind==revision) {
                if (capture->smoke>=stageGraph || (desktop::bundled() && s.key!=129))
                    ImGui::TextColored(mint,"%u   %s   validated %d   attached %d",s.draw,s.name,s.before,s.after);
                else ImGui::TextColored(mint,"%u   %s   nested %d > %d",s.draw,s.name,s.before,s.after);
            } else if (s.kind==condition) {
                ImGui::TextWrapped("%u   %s   %s",s.draw,s.key?"TRUE":"FALSE",s.name);
            } else if (s.kind==tracepoint) {
                if (!summary) ImGui::TextColored(mint,"%u   Trace hit: %s",s.draw,s.name);
            } else if (s.kind==control) {
                if (summary && (s.draw+2<f.draw || rows)) continue;
                ImGui::Text("%u   %s   %.4fs > %.4fs",s.draw,s.name,s.phase,s.weight);
            } else {
                if (summary && (s.draw+2<f.draw || rows)) continue;
                ImGui::Text("%u   T%d > T%d   phase %.3f   weight %.3f",s.draw,s.before,s.after,s.phase,s.weight);
            }
            if (summary && ++rows==4) break;
        }
        if (summary && !rows) ImGui::TextDisabled("Waiting for a transition");
    }

    void showWords(const Frame& f,const Frame* prior)
    {
        const auto& file=files[f.owner];
        ImGui::TextDisabled("Root words   %u / %zu   changes highlighted",f.words,file.vars.size());
        for (unsigned i=0;i<f.words;++i) {
            const auto bits=f.variables[i];
            const bool changed=prior && prior->owner==f.owner && prior->words>i && prior->variables[i]!=bits;
            if (changed) ImGui::PushStyleColor(ImGuiCol_Text,amber);
            ImGui::Text("%3u  %s",i,file.vars[i].c_str());
            ImGui::SameLine(ImGui::GetWindowWidth()*.69f);
            switch (file.types[i]) {
                case 0: ImGui::TextUnformatted(bits&255 ? "true":"false"); break;
                case 1: ImGui::Text("%d",int(int8_t(bits))); break;
                case 2: ImGui::Text("%d",int(int16_t(bits))); break;
                case 3: ImGui::Text("%d",int(bits)); break;
                case 4: ImGui::Text("%.6g",bit_cast<float>(bits)); break;
                default: ImGui::TextDisabled("word %08X",bits);
            }
            if (changed) ImGui::PopStyleColor();
        }
    }

    struct Breakpoint {
        int mode=0;
        unsigned index=0,from=0;
        bool armed=false,hit=false;

        bool matches(const Frame& prev,const Frame& next) const
        {
            if (mode==1) return prev.owner==next.owner && index<min(prev.words,next.words) &&
                prev.variables[index]!=next.variables[index];
            if (mode==2) {
                auto present=[&](const Frame& f) {
                    return any_of(f.nodes,f.nodes+f.count,[&](auto& n){ return n.source==index+1; });
                };
                return !present(prev) && present(next);
            }
            if (!next.owner || index>=files[next.owner].events.size()) return false;
            const auto& wanted=files[next.owner].events[index];
            const auto lo=atomic_ref(prev.ready).load(),hi=atomic_ref(next.ready).load();
            const unsigned total=min<unsigned>(atomic_ref(capture->count).load(),size(capture->signals));
            for (unsigned i=0;i<total;++i) {
                auto& s=capture->signals[i];
                const auto stamp=atomic_ref(s.ready).load();
                if (stamp>lo && stamp<=hi && s.actor==next.actor && s.kind==event && wanted==s.name) return true;
            }
            return false;
        }

        int scan(const vector<const Frame*>& timeline)
        {
            if (!armed) return -1;
            for (int i=1;i<int(timeline.size());++i) {
                auto& f=*timeline[i];
                if (f.step<=from) continue;
                from=f.step;
                if (!matches(*timeline[i-1],f)) continue;
                hit=true;
                armed=false;
                const auto& file=files[f.owner];
                const auto& name=mode==0 ? file.events[index] : mode==1 ? file.vars[index] : sources[index+1].name;
                Signal s{0,f.actor,f.draw,tracepoint,f.owner,0,mode,int(index),int(f.step)};
                post(s,name.c_str());
                return i;
            }
            return -1;
        }

        void menu(const Frame& frame)
        {
            const auto& file=files[frame.owner];
            ImGui::SetNextItemWidth(90);
            if (ImGui::Combo("##break",&mode,"Event\0Variable\0Node\0")) {
                index=0;
                armed=hit=false;
            }
            ImGui::SameLine();
            const auto count=mode==0 ? file.events.size() : mode==1 ? frame.words : sources.size()-1;
            if (!count) { ImGui::TextDisabled("No symbols"); return; }
            if (index>=count) { index=0; armed=hit=false; }
            auto label=[&](unsigned i) {
                if (mode==0) return file.events[i];
                if (mode==1) return file.vars[i];
                const auto& src=sources[i+1];
                return src.name+"  /  "+files[src.file].root+" +"+to_string(src.offset);
            };
            ImGui::SetNextItemWidth(max(100.f,ImGui::GetContentRegionAvail().x-95));
            if (ImGui::BeginCombo("##watch",label(index).c_str())) {
                for (unsigned i=0;i<count;++i) {
                    ImGui::PushID(int(i));
                    if (ImGui::Selectable(label(i).c_str(),index==i)) { index=i; armed=hit=false; }
                    ImGui::PopID();
                }
                ImGui::EndCombo();
            }
            ImGui::SameLine();
            if (ImGui::Button(armed ? "Disarm" : "Arm trace")) {
                from=frame.step;
                armed=!armed;
                hit=false;
            }
        }
    };

    void edgePanel(const Frame& live,bool following)
    {
        if (!apply || (desktop::bundled() && (!clockAvailable || previewBusy() || live.owner!=1)) ||
            live.actor!=subject || gate.load()) return;
        if (auto edit=request.load()) {
            if (live.draw>=edit->expires || (!capture->smoke && ImGui::Button("Cancel private preview")))
                request.compare_exchange_strong(edit,nullptr);
            return;
        }
        if (!following) return;
        for (unsigned i=0;i<live.count;++i) {
            const auto& n=live.nodes[i];
            if (n.kind!=1 || n.value || !n.clone || sources[n.source].name!="RootBehavior") continue;
            const bool test=capture->smoke==privateEdge;
            if (test ? (drawID()==48 || drawID()==290) : ImGui::Button("Preview Attack2 -> Attack1 once")) {
                // Second smoke request deliberately asks for a nonexistent nested state.
                static uint32_t serial;
                request.store(make_shared<Request>(++serial,live.graph,n.clone,live.draw+30,test && drawID()==290 ? -1 : 0));
                animation::replay(live.actor,"attackStart_Attack2",serial);
            }
            return;
        }
    }

    void authorPanel(const Frame& live)
    {
        if (!desktop::bundled() || live.actor!=subject || !live.owner) return;
        auto& box=desktop::state()->graph;
        const auto state=atomic_ref(box.state).load();
        if (!box.stock) {
            const auto& events=files[live.owner].events;
            if (events.size()>=142 && events[141].starts_with("HLE_") &&
                files[live.owner].root=="HorseRootBehavior" &&
                ImGui::Button(("Replay "+events[141]).c_str()))
                animation::replay(live.actor,events[141].c_str());
            return;
        }
        if (state==2) { ImGui::TextDisabled("Validating behavior..."); return; }
        if (state>=5) {
            ImGui::TextWrapped("%s",state==5 ? "Staging the private branch..." :
                state==8 ? "Removing preview files..." : preview==Preview::playing ?
                "Private branch active. Restoring when idle..." : "Waiting for an idle graph...");
            return;
        }
        switch (preview.load()) {
            case Preview::restored: {
                unsigned expected=entered|played|hit|returned;
                if (privateNodes!=177) expected|=marker;
                ImGui::TextColored(mint,"Original graph restored.");
                const unsigned seen=evidence.load();
                if (seen==expected)
                    ImGui::TextColored(mint,"Verified Attack2 / slot 1 / HitFrame%s",privateNodes==177 ? "" : " + marker");
                else {
                    ImGui::TextColored(amber,"Playback not confirmed");
                    if (!(seen&entered)) ImGui::TextDisabled("No entry into attack state 21");
                    if (!(seen&played)) ImGui::TextDisabled("Expected nested state or slot 1 missing");
                    if (!(seen&hit)) ImGui::TextDisabled("No HitFrame receipt");
                    if ((expected&marker) && !(seen&marker)) ImGui::TextDisabled("No hit marker receipt");
                    if (!(seen&returned)) ImGui::TextDisabled("No return to state 0");
                    if (seen&duplicate) ImGui::TextDisabled("Repeated hit or marker");
                }
                break;
            }
            case Preview::timeout: ImGui::TextWrapped("No quiet update. Stop movement and try again."); break;
            case Preview::rejected: ImGui::TextWrapped("Candidate rejected. Original graph retained."); break;
            case Preview::lost:
                ImGui::TextColored(amber,"Actor or graph retired. Select the actor again with F10.");
                return;
            case Preview::failed:
                ImGui::TextColored(amber,"Graph unconfirmed. Restart Skyrim before editing.");
                return;
            default: break;
        }
        if (state>=3) ImGui::TextWrapped("%s",box.message);
        if (state==3 || !ImGui::CollapsingHeader("New Attack2 action")) return;
        if (!*box.action) strcpy_s(box.action,"HLE_Attack2");
        int kind=int(box.kind);
        ImGui::SetNextItemWidth(-1);
        if (ImGui::Combo("##branch",&kind,"Transition only\0Nested state + hit event\0Referenced state + hit event\0"))
            box.kind=kind;
        ImGui::Text("Input: %s",box.action);
        ImGui::SameLine();
        if (ImGui::SmallButton("Paste name")) {
            const char* text=ImGui::GetClipboardText();
            if (text && strlen(text)<sizeof(box.action)) strcpy_s(box.action,text);
        }
        ImGui::SameLine();
        if (ImGui::SmallButton("Reset")) strcpy_s(box.action,"HLE_Attack2");
        ImGui::Text("Root 0 > 21 / %d    Attack2   slot 1",kind ? 2 : 1);
        if (kind) ImGui::TextWrapped("HitFrame sends %s_Hit.",box.action);
        if (clockAvailable && live.owner==1 && !gate.load() && !request.load() &&
            ImGui::Button("Try branch once")) {
            previewGraph=live.graph;
            preview=Preview::idle;
            atomic_ref(box.state).store(5);
            return;
        }
        ImGui::TextWrapped("Shared: HorseBehavior.hkx%s. Restart to use the new action.",
            kind==2 ? " + HLEProbe.hkx" : "");
        if (ImGui::Button("Save shared behavior")) atomic_ref(box.state).store(2);
    }

    void clockPanel(const Frame& live,const vector<const Frame*>& timeline)
    {
        if (!clockAvailable || live.actor!=subject || previewBusy()) return;
        static Breakpoint hit;
        if (cancelStop.exchange(false)) hit={};
        const auto& events=files[live.owner].events;
        auto it=ranges::find(events,"HitFrame");
        if (it==events.end()) return;
        const bool test=capture->smoke==3;
        if ((test && live.draw==30) || (!test && !gate.load() &&
            ImGui::Button(hit.armed ? "Cancel HitFrame stop" : "Hold graph after HitFrame"))) {
            hit={0,unsigned(it-events.begin()),live.step,!hit.armed};
        }
        if (hit.scan(timeline)>=0) {
            for (unsigned i=0;i<live.count;++i) {
                const auto& n=live.nodes[i];
                if (n.kind==2 && n.value==1 && sources[n.source].name=="Attack2")
                    gate.store(make_shared<Gate>(live.graph,n.clone,live.draw+(test?21u:120u),false));
            }
        }
        auto active=gate.load();
        if (!active) return;
        ImGui::TextColored(amber,"Graph clock held   /   world running");
        if ((test && live.draw+11==active->expires) || (!test && ImGui::Button("Step graph"))) {
            auto next=make_shared<Gate>(active->graph,active->clip,active->expires,true);
            gate.compare_exchange_strong(active,next);
        }
        if (!test) {
            ImGui::SameLine();
            if (ImGui::Button("Resume")) resume();
        }
    }
}

void draw(uint32_t form,uint32_t slot)
{
    if (!enabled || slot>=size(capture->frames)) return;
    auto& latest=capture->frames[slot];
    if (!atomic_ref(latest.ready).load() || latest.actor!=form) return;
    static uint32_t lastActor,lastGraph,lastHistory;
    static int held=-1;
    static Breakpoint watch;
    if (lastHistory!=history || lastActor!=form || lastGraph!=latest.graph) {
        lastHistory=history;
        resume();
        lastActor=form;
        lastGraph=latest.graph;
        held=-1;
        watch={};
    }
    vector<const Frame*> timeline;
    for (unsigned i=0;i<=slot;++i) {
        auto& frame=capture->frames[i];
        if (atomic_ref(frame.ready).load() && frame.actor==form && frame.graph==latest.graph)
            timeline.push_back(&frame);
    }
    int end=int(timeline.size())-1;
    if (held>end) held=-1;
    if (capture->smoke==1 && form==subject) {
        static Breakpoint probes[3];
        if (latest.draw==30 && latest.owner) {
            const auto& file=files[latest.owner];
            for (unsigned i=0;i<file.events.size();++i)
                if (file.events[i]=="HitFrame") probes[0]={0,i,latest.step,true};
            for (unsigned i=0;i<latest.words;++i)
                if (file.vars[i]=="IsAttacking") probes[1]={1,i,latest.step,true};
            for (unsigned i=1;i<sources.size();++i)
                if (sources[i].name=="Attack2") probes[2]={2,i-1,latest.step,true};
        }
        for (auto& probe:probes) probe.scan(timeline);
    }
    if (int sample=watch.scan(timeline);sample>=0) held=sample;
    if ((capture->smoke==1 && latest.draw==53) || (capture->smoke==2 && latest.draw==16)) held=end;
    ImGui::TextColored(mint,"GRAPH   /   %08X    G%u    %s",form,latest.graph,held<0?"LIVE":"TRACE HELD");
    if (ImGui::Button(held<0 ? "Hold trace" : "Go live")) {
        held=held<0 ? end : -1;
        watch.hit=false;
    }
    ImGui::SameLine();
    if (ImGui::Button("<")) held=max(0,(held<0?end:held)-1);
    ImGui::SameLine();
    if (ImGui::Button(">") && held>=0) held=min(held+1,end);
    ImGui::SameLine();
    int selected=held<0 ? end : held;
    ImGui::SetNextItemWidth(-1);
    if (ImGui::SliderInt("##step",&selected,0,end,"sample %d",ImGuiSliderFlags_AlwaysClamp)) held=selected;
    const auto& f=*timeline[selected];
    const auto& file=files[f.owner];
    ImGui::TextDisabled("Step %u   Draw %u    %u nodes   %u omitted",f.step,f.draw,f.count,f.omitted);
    ImGui::TextWrapped("%s",f.owner ? file.path.c_str() : "Unresolved behavior");
    if (desktop::editing() && desktop::state()->mode==desktop::idles) {
        if (!chooseIdle || !checkIdle) ImGui::TextColored(amber,"IDLE trace incomplete: hook unavailable");
        ImGui::TextDisabled("Signals: condition tests, selection and set lookups. File readiness unknown.");
    }
    watch.menu(latest);
    clockPanel(latest,timeline);
    edgePanel(latest,held<0);
    if (!desktop::bundled() || desktop::state()->mode!=desktop::idles) authorPanel(latest);
    if (watch.hit && held>=0) ImGui::TextColored(amber,"Trace breakpoint   /   game continues");
    const auto drops=atomic_ref(capture->dropped).load();
    if (drops) ImGui::TextColored(amber,"%u dropped observations",drops);
    if ((!desktop::bundled() || desktop::state()->mode!=desktop::idles) &&
        !capture->smoke && !gate.load() && !previewBusy() && ranges::find(file.events,"attackStart_Attack2")!=file.events.end() &&
        ImGui::Button("Replay Attack2")) animation::replay(form,"attackStart_Attack2");
    if (ImGui::BeginTabBar("graph")) {
        for (auto tab:{"States","Signals","Variables","Nodes","Source"}) {
            if (!ImGui::BeginTabItem(tab)) continue;
            const float available=ImGui::GetIO().DisplaySize.y-ImGui::GetCursorScreenPos().y-30;
            if (ImGui::BeginChild(tab,{0,max(available,70.f)})) {
                const string_view page=tab;
                if (page=="Signals") showSignals(f,false);
                else if (page=="Variables") showWords(f,selected ? timeline[selected-1] : nullptr);
                else if (page=="Source") {
                    for (unsigned i=0;i<f.count;++i) {
                        const auto& n=f.nodes[i];
                        const auto& src=sources[n.source];
                        if (!n.source) continue;
                        ImGui::PushID(int(i));
                        if (ImGui::TreeNodeEx("node",0,"%s   T%u > C%u",src.name.c_str(),n.original,n.clone)) {
                            ImGui::TextWrapped("%s  +0x%X",files[src.file].path.c_str(),src.offset);
                            ImGui::TextUnformatted(src.type.c_str());
                            ImGui::TextWrapped("%s",src.detail.c_str());
                            ImGui::TreePop();
                        }
                        ImGui::PopID();
                    }
                } else {
                    if (page=="States") {
                        showSignals(f,true);
                        ImGui::Separator();
                    }
                    for (unsigned i=0;i<f.count;++i) {
                        const auto& n=f.nodes[i];
                        if (page=="Nodes" || n.kind==1 || n.kind==2) showNode(n);
                    }
                }
            }
            ImGui::EndChild();
            ImGui::EndTabItem();
        }
        ImGui::EndTabBar();
    }
}
}
