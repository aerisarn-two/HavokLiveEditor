using System.Text.Json;
using HKSK.Cache;
using HKSK.Model;
using HKSK.Speed;
using HKSK.Havok;
using HKX2;
using Mutagen.Bethesda.Skyrim;

static class Projects
{
    static IEnumerable<object> Sweep(SpeedProjectBlock block)
    {
        foreach (var e in block.Entries)
        {
            object Case(float d, float y) => new { state = e.Key, d, y, x = e.Sample(d, y) };
            foreach (var r in e.Records)
            {
                float last = 0;
                yield return Case(r.Direction, 0);
                foreach (var p in r.Points)
                {
                    yield return Case(r.Direction, p.Y);
                    yield return Case(r.Direction, (last + p.Y) / 2);
                    last = p.Y;
                }
                yield return Case(r.Direction, last + 1);
                yield return Case(MathF.BitIncrement(r.Direction), last * 0.41f);
            }
            yield return Case(0.975f, 35.25f);
        }
        yield return new { state = uint.MaxValue, d = 0f, y = 31.25f, x = 31.25f };
    }

    static string? Stem(string? path) => Path.GetFileNameWithoutExtension(path?.Replace('\\', '/'));

    record Candidate(string form, string? id, string race, string project, string projectPath);

    static IEnumerable<Candidate> Candidates(string data, params string[] extra)
    {
        string[] masters = ["Skyrim.esm", "Update.esm", "Dawnguard.esm", "HearthFires.esm", "Dragonborn.esm"];
        var races = new Dictionary<string, string?[]>();
        var npcs = new Dictionary<string, (string race, string? id, bool female)>();
        foreach (string master in masters.Concat(extra))
        {
            if (master!=Path.GetFileName(master) || master.Contains('\\') ||
                Path.GetExtension(master).ToLowerInvariant() is not (".esp" or ".esm" or ".esl"))
                throw new InvalidDataException($"Expected plugin filename: {master}");
            using var mod = SkyrimMod.CreateFromBinaryOverlay(Path.Combine(data, master), SkyrimRelease.SkyrimSE);
            foreach (var r in mod.Races)
                if (r.IsDeleted) races.Remove(r.FormKey.ToString());
                else races[r.FormKey.ToString()] =
                    [r.BehaviorGraph.Male?.File.GivenPath,r.BehaviorGraph.Female?.File.GivenPath];
            foreach (var n in mod.Npcs)
            {
                var key = n.FormKey.ToString();
                if (n.IsDeleted || !n.Template.IsNull) npcs.Remove(key);
                else npcs[key] = (n.Race.FormKey.ToString(), n.EditorID,
                                  n.Configuration.Flags.HasFlag(NpcConfiguration.Flag.Female));
            }
        }
        foreach (var (form,npc) in npcs)
        {
            var path = races.GetValueOrDefault(npc.race)?[npc.female ? 1 : 0];
            if (string.IsNullOrEmpty(path)) continue;
            string key = path.Replace('\\','/').ToLowerInvariant();
            if (!key.StartsWith("meshes/",StringComparison.Ordinal)) key = "meshes/"+key;
            yield return new Candidate(form,npc.id,npc.race,Stem(path)!,key);
        }
    }

    public static void GraphActor(string data,string form,string[] plugins)
    {
        var actor = Candidates(data,plugins).SingleOrDefault(c=>c.form.Equals(form,StringComparison.OrdinalIgnoreCase))
            ?? throw new InvalidDataException($"No direct NPC and race graph for {form}");
        Console.WriteLine(JsonSerializer.Serialize(actor));
    }

    public static void Rigs(string meshes)
    {
        var cache = SkyrimCache.Load(meshes);
        var rigs = cache.SetData.Projects.ToDictionary(set => set.Stem, set =>
        {
            var actor = cache.OpenActor(set.Stem)!;
            var rig = HavokFile.Load(actor.SkeletonPath!).First<hkaAnimationContainer>()!.m_skeletons[0];
            var sampler = SpeedSampler.FromProject(actor);
            return new
            {
                bones = rig.m_bones.Select((b, i) =>
                {
                    var p = rig.m_referencePose[i];
                    return new { name = b.m_name, parent = rig.m_parentIndices[i],
                                 offset = new[] {p.M11,p.M12,p.M13}, rotation = new[] {p.M21,p.M22,p.M23,p.M24},
                                 scale = new[] {p.M31,p.M32,p.M33} };
                }),
                ladders = sampler?.Ladders.Select(l => new { l.Name, l.Ladder.Synchronised,
                    steps = l.Ladder.Rungs.Select(r => new { r.Weight, r.Duration, r.Animation,
                        travel = new[] { r.Travel.X, r.Travel.Y, r.Travel.Z } }) })
            };
        });
        Console.WriteLine(JsonSerializer.Serialize(rigs));
    }

    public static void Export(string meshes, string data)
    {
        var cache = SkyrimCache.Load(meshes);
        var speed = cache.SpeedData ?? throw new InvalidDataException("Missing SpeedData");
        var names = cache.SetData.Projects.Select(p => p.Stem).Order().ToArray();
        if (names.Distinct().Count() != names.Length ||
            !names.SequenceEqual(cache.Actors().Select(a => a.Name).Order()) ||
            !names.SequenceEqual(speed.ProjectNames.Order())) throw new InvalidDataException("Project inventory mismatch");
        var projects = cache.SetData.Projects.Select(set =>
        {
            var actor = cache.OpenActor(set.Stem)!;
            if (!actor.HasHavok || actor.Behaviors.Count == 0) throw new InvalidDataException(set.Stem);
            var sampler = SpeedSampler.FromProject(actor);
            var block = speed.Block(set.Stem)!;
            var clips = actor.Data.Block.Clips;
            return new
            {
                name = set.Stem, sets = set.Sets.Sets.Count, clips = clips.Count,
                output = sampler?.SamplerOutput, axis = sampler?.SpeedVariable,
                ladders = sampler?.Ladders.Count, behaviors = actor.Behaviors.Count,
                states = block.Entries.Select(e => new { e.Key, headings = e.Records.Count,
                    points = e.Records.Sum(r => r.Points.Count) }),
                queries = Sweep(block),
                motions = actor.Data.Movements!.Movements.Select(m => new {
                    key = m.CacheIndex, duration = m.Duration, travel = m.Travel,
                    names = clips.Where(c => c.CacheIndex == m.CacheIndex).Select(c => c.Name).Distinct(),
                    xyz = m.Translations.Select(k => new[] { k.Time, k.Value.X, k.Value.Y, k.Value.Z }),
                    quat = m.Rotations.Select(k => new[] { k.Time, k.Value.X, k.Value.Y, k.Value.Z, k.Value.W })
                })
            };
        });
        Console.WriteLine(JsonSerializer.Serialize(new { projects, candidates = Candidates(data) }));
    }
}
