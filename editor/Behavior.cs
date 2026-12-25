using System.Text;
using HKX2;
using static Assets;
using static GraphIndex;

sealed unsafe partial class Editor
{
    const int GraphBox=Control+688;
    const string Horse="meshes/actors/horse/";
    const string Behavior=Horse+"behaviors/horsebehavior.hkx", Child=Horse+"behaviors/hleprobe.hkx";
    const string PreviewProject=Horse+"hle01project.hkx", PreviewCharacter=Horse+"characters/hle01.hkx",
                 PreviewBehavior=Horse+"behaviors/hle01behavior.hkx";

    // Keep the tested path, symbol layout and character bindings for the
    // private preview. The shared action has its own new input/output names.
    Dictionary<string,byte[]> PrivateFiles(Layout stock,int kind)
    {
        static byte[] Rename(byte[] source,string before,string after) {
            byte[] needle=Encoding.ASCII.GetBytes(before+"\0");
            int offset=source.AsSpan().IndexOf(needle);
            Check(offset>=0 && source.AsSpan().LastIndexOf(needle)==offset &&
                  before.Length==after.Length,"Unexpected project path");
            Encoding.ASCII.GetBytes(after).CopyTo(source,offset);
            return source;
        }
        var bytes=assets.Files[Behavior]();
        Dictionary<string,byte[]> files=new() {
            [PreviewProject]=Rename(assets.Files[stock.Project](),@"Characters\Horse.hkx",@"Characters\HLE01.hkx"),
            [PreviewCharacter]=Rename(assets.Files[stock.Character](),@"Behaviors\HorseBehavior.hkx",@"Behaviors\HLE01Behavior.hkx"),
            [PreviewBehavior]=kind==2 ? GraphFixture.Reference(bytes,false,true) :
                GraphFixture.AddTransition(bytes,true,kind==1)
        };
        if (kind==2) files.Add(Child,GraphFixture.Reference(bytes,true,true));
        var map=new Dictionary<string,Func<byte[]>>(assets.Files);
        foreach (var (key,raw) in files)
            Check(map.TryAdd(key,()=>raw) && !File.Exists(assets.Physical(key)),"Preview path in use: "+key);
        var layout=Walk(PreviewProject,map);
        Check(layout.Graphs.Count==(kind==2 ? 2 : 1) && layout.Graphs[0].Path==PreviewBehavior &&
              layout.Slots.SequenceEqual(stock.Slots) && layout.Rig==stock.Rig &&
              files.All(f=>Hash(f.Value)==layout.Hashes[f.Key]),"Unexpected private graph");
        using var w=new BinaryWriter(File.Create(Path.Combine(folder,"hle-private.bin")));
        w.Write(layout.Graphs.Count);
        foreach (var g in layout.Graphs) WriteGraph(w,layout,g);
        return files;
    }

    void Preview(Layout layout,int kind)
    {
        ValidateProject();
        Check(layout.Slots.All(key=>assets.Archived(key) && !File.Exists(assets.Physical(key))),
              "Private playback requires stock character slots");
        var files=PrivateFiles(layout,kind);
        List<FileStream> held=[];
        List<string> created=[];
        try {
            foreach (var (key,raw) in files.Reverse()) {
                string path=assets.Physical(key);
                Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                var temp=path+"."+Guid.NewGuid().ToString("N")+".tmp";
                var output=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None);
                try {
                    using (output) {
                        output.Write(raw);
                        output.Flush(true);
                    }
                    File.Move(temp,path);
                    created.Add(key);
                } finally { File.Delete(temp); }
                held.Add(File.Open(path,FileMode.Open,FileAccess.Read,FileShare.Read));
                Check(Hash(File.ReadAllBytes(path))==Hash(raw),"Preview changed during staging");
            }
            ValidateProject();
            Check(layout.Slots.All(key=>!File.Exists(assets.Physical(key))),"Character slot changed during staging");
            Publish(GraphBox,6);
            // Once admitted the renderer owns the lease through any
            // in-flight game task, including recovery after a load.
            while (true) {
                int state=Read(GraphBox);
                if (state is not (6 or 7)) break;
                if (state==6 && Read(Done)!=0 && Interlocked.CompareExchange(ref Word(GraphBox),8,6)==6) break;
                Thread.Sleep(20);
            }
        } finally {
            foreach (var handle in held) handle.Dispose();
            Exception? failure=null;
            foreach (var key in created.AsEnumerable().Reverse()) {
                try {
                    string path=assets.Physical(key);
                    if (File.Exists(path) && Hash(File.ReadAllBytes(path))==Hash(files[key])) File.Delete(path);
                } catch (Exception e) { failure??=e; }
            }
            if (failure!=null) throw new IOException("Preview cleanup failed: "+failure.Message,failure);
        }
        Publish(GraphBox,1);
    }

    static void WriteGraph(BinaryWriter w,Layout layout,Behavior file)
    {
        var graph=file.Graph;
        var data=graph.m_data!;
        var names=data.m_stringData!;
        var objects=file.Pack.Objects;
        var origin=objects.Single(k=>ReferenceEquals(k.Value,data)).Key;
        void Count(int n) {
            Check(n>=0 && n<=16384,"Graph index limit exceeded");
            w.Write(n);
        }
        void String(string? s) {
            s??="";
            Check(!s.Contains('\0'),"Invalid graph label");
            byte[] b=Encoding.UTF8.GetBytes(s);
            Count(b.Length);
            w.Write(b);
        }
        String(file.Path);
        String(graph.m_rootGenerator!.m_name);
        Check(names.m_eventNames.Count==data.m_eventInfos.Count &&
              names.m_variableNames.Count==data.m_variableInfos.Count,"Inconsistent behavior symbols");
        Count(names.m_eventNames.Count);
        foreach (var name in names.m_eventNames) String(name);
        Count(names.m_variableNames.Count);
        for (int i=0;i<names.m_variableNames.Count;i++) {
            String(names.m_variableNames[i]);
            w.Write((int)data.m_variableInfos[i].m_type);
        }
        Count(objects.Values.OfType<hkbNode>().Count());
        foreach (var (offset,item) in objects) {
            if (item is not hkbNode node) continue;
            w.Write(offset);
            w.Write(checked((int)offset-(int)origin));
            String(node.m_name);
            String(node.GetType().Name);
            var detail=new StringBuilder();
            if (node is hkbClipGenerator clip && !string.IsNullOrEmpty(clip.m_animationName)) {
                var path=layout.Relative(clip.m_animationName);
                var slots=Enumerable.Range(0,layout.Slots.Length).Where(i=>layout.Slots[i]==path);
                detail.AppendLine($"{path}   character slots: {string.Join(", ",slots)}");
            }
            if (node is hkbBehaviorReferenceGenerator reference)
                detail.AppendLine(layout.Relative(reference.m_behaviorName));
            if (node is hkbStateMachine machine) {
                void Edges(string from,hkbStateMachineTransitionInfoArray? array) {
                    if (array==null) return;
                    foreach (var edge in array.m_transitions) {
                        var id=edge.m_eventId;
                        var input=id<0 ? "automatic" : names.m_eventNames[id];
                        var nested=(edge.m_flags&0x2000)!=0 ? $" / {edge.m_toNestedStateId}" : "";
                        detail.AppendLine($"{from} > {edge.m_toStateId}{nested}   {input}   {edge.m_transition?.m_name}");
                    }
                }
                foreach (var s in machine.m_states) Edges(s.m_stateId.ToString(),s.m_transitions);
                Edges("*",machine.m_wildcardTransitions);
            }
            if (node is hkbEvaluateExpressionModifier expr && expr.m_expressions!=null)
                foreach (var e in expr.m_expressions.m_expressionsData) detail.AppendLine(e.m_expression);
            if (node.m_variableBindingSet!=null)
                foreach (var b in node.m_variableBindingSet.m_bindings) {
                    var table=b.m_bindingType==0 ? names.m_variableNames : names.m_characterPropertyNames;
                    detail.AppendLine($"{b.m_memberPath} <- {table[b.m_variableIndex]}");
                }
            String(detail.ToString());
            if (node is not hkbStateMachine sm) { Count(0); continue; }
            Count(sm.m_states.Count);
            foreach (var state in sm.m_states) { w.Write(state.m_stateId); String(state.m_name); }
        }
    }

    void GraphEditor(bool idles)
    {
        var layout=Walk(index.root+"/"+Stem.ToLowerInvariant()+".hkx",assets.Files);
        var root=layout.Graphs[0];
        using (var w=Manifest("hle-graph.bin")) {
            w.Write(layout.Graphs.Count);
            foreach (var file in layout.Graphs) WriteGraph(w,layout,file);
        }
        bool stock=layout.Project==Horse+"horseproject.hkx" && layout.Graphs.Count==1 &&
            root.Path==Behavior && root.Pack.Hash=="4c8bb97e7cff2bce9a19ceb78fa72193fa7a2afeaf88e2747e3c08371648fb2c" &&
            layout.Hashes[layout.Project]=="843e772d18387a9b109bedfffaae330ffc641418c13157ecd6b68f332c4344db" &&
            layout.Hashes[layout.Character]=="84ee4e18a008baffcd5bb03504d6ac9e93a8d4b4195a71c65e6077200e4bb34c" &&
            layout.Hashes[layout.Rig]=="3fa7b727882388f0ef6235968308e10fd04d5219fa118e104638dd359e26e708" &&
            layout.Slots.Length==51 && layout.Slots[1]==Horse+"animations/attack2.hkx" &&
            layout.Slots.All(assets.Files.ContainsKey);
        foreach (var (key,hash) in layout.Hashes) {
            Check(!index.hashes.TryGetValue(key,out var old) || old==hash,"Behavior changed during indexing");
            index.hashes[key]=hash;
        }
        if (idles) { IdleEditor(layout); return; }
        Publish(GraphBox+4,stock ? 1 : 0);
        Publish(GraphBox,1);
        Publish(Control,3);
        if (!stock) return;
        while (Read(Done)==0) {
            int request=Read(GraphBox);
            if (request is not (2 or 5)) { Thread.Sleep(20); continue; }
            try {
                int kind=Read(GraphBox+8);
                Check(kind is >=0 and <=2,"Unknown branch type");
                if (request==5) { Preview(layout,kind); continue; }
                string action=Name(GraphBox+12,64);
                ValidateProject();
                var bytes=assets.Files[Behavior]();
                var files=new Dictionary<string,Func<byte[]>>(assets.Files);
                Dictionary<string,(byte[] before,byte[] after)> changes=[];
                if (kind==2) {
                    var child=GraphFixture.Reference(bytes,true,false,action);
                    Check(files.TryAdd(Child,()=>child),"HLEProbe.hkx already exists");
                    changes.Add(Child,([],child));
                }
                var edit=kind==2 ? GraphFixture.Reference(bytes,false,false,action) :
                    GraphFixture.AddTransition(bytes,false,kind==1,action);
                files[Behavior]=()=>edit;
                changes.Add(Behavior,(bytes,edit));
                var test=Walk(layout.Project,files);
                Check(test.Graphs.Count==(kind==2 ? 2 : 1) && test.Slots.SequenceEqual(layout.Slots) &&
                      test.Graphs.All(g=>Hash(changes[g.Path].after)==g.Pack.Hash) &&
                      test.Graphs.SelectMany(g=>g.Pack.Objects.Values.OfType<hkbClipGenerator>())
                          .All(c=>test.Slots.Count(path=>path==test.Relative(c.m_animationName))==1),
                      "Unresolved behavior or animation binding");
                ValidateProject();
                Check(Read(Done)==0,"Session closed");
                assets.Commit(changes);
                Label(memory+GraphBox+76,256,"Saved. Restart Skyrim to load "+action+".");
                Publish(GraphBox,3);
                return;
            } catch (Exception e) {
                Label(memory+GraphBox+76,256,e.Message);
                Publish(GraphBox,4);
            }
        }
    }
}
