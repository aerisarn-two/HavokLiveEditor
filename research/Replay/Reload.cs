using System.Text.Json;
using HKFBX.Codec;
using HKFBX.Hkx;
using HKSK.Cache;
using HKSK.Havok;
using HKX2;
using Pack = EventSources.Pack;

static class Reload
{
    static void Check(bool ok, string error)
    {
        if (!ok) throw new InvalidDataException(error);
    }

    static (string Root,string Character,string Rig,string[] Bones,string[] Slots) Resolve(
        string stem, Dictionary<string,Func<byte[]>> files)
    {
        string suffix = "/" + stem.ToLowerInvariant() + ".hkx";
        var (path, data) = files.Where(k => k.Key.StartsWith("meshes/actors/") && k.Key.EndsWith(suffix))
            .Select(k => (k.Key,new Pack(k.Value()).Objects.Values.OfType<hkbProjectData>().SingleOrDefault()))
            .Single(pair => pair.Item2!=null);
        var root = path[..^suffix.Length];
        string Key(string name) => root+"/"+name.Replace('\\','/').ToLowerInvariant();
        var character = Key(data!.m_stringData!.m_characterFilenames.First());
        var strings = new Pack(files[character]()).Objects.Values.OfType<hkbCharacterStringData>().Single();
        var rig = Key(strings.m_rigName);
        var skeleton = new Pack(files[rig]()).Objects.Values.OfType<hkaAnimationContainer>().Single().m_skeletons.First();
        return (root,character,rig,skeleton.m_bones.Select(b=>b.m_name).ToArray(),
                strings.m_animationNames.Select(Key).ToArray());
    }

    public static void Index(string stem, Dictionary<string,Func<byte[]>> files)
    {
        var (root,character,rig,bones,slots) = Resolve(stem,files);
        var entries = slots.Select((path,index) => {
            var id = HavokCrc.Triple(path.Replace('/','\\'));
            return new {path,index,file=new[]{id.Name,id.Extension,id.Folder}};
        });
        Console.WriteLine(JsonSerializer.Serialize(new {root,character,rig,bones,entries}));
    }

    public static void Inventory(Dictionary<string,Func<byte[]>> files)
    {
        foreach (var stem in JsonSerializer.Deserialize<string[]>(Console.In.ReadToEnd())!)
        {
            var (_,_,_,bones,slots) = Resolve(stem,files);
            foreach (var path in slots.Distinct())
            {
                if (!files.ContainsKey(path)) continue;
                var pack = new Pack(files[path]());
                var anim = pack.Objects.Values.OfType<hkaAnimation>().FirstOrDefault();
                var b = pack.Objects.Values.OfType<hkaAnimationBinding>().FirstOrDefault();
                if (anim==null || b==null) continue;
                Console.WriteLine(JsonSerializer.Serialize(new {stem,path,bones=bones.Length,
                    skeleton=b.m_originalSkeletonName, tracks=anim.m_numberOfTransformTracks,
                    floats=anim.m_numberOfFloatTracks, map=b.m_transformTrackToBoneIndices.Count,
                    motion=anim.m_extractedMotion?.GetType().Name, type=anim.GetType().Name,
                    events=anim.m_annotationTracks.Sum(t=>t.m_annotations.Count)}));
            }
        }
    }

    public static void Export(string source,string output)
    {
        var bytes = File.ReadAllBytes(source);
        Check(bytes.Length is >= 256 and <= 67108864 && BitConverter.ToInt32(bytes,180)>=208 &&
            (long)BitConverter.ToInt32(bytes,180)+BitConverter.ToInt32(bytes,196)==bytes.Length,
            "Incomplete SE packfile");
        var pack = new Pack(bytes);
        var container = pack.Objects.Values.OfType<hkaAnimationContainer>().Single();
        var a = pack.Objects.Values.OfType<hkaAnimation>().Single();
        var b = pack.Objects.Values.OfType<hkaAnimationBinding>().Single();
        Check(ReferenceEquals(container.m_animations.Single(),a) && ReferenceEquals(b.m_animation,a) &&
            ReferenceEquals(container.m_bindings.Single(),b) && container.m_skeletons.Count==0 &&
            a.m_numberOfTransformTracks is >0 and <=1024 && a.m_numberOfFloatTracks is >=0 and <=128 &&
            b.m_blendHint is 0 or 1 &&
            a.m_duration is >=.001f and <=600 && a.m_annotationTracks.Count<=1024 &&
            a.m_extractedMotion is null or hkaDefaultAnimatedReferenceFrame, "Invalid clip or binding");
        var count = a.m_numberOfTransformTracks;
        var frames = a switch {
            hkaSplineCompressedAnimation s when s.m_type==5 && s.m_numBlocks>0 &&
                s.m_blockOffsets.Count==s.m_numBlocks && s.m_blockOffsets.All(i=>i<s.m_data.Count) => s.m_numFrames,
            hkaInterleavedUncompressedAnimation raw when raw.m_type==1 && raw.m_transforms.Count%count==0 &&
                raw.m_floats.Count==(long)raw.m_transforms.Count/count*a.m_numberOfFloatTracks => raw.m_transforms.Count/count,
            _ => throw new InvalidDataException("Expected SE spline or interleaved animation")
        };
        Check(frames>=2 && (long)frames*count<=699050,"Invalid pose size");
        if (a is hkaSplineCompressedAnimation)
        {
            var (spline,map,_,_) = HkxAnimationFile.ReadAnimationWithEvents(source);
            var decoded = new MopperAnimationCodec().Decompress(spline) with {TrackToBone=map};
            Check(decoded.FrameCount==frames && decoded.TrackCount==count && decoded.Floats.Length==frames*a.m_numberOfFloatTracks &&
                Math.Abs(decoded.Duration-a.m_duration)<.0001f,"Spline sample mismatch");
            UncompressedAnimation.Write(source, decoded, output);
            // HKSK's import path drops extracted motion. A reload must preserve it.
            if (a.m_extractedMotion!=null)
            {
                var root = (hkRootLevelContainer)Util.ReadHKX(output);
                root.m_namedVariants.Select(v=>v?.m_variant).OfType<hkaAnimationContainer>().Single()
                    .m_animations.Single().m_extractedMotion = a.m_extractedMotion;
                using var stream = File.Create(output);
                Util.WriteHKX(root,HKXHeader.SkyrimSE(),stream);
            }
        }
        else File.WriteAllBytes(output,bytes);
        var rawPack = new Pack(File.ReadAllBytes(output));
        var (owner,item) = rawPack.Objects.Single(o=>o.Value is hkaAnimation);
        var rawAnim = (hkaInterleavedUncompressedAnimation)item;
        Check(rawAnim.m_transforms.Count==frames*count && rawAnim.m_duration==a.m_duration,
              "Incorrect decompressed pose");
        var events = new List<object>();
        for (int i=0;i<rawAnim.m_annotationTracks.Count;i++)
        {
            var list = rawAnim.m_annotationTracks[i].m_annotations;
            if (list.Count==0) continue;
            uint array = rawPack.Array(checked(rawPack.Array(owner,40)+(uint)i*24),8);
            for (int j=0;j<list.Count;j++)
                events.Add(new {track=i,text=list[j].m_text,offset=rawPack.Time(array,j,16,list[j].m_time)});
        }
        object? motion = null;
        if (rawAnim.m_extractedMotion is hkaDefaultAnimatedReferenceFrame m)
        {
            var key = rawPack.Objects.Single(o=>ReferenceEquals(o.Value,m)).Key;
            Check(m.m_referenceFrameSamples.Count is >=2 and <=16384,"Bad reference frame");
            motion = new {count=m.m_referenceFrameSamples.Count,offset=rawPack.Absolute(rawPack.Array(key,56)),
                          axes=rawPack.Absolute(key+16),duration=rawPack.Absolute(key+48)};
        }
        Console.WriteLine(JsonSerializer.Serialize(new {frames,tracks=count,codec=a.m_type,
            skeleton=b.m_originalSkeletonName,map=b.m_transformTrackToBoneIndices,blend=b.m_blendHint,
            floats=a.m_numberOfFloatTracks,floatMap=b.m_floatTrackToFloatSlotIndices,
            floatOffset=a.m_numberOfFloatTracks==0 ? 0 : rawPack.Absolute(rawPack.Array(owner,72)),
            offset=rawPack.Absolute(rawPack.Array(owner,56)),duration=rawPack.Absolute(owner+20),
            events,motion,hash=pack.Hash,rawHash=rawPack.Hash}));
    }

    // Isolate 59274 from AnimationData: unchanged poses, +8 units/s along local Y.
    public static void MotionFixture(string source,string output)
    {
        var root = (hkRootLevelContainer)Util.ReadHKX(source);
        var anim = root.m_namedVariants.Select(v=>v?.m_variant).OfType<hkaAnimationContainer>().Single()
            .m_animations.Single();
        Check(anim is hkaInterleavedUncompressedAnimation && anim.m_extractedMotion==null, "Expected pose-only fixture");
        anim.m_extractedMotion = new hkaDefaultAnimatedReferenceFrame {
            m_up = new(0,0,1,0), m_forward = new(0,1,0,0), m_duration = anim.m_duration,
            m_referenceFrameSamples = [new(0,0,0,0), new(0,8*anim.m_duration,0,0)]
        };
        using var stream = File.Open(output,FileMode.CreateNew);
        Util.WriteHKX(root,HKXHeader.SkyrimSE(),stream);
    }
}
