using System.Security.Cryptography;
using System.Text.Json;
using HKSK.Cache;
using HKSK.Havok;
using HKFBX.Codec;
using HKFBX.Hkx;
using HKX2;

// Keep the original Skyrim SE packfile. Use HKX2's object offsets and follow the
// __data__ local fixups to the time word, including for inline array elements.
static class EventSources
{
    internal sealed class Pack
    {
        readonly byte[] bytes;
        readonly int start, length;
        readonly Dictionary<uint,uint> local = [];
        public readonly Dictionary<uint,IHavokObject> Objects;
        public readonly string Hash;

        public Pack(byte[] bytes)
        {
            this.bytes = bytes;
            Hash = Convert.ToHexStringLower(SHA256.HashData(bytes));
            var reader = new PackFileDeserializer();
            reader.Deserialize(new BinaryReaderEx(bytes), out Objects);
            if (reader._header is not { PointerSize: 8, Endian: 1, SectionOffset: -1,
                                        ContentsVersionString: "hk_2010.2.0-r1" })
                throw new InvalidDataException("Expected a Skyrim SE HKX");
            const int section = 0x40 + 2 * 48;
            if (!bytes.AsSpan(section,8).SequenceEqual("__data__"u8)) throw new InvalidDataException("Wrong section");
            start = BitConverter.ToInt32(bytes, section+20);
            length = BitConverter.ToInt32(bytes, section+24);
            int end = BitConverter.ToInt32(bytes, section+28);
            if (start < 0 || length < 0 || end < length || end > bytes.Length-start)
                throw new InvalidDataException("Invalid local fixups");
            for (int i = length; i <= end-8; i+=8)
            {
                uint src = BitConverter.ToUInt32(bytes,start+i);
                if (src != uint.MaxValue) local.Add(src,BitConverter.ToUInt32(bytes,start+i+4));
            }
        }

        public uint Array(uint owner, uint offset) => local[checked(owner+offset)];
        public int Absolute(uint offset) => checked(start+(int)offset);

        public int Time(uint array, int index, int stride, float expected)
        {
            int offset = checked((int)array + index*stride);
            if (offset > length-4 || offset%4 != 0 || !float.IsFinite(expected) ||
                BitConverter.ToSingle(bytes,start+offset) != expected)
                throw new InvalidDataException("HKX time offset mismatch");
            return start+offset;
        }
    }

#if !IN_GAME
    // Generate a trusted, fixed-layout reference once. The live watcher accepts
    // only changes inside its transform array; no parsing partial files in-game.
    public static void IdleTemplate(string source, string output)
    {
        var (spline, mapping, _, annotations) = HkxAnimationFile.ReadAnimationWithEvents(source);
        var samples = new MopperAnimationCodec().Decompress(spline) with { TrackToBone = mapping };
        if (samples.TrackCount != 53 || samples.FrameCount != 121 || samples.Duration != 4 ||
            samples.Floats.Length != 0 || mapping.Count != 0 || annotations.Any(t => t.Events.Count != 0))
            throw new InvalidDataException("Expected the unannotated HorseProject idle");
        UncompressedAnimation.Write(source,samples,output);
        var pack = new Pack(File.ReadAllBytes(output));
        var (owner, item) = pack.Objects.Single(o => o.Value is hkaAnimation);
        var anim = (hkaInterleavedUncompressedAnimation)item;
        var binding = pack.Objects.Values.OfType<hkaAnimationBinding>().Single();
        if (binding.m_originalSkeletonName != "NPC Root [Root]" || binding.m_animation != anim ||
            binding.m_transformTrackToBoneIndices.Count != 0 || anim.m_transforms.Count != 53*121 ||
            anim.m_annotationTracks.Any(t => t.m_annotations.Count != 0) || anim.m_extractedMotion != null)
            throw new InvalidDataException("Invalid idle template");
        var id = HavokCrc.Triple(@"meshes\actors\horse\animations\idle.hkx");
        Console.WriteLine(JsonSerializer.Serialize(new {
            offset = pack.Absolute(pack.Array(owner,56)), pack.Hash, file = new[]{id.Name,id.Extension,id.Folder}
        }));
    }

#endif
    public record Occurrence(string Path, string Kind, int Offset, float Raw, bool Relative, string Text,
                      float? Previous = null, float? Next = null);
    public record Hit(string name, float time, Occurrence source);
    public record Record(string project, string clip, string animation, float Duration, float span,
                         List<Hit> occurrences, int flags, int mode, float enforced);
    public record Catalog(string root, Dictionary<string,string> hashes, List<Record> records);

    static string? EventName(string name, IList<string> names)
    {
        while (!names.Contains(name, StringComparer.OrdinalIgnoreCase))
        {
            int i = name.LastIndexOf('.');
            if (i < 0) return null;
            name = name[..i];
        }
        return name;
    }

#if !IN_GAME
    public static void Index(AnimationDataFile cache, string stem, Dictionary<string,Func<byte[]>> files) =>
        Console.WriteLine(JsonSerializer.Serialize(Resolve(cache,stem,files)));
#endif
    public static Catalog Resolve(AnimationDataFile cache, string stem, Dictionary<string,Func<byte[]>> files)
    {
        string suffix = "/" + stem.ToLowerInvariant() + ".hkx";
        var records = new List<Record>();
        var hashes = new Dictionary<string,string>();
        var animations = new Dictionary<string,(float Duration,List<Occurrence> Events)>();
        Pack Read(string path)
        {
            var pack = new Pack(files[path]());
            hashes[path] = pack.Hash;
            return pack;
        }
        // A character or a behavior can have the same basename as its project.
        var projects = files.Keys.Where(k => k.StartsWith("meshes/actors/") && k.EndsWith(suffix))
            .Where(k => Read(k).Objects.Values.OfType<hkbProjectData>().Any()).ToList();
        if (projects.Count != 1) throw new InvalidDataException($"No unique project HKX for {stem}");
        string root = projects[0][..^suffix.Length];
        string PathOf(string name) => root + "/" + name.Replace('\\','/').ToLowerInvariant();
        (float Duration,List<Occurrence> Events) Animation(string path)
        {
            if (animations.TryGetValue(path, out var saved)) return saved;
            var pack = Read(path);
            var (owner, item) = pack.Objects.Single(o => o.Value is hkaAnimation);
            var anim = (hkaAnimation)item;
            List<Occurrence> events = [];
            for (int i=0; i<anim.m_annotationTracks.Count; ++i)
            {
                var list = anim.m_annotationTracks[i].m_annotations;
                if (list.Count == 0) continue;
                uint array = pack.Array(checked(pack.Array(owner,40) + (uint)i*24),8);
                for (int j=0; j<list.Count; ++j)
                {
                    var a = list[j];
                    events.Add(new(path,"annotation",pack.Time(array,j,16,a.m_time),a.m_time,false,a.m_text,
                        j > 0 ? list[j-1].m_time : null, j+1 < list.Count ? list[j+1].m_time : null));
                }
            }
            return animations[path] = (anim.m_duration,events);
        }

        // Projects such as Dog and Wolf share a folder; count owners by actual
        // source path and offset, not by a project's movement index.
        foreach (var p in cache.Projects.Where(p => files.ContainsKey(PathOf(p.Stem+".hkx"))))
        foreach (var behavior in p.Block.Files.Where(f => f.StartsWith("behaviors",StringComparison.OrdinalIgnoreCase)))
        {
            var path = PathOf(behavior);
            var graph = Read(path);
            var names = graph.Objects.Values.OfType<hkbBehaviorGraphStringData>().Single().m_eventNames;
            foreach (var c in graph.Objects.Values.OfType<hkbClipGenerator>())
            {
                if (string.IsNullOrEmpty(c.m_animationName)) continue;
                var animPath = PathOf(c.m_animationName);
                if (!files.ContainsKey(animPath)) continue;
                var anim = Animation(animPath);
                float span = (anim.Duration-c.m_cropStartAmountLocalTime-c.m_cropEndAmountLocalTime) /
                             (c.m_playbackSpeed == 0 ? 1 : Math.Abs(c.m_playbackSpeed));
                List<Hit> occurrences = [];
                foreach (var a in anim.Events)
                    if (EventName(a.Text,names) is { } name)
                        occurrences.Add(new(name, Math.Min(a.Raw,span), a));
                if (c.m_triggers is { } triggers && triggers.m_triggers.Count > 0)
                {
                    var owner = graph.Objects.Single(o => ReferenceEquals(o.Value,triggers)).Key;
                    uint array = graph.Array(owner,16);
                    for (int i=0; i<triggers.m_triggers.Count; ++i)
                    {
                        var t = triggers.m_triggers[i];
                        var name = names[t.m_event.m_id];
                        var source = new Occurrence(path,"trigger",graph.Time(array,i,32,t.m_localTime),
                            t.m_localTime,t.m_relativeToEndOfClip,name);
                        occurrences.Add(new(name, source.Relative ? span+source.Raw : source.Raw, source));
                    }
                }
                records.Add(new(p.Stem,c.m_name,animPath,anim.Duration,span,occurrences,
                    (int)c.m_flags,(int)c.m_mode,c.m_enforcedDuration));
            }
        }
        return new(root,hashes,records);
    }
}
