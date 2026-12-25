using System.Numerics;
using System.Runtime.InteropServices;
using HKSK.Cache;
using HKX2;
using static Assets;
using Pack=EventSources.Pack;

sealed unsafe partial class Editor
{
    const int Pose=ReloadBox+32, MaxPose=32*1024*1024, Export=Control+680;
    static int Size(int frames,int tracks,int floats) =>
        checked(frames*tracks*48+((frames*floats*4+15)&~15));

    void LiveClip(string name)
    {
        var clip=Clips.Single(c=>c.Name==name);
        var record=index.records.Single(r=>r.project==Stem && r.clip==name);
        string key=record.animation;
        var users=index.records.Where(r=>r.animation==key).ToArray();
        string FileKey(string s) => index.root+"/"+s.Replace('\\','/').ToLowerInvariant();
        Pack ReadFile(string path) {
            var input=new Pack(assets.Files[path]());
            Check(!index.hashes.TryGetValue(path,out var expected) || expected==input.Hash,"Project changed");
            index.hashes[path]=input.Hash;
            return input;
        }
        var projectData=ReadFile(FileKey(Stem+".hkx")).Objects.Values.OfType<hkbProjectData>().Single();
        var character=ReadFile(FileKey(projectData.m_stringData!.m_characterFilenames.First()))
            .Objects.Values.OfType<hkbCharacterStringData>().Single();
        var skeleton=ReadFile(FileKey(character.m_rigName)).Objects.Values.OfType<hkaAnimationContainer>()
            .Single().m_skeletons.First();
        var bones=skeleton.m_bones;
        var slot=character.m_animationNames.Select((s,i)=>(s,i)).Single(p=>FileKey(p.s)==key).i;
        var source=assets.Files[key]();
        var pack=new Pack(source);
        Check(pack.Hash==index.hashes[key],"Selected animation changed");
        var original=pack.Objects.Values.OfType<hkaAnimation>().Single();
        var binding=pack.Objects.Values.OfType<hkaAnimationBinding>().Single();
        int tracks=original.m_numberOfTransformTracks, floats=original.m_numberOfFloatTracks;
        var map=binding.m_transformTrackToBoneIndices;
        var fMap=binding.m_floatTrackToFloatSlotIndices;
        Check(binding.m_animation==original && binding.m_originalSkeletonName==bones[0].m_name &&
              binding.m_blendHint is 0 or 1 && tracks is >=1 and <=1024 && floats is >=0 and <=128 &&
              (map.Count==0 ? tracks<=bones.Count : map.Count==tracks && map.Distinct().Count()==tracks &&
              map.All(n=>n>=0 && n<bones.Count)) && (fMap.Count==0 || fMap.Count==floats &&
              fMap.Distinct().Count()==floats && fMap.All(n=>n>=0)), "Incompatible binding");
        int marker=map.Count==0 ? Math.Min(tracks-1,1) : Math.Max(0,map.IndexOf(1));
        var work=Path.Combine(Path.GetDirectoryName(folder)!,"Work");
        Directory.CreateDirectory(work);
        var path=Path.Combine(work,new string((Stem+"-"+name).Take(100).Select(ch=>char.IsAsciiLetterOrDigit(ch)?ch:'_').ToArray())
                              +"-"+DateTime.UtcNow.Ticks+".hkx");
        var id=HavokCrc.Triple(key.Replace('/','\\'));
        using (var w=Manifest("hle-reload.bin")) {
            w.Write(Clips.IndexOf(clip)); w.Write(slot);
            w.Write(uint.Parse(id.Name)); w.Write(uint.Parse(id.Extension)); w.Write(uint.Parse(id.Folder));
            w.Write(tracks); w.Write(floats); w.Write(map.Count); w.Write(fMap.Count);
            w.Write((int)binding.m_blendHint); w.Write(marker); w.Write(users.Length); w.Write(original.m_duration);
            Text(w,binding.m_originalSkeletonName,128); Text(w,bones[map.Count==0 ? marker : map[marker]].m_name,128);
            Text(w,key,256); Text(w,path,256);
            foreach (var n in map.Concat(fMap)) w.Write(n);
        }
        bool shared=users.Any(r=>r.project!=Stem);
        if (!shared) Publish(Command,1);
        byte[] current;
        if (original is hkaSplineCompressedAnimation spline) {
            int frames=spline.m_numFrames;
            Check(frames>=2 && Size(frames,tracks,floats)<=MaxPose,"Animation exceeds live export limits");
            Publish(Export,frames);
            Publish(Control,3);
            // Only Skyrim samples the original binding. Never hand a file's pointers to the engine.
            while (Read(Export+4)<frames) {
                if (Read(Done)!=0) return;
                Check(Read(Export+4)>=0,"Live spline does not match the selected animation");
                Thread.Sleep(20);
            }
            var raw=new hkaInterleavedUncompressedAnimation {
                m_type=1,m_duration=original.m_duration,m_numberOfTransformTracks=tracks,m_numberOfFloatTracks=floats,
                m_annotationTracks=original.m_annotationTracks,m_extractedMotion=original.m_extractedMotion,
                m_floats=new ReadOnlySpan<float>(memory+Pose+frames*tracks*48,frames*floats).ToArray(),
                m_transforms=new Matrix4x4[frames*tracks]
            };
            for (int i=0;i<frames*tracks;i++) {
                float* t=(float*)(memory+Pose+48*i);
                // The live spline sampler can return approximate unit rotations.
                // Normalize only this export, never a user's edited revision.
                var q=new Quaternion(t[4],t[5],t[6],t[7]);
                if (!(Math.Abs(q.LengthSquared()-1)<.05f))
                    throw new InvalidDataException($"Frame {i/tracks}, track {i%tracks}: invalid sampled rotation ({q.LengthSquared()})");
                q=Quaternion.Normalize(q);
                raw.m_transforms[i]=new(t[0],t[1],t[2],0,q.X,q.Y,q.Z,q.W,t[8],t[9],t[10],0,0,0,0,0);
            }
            var container=pack.Objects.Values.OfType<hkaAnimationContainer>().Single();
            container.m_animations=[raw];
            binding.m_animation=raw;
            using var stream=new MemoryStream();
            Util.WriteHKX(pack.Objects.Values.OfType<hkRootLevelContainer>().Single(),HKXHeader.SkyrimSE(),stream);
            current=stream.ToArray();
        } else {
            Check(original is hkaInterleavedUncompressedAnimation,"Expected SE spline or interleaved HKX");
            current=source;
            Publish(Control,3);
        }
        void Validate(byte[] bytes)
        {
            Check(bytes.Length is >=256 and <=67108864 && (long)BitConverter.ToInt32(bytes,180)+
                  BitConverter.ToInt32(bytes,196)==bytes.Length,"Incomplete packfile");
            var objects=new Pack(bytes).Objects.Values;
            var a=objects.OfType<hkaAnimation>().Single() as hkaInterleavedUncompressedAnimation ??
                  throw new InvalidDataException("Save as SE interleaved HKX");
            var b=objects.OfType<hkaAnimationBinding>().Single();
            var container=objects.OfType<hkaAnimationContainer>().Single();
            int frames=a.m_transforms.Count/tracks;
            Check(a.m_type==1 && container.m_animations.Single()==a && container.m_bindings.Single()==b &&
                  container.m_skeletons.Count==0 && b.m_animation==a && b.m_originalSkeletonName==binding.m_originalSkeletonName &&
                  b.m_blendHint==binding.m_blendHint && map.SequenceEqual(b.m_transformTrackToBoneIndices) &&
                  fMap.SequenceEqual(b.m_floatTrackToFloatSlotIndices) && a.m_numberOfTransformTracks==tracks &&
                  a.m_numberOfFloatTracks==floats && frames>=2 && frames*tracks==a.m_transforms.Count &&
                  frames*floats==a.m_floats.Count,"Incompatible animation or binding");
            var duration=a.m_duration;
            Check(duration is >=.001f and <=600 && duration>=original.m_duration*.25f && duration<=original.m_duration*4 &&
                  (duration==original.m_duration || record.enforced==0 && clip.CropStartTime==0 &&
                  clip.CropEndTime==0 && record.mode is 0 or 1),"Unsupported duration or cropped clip");
            var motion=a.m_extractedMotion as hkaDefaultAnimatedReferenceFrame;
            Check(motion!=null || (a.m_extractedMotion==null && original.m_extractedMotion==null),"Missing or unknown motion");
            int n=motion?.m_referenceFrameSamples.Count??0;
            Check(motion==null || n is >=2 and <=16384 && motion.m_duration==duration &&
                  motion.m_up==new Vector4(0,0,1,0) && motion.m_forward==new Vector4(0,1,0,0) &&
                  (record.flags&32)==0,"Invalid extracted motion");
            int tail=Size(frames,tracks,floats);
            Check(tail+(n+2)*16<=MaxPose,"Revision exceeds 32 MiB");
            var changes=new List<(float before,float after,string name)>();
            Check(original.m_annotationTracks.Count==a.m_annotationTracks.Count,"Annotation track count changed");
            for (int i=0;i<a.m_annotationTracks.Count;i++) {
                var before=original.m_annotationTracks[i].m_annotations;
                var after=a.m_annotationTracks[i].m_annotations;
                Check(before.Count==after.Count,"Annotation count changed");
                for (int j=0;j<after.Count;j++) {
                    var x=before[j]; var y=after[j];
                    Check(y.m_text==x.m_text && y.m_time>=0 && y.m_time<=duration,"Changed annotation identity or invalid time");
                    if (x.m_time==y.m_time) continue;
                    Check(i==0 && users.Length==1 && (record.flags&16)==0 &&
                          (j==0 || after[j-1].m_time<=y.m_time) && (j+1==after.Count || after[j+1].m_time>=y.m_time),
                          "Shared or unordered annotation");
                    var hit=record.occurrences.Single(h=>h.source.Kind=="annotation" && h.source.Text==x.m_text &&
                        Math.Abs(h.source.Raw-x.m_time)<.00001f);
                    changes.Add((x.m_time,y.m_time,hit.name));
                }
            }
            Check(changes.Count<=128,"Too many changed annotations");
            using var data=new UnmanagedMemoryStream(memory+Pose,MaxPose,MaxPose,FileAccess.Write);
            using var w=new BinaryWriter(data);
            foreach (var t in a.m_transforms) {
                Check(t.M14==0 && t.M34==0 && Math.Abs(t.M21*t.M21+t.M22*t.M22+t.M23*t.M23+t.M24*t.M24-1)<=.002f &&
                      Math.Abs(t.M31)<=100 && Math.Abs(t.M32)<=100 && Math.Abs(t.M33)<=100,"Invalid rotation or scale");
                w.Write(t.M11); w.Write(t.M12); w.Write(t.M13); w.Write(0);
                w.Write(t.M21); w.Write(t.M22); w.Write(t.M23); w.Write(t.M24);
                w.Write(t.M31); w.Write(t.M32); w.Write(t.M33); w.Write(0);
            }
            foreach (float f in a.m_floats) w.Write(f);
            while (data.Position<tail) w.Write(0);
            if (motion!=null)
                foreach (var v in new[]{motion.m_up,motion.m_forward}.Concat(motion.m_referenceFrameSamples)) {
                    w.Write(v.X); w.Write(v.Y); w.Write(v.Z); w.Write(v.W);
                }
            foreach (float f in new ReadOnlySpan<float>(memory+Pose,(int)data.Position/4))
                Check(Math.Abs(f)<=100000,"Invalid sample");
            using var meta=new BinaryWriter(new UnmanagedMemoryStream(memory+Payload,13332,13332,FileAccess.Write));
            meta.Write(frames); meta.Write(n); meta.Write(changes.Count); meta.Write(1); meta.Write(duration);
            foreach (var e in changes) { meta.Write(e.before); meta.Write(e.after); Text(meta,e.name,96); }
        }
        Validate(current);
        using (var output=File.Open(path,FileMode.CreateNew)) output.Write(current);
        long stamp=File.GetLastWriteTimeUtc(path).Ticks;
        const int exchange=Control+1020;
        string fbx=Path.ChangeExtension(path,".fbx");
        PoseFbx? pose=null;
        byte[]? last=null;
        Publish(exchange,1);
        Publish(Export,0);
        int serial=0;
        bool valid=false;
        string? journal=null;
        while (Read(Done)==0) {
            int status=Read(Command);
            if (status is 2 or 5) {
                try {
                    if (status==2) {
                        Check(!shared && valid && serial==Read(Command+4) && journal==null &&
                              File.ReadAllBytes(path).AsSpan().SequenceEqual(current),"Working file or selection changed");
                        ValidateProject();
                        assets.Commit(new(){[key]=(source,current)});
                        journal=assets.Latest();
                    } else assets.Restore(journal??throw new InvalidOperationException("No saved revision"));
                    Label(memory+Command+16,160,status==2 ? "Saved HKX. Restart for all users." : "Disk restored. Preview remains local.");
                    Publish(Command,status==2 ? 3 : 6);
                } catch (Exception e) {
                    Label(memory+Command+16,160,e.Message);
                    Publish(Command,status==2 ? 4 : 3);
                }
            }
            Thread.Sleep(60);
            int operation=Read(exchange);
            if (operation is 2 or 3 && serial==Read(ReloadBox+4)) {
                try {
                    Check(Read(Command) is 0 or 1,"Finish or dismiss the save first");
                    void Unchanged() {
                        var file=new FileInfo(path);
                        Check(file.Exists && file.LinkTarget==null && file.Length==current.Length &&
                              File.ReadAllBytes(path).AsSpan().SequenceEqual(current),"Working HKX changed");
                    }
                    Unchanged();
                    if (operation==2) {
                        var candidate=new PoseFbx(skeleton,current);
                        var stream=File.Open(fbx,FileMode.CreateNew,FileAccess.Write,FileShare.None);
                        try { using (stream) candidate.Export(stream); }
                        catch { File.Delete(fbx); throw; }
                        pose=candidate;
                        last=current;
                        Label(memory+exchange+4,256,"Edit in Blender, then export over "+Path.GetFileName(fbx));
                    } else {
                        Check(last==current && pose!=null,"HKX revision changed. Reopen Live HKX to export again.");
                        Check(new FileInfo(fbx).LinkTarget==null,"Cannot import linked FBX");
                        byte[] changed;
                        using (var stream=File.Open(fbx,FileMode.Open,FileAccess.Read,FileShare.Read))
                            changed=pose!.Import(stream);
                        Validate(changed);
                        string temp=path+"."+Guid.NewGuid().ToString("N")+".tmp";
                        var output=File.Open(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None);
                        try {
                            using (output) output.Write(changed);
                            Unchanged();
                            Check(Read(Done)==0,"Session closed");
                            File.Move(temp,path,true);
                        } finally { File.Delete(temp); }
                        current=last=changed;
                        valid=true;
                        stamp=File.GetLastWriteTimeUtc(path).Ticks;
                        Word(ReloadBox+8)=1;
                        Publish(ReloadBox,++serial);
                        Label(memory+exchange+4,256,$"Imported pose revision {serial}. Replay to check it.");
                    }
                } catch (Exception e) {
                    Label(memory+exchange+4,256,e.Message);
                }
                Publish(exchange,pose==null ? 1 : 4);
            }
            long next=File.GetLastWriteTimeUtc(path).Ticks;
            if (next==stamp || serial!=Read(ReloadBox+4)) continue;
            try {
                var file=new FileInfo(path);
                Check(file.Exists && file.Length<=67108864 && file.LinkTarget==null,"Missing or oversized working HKX");
                var changed=File.ReadAllBytes(path);
                if (File.GetLastWriteTimeUtc(path).Ticks!=next) continue;
                Validate(changed);
                current=changed;
                valid=true;
                Word(ReloadBox+8)=1;
            } catch (IOException) { continue; }
            catch (Exception e) {
                valid=false;
                Label(memory+Command-160,160,e.Message);
                Word(ReloadBox+8)=2;
            }
            stamp=next;
            Publish(ReloadBox,++serial);
        }
    }
}
