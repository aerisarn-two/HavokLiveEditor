using System.Security.Cryptography;
using System.Text;
using HKSK.Cache;

record SetPatch(string Sha256, string Project, int Disk, int Loaded, string File,
                HandVariable[] Ranges, uint Hands, int Attack, string Event, string[] Clips, int Old, int Value)
{
    public byte[] Apply(byte[] original)
    {
        if (Convert.ToHexStringLower(SHA256.HashData(original)) != Sha256 ||
            Old is not (0 or 1) || Value != 1-Old || Disk < 0 || Loaded < 0 || Attack < 0)
            throw new InvalidDataException("Stale or invalid MovingAttack request");
        var data = AnimationSetDataFile.Parse(new UTF8Encoding(false, true).GetString(original));
        if (!original.AsSpan().SequenceEqual(Encoding.UTF8.GetBytes(data.Write())))
            throw new InvalidDataException("Noncanonical SetData; refusing unrelated rewrites");
        var project = data.Projects.Single(p => p.Stem == Project).Sets;
        var loaded = project.Sets.Where(s => s.Checksums.Triples().Any(t => t != ("0","0","0"))).ToList();
        var set = project.Sets[Disk];
        if (set.Version != "V3" || project.SetFiles[Disk] != File || loaded[Loaded] != set ||
            !set.HandVariables.Variables.SequenceEqual(Ranges) || Hands >> 16 > 12 || (Hands & 65535) > 12)
            throw new InvalidDataException("Set or hand range mismatch");
        // 32629: variable-only lookup in loaded order, then the one-set fallback.
        bool Matches(ProjectAttackBlock s) => s.HandVariables.Variables.Count > 0 &&
            s.HandVariables.Variables.All(v => v.Name.ToLowerInvariant() switch
            {
                "ilefthandtype" => v.Min <= (Hands & 65535) && (Hands & 65535) <= v.Max,
                "irighthandtype" => v.Min <= (Hands >> 16) && (Hands >> 16) <= v.Max,
                _ => s.Attacks.Attacks.Count > 0 && v.Min <= v.Max
            });
        var owner = loaded.FirstOrDefault(Matches) ?? (loaded.Count == 1 ? loaded[0] : null);
        var attack = set.Attacks.Attacks[Attack];
        if (owner != set || attack.EventName != Event || attack.MovingAttack != Old ||
            Clips.Length == 0 || !attack.Clips.SequenceEqual(Clips) ||
            set.Attacks.Attacks.Count(a => a.EventName.Equals(Event,StringComparison.OrdinalIgnoreCase)) != 1)
            throw new InvalidDataException("Stale or ambiguous race attack mapping");
        attack.MovingAttack = Value;
        var text = data.Write();
        var result = Encoding.UTF8.GetBytes(text);
        int i = original.AsSpan().CommonPrefixLength(result);
        if (result.Length != original.Length || i == result.Length || original[i] != '0'+Old ||
            result[i] != '0'+Value || !original.AsSpan(i+1).SequenceEqual(result.AsSpan(i+1)) ||
            AnimationSetDataFile.Parse(text).Projects.Single(p => p.Stem == Project)
                .Sets.Sets[Disk].Attacks.Attacks[Attack].MovingAttack != Value)
            throw new InvalidDataException("Expected a single MovingAttack digit change");
        return result;
    }
}
