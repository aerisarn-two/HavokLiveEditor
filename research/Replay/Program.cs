using System.Text.Json;
using HKSK.Cache;
using Mutagen.Bethesda;
using Mutagen.Bethesda.Archives;
using Mutagen.Bethesda.Skyrim;

if (args.Length < 2)
{
    Console.Error.WriteLine("Usage: Replay <Data> [--preview <hex form> | --cold] <trace.jsonl> [...] " +
                            "| --curves <project> <state> | --motion <project> <clip> [...] " +
            "| --movt [additional plugins in load order ...] | --export <empty sandbox meshes folder> | --projects " +
            "| --rigs | --strides | --speed-bytes | --cache <source> [--actor-curves | --patch-point | <trace.jsonl>] " +
            "| --animation-bytes | --animation <source> <project> | --patch-animation <source> | --graph-events <actor folder> [clip] " +
            "| --event-index <source> <project> | --actor-hkx <path> | --patch-events <source> " +
            "| --set-index [stock|omit|split|hands|paired|moving] | --set-fixture <stock|omit|split|hands|paired|moving> " +
            "| --set-bytes | --set-file-index <source> <project> | --patch-set <source> " +
            "| --set-test-patch <source> <omit|split|hands|paired|moving> | --idle-template <source> <output> " +
            "| --hkx-pose <source> <output> | --reload-index <project> | --reload-inventory | --graph-index <actor root> " +
            "| --graph-project <project HKX> [additional BSAs in load order ...] | --graph-actor <FormKey> [plugins ...] | --graph-fixture [isolated|branch|branch-private] " +
            "| --paired-layout <animation> <driver rig> <partner rig> | --graph-reference <root|child> [isolated] " +
            "| --tune-graph <behavior> <profile.json> <new.hkx> <preview|bake>");
    return 2;
}

if (args is [_, "--tune-graph", var sourceGraph, var tuneProfile, var targetGraph, "preview" or "bake"])
{
    try {
        GraphTuning.Export(sourceGraph,tuneProfile,targetGraph,args[5]=="preview");
        return 0;
    } catch(Exception error) when(error is InvalidDataException or IOException or JsonException
                                  or InvalidOperationException or ArgumentException or FormatException) {
        Console.Error.WriteLine("Graph tuning: "+error.Message);
        return 2;
    }
}
if (args is [_, "--live-graph", var projectFile, var characterFile, var behaviorFile, var destination,
             var revisionStem, var clipName, var playback])
{
    GraphFixture.Isolate(projectFile,characterFile,behaviorFile,destination,revisionStem,clipName,
                         playback=="probe" ? 0 : float.Parse(playback,System.Globalization.CultureInfo.InvariantCulture),
                         playback=="probe");
    return 0;
}
if (args is [_, "--graph-actor", var actorKey, ..])
{
    Projects.GraphActor(args[0],actorKey,args[3..]);
    return 0;
}
if (args[1] == "--movt")
{
    string[] masters = ["Skyrim.esm", "Update.esm", "Dawnguard.esm", "HearthFires.esm", "Dragonborn.esm"];
    var records = new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase);
    foreach (var plugin in masters.Concat(args.Skip(2)))
    {
        using var mod = SkyrimMod.CreateFromBinaryOverlay(Path.Combine(args[0], plugin), SkyrimRelease.SkyrimSE);
        foreach (var m in mod.MovementTypes)
        {
            string key = m.FormKey.ToString();
            if (m.IsDeleted) records.Remove(key);
            else records[key] = new
            {
                source = Path.GetFileName(plugin), m.EditorID, m.Name,
                m.ForwardWalk, m.ForwardRun, m.BackWalk, m.BackRun,
                m.LeftWalk, m.LeftRun, m.RightWalk, m.RightRun
            };
        }
    }
    Console.WriteLine(JsonSerializer.Serialize(records));
    return 0;
}

// The probe uses the stock game profile. Other mod load orders need their own asset resolver.
if (args is [_, "--reload-motion-fixture", var motionSource, var motionOutput])
{
    Reload.MotionFixture(motionSource,motionOutput);
    return 0;
}
if (args is [_, "--hkx-pose", var poseSource, var poseOutput])
{
    Reload.Export(poseSource,poseOutput);
    return 0;
}
if (args is [_, "--idle-template", var idleSource, var idleOutput])
{
    EventSources.IdleTemplate(idleSource, idleOutput);
    return 0;
}
if (args is [_, "--patch-set", var setSource])
{
    var patch = JsonSerializer.Deserialize<SetPatch>(Console.In.ReadToEnd())!;
    Console.OpenStandardOutput().Write(patch.Apply(File.ReadAllBytes(setSource)));
    return 0;
}
if (args is [_, "--set-file-index", var setPath, var setProject])
{
    SetProbe.Export(File.ReadAllBytes(setPath), "stock", true, setProject);
    return 0;
}
if (args is [_, "--set-test-patch", var original, "omit" or "split" or "hands" or "paired" or "moving"])
{
    SetProbe.Export(File.ReadAllBytes(original), args[3], false);
    return 0;
}
var archive = Archive.CreateReader(GameRelease.SkyrimSE, Path.Combine(args[0], "Skyrim - Animations.bsa"));
if (args is [_, "--paired-layout", var animationPath, var driverRig, var partnerRig])
{
    byte[] Read(string path) => archive.Files.Single(f =>
        f.Path.Replace('\\','/').Equals(path, StringComparison.OrdinalIgnoreCase)).GetBytes();
    GraphIndex.Paired(animationPath, Read(animationPath), Read(driverRig), Read(partnerRig));
    return 0;
}
if (args is [_, "--graph-fixture"] or [_, "--graph-fixture","isolated" or "branch" or "branch-private"]
    or [_, "--graph-reference","root" or "child"] or [_, "--graph-reference","root" or "child","isolated"])
{
    var horse = archive.Files.Single(f => f.Path.Replace('\\','/').Equals(
        "meshes/actors/horse/behaviors/horsebehavior.hkx", StringComparison.OrdinalIgnoreCase));
    var fixtureBytes = args[1]=="--graph-reference"
        ? GraphFixture.Reference(horse.GetBytes(),args[2]=="child",args.Length==4)
        : GraphFixture.AddTransition(horse.GetBytes(),args.Last() is "isolated" or "branch-private",
                                     args.Last() is "branch" or "branch-private");
    Console.OpenStandardOutput().Write(fixtureBytes);
    return 0;
}
if (args is [_, "--set-index" or "--set-bytes"] or [_, "--set-index" or "--set-fixture", "stock" or "omit" or "split" or "hands" or "paired" or "moving"])
{
    var setBytes = archive.Files.Single(f => f.Path.Replace('\\', '/')
        .Equals("meshes/animationsetdatasinglefile.txt", StringComparison.OrdinalIgnoreCase)).GetBytes();
    SetProbe.Export(setBytes, args.Length == 3 ? args[2] : "stock", args[1] == "--set-index");
    return 0;
}
if (args[1] is "--event-index" or "--reload-index" or "--reload-inventory" or "--graph-index" or "--graph-project")
{
    var assets = archive.Files.Where(f => f.Path.EndsWith(".hkx", StringComparison.OrdinalIgnoreCase))
        .ToDictionary(f => f.Path.Replace('\\','/').ToLowerInvariant(), f => new Func<byte[]>(() => f.GetBytes()));
    if (args[1]=="--reload-inventory")
        Reload.Inventory(assets);
    else
    {
        var sources = new Dictionary<string,string>();
        if (args[1]=="--graph-project")
            foreach (var path in args.Skip(3))
                foreach (var file in Archive.CreateReader(GameRelease.SkyrimSE,path).Files)
                    if (file.Path.EndsWith(".hkx",StringComparison.OrdinalIgnoreCase))
                    {
                        var key = file.Path.Replace('\\','/').ToLowerInvariant();
                        assets[key] = () => file.GetBytes();
                        sources[key] = path;
                    }
        foreach (var (key, path) in JsonSerializer.Deserialize<Dictionary<string,string>>(Console.In.ReadToEnd())!)
        {
            assets[key] = () => File.ReadAllBytes(path);
            sources[key] = path;
        }
        if (args[1]=="--graph-project") GraphIndex.Project(args[2],assets,sources);
        else if (args[1]=="--graph-index") GraphIndex.Export(args[2],assets);
        else if (args[1]=="--reload-index") Reload.Index(args[2],assets);
        else EventSources.Index(AnimationDataFile.Load(args[2]), args[3], assets);
    }
    return 0;
}
if (args is [_, "--actor-hkx", var asset])
{
    Console.OpenStandardOutput().Write(archive.Files.Single(f => f.Path.Replace('\\','/')
        .Equals(asset, StringComparison.OrdinalIgnoreCase)).GetBytes());
    return 0;
}
if (args is [_, "--graph-events", var folderName, ..])
{
    string root = $"meshes/actors/{folderName}/";
    var graphs = archive.Files.Where(f => f.Path.Replace('\\', '/').StartsWith(
        root+"behaviors/", StringComparison.OrdinalIgnoreCase) && f.Path.EndsWith(".hkx", StringComparison.OrdinalIgnoreCase))
        .Select(f => HKSK.Havok.HavokFile.Of((HKX2.hkRootLevelContainer)HKX2.Util.ReadHKX(f.GetBytes()), f.Path));
    if (args.Length == 3)
        Console.WriteLine(JsonSerializer.Serialize(graphs.SelectMany(f => f.All<HKX2.hkbBehaviorGraphStringData>())
            .SelectMany(s => s.m_eventNames).Distinct().Order()));
    else foreach (var graph in graphs)
    foreach (var clip in graph.All<HKX2.hkbClipGenerator>().Where(c => c.m_name == args[3]))
    {
        var names = graph.All<HKX2.hkbBehaviorGraphStringData>().Single().m_eventNames;
        var path = root + clip.m_animationName.Replace('\\', '/');
        var animation = archive.Files.Single(f => f.Path.Replace('\\', '/').Equals(path, StringComparison.OrdinalIgnoreCase));
        var file = HKSK.Havok.HavokFile.Of((HKX2.hkRootLevelContainer)HKX2.Util.ReadHKX(animation.GetBytes()));
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            behavior = graph.Path, animation = animation.Path,
            triggers = clip.m_triggers?.m_triggers.Select(t => new { name = names[t.m_event.m_id],
                time = t.m_localTime, fromEnd = t.m_relativeToEndOfClip }),
            annotations = file.All<HKX2.hkaAnimation>().SelectMany(a => a.m_annotationTracks)
                .SelectMany(t => t.m_annotations).Select(a => new { name = a.m_text, time = a.m_time })
        }));
    }
    return 0;
}
if (args is [_, "--animation-bytes"])
{
    Console.OpenStandardOutput().Write(archive.Files.Single(f => f.Path.Replace('\\', '/')
        .Equals("meshes/animationdatasinglefile.txt", StringComparison.OrdinalIgnoreCase)).GetBytes());
    return 0;
}
if (args is [_, "--animation", var source, var actorProject])
{
    AnimationPatch.Inspect(AnimationDataFile.Load(source), actorProject);
    return 0;
}
if (args is [_, "--patch-animation", var animationSource])
{
    var patch = JsonSerializer.Deserialize<AnimationPatch>(Console.In.ReadToEnd())
                ?? throw new InvalidDataException("Missing AnimationData edit");
    Console.OpenStandardOutput().Write(patch.Apply(File.ReadAllBytes(animationSource)));
    return 0;
}
if (args is [_, "--patch-events", var eventSource])
{
    var edits = JsonSerializer.Deserialize<AnimationPatch[]>(Console.In.ReadToEnd());
    if (edits is not { Length: > 0 } || edits.Any(e => e.Field != "Event" || e.Project != edits[0].Project) ||
        edits.Select(e => e.Clip).Distinct().Count() != edits.Length)
        throw new InvalidDataException("Expected one event per owning clip in a single project");
    Console.OpenStandardOutput().Write(AnimationPatch.ApplyAll(File.ReadAllBytes(eventSource), edits));
    return 0;
}
if (args is [_, "--projects" or "--rigs" or "--strides"])
{
    var temp = Directory.CreateTempSubdirectory("hle-projects-");
    try
    {
        foreach (var file in archive.Files)
        {
            string path = file.Path.Replace('\\', '/').ToLowerInvariant();
            if (!(path.StartsWith("meshes/actors/") && path.EndsWith(".hkx")) &&
                path is not ("meshes/animationdatasinglefile.txt" or "meshes/animationsetdatasinglefile.txt"
                             or "meshes/speeddatasinglefile.txt")) continue;
            if (path.Split('/').Contains("..")) throw new InvalidDataException(path);
            var dest = Path.Combine(temp.FullName, path);
            Directory.CreateDirectory(Path.GetDirectoryName(dest)!);
            File.WriteAllBytes(dest, file.GetBytes());
        }
        var meshes = Path.Combine(temp.FullName, "meshes");
        if (args[1] == "--strides") Strides.Export(meshes);
        else if (args[1] == "--rigs") Projects.Rigs(meshes);
        else Projects.Export(meshes, args[0]);
    }
    finally { temp.Delete(true); }
    return 0;
}
if (args is [_, "--motion", var stem, _, ..])
{
    var file = archive.Files.Single(f => f.Path.Replace('\\', '/')
        .Equals("meshes/animationdatasinglefile.txt", StringComparison.OrdinalIgnoreCase));
    var data = AnimationDataFile.Parse(System.Text.Encoding.UTF8.GetString(file.GetBytes()));
    var projectData = data.Projects.Single(p => p.Stem.Equals(stem, StringComparison.OrdinalIgnoreCase));
    var result = args.Skip(3).Distinct().ToDictionary(name => name, name =>
    {
        var clip = projectData.Block.Clips.Single(c => c.Name.Equals(name, StringComparison.OrdinalIgnoreCase));
        var movement = projectData.Movements?.For(clip.CacheIndex);
        return new
        {
            clip.CacheIndex, clip.PlaybackSpeed, clip.CropStartTime, clip.CropEndTime,
            movement = movement is null ? null : new
            {
                movement.Duration, movement.Travel,
                translations = movement.Translations.Select(k => new[] { k.Time, k.Value.X, k.Value.Y, k.Value.Z }),
                rotations = movement.Rotations.Select(k => new[] { k.Time, k.Value.X, k.Value.Y, k.Value.Z, k.Value.W })
            }
        };
    });
    Console.WriteLine(JsonSerializer.Serialize(result));
    return 0;
}
string? sourceFile = null;
if (args is [_, "--cache", var pathArg, _, ..])
{
    sourceFile = Path.GetFullPath(pathArg);
    args = [args[0], .. args.Skip(3)];
}
var bytes = sourceFile is not null ? File.ReadAllBytes(sourceFile) : archive.Files.Single(f =>
    f.Path.Replace('\\', '/').Equals($"meshes/{SpeedDataFile.FileName}", StringComparison.OrdinalIgnoreCase)).GetBytes();
var cache = SpeedDataFile.Parse(bytes);
if (args is [_, "--speed-bytes"])
{
    Console.OpenStandardOutput().Write(bytes);
    return 0;
}
if (args is [_, "--patch-point"])
{
    var patch = JsonSerializer.Deserialize<SpeedPatch>(Console.In.ReadToEnd())
                ?? throw new InvalidDataException("Missing SpeedData edit");
    Console.OpenStandardOutput().Write(patch.Apply(cache, bytes));
    return 0;
}
if (args is [_, "--actor-curves"])
{
    Console.WriteLine(JsonSerializer.Serialize(cache.ProjectNames.ToDictionary(name => name,
        name => cache.Block(name)!.Entries.Where(e => !e.IsEmpty))));
    return 0;
}
if (args is [_, "--curves", var project, var stateKey])
{
    var curves = cache.Block(project)?.Entry(uint.Parse(stateKey)) ?? throw new InvalidDataException("Unknown state");
    Console.WriteLine(JsonSerializer.Serialize(curves.Records));
    return 0;
}
bool cold = args[1] == "--cold";
string? target = args[1] == "--preview" ? Convert.ToUInt32(args[2], 16).ToString("X8") : null;
var traces = args.Skip(cold ? 2 : target is null ? 1 : 3).ToArray();
SpeedDataFile? edited = null;
if (cold || target is not null || args[1] == "--export")
{
    var copy = SpeedDataFile.Parse(bytes);
    var forward = copy.Block(target == "00000014" ? "DefaultMale" : "DefaultFemale")!.Entry(0)!.Records[0];
    if (forward.Direction != 0 || forward.Points[3].X != 76) throw new InvalidDataException("Unexpected source curve");
    forward.Points[3] = forward.Points[3] with { X = 70 };
    var export = copy.Write();
    forward.Points[3] = forward.Points[3] with { X = 76 };
    if (!copy.Write().SequenceEqual(bytes)) throw new InvalidDataException("Source does not round-trip");
    edited = SpeedDataFile.Parse(export);
    if (args is [_, "--export", var folder])
    {
        var path = Path.Combine(folder, SpeedDataFile.FileName);
        using (var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write)) file.Write(export);
        if (!SpeedDataFile.Load(path).Write().SequenceEqual(export)) throw new InvalidDataException("Export readback failed");
        Console.WriteLine($"Verified export: {path} (DefaultFemale/0/0 point 3, X 76 -> 70)");
        return 0;
    }
}
if (traces.Length == 0) return 2;
using var master = SkyrimMod.CreateFromBinaryOverlay(Path.Combine(args[0], "Skyrim.esm"), SkyrimRelease.SkyrimSE);
var cells = master.Cells.SelectMany(block => block.SubBlocks).SelectMany(block => block.Cells)
    .Where(cell => cell.EditorID is "WhiterunBanneredMare" or "PurewaterRun01" or "QASmoke");
var placements = cells.SelectMany(cell => cell.Persistent.Concat(cell.Temporary)).OfType<IPlacedNpcGetter>()
    .ToDictionary(n => n.FormKey.ID, n => n.Base.FormKey);
var actors = master.Npcs.Where(n => placements.ContainsValue(n.FormKey)).ToDictionary(n => n.FormKey, n => n.EditorID);

int failures = 0;
foreach (string trace in traces)
{
    var owners = new HashSet<(string, string)>();
    var affected = new HashSet<string>();
    int edits = 0, controls = 0, viewControls = 0, undo = 0, actorHits = 0, actorControls = 0;
    int rows = 0, curves = 0, changed = 0, forwardDifferences = 0;
    float maxError = 0;
    var revisions = new Dictionary<uint, SpeedDataFile> { [0] = cache };
    foreach (string line in File.ReadLines(trace))
    {
        var s = JsonSerializer.Deserialize<Sample>(line) ?? throw new InvalidDataException(line);
        if (owners.Add((s.project, s.form)))
        {
            string? identity = s.player ? "Player" : s.form.StartsWith("FF") ? "dynamic reference" :
                placements.TryGetValue(Convert.ToUInt32(s.form, 16), out var key) ? actors.GetValueOrDefault(key) : null;
            Console.WriteLine($"{s.project} {s.form}: {identity ?? "unresolved in stock test cells"}");
        }
        uint state = unchecked((uint)s.state);
        var entry = s.enabled ? cache.Block(s.project)?.Entry(state) : null;
        float expected = s.enabled ? cache.Sample(s.project, state, s.direction, s.goal) : s.goal;
        if (entry is not null && expected != RuntimeSpeed.Query(entry, s.direction, s.goal))
            throw new InvalidDataException($"HKSK disagrees with the 1.7.104 reference: {line}");
        if (s.actorEdit is not null || s.revision != 0)
        {
            if (!revisions.TryGetValue(s.revision, out var saved))
            {
                if (sourceFile is null) throw new InvalidDataException("Missing --cache for saved trace");
                saved = SpeedDataFile.Load(Path.Combine(Path.GetDirectoryName(sourceFile)!, $"{s.revision}.bin"));
                revisions.Add(s.revision, saved);
            }
            float effective = s.enabled ? saved.Sample(s.project, state, s.direction, s.goal) : s.goal;
            if (s.actorEdit is { } edit && s.form == edit.form && s.frame?.graph == edit.graph && s.state == edit.state)
            {
                entry = saved.Block(s.project)?.Entry(state);
                var points = entry?.Records.Single(r => r.Direction == edit.heading).Points
                             ?? throw new InvalidDataException($"No curve: {line}");
                int i = edit.point;
                if (i < 0 || i >= points.Count || !float.IsFinite(edit.x) || edit.x < 0 ||
                    (i > 0 && edit.x < points[i-1].X) || (i+1 < points.Count && edit.x > points[i+1].X))
                    throw new InvalidDataException($"Invalid point: {line}");
                var old = points[i];
                points[i] = old with { X = edit.x };
                effective = entry!.Sample(s.direction, s.goal);
                points[i] = old;
                if (effective != expected) actorHits++;
            }
            else if (s.actorEdit is not null) actorControls++;
            if (effective != s.effective) throw new InvalidDataException($"Unsafe actor preview: {line}");
        }
        else if (edited is not null)
        {
            if (s.editedX is not null && target != "00000014")
                throw new InvalidDataException($"Unexpected inspector revision: {line}");
            if (target == "00000014")
            {
                // Fixed A/B captures omit editedX, including after a manual reset in a prior trace.
                float x = s.editedX ?? 70;
                if (!(x > 67.5f && x < 80.5f))
                    throw new InvalidDataException($"Invalid inspector revision: {line}");
                var points = edited.Block("DefaultMale")!.Entry(0)!.Records[0].Points;
                points[3] = points[3] with { X = x };
            }
            float alternative = s.enabled ? edited.Sample(s.project, state, s.direction, s.goal) : s.goal;
            bool apply = cold || (s.phase == 1 && s.form == target);
            float effective = apply ? alternative : expected;
            if (s.effective != effective || s.phase is not (0 or 1 or 2) || (cold && s.phase != 0))
            {
                if (failures++ < 5) Console.Error.WriteLine($"Expected effective {effective:R}: {line}");
            }
            if (alternative != expected)
            {
                if (apply) { edits++; affected.Add(s.form); }
                else if (s.phase == 1) controls++;
                else if (s.phase == 2 && s.form == target) undo++;
            }
            if (target == "00000014" && s.player && s.form == target && s.phase == 1 &&
                s.project == "FirstPerson" && s.goal > 0 && s.effective == s.sampled) viewControls++;
            if (cold) expected = alternative;
        }
        else if (s.effective is not null && s.effective != expected && s.phase != 1)
            throw new InvalidDataException($"Unexpected override: {line}");
        if (entry is not null && Math.Abs(entry.SampleForward(s.direction, s.goal) - s.sampled) > 0.0001f)
            forwardDifferences++;
        float error = Math.Abs(expected - s.sampled);
        if (!float.IsFinite(error) || error > 0.0001f)
        {
            if (failures < 5) Console.Error.WriteLine($"Mismatch: expected {expected:R}, got {s.sampled:R}: {line}");
            failures++;
        }
        rows++;
        if (entry is not null) curves++;
        if (s.goal != s.sampled) changed++;
        maxError = Math.Max(maxError, error);
    }
    if (rows == 0) throw new InvalidDataException($"No samples in {trace}");
    if (actorHits + actorControls > 0)
        Console.WriteLine($"Actor widget: {actorHits} edited hits, {actorControls} bystander or state controls");
    if (edited is not null)
    {
        Console.WriteLine($"{edits} edited hits on {string.Join(", ", affected)}, {controls} same-curve controls, " +
                          $"{viewControls} first-person controls, {undo} undo hits");
        bool hasControl = target == "00000014" ? viewControls > 0 : controls > 0;
        if (cold ? affected.Count < 2 : edits == 0 || !hasControl || undo == 0)
        {
            Console.Error.WriteLine("Insufficient preview/restore or shared-file coverage");
            failures++;
        }
    }
    Console.WriteLine($"{trace}: {rows} queries, {curves} state matches, {changed} non-identity, " +
                      $"{forwardDifferences} differ from SampleForward, max runtime error {maxError:R}");
}
return failures == 0 ? 0 : 1;

record ActorEdit(string form, uint graph, int point, int state, float heading, float x);
record GraphFrame(uint graph);
record Sample(string form, bool player, string project, int state, float direction, float goal, float sampled,
              bool enabled, int? phase, float? effective, float? editedX, ActorEdit? actorEdit, GraphFrame? frame,
              uint revision);
