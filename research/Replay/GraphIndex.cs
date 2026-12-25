using System.Text.Json;
using HKSK.Havok;
using HKX2;

static class GraphIndex
{
#if !IN_GAME
    // Stock archive probe. A synchronized child slot is not a bone map.
    public static void Paired(string path, byte[] bytes, byte[] driver, byte[] partner)
    {
        static HavokFile Load(byte[] raw) => HavokFile.Of((hkRootLevelContainer)Util.ReadHKX(raw));
        static object Compare(byte[] rig, IEnumerable<string> tracks)
        {
            var bones = Load(rig).All<hkaAnimationContainer>().Single().m_skeletons.First().m_bones
                .Select(b => b.m_name).ToArray();
            var cmp = StringComparer.OrdinalIgnoreCase;
            return new { bones = bones.Length, tracks = tracks.Count(),
                unmatched = tracks.Except(bones,cmp), unused = bones.Except(tracks,cmp) };
        }
        var file = Load(bytes);
        var animation = file.All<hkaAnimation>().Single();
        var binding = file.All<hkaAnimationBinding>().Single();
        var pair = PairedAnimation.From(path,file);
        if (!pair.IsCombined || !ReferenceEquals(binding.m_animation,animation) ||
            animation.m_numberOfTransformTracks != pair.Tracks.Count ||
            binding.m_transformTrackToBoneIndices.Count != 0 ||
            pair.Tracks.Distinct(StringComparer.OrdinalIgnoreCase).Count() != pair.Tracks.Count)
            throw new InvalidDataException("Expected a combined clip with unique identity-mapped tracks");
        Console.WriteLine(JsonSerializer.Serialize(new {
            path, hash = Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(bytes)),
            skeleton = pair.BoundSkeletonName, tracks = pair.Tracks.Count,
            roots = new[] { pair.RootTrack, pair.DriverRootTrack, pair.PartnerRootTrack },
            driver = Compare(driver,pair.DriverBones), partner = Compare(partner,pair.PartnerBones)
        }));
    }

    public static void Export(string root, Dictionary<string, Func<byte[]>> files)
    {
        var graphs = new List<object>();
        foreach (var (path, read) in files.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            if (!path.StartsWith(root + "/behaviors/", StringComparison.Ordinal) || !path.EndsWith(".hkx")) continue;
            var pack = new EventSources.Pack(read());
            var graph = pack.Objects.Values.OfType<hkbBehaviorGraph>().SingleOrDefault();
            // Some creature folders also contain empty behavior stubs.
            if (graph?.m_data?.m_stringData == null || graph.m_rootGenerator == null) continue;
            graphs.Add(Describe(path, pack, graph));
        }
        Console.WriteLine(JsonSerializer.Serialize(graphs));
    }

    public static void Project(string project, Dictionary<string, Func<byte[]>> files, Dictionary<string, string> sources)
    {
        var p = Walk(project,files);
        string? Origin(string path) => files.ContainsKey(path)
            ? sources.GetValueOrDefault(path, "Skyrim - Animations.bsa") : null;
        var slots = p.Slots.Select((path,index) => new { index,path,available=files.ContainsKey(path),origin=Origin(path) });
        var byPath = slots.ToLookup(s => s.path, s => s.index);
        object Binding(hkbClipGenerator clip)
        {
            string? path = string.IsNullOrEmpty(clip.m_animationName) ? null : p.Relative(clip.m_animationName);
            int[] candidates = path == null ? [] : byPath[path].ToArray();
            return new { path, slots = candidates, origin = path == null ? null : Origin(path) };
        }
        Console.WriteLine(JsonSerializer.Serialize(new {
            project=p.Project, character=p.Character, rig=p.Rig, bones=p.Bones,
            origins=p.Hashes.Keys.ToDictionary(k=>k,Origin), entry=p.Graphs[0].Path, hashes=p.Hashes,
            slots, references=p.References, graphs=p.Graphs.Select(g=>Describe(g.Path,g.Pack,g.Graph,Binding))
        }));
    }
#endif

    internal record Behavior(string Path, EventSources.Pack Pack, hkbBehaviorGraph Graph);
    internal record Reference(string path,uint offset,string target);
    internal record Layout(string Project,string Character,string Rig,int Bones,string[] Slots,
        Dictionary<string,string> Hashes,List<Reference> References,List<Behavior> Graphs,Func<string,string> Relative);

    // Follow the character's entry point, not the contents of a directory.
    // All keys address the resolved asset map; never open a path from an HKX.
    internal static Layout Walk(string project, Dictionary<string, Func<byte[]>> files)
    {
        string Key(string name)
        {
            string key = name.Replace('\\', '/').ToLowerInvariant();
            if (!key.StartsWith("meshes/actors/", StringComparison.Ordinal) ||
                !key.EndsWith(".hkx", StringComparison.Ordinal) || key.Contains(':') ||
                key.Split('/').Any(s => s is "" or "." or ".."))
                throw new InvalidDataException($"Invalid project asset: {name}");
            return key;
        }
        project = Key(project);
        string folder = project[..(project.LastIndexOf('/') + 1)];
        string Relative(string name)
        {
            // Paired clips commonly live in ..\SharedKillMoves. Resolve inside
            // the virtual asset map, keeping meshes/actors as the lower bound.
            var parts = folder.TrimEnd('/').Split('/').ToList();
            foreach (var part in name.Replace('\\', '/').Split('/'))
            {
                if (part == ".") continue;
                if (part == ".." && parts.Count <= 2) throw new InvalidDataException($"Outside actor assets: {name}");
                if (part == "..") parts.RemoveAt(parts.Count - 1);
                else parts.Add(part);
            }
            return Key(string.Join('/', parts));
        }
        var hashes = new Dictionary<string, string>();
        EventSources.Pack Read(string path)
        {
            if (!files.TryGetValue(path, out var read)) throw new InvalidDataException($"Missing HKX: {path}");
            var pack = new EventSources.Pack(read());
            hashes.Add(path, pack.Hash);
            return pack;
        }
        var characters = Read(project).Objects.Values.OfType<hkbProjectData>().Single().m_stringData?.m_characterFilenames;
        if (characters?.Count != 1) throw new InvalidDataException($"Expected one character: {project}");
        string character = Relative(characters[0]);
        var strings = Read(character).Objects.Values.OfType<hkbCharacterData>().Single().m_stringData
            ?? throw new InvalidDataException($"Missing character strings: {character}");
        string entry = Relative(strings.m_behaviorFilename);
        string rig = Relative(strings.m_rigName);
        var skeleton = Read(rig).Objects.Values.OfType<hkaAnimationContainer>().Single().m_skeletons.First();
        var slots = strings.m_animationNames.Select(Relative).ToArray();
        var graphs = new List<Behavior>();
        var active = new HashSet<string>();
        var visited = new HashSet<string>();
        var references = new List<Reference>();
        void Visit(string path)
        {
            if (active.Contains(path)) throw new InvalidDataException($"Behavior reference cycle: {path}");
            if (!visited.Add(path)) return;
            if (visited.Count > 128) throw new InvalidDataException("Too many behavior files");
            active.Add(path);
            var pack = Read(path);
            var graph = pack.Objects.Values.OfType<hkbBehaviorGraph>().SingleOrDefault();
            if (graph?.m_rootGenerator == null || graph.m_data?.m_stringData == null)
                throw new InvalidDataException($"Missing behavior root: {path}");
            graphs.Add(new(path,pack,graph));
            var seen = new HashSet<IHavokObject>(ReferenceEqualityComparer.Instance);
            var todo = new Stack<IHavokObject>();
            todo.Push(graph.m_rootGenerator);
            while (todo.TryPop(out var node))
            {
                if (!seen.Add(node)) continue;
                if (node is hkbBehaviorReferenceGenerator reference)
                {
                    string target = Relative(reference.m_behaviorName);
                    var offset = pack.Objects.Single(x => ReferenceEquals(x.Value, node)).Key;
                    references.Add(new(path,offset,target));
                    Visit(target);
                    continue;
                }
                foreach (var edge in HavokEdges.Of(node)) todo.Push(edge.Child);
            }
            active.Remove(path);
        }
        Visit(entry);
        return new(project,character,rig,skeleton.m_bones.Count,slots,hashes,references,graphs,Relative);
    }

#if !IN_GAME
    static object Describe(string path, EventSources.Pack pack, hkbBehaviorGraph graph,
                           Func<hkbClipGenerator, object>? binding = null)
    {
        var data = graph.m_data!;
        var strings = data.m_stringData!;
        var offsets = new Dictionary<object, int>(ReferenceEqualityComparer.Instance);
        foreach (var (offset, item) in pack.Objects) offsets.Add(item, checked((int)offset));
        int Key(object? o) => o == null ? -1 : offsets[o];
        object Symbol(string name, hkbVariableInfo info) => new
        {
            name,
            type = info.m_type,
            role = info.m_role.m_role,
            flags = info.m_role.m_flags
        };
        var variables = strings.m_variableNames.Select((name, i) => Symbol(name, data.m_variableInfos[i]));
        var properties = strings.m_characterPropertyNames.Select((name, i) => Symbol(name, data.m_characterPropertyInfos[i]));
        var eventFlags = strings.m_eventNames.Select((_, i) => data.m_eventInfos[i].m_flags);
        IEnumerable<object> Edges(hkbStateMachineTransitionInfoArray? array, int? from)
        {
            if (array == null) yield break;
            foreach (var t in array.m_transitions)
                yield return new
                {
                    from,
                    to = t.m_toStateId,
                    id = t.m_eventId,
                    priority = t.m_priority,
                    flags = (ushort)t.m_flags,
                    effect = Key(t.m_transition),
                    condition = Key(t.m_condition),
                    predicate = (t.m_condition as hkbExpressionCondition)?.m_expression,
                    nestedFrom = t.m_fromNestedStateId,
                    nestedTo = t.m_toNestedStateId
                };
        }
        object? Details(hkbNode node) => node switch
        {
            hkbStateMachine m => new
            {
                start = m.m_startStateId,
                startMode = m.m_startStateMode,
                syncVariable = m.m_syncVariableIndex,
                states = m.m_states.Select(s => new
                {
                    id = s.m_stateId,
                    name = s.m_name,
                    enabled = s.m_enable,
                    generator = Key(s.m_generator)
                }),
                edges = m.m_states.SelectMany(s => Edges(s.m_transitions, s.m_stateId)).Concat(Edges(m.m_wildcardTransitions, null))
            },
            hkbBehaviorReferenceGenerator r => new { reference = r.m_behaviorName },
            BSSynchronizedClipGenerator s => new
            {
                child = Key(s.m_pClipGenerator),
                prefix = s.m_SyncAnimPrefix,
                lead = s.m_bLeadCharacter,
                ignoreMark = s.m_bSyncClipIgnoreMarkPlacement,
                reorient = s.m_bReorientSupportChar,
                rootMotion = s.m_bApplyMotionFromRoot,
                authoredBinding = s.m_sAnimationBindingIndex
            },
            hkbClipGenerator c => new
            {
                asset = c.m_animationName,
                binding = binding?.Invoke(c),
                triggers = c.m_triggers?.m_triggers.Select(t => new
                {
                    id = t.m_event.m_id,
                    time = t.m_localTime,
                    relative = t.m_relativeToEndOfClip
                })
            },
            hkbBlendingTransitionEffect b => new { duration = b.m_duration, curve = b.m_blendCurve },
            hkbEvaluateExpressionModifier e => new
            {
                expressions = e.m_expressions?.m_expressionsData.Select(x => new
                {
                    text = x.m_expression,
                    variable = x.m_assignmentVariableIndex,
                    eventId = x.m_assignmentEventIndex
                })
            },
            hkbModifierGenerator g => new { child = Key(g.m_generator), modifier = Key(g.m_modifier) },
            BSEventEveryNEventsModifier m => new {
                enabled = m.m_enable, input = m.m_eventToCheckFor.m_id, output = m.m_eventToSend.m_id,
                every = m.m_numberOfEventsBeforeSend, minimum = m.m_minimumNumberOfEventsBeforeSend,
                random = m.m_randomizeNumberOfEvents
            },
            BSiStateTaggingGenerator g => new { child = Key(g.m_pDefaultGenerator), tag = g.m_iStateToSetAs },
            _ => null
        };
        var nodes = pack.Objects.Values.OfType<hkbNode>().Select(n => new
        {
            offset = Key(n),
            name = n.m_name,
            type = n.GetType().Name,
            details = Details(n),
            bindings = n.m_variableBindingSet?.m_bindings.Select(b => new
            {
                member = b.m_memberPath,
                variable = b.m_variableIndex,
                kind = b.m_bindingType
            })
        });
        return new
        {
            path,
            hash = pack.Hash,
            name = graph.m_name,
            root = Key(graph.m_rootGenerator),
            data = Key(data),
            events = strings.m_eventNames,
            eventFlags,
            variables,
            properties,
            nodes
        };
    }
#endif
}
