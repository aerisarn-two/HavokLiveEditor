using System.IO.Compression;
using System.Text;
using static Assets;

// Only the IDLE group is read. Resolve record-local indices through MAST,
// then require the winning TESFile reported by Skyrim at DataLoaded.
sealed class IdleRecords
{
    public const string Patch="HLE-Idles.esp";
    public record Test(int Function,int Op,int Target,float Value);
    public record Row(uint Id,uint Parent,uint Previous,string Event,string Path,
                      int Min,int Max,int Flags,int Delay,Test[] Conditions);
    record Field(string Tag,byte[] Bytes);
    record Record(string Name,string Winner,byte[] Header,List<Field> Fields,Row Value,bool Editable);
    readonly Dictionary<uint,Record> records=[];
    readonly Dictionary<uint,string> plugins=[];
    readonly Dictionary<string,uint> prefixes=new(StringComparer.OrdinalIgnoreCase);
    readonly Dictionary<uint,uint> winners=[];
    readonly HashSet<uint> visible=[];
    readonly Dictionary<string,HashSet<string>> events=new(StringComparer.OrdinalIgnoreCase);
    readonly string data;
    static readonly int[] Functions=[25,704,289,714,327,365,77];
    static uint Prefix(uint id)=>id>=0xfe000000 ? id&0xfffff000 : id&0xff000000;
    static uint U(byte[] b,int at)=>BitConverter.ToUInt32(b,at);
    static readonly UTF8Encoding Utf8=new(false,true);
    static string Z(byte[] bytes)=>Utf8.GetString(bytes).TrimEnd('\0');
    static string Key(string path)=>path.Replace('/','\\');
    static byte[] Raw(string s)=>Encoding.UTF8.GetBytes(s+"\0");

    static IEnumerable<(uint Prefix,string Name)> Plugins(BinaryReader r)
    {
        int n=r.ReadInt32();
        Check(n is >=0 and <=4350,"Invalid plugin count");
        for (int i=0;i<n;i++) {
            uint id=r.ReadUInt32();
            string name=Z(r.ReadBytes(260));
            Check(name.Length>0 && name==Path.GetFileName(name) && !name.Contains(':') &&
                  !name.Contains('\0') && Path.GetExtension(name).ToLowerInvariant() is ".esm" or ".esp" or ".esl",
                  "Invalid plugin filename");
            yield return (id,name);
        }
    }

    public static bool PatchLoaded(string folder)
    {
        var path=Path.Combine(folder,"hle-order.bin");
        if (!File.Exists(path)) return false;
        using var r=new BinaryReader(File.OpenRead(path));
        return Plugins(r).Any(p=>p.Name.Equals(Patch,StringComparison.OrdinalIgnoreCase));
    }

    static List<Field> Fields(byte[] raw)
    {
        List<Field> fields=[];
        for (int at=0;at<raw.Length;) {
            string tag=Encoding.ASCII.GetString(raw,at,4);
            int size=BitConverter.ToUInt16(raw,at+4);
            at+=6;
            if (tag=="XXXX") {
                Check(size==4,"Invalid extended field");
                size=checked((int)U(raw,at));
                tag=Encoding.ASCII.GetString(raw,at+4,4);
                at+=10;
            }
            Check(size<=raw.Length-at && fields.Count<65536,"Invalid plugin fields");
            fields.Add(new(tag,raw[at..(at+size)]));
            at+=size;
        }
        return fields;
    }

    static byte[] Read(BinaryReader r,int length)
    {
        Check(length is >=0 and <=16777216,"Oversized plugin record");
        var bytes=r.ReadBytes(length);
        Check(bytes.Length==length,"Truncated plugin");
        return bytes;
    }

    void Scan(uint plugin,Dictionary<uint,Record> result)
    {
        string name=plugins[plugin];
        using var file=File.Open(Path.Combine(data,name),FileMode.Open,FileAccess.Read,FileShare.ReadWrite|FileShare.Delete);
        Parse(name,plugin,file,result);
    }

    void Parse(string name,uint plugin,Stream file,Dictionary<uint,Record> result,bool checkPatch=false)
    {
        using var r=new BinaryReader(file,Encoding.UTF8,true);
        var header=Read(r,24);
        Check(Encoding.ASCII.GetString(header,0,4)=="TES4","Missing TES4: "+name);
        var masters=Fields(Read(r,checked((int)U(header,4)))).Where(f=>f.Tag=="MAST")
            .Select(f=>prefixes[Z(f.Bytes)]).Append(plugin).ToArray();
        Check(masters.Length<=255 && masters.Distinct().Count()==masters.Length,"Duplicate masters: "+name);
        uint Map(uint raw) {
            if (raw==0) return 0;
            var prefix=masters[raw>>24];
            uint local=raw&0xffffff;
            Check(prefix<0xfe000000 || local<4096,"Invalid compact FormID");
            return prefix|local;
        }
        while (file.Position<file.Length) {
            var group=Read(r,24);
            long end=file.Position+U(group,4)-24;
            Check(Encoding.ASCII.GetString(group,0,4)=="GRUP" && file.Position<=end && end<=file.Length,
                  "Invalid group: "+name);
            if (Encoding.ASCII.GetString(group,8,4)!="IDLE") { file.Position=end; continue; }
            while (file.Position<end) {
                var h=Read(r,24);
                Check(Encoding.ASCII.GetString(h,0,4)=="IDLE","Unexpected IDLE group member");
                uint id=Map(U(h,12)), flags=U(h,8);
                var bytes=Read(r,checked((int)U(h,4)));
                Check(file.Position<=end,"IDLE crosses group boundary");
                if (!checkPatch && (!winners.TryGetValue(id,out var winner) || winner!=plugin)) continue;
                Check((flags&0x1020)==0,"Deleted or ignored winning IDLE: "+name);
                if ((flags&0x40000)!=0) {
                    int count=checked((int)U(bytes,0));
                    Check(count<=1048576,"Oversized IDLE");
                    using var z=new ZLibStream(new MemoryStream(bytes,4,bytes.Length-4),CompressionMode.Decompress);
                    bytes=new byte[count];
                    z.ReadExactly(bytes);
                    Check(z.ReadByte()==-1,"Invalid compressed IDLE length");
                }
                var fields=Fields(bytes);
                byte[] Get(string key)=>fields.SingleOrDefault(f=>f.Tag==key)?.Bytes??[];
                var links=Get("ANAM"); var d=Get("DATA");
                Check(links.Length==8,"Missing IDLE links: "+name);
                bool editable=d.Length==6 && fields.All(f=>f.Tag is "EDID" or "ANAM" or "ENAM" or "DNAM" or "DATA" or "CTDA");
                if (d.Length!=6) d=new byte[6];
                List<Test> tests=[];
                foreach (var f in fields.Where(f=>f.Tag=="CTDA")) {
                    var b=f.Bytes;
                    if (b.Length!=32 || (b[0]&31)!=0 || U(b,20)>1 || U(b,24)!=0 ||
                        U(b,12)>1 || U(b,16)!=0) { editable=false; continue; }
                    var t=new Test(BitConverter.ToUInt16(b,8),b[0]>>5,(int)U(b,20),BitConverter.ToSingle(b,4));
                    editable&=Valid(t);
                    tests.Add(t);
                }
                var row=new Row(id,Map(U(links,0)),Map(U(links,4)),Z(Get("ENAM")),Z(Get("DNAM")),
                    d[0],d[1],d[2],BitConverter.ToUInt16(d,4),tests.ToArray());
                string editor=Z(Get("EDID"));
                editable&=tests.Count<=16 && editor.Length>0 && d[0]<=d[1] && d[1]<=127;
                Check(result.TryAdd(id,new(editor,name,h,fields,row,editable)),"Duplicate winning IDLE");
            }
        }
    }

    static bool Valid(Test t)=>Functions.Contains(t.Function) && t.Op is >=0 and <=5 &&
        t.Target is 0 or 1 && t.Value is >=0 and <=100;

    public IdleRecords(string data,string folder,GraphIndex.Layout layout)
    {
        this.data=data;
        using var r=new BinaryReader(File.OpenRead(Path.Combine(folder,"hle-order.bin")));
        foreach (var (prefix,name) in Plugins(r)) {
            plugins.Add(prefix,name);
            prefixes.Add(name,prefix);
        }
        int n=r.ReadInt32();
        Check(n is >0 and <=100000,"Missing loaded IDLE records");
        for (int i=0;i<n;i++) winners.Add(r.ReadUInt32(),r.ReadUInt32());
        foreach (var plugin in winners.Values.Distinct()) Scan(plugin,records);
        Check(records.Count==winners.Count,"Missing winning IDLE records. Check the profile and restart.");
        foreach (var g in layout.Graphs)
            events.Add(Key(g.Path["meshes/".Length..]),new(g.Graph.m_data!.m_stringData!.m_eventNames,StringComparer.OrdinalIgnoreCase));
        foreach (var (id,rec) in records) {
            var row=rec.Value;
            for (int i=0;i<64 && row.Path=="" && records.TryGetValue(row.Parent,out var parent);i++)
                row=parent.Value;
            if (events.ContainsKey(Key(row.Path))) visible.Add(id);
        }
        Check(visible.Count is >0 and <=16384,"No IDLE records match the selected behavior files");
    }

    public void Manifest(BinaryWriter w)
    {
        void Text(string s,int size) {
            var b=Raw(s);
            Check(b.Length<=size && !s.Contains('\0'),"Invalid IDLE string");
            w.Write(b); w.Write(new byte[size-b.Length]);
        }
        w.Write(visible.Count);
        foreach (var id in visible.OrderBy(i=>records[i].Name)) {
            var rec=records[id]; var row=rec.Value;
            w.Write(id); w.Write(row.Parent); w.Write(row.Previous);
            w.Write(row.Min); w.Write(row.Max); w.Write(row.Flags); w.Write(row.Delay);
            w.Write(rec.Editable ? row.Conditions.Length : -1);
            Text(row.Event,128); Text(row.Path,260);
            for (int i=0;i<16;i++) {
                var t=row.Conditions.ElementAtOrDefault(i)??new(0,0,0,0);
                w.Write(t.Function); w.Write(t.Op); w.Write(t.Target); w.Write(t.Value);
            }
            Text(rec.Name,128); Text(plugins[Prefix(id)],260); Text(rec.Winner,260);
        }
    }

    // Rebuild both affected sibling chains, including the old successor.
    // Never infer order from FormID or the order of records on disk.
    List<uint> Children(uint parent)
    {
        var rows=records.Values.Where(r=>r.Value.Parent==parent).Select(r=>r.Value).ToList();
        var next=new Dictionary<uint,uint>();
        foreach (var r in rows) Check(next.TryAdd(r.Previous,r.Id),"Ambiguous sibling order");
        List<uint> order=[];
        uint at=0;
        while (next.Remove(at,out var id)) { order.Add(id); at=id; }
        Check(next.Count==0,"Broken previous link or cycle");
        return order;
    }

    public string Apply(Row edit,int actor,int target,int roll,Assets? save)
    {
        var rec=records[edit.Id]; var old=rec.Value;
        Check(visible.Contains(edit.Id) && rec.Editable && edit.Min>=0 && edit.Max>=edit.Min && edit.Max<=127 &&
              edit.Delay is >=0 and <=65535 && ((old.Flags^edit.Flags)&~15)==0 &&
              edit.Conditions.Length<=16 && edit.Conditions.All(Valid),"Invalid IDLE settings");
        Check(roll is >=0 and <100 && edit.Event.All(c=>c is >= ' ' and <= '~'),"Invalid roll or event");
        Dictionary<uint,Row> edits=new() { [edit.Id]=edit };
        Row Get(uint id)=>edits.GetValueOrDefault(id)??records[id].Value;
        uint Root(uint id) {
            HashSet<uint> seen=[];
            while (true) {
                Check(seen.Add(id) && seen.Count<=64,"Parent cycle or hierarchy too deep");
                var row=Get(id);
                if (!records.ContainsKey(row.Parent)) return id;
                id=row.Parent;
            }
        }
        var root=Root(edit.Id);
        if (old.Parent!=edit.Parent || old.Previous!=edit.Previous) {
            Check(visible.Contains(old.Parent) && visible.Contains(edit.Parent) &&
                  Root(old.Parent)==root,"Only move siblings inside one behavior tree");
            foreach (var p in new[]{old.Parent,edit.Parent}.Distinct()) {
                var list=Children(p);
                list.Remove(edit.Id);
                if (p==edit.Parent) {
                    int at=edit.Previous==0 ? 0 : list.IndexOf(edit.Previous)+1;
                    Check(edit.Previous==0 || at>0,"Previous IDLE is not a sibling");
                    list.Insert(at,edit.Id);
                }
                uint previous=0;
                foreach (uint id in list) {
                    var row=Get(id);
                    if (row.Previous!=previous) edits[id]=row with { Previous=previous };
                    previous=id;
                }
            }
        }
        string Effective(uint id) {
            for (int i=0;i<64 && records.ContainsKey(id);i++) {
                var row=Get(id);
                if (row.Path.Length!=0) return Key(row.Path);
                id=row.Parent;
            }
            return "";
        }
        foreach (uint id in edits.Keys)
            Check(visible.Contains(id) && records[id].Editable && Root(id)==root,"Unsupported adjacent IDLE");
        var byParent=records.Keys.Select(Get).ToLookup(r=>r.Parent);
        var ordered=new Dictionary<uint,List<uint>>();
        void Validate(uint id,int depth,bool inheritedChange) {
            Check(depth<=64 && !ordered.ContainsKey(id),"Parent cycle or hierarchy too deep");
            var row=Get(id);
            var children=new Dictionary<uint,uint>();
            foreach (var c in byParent[id]) Check(children.TryAdd(c.Previous,c.Id),"Ambiguous sibling order");
            if (edits.ContainsKey(id) || inheritedChange && row.Path=="") {
                Check(events.TryGetValue(Effective(id),out var names) &&
                      (row.Event.Length==0 || names.Contains(row.Event)),"Unknown behavior or event in selected project");
                Check(row.Event.Length>0 || children.Count>0,"Leaf needs an event");
            }
            if (id==old.Parent && old.Parent!=edit.Parent)
                Check(row.Event.Length>0 || children.Count>0,"Move would leave an empty branch");
            var order=ordered[id]=[];
            uint prev=0;
            while (children.Remove(prev,out var child)) {
                order.Add(child);
                Validate(child,depth+1,id==edit.Id && (edit.Path!=old.Path || edit.Parent!=old.Parent) ||
                                      inheritedChange && row.Path=="");
                prev=child;
            }
            Check(children.Count==0,"Broken previous link or cycle");
        }
        Validate(root,1,false);
        Check(ordered.ContainsKey(edit.Id),"Unreachable IDLE");
        string? failure=null;
        uint Choose(uint id) {
            var r=Get(id);
            Check(records[id].Editable && (r.Flags&10)==0,"Selection model cannot evaluate "+records[id].Name);
            foreach (var test in r.Conditions) {
                if (test.Target!=0 && (target&64)==0) {
                    if (id==edit.Id) failure="no target";
                    return 0;
                }
                int bits=test.Target==0 ? actor : target;
                int value=test.Function==77 ? roll : (bits>>Array.IndexOf(Functions,test.Function))&1;
                bool pass=test.Op switch { 0=>value==test.Value,1=>value!=test.Value,2=>value>test.Value,
                    3=>value>=test.Value,4=>value<test.Value,_=>value<=test.Value };
                if (!pass) {
                    if (id==edit.Id || id==root || id==edit.Parent) failure=records[id].Name+" failed a condition";
                    return 0;
                }
            }
            foreach (uint child in ordered[id]) {
                uint chosen=Choose(child);
                if (chosen!=0) return chosen;
            }
            return r.Event.Length==0 ? 0 : r.Id;
        }
        if (save==null) {
            uint match=Choose(root);
            return match==0 ? "Model: no match"+(failure==null ? "" : " - "+failure) :
                $"Model: {records[match].Name} {match:X8} -> {Get(match).Event}";
        }
        Check(!prefixes.ContainsKey(Patch),"Disable the existing patch and restart");
        var fresh=new Dictionary<uint,Record>();
        foreach (var p in winners.Values.Distinct()) Scan(p,fresh);
        Check(records.Count==fresh.Count && records.All(pair=>fresh.TryGetValue(pair.Key,out var now) &&
              pair.Value.Winner==now.Winner && pair.Value.Value.Parent==now.Value.Parent &&
              pair.Value.Value.Previous==now.Value.Previous && pair.Value.Header.SequenceEqual(now.Header) &&
              Same(pair.Value.Fields,now.Fields)),
              "IDLE source changed. Restart Skyrim");
        var bytes=Encode(edits);
        save.Commit(new(){[Patch]=([],bytes)});
        return $"Exported {edits.Count} override(s). Enable {Patch} last and restart Skyrim.";
    }

    static bool Same(List<Field> a,List<Field> b)=>a.Count==b.Count &&
        a.Zip(b).All(p=>p.First.Tag==p.Second.Tag && p.First.Bytes.SequenceEqual(p.Second.Bytes));

    byte[] Encode(Dictionary<uint,Row> edits)
    {
        // Only parameter-free CTDAs are editable. ANAM and the record ID
        // are the only FormIDs in the supported payload.
        var masters=edits.Values.SelectMany(e=>new[]{e.Id,e.Parent,e.Previous,prefixes[records[e.Id].Winner]})
            .Select(Prefix).Append(0u).Distinct().Order().ToArray();
        Check(masters.Length<=253 && masters.All(p=>plugins.ContainsKey(p) && p<0xfe000000),
              "Patch requires full, loaded masters");
        uint Map(uint id)=>id==0 ? 0 : (uint)Array.IndexOf(masters,Prefix(id))<<24 | (id&0xffffff);
        using var stream=new MemoryStream();
        using var w=new BinaryWriter(stream);
        void Tag(string name)=>w.Write(Encoding.ASCII.GetBytes(name));
        void Field(string tag,byte[] bytes) {
            Tag(tag); w.Write(checked((ushort)bytes.Length)); w.Write(bytes);
        }
        void Length(long start,int header) {
            long end=stream.Position;
            stream.Position=start+4; w.Write(checked((int)(end-start-header))); stream.Position=end;
        }
        Tag("TES4"); w.Write(new byte[16]); w.Write(44);
        Tag("HEDR"); w.Write((ushort)12); w.Write(1.7f); w.Write(edits.Count+1); w.Write(0x800);
        Field("CNAM",Raw("Havok Live Editor"));
        foreach (uint master in masters) { Field("MAST",Raw(plugins[master])); Field("DATA",new byte[8]); }
        Length(0,24);
        long group=stream.Position;
        Tag("GRUP"); w.Write(0); Tag("IDLE"); w.Write(new byte[12]);
        foreach (var e in edits.Values) {
            var rec=records[e.Id];
            long start=stream.Position;
            Tag("IDLE"); w.Write(0); w.Write(U(rec.Header,8)&~0x40000u); w.Write(Map(e.Id)); w.Write(rec.Header,16,8);
            Field("EDID",rec.Fields.Single(f=>f.Tag=="EDID").Bytes);
            var old=rec.Fields.Where(f=>f.Tag=="CTDA").ToArray();
            for (int i=0;i<e.Conditions.Length;i++) {
                var t=e.Conditions[i];
                byte[] b=i<old.Length && rec.Value.Conditions[i].Function==t.Function ?
                    (byte[])old[i].Bytes.Clone() : new byte[32];
                b[0]=(byte)(t.Op<<5);
                BitConverter.GetBytes(t.Value).CopyTo(b,4);
                BitConverter.GetBytes((ushort)t.Function).CopyTo(b,8);
                BitConverter.GetBytes(t.Target).CopyTo(b,20);
                if (i>=old.Length || rec.Value.Conditions[i].Function!=t.Function) BitConverter.GetBytes(-1).CopyTo(b,28);
                Field("CTDA",b);
            }
            if (e.Path!="") Field("DNAM",Raw(e.Path));
            if (e.Event!="") Field("ENAM",Raw(e.Event));
            Tag("ANAM"); w.Write((ushort)8); w.Write(Map(e.Parent)); w.Write(Map(e.Previous));
            byte groupByte=rec.Fields.Single(f=>f.Tag=="DATA").Bytes[3];
            Field("DATA",[(byte)e.Min,(byte)e.Max,(byte)e.Flags,groupByte,(byte)e.Delay,(byte)(e.Delay>>8)]);
            Length(start,24);
        }
        Length(group,0);
        stream.Position=0;
        var decoded=new Dictionary<uint,Record>();
        Parse(Patch,0xff000000,stream,decoded,true);
        Check(decoded.Count==edits.Count && edits.Values.All(e=>decoded.TryGetValue(e.Id,out var record) &&
              record.Editable && record.Name==records[e.Id].Name && record.Value.Conditions.SequenceEqual(e.Conditions) &&
              (record.Value with { Conditions=e.Conditions })==e),"Invalid IDLE readback");
        return stream.ToArray();
    }
}

sealed unsafe partial class Editor
{
    void IdleEditor(GraphIndex.Layout layout)
    {
        const int box=Control+1280, b=box+16;
        var records=new IdleRecords(assets.Data,folder,layout);
        using (var output=Manifest("hle-idle.bin")) records.Manifest(output);
        Publish(box,1);
        Publish(Control,3);
        while (Read(Done)==0) {
            int op=Read(box);
            if (op is not (2 or 3)) { Thread.Sleep(20); continue; }
            try {
                int n=Read(b+28);
                Check(n is >=0 and <=16,"Invalid condition count");
                var conditions=new IdleRecords.Test[n];
                for (int i=0;i<n;i++) {
                    int c=b+420+i*16;
                    conditions[i]=new(Read(c),Read(c+4),Read(c+8),Float(c+12));
                }
                var row=new IdleRecords.Row((uint)Read(b),(uint)Read(b+4),(uint)Read(b+8),Name(b+32,128),
                    Name(b+160,260),Read(b+12),Read(b+16),Read(b+20),Read(b+24),conditions);
                if (op==3) ValidateProject();
                var message=records.Apply(row,Read(box+4),Read(box+8),Read(box+12),op==3 ? assets : null);
                Label(memory+b+676,512,message);
                Publish(box,op==3 ? 4 : 1);
                if (op==3) return;
            } catch (Exception e) {
                Label(memory+b+676,512,e.Message);
                Publish(box,1);
            }
        }
    }
}
