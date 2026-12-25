using System.Numerics;
using System.Text;
using System.Text.Json;
using HKSK.Cache;

record AnimationPatch(string Project, string Clip, int Key, string Field, int Index, float Old, float Value)
{
    static AnimationDataProject Resolve(AnimationDataFile file, string project) =>
        file.Projects.Single(p => p.Stem.Equals(project, StringComparison.OrdinalIgnoreCase));

#if !IN_GAME
    public static void Inspect(AnimationDataFile file, string project)
    {
        var p = Resolve(file, project);
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            p.Stem, p.Block.Clips,
            Movements = p.Movements?.Movements.Select(m => new
            {
                m.CacheIndex, m.Duration,
                XYZ = m.Translations.Select(k => new[] { k.Time, k.Value.X, k.Value.Y, k.Value.Z }),
                Quat = m.Rotations.Select(k => new[] { k.Time, k.Value.X, k.Value.Y, k.Value.Z, k.Value.W })
            })
        }));
    }

#endif
    static float Stored(float v) => CacheText.ParseFloat(CacheText.Float(v));

    static void CheckTimes(IEnumerable<float> times)
    {
        float last = 0;
        foreach (float t in times)
        {
            float runtime = (float)(Half)Stored(t);
            if (!(runtime > last && float.IsFinite(runtime)))
                throw new InvalidDataException("Overlapping runtime motion keys");
            last = runtime;
        }
    }

    public byte[] Apply(byte[] original) => ApplyAll(original, [this]);

    public static byte[] ApplyAll(byte[] original, AnimationPatch[] edits)
    {
        var file = AnimationDataFile.Parse(new UTF8Encoding(false, true).GetString(original));
        if (!Encoding.UTF8.GetBytes(file.Write()).SequenceEqual(original))
            throw new InvalidDataException("Noncanonical AnimationData; refusing unrelated rewrites");
        foreach (var edit in edits) edit.ApplyTo(file);
        var text = file.Write();
        var result = Encoding.UTF8.GetBytes(text);
        if (original.SequenceEqual(result) || AnimationDataFile.Parse(text).Write() != text)
            throw new InvalidDataException("No representable change or failed AnimationData readback");
        return result;
    }

    void ApplyTo(AnimationDataFile file)
    {
        var project = Resolve(file, Project);
        var clip = project.Block.Clips.Single(c => c.Name == Clip);
        var motion = project.Movements!.Movements.Single(m => m.CacheIndex == Key);
        if (clip.CacheIndex != Key || !float.IsFinite(Value) || !float.IsFinite(Old) || Index < 0 ||
            Key is < 0 or > 32767 || Value == Old)
            throw new InvalidDataException("Invalid AnimationData edit");
        var xyz = motion.Translations;
        var quat = motion.Rotations;
        switch (Field)
        {
            case "Playback" when Index == 0 && clip.PlaybackSpeed == Old && Value is >= .01f and <= 8:
                clip.PlaybackSpeed = Value;
                break;
            case "Event" when Index < clip.Events.Count && clip.Events[Index].Time == Old:
                float span = (motion.Duration - clip.CropStartTime - clip.CropEndTime) / clip.PlaybackSpeed;
                float lower = Index == 0 ? 0 : clip.Events[Index-1].Time;
                float upper = Index+1 == clip.Events.Count ? span : Math.Min(span, clip.Events[Index+1].Time);
                if (!(clip.PlaybackSpeed > 0 && Stored(Value) != Old &&
                      Stored(Value) >= Math.Max(0, lower) && Stored(Value) <= upper))
                    throw new InvalidDataException("Event crosses a neighbor or clip boundary");
                clip.Events[Index] = clip.Events[Index] with { Time = Value };
                break;
            case "Travel" when Index == 0 && Old == 1 && Value is >= .25f and <= 2 && xyz.Count > 0:
                for (int i = 0; i < xyz.Count; i++)
                    xyz[i] = xyz[i] with { Value = xyz[i].Value * Value };
                break;
            case "Duration" when Index == 0 && Old == motion.Duration && Old > 0 && Value is >= .01f and <= 300:
                if (project.Block.Clips.Where(c => c.CacheIndex == Key).Any(c =>
                    c.CropStartTime + c.CropEndTime >= Stored(Value)))
                    throw new InvalidDataException("Duration too short for a shared clip");
                for (int i = 0; i < xyz.Count; i++) xyz[i] = xyz[i] with { Time = xyz[i].Time / Old * Value };
                for (int i = 0; i < quat.Count; i++) quat[i] = quat[i] with { Time = quat[i].Time / Old * Value };
                motion.Duration = Value;
                CheckTimes(xyz.Select(k => k.Time));
                CheckTimes(quat.Select(k => k.Time));
                break;
            case "X" or "Y" or "Z" when Index < xyz.Count && Math.Abs(Value) <= 100000:
                int axis = "XYZ".IndexOf(Field, StringComparison.Ordinal);
                var vector = xyz[Index].Value;
                if (vector[axis] != Old) throw new InvalidDataException("Stale translation key");
                vector[axis] = Value;
                xyz[Index] = xyz[Index] with { Value = vector };
                break;
            case "Yaw" when Index < quat.Count && Old == 0 && Math.Abs(Value) <= 180:
                var turn = Quaternion.CreateFromAxisAngle(Vector3.UnitZ, Value * MathF.PI / 180);
                var q = quat[Index].Value;
                if (Math.Abs(q.LengthSquared()-1) > .001f) throw new InvalidDataException("Invalid rotation");
                quat[Index] = quat[Index] with { Value = Quaternion.Normalize(turn * q) };
                break;
            default: throw new InvalidDataException("Stale or unsupported AnimationData edit");
        }
    }
}
