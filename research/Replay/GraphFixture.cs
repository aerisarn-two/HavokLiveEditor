using HKSK.Behavior;
using HKSK.Havok;
using HKX2;

static class GraphFixture
{
    static GraphEditor Read(byte[] bytes) =>
        new(HavokFile.Of((hkRootLevelContainer)Util.ReadHKX(bytes)));

    static byte[] Write(GraphEditor editor) =>
        Util.WriteHKX(editor.File.Root,HKXHeader.SkyrimSE());

    // Keep the original rig, character slot order and cache identity. Only
    // the three private files are serialized, always into empty staging.
    public static void Isolate(string project,string character,string behavior,string folder,
                               string stem,string clip,float rate,bool probe=false)
    {
        if (!System.Text.RegularExpressions.Regex.IsMatch(stem,@"\Ahlelive[1-6]\z"))
            throw new InvalidDataException("Invalid revision");
        void Put(string name,byte[] bytes) {
            using var output=new FileStream(Path.Combine(folder,name),FileMode.CreateNew);
            output.Write(bytes);
        }
        var p=HavokFile.Load(project);
        var c=HavokFile.Load(character);
        var paths=p.All<hkbProjectStringData>().Single().m_characterFilenames;
        if (paths.Count!=1) throw new InvalidDataException("Expected one character");
        paths[0]=@"characters\"+stem+".hkx";
        c.All<hkbCharacterStringData>().Single().m_behaviorFilename=@"behaviors\"+stem+"behavior.hkx";
        var graph=Read(File.ReadAllBytes(behavior));
        if (graph.Reachable().OfType<hkbBehaviorReferenceGenerator>().Any())
            throw new InvalidDataException("Separate referenced owners require their own contract");
        var root=graph.Graph.m_rootGenerator!;
        var original=root.m_name;
        var generator=graph.Reachable().OfType<hkbClipGenerator>().Single(x=>x.m_name==clip);
        if (probe) {
            // The authored speed stays at 1. Only a working BOOL -> REAL ->
            // member chain can produce 1.25 instead of the .75 initial value.
            if (generator.m_playbackSpeed!=1 || generator.m_variableBindingSet!=null)
                throw new InvalidDataException($"Probe requires an unbound unit-rate clip: {clip}");
            var speedIndex=graph.VariableIndex("Speed");
            if (speedIndex<0 || graph.Data.m_variableInfos[speedIndex].m_type!=(sbyte)VariableType.VARIABLE_TYPE_REAL ||
                graph.VariableIndex("hleProbeFast")>=0 || graph.VariableIndex("hleProbeRate")>=0 ||
                graph.Reachable().OfType<hkbEvaluateExpressionModifier>().Any(m=>m.m_name=="HLE_RateProbe"))
                throw new InvalidDataException("Probe requires REAL Speed and unused probe symbols");
            var hosts=graph.Reachable().OfType<hkbModifierList>()
                .Where(list=>list.m_enable && list.m_modifiers.OfType<BSSpeedSamplerModifier>().Any(m=>m.m_enable))
                .ToArray();
            if (hosts.Length!=1)
                throw new InvalidDataException("Probe requires one enabled modifier list containing a speed sampler");
            graph.BoolVariable("hleProbeFast");
            graph.RealVariable("hleProbeRate",.75f);
            hosts[0].m_modifiers.Add(
                graph.Expressions("HLE_RateProbe","hleProbeFast = Speed < 1",
                                  "hleProbeRate = cond(hleProbeFast,1.25,0.75)"));
            graph.Bind(generator,"playbackSpeed","hleProbeRate");
        }
        var before=Write(graph);
        root.m_name=stem+"Root";
        float speed=generator.m_playbackSpeed;
        if (rate!=0) {
            if (!float.IsFinite(rate) || rate<.5f || rate>2f ||
                generator.m_variableBindingSet?.m_bindings.Any(b=>b.m_memberPath=="playbackSpeed")==true)
                throw new InvalidDataException("Expected unbound playback in [0.5,2]");
            generator.m_playbackSpeed=rate;
        }
        var bytes=Write(graph);
        var check=Read(bytes);
        var read=check.Reachable().OfType<hkbClipGenerator>().Single(x=>x.m_name==clip);
        if (read.m_playbackSpeed!=generator.m_playbackSpeed || check.Graph.m_rootGenerator!.m_name!=root.m_name)
            throw new InvalidDataException("Private revision readback failed");
        read.m_playbackSpeed=speed;
        check.Graph.m_rootGenerator.m_name=original;
        if (!Write(check).SequenceEqual(before)) throw new InvalidDataException("Unexpected HKX changes");
        Put(stem+"project.hkx",Util.WriteHKX(p.Root,HKXHeader.SkyrimSE()));
        Put(stem+".hkx",Util.WriteHKX(c.Root,HKXHeader.SkyrimSE()));
        Put(stem+"behavior.hkx",bytes);
        Console.WriteLine((probe ? 1.25f : generator.m_playbackSpeed).ToString(System.Globalization.CultureInfo.InvariantCulture));
    }

    public static byte[] Reference(byte[] bytes, bool child, bool isolated, string? action=null)
    {
        const string path = @"Behaviors\HLEProbe.hkx";
        var baseline = AddTransition(bytes,isolated,true,action);
        var graph = Read(baseline);
        var wrapper = graph.Require<hkbModifierGenerator>("HLE_ProbeMG");
        if (child)
        {
            graph.Graph.m_name = "HLEProbe";
            graph.Graph.m_rootGenerator = wrapper;
            // Only the probe emits this name. Move its slot in the child
            // to prove translation at link time; leave clip triggers intact.
            var names = graph.Strings.m_eventNames;
            var flags = graph.Data.m_eventInfos;
            var output = graph.Require<BSEventEveryNEventsModifier>("HLE_HitProbe").m_eventToSend;
            int slot = output.m_id;
            (names[0],names[slot]) = (names[slot],names[0]);
            (flags[0],flags[slot]) = (flags[slot],flags[0]);
            output.m_id = 0;
            var result = Write(graph);
            var check = Read(result);
            if (check.Graph.m_rootGenerator?.m_name!="HLE_ProbeMG" ||
                check.EventName(0)!=Marker(action) || check.EventName(slot)!="moveStart" ||
                check.Require<BSEventEveryNEventsModifier>("HLE_HitProbe").m_eventToSend.m_id!=0 ||
                check.Require<hkbClipGenerator>("Attack2").m_triggers!.m_triggers.Single().m_event.m_id!=18 ||
                !Write(check).AsSpan().SequenceEqual(result))
                throw new InvalidDataException("Invalid referenced behavior");
            return result;
        }
        var state = graph.Require<hkbStateMachine>("Attack1Behavior").m_states.Single(s=>s.m_stateId==2);
        state.m_generator = new hkbBehaviorReferenceGenerator { m_name="HLE_ProbeRef",m_behaviorName=path };
        var root = Write(graph);
        var readback = Read(root);
        var added = readback.Require<hkbStateMachine>("Attack1Behavior").m_states.Single(s=>s.m_stateId==2);
        if (added.m_generator is not hkbBehaviorReferenceGenerator reference || reference.m_behaviorName!=path)
            throw new InvalidDataException("Lost behavior reference");
        wrapper.m_generator = readback.Require<hkbClipGenerator>("Attack2");
        added.m_generator = wrapper;
        if (!Write(readback).AsSpan().SequenceEqual(baseline))
            throw new InvalidDataException("Reference rollback changed the nested branch");
        return root;
    }

    static string Marker(string? action) => action==null ? "cannedTurnStrafeLeft90" : action+"_Hit";

    static void AddBranch(GraphEditor edit,string? action)
    {
        var machine = edit.Require<hkbStateMachine>("Attack1Behavior");
        var clip = edit.Require<hkbClipGenerator>("Attack2");
        if (machine.m_states.Count!=2 || machine.m_startStateId!=0 ||
            !ReferenceEquals(machine.m_states.Single(s=>s.m_stateId==1 && s.m_enable).m_generator,clip) ||
            edit.EventIndex("HitFrame")!=25 || edit.EventIndex("cannedTurnStrafeLeft90")!=46)
            throw new InvalidDataException("Unexpected nested machine or probe symbols");
        // Reuse a dormant event in this stock fixture only. Keep the existing
        // clip and its binding; never edit the generator shared by states 1/2.
        var probe = edit.EveryN("HLE_HitProbe","HitFrame",Marker(action),1,1,false);
        edit.State(machine,"HLE_ProbedAttack",edit.Modified("HLE_ProbeMG",probe,clip),2);
    }

    static void CheckAndRemoveBranch(GraphEditor edit,string? action)
    {
        var machine = edit.Require<hkbStateMachine>("Attack1Behavior");
        var state = machine.m_states.Last();
        if (machine.m_states.Count!=3 || state.m_stateId!=2 || !state.m_enable ||
            state.m_name!="HLE_ProbedAttack" || state.m_generator is not hkbModifierGenerator mg ||
            mg.m_name!="HLE_ProbeMG" || !ReferenceEquals(mg.m_generator,machine.m_states.Single(s=>s.m_stateId==1).m_generator) ||
            mg.m_modifier is not BSEventEveryNEventsModifier probe || !probe.m_enable || probe.m_name!="HLE_HitProbe" ||
            probe.m_eventToCheckFor.m_id!=25 || probe.m_eventToSend.m_id!=(action==null ? 46 : 142) ||
            edit.EventName(probe.m_eventToSend.m_id)!=Marker(action) ||
            probe.m_numberOfEventsBeforeSend!=1 || probe.m_minimumNumberOfEventsBeforeSend!=1 ||
            probe.m_randomizeNumberOfEvents)
            throw new InvalidDataException("Lost nested branch or event probe on readback");
        machine.m_states = machine.m_states.SkipLast(1).ToArray();
    }

    public static byte[] AddTransition(byte[] bytes, bool isolated=false, bool branch=false, string? action=null)
    {
        var source = new EventSources.Pack(bytes);
        if (source.Hash!="4c8bb97e7cff2bce9a19ceb78fa72193fa7a2afeaf88e2747e3c08371648fb2c")
            throw new InvalidDataException("Expected stock HorseBehavior");
        var edit = Read(bytes);
        var baseline = Write(edit);
        string input = isolated ? "IdleChairSitting" : action ?? "HLE_Attack2";
        var root = edit.Require<hkbStateMachine>("RootBehavior");
        var from = root.m_states.Single(s=>s.m_stateId==0 && s.m_enable);
        var to = root.m_states.Single(s=>s.m_stateId==21 && s.m_enable);
        var original = from.m_transitions!.m_transitions.Single(t=>t.m_eventId==edit.EventIndex("attackStart_Attack2"));
        int next = edit.Strings.m_eventNames.Count;
        if ((isolated ? edit.EventIndex(input)!=132 : edit.EventIndex(input)>=0) ||
            next!=edit.Data.m_eventInfos.Count || original.m_toStateId!=to.m_stateId ||
            original.m_transition?.m_name!="FastReset" || original.m_condition!=null || original.m_toNestedStateId!=1)
            throw new InvalidDataException("Unexpected source transition");
        if (isolated) edit.Require<hkbStateMachine>("HorseRootBehavior").m_name="HLE01RootBehavior";
        if (action!=null) {
            if (isolated || next!=141 || action.Length is <5 or >56 || !action.StartsWith("HLE_",StringComparison.Ordinal) ||
                action.Any(c=>c!='_' && !char.IsAsciiLetterOrDigit(c)) ||
                edit.Strings.m_eventNames.Any(n=>n.Equals(action,StringComparison.OrdinalIgnoreCase) ||
                    n.Equals(Marker(action),StringComparison.OrdinalIgnoreCase)))
                throw new InvalidDataException("Expected a unique HLE_ event (letters, digits and underscores)");
            edit.Event(input);
        }
        if (branch) AddBranch(edit,action);
        int nested = branch ? 2 : 1;
        edit.Transition(from,input,to,original.m_transition,toNestedStateId:nested);
        var candidate = Write(edit);
        var check = Read(candidate);
        var edges = check.Require<hkbStateMachine>("RootBehavior").m_states.Single(s=>s.m_stateId==0).m_transitions!;
        var added = edges.m_transitions.Last();
        var stock = edges.m_transitions.Single(t=>t.m_eventId==check.EventIndex("attackStart_Attack2"));
        int id = isolated ? 132 : next;
        if (check.EventIndex(input)!=id || check.Data.m_eventInfos.Count!=next+(isolated ? 0 : branch && action!=null ? 2 : 1) ||
            added.m_eventId!=id || added.m_toStateId!=21 || added.m_toNestedStateId!=nested ||
            added.m_flags!=stock.m_flags || added.m_condition!=null || !ReferenceEquals(added.m_transition,stock.m_transition))
            throw new InvalidDataException("Lost transition or binding on readback");
        edges.m_transitions = edges.m_transitions.SkipLast(1).ToArray();
        if (branch) CheckAndRemoveBranch(check,action);
        if (isolated) check.Require<hkbStateMachine>("HLE01RootBehavior").m_name="HorseRootBehavior";
        else
        {
            check.Strings.m_eventNames = check.Strings.m_eventNames.Take(next).ToArray();
            check.Data.m_eventInfos = check.Data.m_eventInfos.Take(next).ToArray();
        }
        if (!Write(check).AsSpan().SequenceEqual(baseline))
            throw new InvalidDataException("Undo did not reproduce the serialized baseline");
        return candidate;
    }
}
