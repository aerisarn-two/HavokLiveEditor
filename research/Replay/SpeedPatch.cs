using HKSK.Cache;

// Keep the original file's directory text, including its exact newline convention.
record SpeedPatch(string Project, uint State, int Ordinal, float Heading, int Point, float OldX, float Y, float X)
{
    SpeedRecord Resolve(SpeedDataFile file)
    {
        int index = file.ProjectNames.Select((name, i) => (name, i)).Single(p =>
            p.name.Equals(Project, StringComparison.OrdinalIgnoreCase)).i;
        var records = file.Blocks[index].Entries.Single(e => e.Key == State && !e.IsEmpty).Records;
        if ((uint)Ordinal >= records.Count || records[Ordinal].Direction != Heading ||
            records.Count(r => r.Direction == Heading) != 1)
            throw new InvalidDataException("Heading changed");
        return records[Ordinal];
    }

    public byte[] Apply(SpeedDataFile file, byte[] original)
    {
        var record = Resolve(file);
        var points = record.Points;
        if ((uint)Point >= points.Count || points[Point] != new SpeedPoint(OldX, Y) ||
            !float.IsFinite(X) || X < 0 || X >= 10000 || X == OldX ||
            (Point > 0 && X < points[Point-1].X) || (Point+1 < points.Count && X > points[Point+1].X))
            throw new InvalidDataException("Stale or invalid X edit");
        var before = file.Write();
        points[Point] = points[Point] with { X = X };
        var after = file.Write();
        var patched = (byte[])original.Clone();
        // All project blocks are fixed-width binary fields counted backwards from EOF.
        // Locate this exact X via serialization rather than searching for a float value.
        int offset = -1;
        for (int i = 0; i < before.Length; ++i)
        {
            if (before[i] == after[i]) continue;
            int at = original.Length - (before.Length - i);
            if (offset < 0) offset = original.Length - ((before.Length - i + 3) & ~3);
            if (at < 0 || at >= offset + 4 || original[at] != before[i])
                throw new InvalidDataException("Unexpected SpeedData diff");
            patched[at] = after[i];
        }
        if (offset < 0 || BitConverter.ToSingle(original, offset) != OldX || BitConverter.ToSingle(patched, offset) != X)
            throw new InvalidDataException("Wrong X field");
        var check = SpeedDataFile.Parse(patched);
        if (Resolve(check).Points[Point] != new SpeedPoint(X, Y) || !check.Write().SequenceEqual(after))
            throw new InvalidDataException("SpeedData readback failed");
        foreach (var point in points)
        {
            float sample = check.Sample(Project, State, Heading, point.Y);
            if (!float.IsFinite(sample) || sample != RuntimeSpeed.Query(check.Block(Project)!.Entry(State)!, Heading, point.Y))
                throw new InvalidDataException("SpeedData replay mismatch");
        }
        return patched;
    }
}
