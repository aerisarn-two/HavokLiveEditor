using System.Numerics;
using System.Runtime.InteropServices;
using HKFBX.Fbx;
using HKFBX.Model;
using HKX2;
using LeanMeshIO;
using static Assets;
using Pack=EventSources.Pack;

// Pose exchange only. Preserve the HKX binding, floats, events, duration and
// extracted motion. Blender empties keep local axes without bone roll conversion.
sealed class PoseFbx
{
    readonly Skeleton rig;
    readonly SampledAnimation take;
    readonly byte[] baseline;

    public PoseFbx(hkaSkeleton skeleton,byte[] source)
    {
        baseline=source;
        var objects=new Pack(source).Objects.Values;
        var clip=objects.OfType<hkaInterleavedUncompressedAnimation>().Single();
        var binding=objects.OfType<hkaAnimationBinding>().Single();
        int tracks=clip.m_numberOfTransformTracks, frames=clip.m_transforms.Count/tracks;
        int count=skeleton.m_bones.Count;
        Check(binding.m_blendHint==0 && count is >0 and <=256 && frames is >=2 and <=3601 &&
              Math.Abs(clip.m_duration*30-(frames-1))<.01f,"FBX requires a normal 30 fps clip (up to 120 s)");
        static BoneTransform Pose(Matrix4x4 t) =>
            new(new(t.M11,t.M12,t.M13),new(t.M21,t.M22,t.M23,t.M24),new(t.M31,t.M32,t.M33));
        var bones=new Bone[count];
        string id=Hash(source)[..10];
        for (int i=0;i<count;i++) {
            int parent=skeleton.m_parentIndices[i];
            Check(i==0 ? parent==-1 : parent>=0 && parent<i,"Unsupported FBX hierarchy");
            string label=new(skeleton.m_bones[i].m_name.Take(40)
                .Select(c=>char.IsAsciiLetterOrDigit(c) ? c : '_').ToArray());
            bones[i]=new($"{id}_{i:D3}_{label}",parent,Pose(skeleton.m_referencePose[i]));
        }
        rig=new(){Name=id,Bones=bones};
        take=new() {
            FrameCount=frames,FrameDuration=1/30f,Duration=clip.m_duration,TrackCount=tracks,
            TrackToBone=binding.m_transformTrackToBoneIndices.ToArray(),
            Transforms=clip.m_transforms.Select(Pose).ToArray()
        };
    }

    public void Export(Stream output)
    {
        // LeanMeshIO 1.0.4 calls Marshal.SizeOf(Type) on boxed FBX arrays.
        // Root the element marshalling descriptors in NativeAOT.
        Check(Marshal.SizeOf<long>()==8 && Marshal.SizeOf<int>()==4 &&
              Marshal.SizeOf<float>()==4 && Marshal.SizeOf<double>()==8,"Unexpected FBX scalar size");
        var document=FbxAnimationWriter.Build(rig,take,"HLE");
        var scene=new FbxScene(document);
        foreach (var model in scene.OfClass("Model")) model.SubClass="Null";
        foreach (var attribute in scene.OfClass("NodeAttribute").ToArray()) scene.Remove(attribute);
        scene.Flush();
        document.Save(output);
    }

    public byte[] Import(Stream input)
    {
        Check(input.Length is >32 and <=67108864,"Invalid FBX size");
        var document=FbxDocument.Load(input);
        var globals=document.Nodes.Single(n=>n.Name=="GlobalSettings").Nodes
            .Single(n=>n.Name=="Properties70").Nodes.Where(p=>p.Name=="P")
            .ToDictionary(p=>(string)p.Properties[0],p=>p.Properties[4]);
        double Axis(string key)=>Convert.ToDouble(globals[key]);
        Check(Axis("UpAxis")==2 && Axis("UpAxisSign")==1 && Axis("FrontAxis")==1 &&
              Axis("FrontAxisSign")==-1 && Axis("CoordAxis")==0 && Axis("CoordAxisSign")==1 &&
              Math.Abs(Axis("UnitScaleFactor")-1)<.00001,"Expected Y Forward, Z Up and FBX Units Scale");
        var scene=new FbxScene(document);
        Check(scene.OfClass("AnimationStack").Count()==1 && scene.OfClass("AnimationLayer").Count()==1,
              "Bake exactly one FBX take and one layer");
        var models=scene.OfClass("Model").ToDictionary(m=>m.Name);
        Check(models.Count==rig.Count,"Export only the original empties");
        for (int i=0;i<rig.Count;i++) {
            var bone=rig.Bones[i];
            if (!models.TryGetValue(bone.Name,out var model) || model.SubClass!="Null")
                throw new InvalidDataException("Missing or renamed empty: "+bone.Name);
            Check(model.Properties.GetInt("RotationOrder")==0,"Use XYZ rotation order");
            var parent=scene.ParentsOf(model.Id).SingleOrDefault(p=>p.Class=="Model");
            Check(parent?.Name==(bone.ParentIndex<0 ? null : rig.Bones[bone.ParentIndex].Name),
                  "FBX parent changed: "+bone.Name);
        }
        for (int track=0;track<take.TrackCount;track++) {
            var model=models[rig.Bones[take.BoneForTrack(track)].Name];
            var channels=scene.PropertyConnectionsTo(model.Id)
                .Where(e=>e.Source.Class=="AnimationCurveNode").ToDictionary(e=>e.Property,e=>e.Source);
            foreach (string key in new[]{"Lcl Translation","Lcl Rotation","Lcl Scaling"}) {
                if (!channels.TryGetValue(key,out var node)) throw new InvalidDataException("Missing "+key);
                var curves=scene.PropertyConnectionsTo(node.Id)
                    .Where(e=>e.Source.Class=="AnimationCurve").ToDictionary(e=>e.Property,e=>e.Source);
                foreach (string axis in new[]{"d|X","d|Y","d|Z"}) {
                    if (!curves.TryGetValue(axis,out var curve) ||
                        curve.Child("KeyTime")?.Properties.FirstOrDefault() is not long[] times ||
                        curve.Child("KeyValueFloat")?.Properties.FirstOrDefault() is not float[] values ||
                        values.Length!=take.FrameCount || times.Length!=values.Length)
                        throw new InvalidDataException("Bake all channels, step 1, simplify 0");
                    for (int j=0;j<times.Length;j++)
                        Check(float.IsFinite(values[j]) && Math.Abs(times[j]/46186158000d-j/30d)<.0001,
                              "Expected 30 fps from frame zero");
                }
            }
        }
        var edited=FbxAnimationReader.ReadAnimation(document,rig,take.FrameCount,take.FrameDuration);
        var objects=new Pack(baseline).Objects.Values;
        var clip=objects.OfType<hkaInterleavedUncompressedAnimation>().Single();
        for (int i=0;i<clip.m_transforms.Count;i++) {
            var t=edited[i/take.TrackCount,take.BoneForTrack(i%take.TrackCount)];
            var v=t.Translation;
            var q=t.Rotation;
            var s=t.Scale;
            var old=take.Transforms[i];
            Check(Vector3.Distance(s,old.Scale)<.001f && Vector3.Distance(v,old.Translation)<100,
                  "FBX scale or units changed");
            if (Quaternion.Dot(q,old.Rotation)<0) q=-q;
            if (Vector3.Distance(v,old.Translation)<.0001f &&
                Quaternion.Dot(q,old.Rotation)>.9999999f) continue;
            s=old.Scale;
            clip.m_transforms[i]=new(v.X,v.Y,v.Z,0,q.X,q.Y,q.Z,q.W,s.X,s.Y,s.Z,0,0,0,0,0);
        }
        return Util.WriteHKX(objects.OfType<hkRootLevelContainer>().Single(),HKXHeader.SkyrimSE());
    }
}
