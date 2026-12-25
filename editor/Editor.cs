using System.Runtime.InteropServices;
using System.Text;
using HKSK.Cache;
using static Assets;

sealed unsafe partial class Editor
{
    const int Control=113509444, Done=2654556, SpeedBox=17176964, AnimBox=18040904,
        SetsBox=34818536, ReloadBox=34819760, Payload=68898512, Command=68912004;
    readonly byte* memory;
    readonly string folder;
    readonly Assets assets;
    readonly byte[] animationBytes;
    readonly AnimationDataFile cache;
    AnimationDataProject project=null!;
    EventSources.Catalog index=null!;
    List<ClipGeneratorEntry> Clips => project.Block.Clips;
    string Stem => project.Stem;
    BinaryWriter Manifest(string file) => new(File.Open(Path.Combine(folder,file),FileMode.CreateNew));
    static void Text(BinaryWriter w,string s,int size)
    {
        var b=Encoding.UTF8.GetBytes(s);
        Check(b.Length<size && !s.Contains('\0'),"Name too long: "+s);
        w.Write(b);
        w.Write(new byte[size-b.Length]);
    }
    ref int Word(int offset) => ref *(int*)(memory+offset);
    int Read(int offset) => Volatile.Read(ref Word(offset));
    void Publish(int offset,int value) => Volatile.Write(ref Word(offset),value);
    float Float(int offset) => *(float*)(memory+offset);
    string Name(int offset,int length) => Encoding.UTF8.GetString(new ReadOnlySpan<byte>(memory+offset,length)).Split('\0')[0];
    static void Label(byte* p,int length,string value)
    {
        var buffer=new Span<byte>(p,length);
        buffer.Clear();
        Encoding.UTF8.GetEncoder().Convert(value,buffer[..^1],true,out _,out _,out _);
    }

    [UnmanagedCallersOnly(EntryPoint="HleRun")]
    public static void Run(byte* address,char* data,char* path)
    {
        try {
            new Editor(address,new string(data),new string(path)).Start();
        } catch (Exception e) {
            Label(address+Control+168,512,e.Message);
            Volatile.Write(ref *(int*)(address+Control),4);
        }
    }

    Editor(byte* address,string data,string path)
    {
        memory=address;
        folder=path;
        assets=new Assets(data,Path.GetDirectoryName(path)!);
        animationBytes=assets.Files[Animation]();
        cache=AnimationDataFile.Parse(Encoding.UTF8.GetString(animationBytes));
    }

    void Start()
    {
        var creatures=AnimationSetDataFile.Parse(Encoding.UTF8.GetString(assets.Files[Sets]()))
            .Projects.Select(p=>p.Stem).ToHashSet(StringComparer.OrdinalIgnoreCase);
        using (var output=File.CreateText(Path.Combine(folder,"catalog.txt")))
            foreach (var p in cache.Projects.OrderBy(p=>p.Stem)) {
                if (!creatures.Contains(p.Stem) || p.Stem is "DefaultMale" or "DefaultFemale" or "FirstPerson") continue;
                foreach (var c in p.Block.Clips.OrderBy(c=>c.Name)) {
                    if (p.Stem.Length>=32 || c.Name.Length>=128 || (p.Stem+c.Name).Any(ch=>ch<' ' || ch>'~')) continue;
                    output.WriteLine($"{p.Stem}\t{c.Name}");
                }
            }
        var last=assets.Latest();
        if (last!=null) Label(memory+Control+168,512,Path.GetFileName(last));
        Publish(Control,1);
        while (Read(Control)==1 && Read(Done)==0) Thread.Sleep(40);
        if (Read(Control)!=2 || Read(Done)!=0) return;
        var mode=Read(Control+4);
        if (mode==5 && last!=null) {
            bool patch;
            using (var log=new BinaryReader(File.OpenRead(last))) patch=log.ReadString()==IdleRecords.Patch;
            Check(!patch || !IdleRecords.PatchLoaded(folder),"Disable HLE-Idles.esp and restart before restoring it.");
            try { assets.Restore(last); }
            catch (IOException e) when (patch && (e.HResult&0xffff) is 32 or 33) {
                throw new IOException("Patch locked. Close Skyrim, move HLE-Idles.esp outside Data, then restart and restore again.",e);
            }
            Label(memory+Control+168,512,"Restored. Restart Skyrim to load the previous files.");
            Publish(Control,5);
            return;
        }
        project=cache.Projects.Single(p=>p.Stem==Name(Control+8,32));
        Check(Clips.Count==Clips.Select(c=>c.Name).Distinct().Count(),"Ambiguous clip names");
        if (mode==1) { SpeedEditor(); return; }
        index=EventSources.Resolve(cache,Stem,assets.Files);
        AnimationManifest(mode is 6 or 7 ? 9 : mode==4 ? 8 : mode==3 ? 7 : 0);
        if (mode==2) Serve(AnimBox,28,Animation,SaveAnimation);
        else if (mode==3) SetsEditor();
        else if (mode==4) LiveClip(Name(Control+40,128));
        else if (mode is 6 or 7) GraphEditor(mode==7);
        else throw new InvalidDataException("Invalid editor selection");
    }

    void Serve(int box,int size,string key,Func<string> save)
    {
        Label(memory+box+size,256,assets.Physical(key));
        Publish(box,1);
        Publish(Control,3);
        while (true) {
            if (Read(box)==2) {
                try {
                    Label(memory+box+size+256,128,save());
                    Publish(box,3);
                    if (box!=SpeedBox) break;
                } catch (Exception e) {
                    Label(memory+box+size+256,128,e.Message);
                    Publish(box,4);
                }
            }
            if (Read(Done)!=0) break;
            Thread.Sleep(20);
        }
    }

    void SpeedEditor()
    {
        var source=assets.Files[Speed]();
        var rows=SpeedDataFile.Parse(source).Block(Stem)?.Entries.Where(s=>!s.IsEmpty)
            .SelectMany(s=>s.Records.Select(r=>(s.Key,r))).ToArray();
        if (rows==null || rows.Length==0) throw new InvalidDataException("No SpeedData curves for "+Stem);
        Calibration();
        using (var w=Manifest("hle-curves.bin")) {
            w.Write(rows.Length);
            foreach (var (key,r) in rows) {
                Text(w,Stem,32); Text(w,"SpeedData",32); w.Write(key); w.Write(r.Direction); w.Write(r.Points.Count);
                foreach (var p in r.Points) { w.Write(p.X); w.Write(p.Y); }
            }
            w.Write(0);
        }
        const int b=SpeedBox;
        int revision=0;
        Serve(b,68,Speed,()=> {
            Check(Read(b+4)==revision && Name(b+8,32)==Stem,"Stale SpeedData request");
            var edit=new SpeedPatch(Stem,(uint)Read(b+40),Read(b+44),Float(b+52),Read(b+48),
                Float(b+56),Float(b+60),Float(b+64));
            var changed=edit.Apply(SpeedDataFile.Parse(source),source);
            assets.Commit(new(){[Speed]=(source,changed)});
            source=changed;
            return $"Saved #{++revision} - shared";
        });
    }

    void AnimationManifest(int trial)
    {
        using var w=Manifest("hle-animation.bin");
        Text(w,Stem,32); w.Write(Clips.Count); w.Write(trial);
        foreach (var c in Clips) {
            var m=project.Movements?.For(c.CacheIndex);
            Text(w,c.Name,128); w.Write(c.CacheIndex); w.Write(c.PlaybackSpeed);
            w.Write(c.CropStartTime); w.Write(c.CropEndTime); w.Write(m?.Duration??0);
            w.Write(c.Events.Count); w.Write(m?.Translations.Count??0); w.Write(m?.Rotations.Count??0);
            foreach (var e in c.Events) {
                Text(w,e.Name,128); w.Write(e.Time);
                var hits=Sources(c,e);
                string label=hits.Count==0 ? "Missing, shared or ambiguous HKX occurrence" :
                    $"{hits[0].time:F5}s  "+string.Join(" + ",hits.Select(h=>h.source.Path));
                w.Write(hits.Count==0 ? 0 : Math.Abs(e.Time-hits[0].time)<.00001f ? 1 : 2);
                Text(w,label,384);
            }
            if (m==null) continue;
            foreach (var t in m.Translations) {
                w.Write(t.Time); w.Write(t.Value.X); w.Write(t.Value.Y); w.Write(t.Value.Z);
            }
            foreach (var r in m.Rotations) {
                w.Write(r.Time); w.Write(r.Value.X); w.Write(r.Value.Y); w.Write(r.Value.Z); w.Write(r.Value.W);
            }
        }
    }

    List<EventSources.Hit> Sources(ClipGeneratorEntry c,ClipEvent e)
    {
        var records=index.records.Where(r=>r.project==Stem && r.clip==c.Name).ToArray();
        if (records.Length!=1) return [];
        bool repeated=c.Events.Count(x=>x.Name==e.Name)>1;
        if (repeated && c.Events.Count(x=>x.Name==e.Name && Math.Abs(x.Time-e.Time)<.00001f)!=1) return [];
        var hits=records[0].occurrences.Where(x=>x.name==e.Name && (!repeated || Math.Abs(x.time-e.Time)<.00001f)).ToList();
        if (hits.Select(h=>h.source.Kind).Distinct().Count()!=hits.Count ||
            hits.Any(h=>Math.Abs(h.time-hits[0].time)>.00001f)) return [];
        foreach (var h in hits)
            if (index.records.Any(r=>r!=records[0] && (h.source.Kind=="annotation" ?
                r.animation==h.source.Path : r.occurrences.Any(x=>x.source.Path==h.source.Path &&
                x.source.Offset==h.source.Offset)))) return [];
        return hits;
    }

    void ValidateProject()
    {
        assets.Validate(Animation,Hash(animationBytes));
        foreach (var (path,hash) in index.hashes) assets.Validate(path,hash);
    }

    string SaveAnimation()
    {
        const int b=AnimBox;
        var c=Clips[Read(b+8)];
        string[] fields=["Travel","Playback","Event","Duration","X","Y","Z","Yaw","Event","Event"];
        int mode=Read(b+12), i=Read(b+16);
        float old=Float(b+20), value=Float(b+24);
        var patch=new AnimationPatch(Stem,c.Name,c.CacheIndex,fields[mode],i,old,value);
        Dictionary<string,(byte[],byte[])> changes=[];
        ValidateProject();
        if (mode is 2 or 8) {
            var hits=Sources(c,c.Events[i]);
            var rec=index.records.Single(r=>r.project==Stem && r.clip==c.Name);
            Check(hits.Count>0 && c.Events[i].Time==old && value>=0 && value<=rec.span,"Ambiguous or stale event");
            foreach (var h in hits) {
                var s=h.source;
                var t=s.Relative ? value-rec.span : value;
                Check(!(t<s.Previous || t>s.Next) && (s.Kind!="annotation" || t<=rec.Duration),
                      "Annotation crosses a neighbor or clip boundary");
                var original=assets.Files[s.Path]();
                Check(Hash(original)==index.hashes[s.Path] && BitConverter.ToSingle(original,s.Offset)==s.Raw,"Stale event time");
                if (s.Raw==t) continue;
                var edited=(byte[])original.Clone();
                BitConverter.TryWriteBytes(edited.AsSpan(s.Offset),t);
                _=new EventSources.Pack(edited);
                changes.Add(s.Path,(original,edited));
            }
            var staged=new Dictionary<string,Func<byte[]>>(assets.Files,StringComparer.OrdinalIgnoreCase);
            foreach (var (key,bytes) in changes) staged[key]=()=>bytes.Item2;
            var reread=EventSources.Resolve(cache,Stem,staged).records.Single(r=>r.project==Stem && r.clip==c.Name);
            var actual=reread.occurrences.Where(x=>x.name==c.Events[i].Name && Math.Abs(x.time-value)<.00001f)
                .Select(x=>(x.source.Path,x.source.Offset)).ToHashSet();
            Check(actual.SetEquals(hits.Select(x=>(x.source.Path,x.source.Offset))),"HKX event readback failed");
        }
        if (mode!=8 && value!=old) changes.Add(Animation,(animationBytes,patch.Apply(animationBytes)));
        assets.Commit(changes);
        return "Saved. Restart Skyrim to load shared files.";
    }

    void SetsEditor()
    {
        var source=assets.Files[Sets]();
        var block=AnimationSetDataFile.Parse(Encoding.UTF8.GetString(source)).Project(Stem)!.Sets;
        int loaded=0;
        int[] mapping=new int[block.Sets.Count];
        string Ranges(int i) {
            var vars=block.Sets[i].HandVariables.Variables;
            return vars.Count==0 ? "None" : string.Join(", ",vars.Select(v=>$"{v.Name} {v.Min}..{v.Max}"));
        }
        using (var w=Manifest("hle-sets.bin")) {
            w.Write("SET2"u8); Text(w,Stem,32); w.Write(File.Exists(assets.Physical(Sets))?1:0); w.Write(mapping.Length);
            for (int i=0;i<block.Sets.Count;i++) {
                var s=block.Sets[i];
                Check(s.Version=="V3","Unknown attack set");
                var ids=s.Checksums.Triples().Where(v=>v!=("0","0","0")).ToArray();
                Text(w,block.SetFiles[i],128); Text(w,s.SwapEvents.Count>0 ? string.Join(", ",s.SwapEvents) : "(base)",1024);
                Text(w,Ranges(i),512); w.Write(mapping[i]=ids.Length==0 ? -1 : loaded++);
                w.Write(ids.Length); w.Write(s.Attacks.Attacks.Count);
                foreach (var id in ids) { w.Write(uint.Parse(id.Name)); w.Write(uint.Parse(id.Extension)); w.Write(uint.Parse(id.Folder)); }
                foreach (var a in s.Attacks.Attacks) {
                    var name=a.Clips.FirstOrDefault()??"";
                    var j=Clips.FindIndex(c=>c.Name.Equals(name,StringComparison.OrdinalIgnoreCase));
                    var time=j<0 ? -1 : Clips[j].Events.FirstOrDefault(e=>e.Name=="HitFrame")?.Time??-1;
                    Text(w,a.EventName,128); Text(w,name,128); Text(w,a.Clips.Count>0 ? string.Join(", ",a.Clips) : "(none)",512);
                    w.Write(j); w.Write(a.MovingAttack>0 ? 1 : 0); w.Write(time);
                    float travel=-1;
                    if (time>=0 && project.Movements?.For(Clips[j].CacheIndex) is {} m) {
                        var pos=System.Numerics.Vector3.Zero;
                        float from=0;
                        foreach (var k in m.Translations) {
                            float to=(float)(Half)k.Time;
                            pos=System.Numerics.Vector3.Lerp(pos,k.Value,to>from ? Math.Min(1,(time-from)/(to-from)) : 1);
                            if (time<=to) break;
                            from=to;
                        }
                        travel=pos.Length();
                    }
                    w.Write(travel);
                }
            }
        }
        const int b=SetsBox;
        Serve(b,840,Sets,()=> {
            int i=Read(b+16), j=Read(b+24);
            var set=block.Sets[i];
            var a=set.Attacks.Attacks[j];
            Check(Read(b+8)!=0 && Name(b+40,32)==Stem && Name(b+72,128)==block.SetFiles[i] &&
                  Name(b+200,128)==a.EventName && Name(b+328,512)==Ranges(i) && Read(b+20)==mapping[i],"Stale set");
            var patch=new SetPatch(Hash(source),Stem,i,mapping[i],block.SetFiles[i],
                [..set.HandVariables.Variables],(uint)Read(b+12),j,a.EventName,[..a.Clips],Read(b+28),Read(b+32));
            ValidateProject();
            assets.Commit(new(){[Sets]=(source,patch.Apply(source))});
            return "Saved MovingAttack. Restart Skyrim.";
        });
    }
}
