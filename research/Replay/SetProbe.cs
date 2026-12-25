using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using HKSK.Cache;

internal static class SetProbe
{
    public static void Export(byte[] stock, string mode, bool index, string? project = null)
    {
        var data = AnimationSetDataFile.Parse(Encoding.UTF8.GetString(stock));
        if (!stock.AsSpan().SequenceEqual(Encoding.UTF8.GetBytes(data.Write())))
            throw new InvalidDataException("AnimationSetData did not round-trip");
        if (mode == "moving")
        {
            var attacks = data.Project("HorseProject")!.Sets.Sets.Single().Attacks.Attacks;
            var attack = attacks.Single(a => a.EventName == "attackStart_Attack2");
            if (attack.MovingAttack != 0) throw new InvalidDataException("Expected stationary Attack2");
            attack.MovingAttack = 1;
        }
        else if (mode != "stock")
        {
            var horse = data.Project("HorseProject")!.Sets;
            var files = horse.Sets.Single().Checksums;
            const string path = @"meshes\actors\horse\animations\attack2.hkx";
            var attack = HavokCrc.Triple(path);
            int position = files.Triples().Select((t, i) => (t, i)).Single(x => x.t == attack).i;
            files.Entries.RemoveRange(position * 3, 3);
            if (mode is "split" or "hands" or "paired")
            {
                var stance = new ProjectAttackBlock { SwapEvents = ["combatStanceStart"] };
                stance.Checksums.Add(path);
                if (mode is "hands" or "paired")
                {
                    stance.HandVariables.Variables.Add(new("iLeftHandType", 0, 0));
                    stance.HandVariables.Variables.Add(new("iRightHandType", 0, 0));
                    stance.Attacks = horse.Sets[0].Attacks;
                    horse.Sets[0].Attacks = new();
                }
                horse.SetFiles.Add("Stance.txt");
                horse.Sets.Add(stance);
                if (mode == "paired")
                {
                    // Same swap key, but reachable even if the graph has no hand variables.
                    var preload = new ProjectAttackBlock { SwapEvents = ["combatStanceStart"] };
                    preload.Checksums.Add(path);
                    horse.SetFiles.Add("Preload.txt");
                    horse.Sets.Add(preload);
                }
            }
        }
        byte[] source = Encoding.UTF8.GetBytes(data.Write());
        if (!index)
        {
            Console.OpenStandardOutput().Write(source);
            return;
        }

        var projects = data.Projects.Where(p => project == null || p.Stem.Equals(project, StringComparison.OrdinalIgnoreCase))
            .ToDictionary(p => p.Stem, p =>
        {
            int loaded = 0;
            return p.Sets.Sets.Select((s, disk) =>
            {
                if (s.Version != "V3") throw new InvalidDataException(s.Version);
                var files = s.Checksums.Triples().Count(t => t != ("0", "0", "0"));
                // AE 32669 rejects sets with no usable file IDs, compacting the array.
                int? runtime = files > 0 ? loaded++ : null;
                return new
                {
                    disk, runtime, name = p.Sets.SetFiles[disk], files,
                    events = s.SwapEvents, variables = s.HandVariables.Variables,
                    resources = project == null ? null : s.Checksums.Triples()
                        .Where(t => t != ("0", "0", "0")).Select(t => new[] { t.Name, t.Extension, t.Folder }),
                    attacks = s.Attacks.Attacks.Select(a => new { a.EventName, a.MovingAttack, a.Clips })
                };
            }).ToArray();
        });
        Console.WriteLine(JsonSerializer.Serialize(new { sha256 = Convert.ToHexStringLower(SHA256.HashData(source)), projects }));
    }
}
