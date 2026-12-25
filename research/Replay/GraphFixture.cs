using HKSK.Behavior;
using HKSK.Havok;
using HKX2;

static class GraphFixture
{
    static GraphEditor Read(byte[] bytes) =>
        new(HavokFile.Of((hkRootLevelContainer)Util.ReadHKX(bytes)));

    static byte[] Write(GraphEditor editor) =>
        Util.WriteHKX(editor.File.Root,HKXHeader.SkyrimSE());

    public static byte[] AddTransition(byte[] bytes, bool isolated=false)
    {
        var source = new EventSources.Pack(bytes);
        if (source.Hash!="4c8bb97e7cff2bce9a19ceb78fa72193fa7a2afeaf88e2747e3c08371648fb2c")
            throw new InvalidDataException("Expected stock HorseBehavior");
        var edit = Read(bytes);
        var baseline = Write(edit);
        string input = isolated ? "IdleChairSitting" : "HLE_Attack2";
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
        edit.Transition(from,input,to,original.m_transition,toNestedStateId:1);
        var candidate = Write(edit);
        var check = Read(candidate);
        var edges = check.Require<hkbStateMachine>("RootBehavior").m_states.Single(s=>s.m_stateId==0).m_transitions!;
        var added = edges.m_transitions.Last();
        var stock = edges.m_transitions.Single(t=>t.m_eventId==check.EventIndex("attackStart_Attack2"));
        int id = isolated ? 132 : next;
        if (check.EventIndex(input)!=id || check.Data.m_eventInfos.Count!=next+(isolated ? 0 : 1) ||
            added.m_eventId!=id || added.m_toStateId!=21 || added.m_toNestedStateId!=1 ||
            added.m_flags!=stock.m_flags || added.m_condition!=null || !ReferenceEquals(added.m_transition,stock.m_transition))
            throw new InvalidDataException("Lost transition or binding on readback");
        edges.m_transitions = edges.m_transitions.SkipLast(1).ToArray();
        if (isolated) check.Require<hkbStateMachine>("HLE01RootBehavior").m_name="HorseRootBehavior";
        else
        {
            check.Strings.m_eventNames = check.Strings.m_eventNames.SkipLast(1).ToArray();
            check.Data.m_eventInfos = check.Data.m_eventInfos.SkipLast(1).ToArray();
        }
        if (!Write(check).AsSpan().SequenceEqual(baseline))
            throw new InvalidDataException("Undo did not reproduce the serialized baseline");
        return candidate;
    }
}
