using HKX2;
using static Assets;

sealed unsafe partial class Editor
{
    // Resolve the winning rig and its actual parent transforms. The indices
    // below describe limbs, never positions in the runtime boneNodes array.
    void Calibration()
    {
        string[] feet=Stem switch {
            "DogProject" or "WolfProject" => ["Canine_LFrontLegToe","Canine_RFrontLegToe",
                                              "Canine_LBackLegToe","Canine_RBackLegToe"],
            "HorseProject" => ["HorseLFrontHoof","HorseFrontRLegFrontHoof","HorseLRearHoof","HorseRRearHoof"],
            _ => []
        };
        if (feet.Length==0) return;
        var projects=assets.Files.Keys.Where(k=>k.StartsWith("meshes/actors/") &&
            k.EndsWith("/"+Stem.ToLowerInvariant()+".hkx",StringComparison.Ordinal)).ToArray();
        if (projects.Length!=1 || !assets.Archived(projects[0])) return;
        var layout=GraphIndex.Walk(projects[0],assets.Files);
        if (!layout.Hashes.Keys.All(assets.Archived) || !layout.Slots.All(assets.Archived)) return;
        var rig=new EventSources.Pack(assets.Files[layout.Rig]()).Objects.Values
            .OfType<hkaAnimationContainer>().Single().m_skeletons.First();
        using var buffer=new MemoryStream();
        using var w=new BinaryWriter(buffer);
        Text(w,Stem,32);
        foreach (var name in feet) {
            var matches=Enumerable.Range(0,rig.m_bones.Count).Where(j=>rig.m_bones[j].m_name==name).ToArray();
            if (matches.Length!=1 || matches[0]==0) return;
            int i=matches[0];
            int parent=rig.m_parentIndices[i];
            if (parent<0 || parent>=i) return;
            var p=rig.m_referencePose[i];
            Text(w,name,64); Text(w,rig.m_bones[parent].m_name,64);
            w.Write(p.M11); w.Write(p.M12); w.Write(p.M13);
        }
        using var output=Manifest("hle-markers.bin");
        output.Write(buffer.ToArray());
    }
}
