using HKSK.Cache;

// AE 1.7.104: 65209 loads {X,Y} verbatim. 63823 inverts the authored sweep:
// find the blend parameter X for a desired speed Y, without sorting the file.
static class RuntimeSpeed
{
    public static float Query(SpeedEntry entry, float direction, float goal)
    {
        if (entry.Records.Count == 0) return goal;
        int heading = Search(entry.Records, direction, r => r.Direction);
        var points = entry.Records[heading == entry.Records.Count ? 0 : heading].Points;
        int i = Search(points, goal, p => p.Y);
        if (i == points.Count) return goal;
        var low = i == 0 ? default : points[i - 1];
        var high = points[i];
        float width = high.Y - low.Y;
        float t = Math.Abs(width) > 1.1920929e-7f ? (high.Y - goal) / width : 1f;
        return (1f - t) * high.X + t * low.X;
    }

    // Exact equality stops at the current midpoint, which matters on plateaus.
    private static int Search<T>(List<T> rows, float key, Func<T, float> value)
    {
        int lo = 0, hi = rows.Count - 1;
        while (lo <= hi)
        {
            int mid = lo + (hi - lo) / 2;
            float v = value(rows[mid]);
            if (v < key) lo = mid + 1;
            else if (v > key) hi = mid - 1;
            else return mid;
        }
        return lo;
    }
}
