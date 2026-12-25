using System.Numerics;
using System.Text.Json;
using HKFBX.Codec;
using HKFBX.Hkx;
using HKFBX.Model;
using HKSK.Cache;
using HKSK.Havok;
using HKSK.Model;
using HKSK.Speed;

// Model-space positions only. Keep the controller's motion separate.
static class Strides
{
    static SampledAnimation Read(string path)
    {
        if (UncompressedAnimation.Read(path) is { } raw) return raw;
        var (spline, mapping, _, annotations) = HkxAnimationFile.ReadAnimationWithEvents(path);
        return new MopperAnimationCodec().Decompress(spline) with {
            TrackToBone = mapping, Annotations = annotations
        };
    }

    static IEnumerable<float[][]> Positions(Skeleton rig, SampledAnimation clip)
    {
        var tracks = Enumerable.Range(0, clip.TrackCount).ToDictionary(clip.BoneForTrack);
        if (tracks.Keys.Any(i => i < 0 || i >= rig.Count)) throw new InvalidDataException("Wrong rig");
        var world = new Matrix4x4[rig.Count];
        for (int frame = 0; frame < clip.FrameCount; ++frame)
        {
            for (int i = 0; i < rig.Count; ++i)
            {
                var b = rig.Bones[i];
                var local = tracks.TryGetValue(i, out int track) ? clip[frame, track] : b.ReferencePose;
                var mat = Matrix4x4.CreateScale(local.Scale) * Matrix4x4.CreateFromQuaternion(local.Rotation)
                        * Matrix4x4.CreateTranslation(local.Translation);
                if (b.ParentIndex >= i) throw new InvalidDataException("Unsorted skeleton");
                world[i] = b.ParentIndex < 0 ? mat : mat * world[b.ParentIndex];
            }
            yield return world.Select(m => new[] {m.M41, m.M42, m.M43}).ToArray();
        }
    }

    public static void Export(string meshes)
    {
        var cache = SkyrimCache.Load(meshes);
        foreach (var set in cache.SetData.Projects)
        {
            if (set.Stem is "DefaultFemale" or "DefaultMale" or "FirstPerson") continue;
            var actor = cache.OpenActor(set.Stem)!;
            var rig = HkxAnimationFile.ReadSkeleton(actor.SkeletonPath!);
            var sampler = SpeedSampler.FromProject(actor);
            var names = (sampler?.Ladders ?? []).Where(l =>
                l.Name.Contains("Forward", StringComparison.OrdinalIgnoreCase) &&
                !new[] {"Left","Right","Levitate","Swim","Fly"}.Any(s =>
                    l.Name.Contains(s, StringComparison.OrdinalIgnoreCase)))
                .SelectMany(l => l.Ladder.Rungs).Select(r => r.Animation)
                .OfType<string>().ToHashSet(StringComparer.OrdinalIgnoreCase);
            foreach (var clip in actor.Data.Block.Clips)
                if ((set.Stem == "DragonProject" && clip.Name == "CLIP_Ground_Locomotion_Forward") ||
                    (set.Stem == "DwarvenSpiderCenturionProject" && clip.Name == "Forward_Walk") ||
                    (set.Stem == "AtronachStormProject" && clip.Name == "WalkF"))
                    names.Add(actor.Animations[clip.CacheIndex].FileStem);
            foreach (var name in names)
            {
                var slot = actor.Animation(name) ?? throw new InvalidDataException($"{set.Stem}: {name}");
                var clip = Read(actor.AnimationPath(slot)!);
                Console.WriteLine(JsonSerializer.Serialize(new { project = set.Stem, name,
                    binding = slot.Index, duration = clip.Duration, clip.Annotations,
                    positions = Positions(rig, clip) }));
            }
        }
    }
}
