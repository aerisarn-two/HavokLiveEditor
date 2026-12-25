using System.Text;
using System.Security.Cryptography;
using K4os.Compression.LZ4.Streams;

// Only the SE Animations archive and the profile's visible loose files are supported.
sealed class Assets
{
    public const string Animation = "meshes/animationdatasinglefile.txt";
    public const string Speed = "meshes/speeddatasinglefile.txt";
    public const string Sets = "meshes/animationsetdatasinglefile.txt";
    public readonly Dictionary<string,Func<byte[]>> Files = new(StringComparer.OrdinalIgnoreCase);
    public readonly string Data, History;
    readonly Dictionary<string,Func<byte[]>> packed;
    readonly Dictionary<string,bool> loose=new();
    readonly byte[] archive;

    public static void Check(bool ok,string message)
    {
        if (!ok) throw new InvalidDataException(message);
    }

    public static string Hash(byte[] bytes) => Convert.ToHexStringLower(SHA256.HashData(bytes));

    public Assets(string data,string home)
    {
        Data = Path.GetFullPath(data);
        History = Path.Combine(home,"History",Hash(Encoding.UTF8.GetBytes(Data))[..16]);
        archive = File.ReadAllBytes(Path.Combine(Data,"Skyrim - Animations.bsa"));
        using var r = new BinaryReader(new MemoryStream(archive));
        Check(r.ReadUInt32()==0x415342 && r.ReadInt32()==105 && r.ReadInt32()==36 &&
              r.ReadInt32()==7, "Expected SE Animations.bsa (105)");
        int folders=r.ReadInt32(), count=r.ReadInt32();
        Check(folders is >0 and <100000 && count is >0 and <500000,"Invalid BSA directory");
        r.BaseStream.Position=36;
        var groups = new int[folders];
        for (int i=0;i<folders;i++) {
            r.BaseStream.Position+=8;
            groups[i]=r.ReadInt32();
            r.BaseStream.Position+=12;
        }
        var entries = new List<(string folder,int size,int offset)>();
        foreach (var n in groups) {
            string folder = Encoding.UTF8.GetString(r.ReadBytes(r.ReadByte())).TrimEnd('\0').Replace('\\','/');
            Check(n>=0 && n<=count-entries.Count,"Invalid BSA file count");
            for (int j=0;j<n;j++) {
                r.BaseStream.Position+=8;
                entries.Add((folder,r.ReadInt32(),r.ReadInt32()));
            }
        }
        Check(entries.Count==count,"Incomplete BSA");
        foreach (var e in entries) {
            var start=(int)r.BaseStream.Position;
            int end=Array.IndexOf(archive,(byte)0,start);
            Check(end>start,"Invalid BSA name");
            r.BaseStream.Position=end+1;
            var key=(e.folder+"/"+Encoding.UTF8.GetString(archive,start,end-start)).ToLowerInvariant();
            Files.Add(key,()=>Extract(e.size,e.offset));
        }
        packed=new(Files,StringComparer.OrdinalIgnoreCase);
        var actors=Path.Combine(Data,"meshes","actors");
        if (Directory.Exists(actors))
            foreach (var f in Directory.EnumerateFiles(actors,"*.hkx",new EnumerationOptions {
                         RecurseSubdirectories=true,AttributesToSkip=FileAttributes.ReparsePoint,IgnoreInaccessible=false,
                         MatchCasing=MatchCasing.CaseInsensitive })) {
                var name=Path.GetRelativePath(Data,f).Replace('\\','/').ToLowerInvariant();
                Files[name]=()=>File.ReadAllBytes(f);
                loose[name]=true;
            }
        foreach (var key in new[]{Animation,Speed,Sets}) {
            string path=Physical(key);
            if (File.Exists(path)) {
                Files[key]=()=>File.ReadAllBytes(path);
                loose[key]=true;
            }
        }
    }

    byte[] Extract(int size,int offset)
    {
        var block=archive.AsSpan(offset,size&0x3fffffff);
        if ((size&0x40000000)!=0) return block.ToArray();
        int length=BitConverter.ToInt32(block);
        Check(length is >0 and <=67108864,"Invalid BSA block size");
        var data=new byte[length];
        using var input=LZ4Stream.Decode(new MemoryStream(archive,offset+4,block.Length-4,false));
        input.ReadExactly(data);
        Check(input.ReadByte()==-1,"Unexpected BSA block length");
        return data;
    }

    public string Physical(string key)
    {
        Check(key is Speed or Animation or Sets or IdleRecords.Patch || key.StartsWith("meshes/actors/") && key.EndsWith(".hkx"),
              "Unexpected asset destination");
        var path=Data;
        foreach (var part in key.Split('/')) {
            Check(part.Length>0 && !part.EndsWith('.') && !part.EndsWith(' ') &&
                  part.IndexOfAny(['\\',':'])<0,"Invalid asset path");
            path=Path.Combine(path,part);
            if (File.Exists(path) || Directory.Exists(path))
                Check(!File.GetAttributes(path).HasFlag(FileAttributes.ReparsePoint),"Cannot edit linked files");
        }
        return path;
    }

    public void Validate(string key,string hash)
    {
        string path=Physical(key);
        Check(File.Exists(path)==loose.ContainsKey(key) && Hash(Files[key]())==hash,
              "Asset changed. Reopen Skyrim: "+key);
    }

    public bool Archived(string key) => packed.ContainsKey(key) && !loose.ContainsKey(key);

    public string? Latest() => !Directory.Exists(History) ? null :
        Directory.GetFiles(History,"*.save").OrderDescending().FirstOrDefault();

    static void Write(string path,byte[] bytes)
    {
        using var output=new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.None);
        output.Write(bytes);
        output.Flush(true);
    }

    public void Commit(Dictionary<string,(byte[] before,byte[] after)> changes)
    {
        void ValidateSource(string key,byte[] before)
        {
            if (before.Length!=0) Validate(key,Hash(before));
            else Check(!Files.ContainsKey(key) && !File.Exists(Physical(key)),
                       "Cannot create an existing asset: "+key);
        }
        Check(changes.Count>0,"No changes");
        Directory.CreateDirectory(History);
        string journal=Path.Combine(History,$"{DateTime.UtcNow.Ticks}.save");
        Dictionary<string,string> staged=[];
        try {
            using (var stream=new FileStream(journal+".tmp",FileMode.CreateNew,FileAccess.Write))
            using (var log=new BinaryWriter(stream)) {
                foreach (var (key,(before,after)) in changes) {
                    string path=Physical(key);
                    Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                    string temp=path+"."+Guid.NewGuid()+".tmp";
                    staged.Add(key,temp);
                    Write(temp,after);
                    Check(File.ReadAllBytes(temp).AsSpan().SequenceEqual(after),"Staging verification failed");
                    ValidateSource(key,before);
                    log.Write(key);
                    log.Write(loose.ContainsKey(key));
                    log.Write(Hash(before));
                    log.Write(Hash(after));
                    log.Write(before.Length);
                    log.Write(before);
                }
                stream.Flush(true);
            }
            File.Move(journal+".tmp",journal);
            try {
                foreach (var (key,temp) in staged) {
                    ValidateSource(key,changes[key].before);
                    var path=Physical(key);
                    File.Move(temp,path,loose.ContainsKey(key));
                    Check(Hash(File.ReadAllBytes(path))==Hash(changes[key].after),"Save readback failed");
                }
            } catch {
                Restore(journal);
                throw;
            }
            foreach (var key in changes.Keys) {
                loose[key]=true;
                Files[key]=()=>File.ReadAllBytes(Physical(key));
            }
        } finally {
            foreach (var temp in staged.Values) File.Delete(temp);
        }
    }

    public void Restore(string journal)
    {
        List<(string key,bool exists,string hash,byte[] before)> pending=[];
        using (var log=new BinaryReader(File.OpenRead(journal))) {
            while (log.BaseStream.Position<log.BaseStream.Length) {
                string key=log.ReadString(), path=Physical(key);
                bool exists=log.ReadBoolean();
                string old=log.ReadString(), current=log.ReadString();
                var before=log.ReadBytes(log.ReadInt32());
                Check(Hash(before)==old && (exists || (before.Length==0 ? !packed.ContainsKey(key) :
                      Hash(packed[key]())==old)),"Backup or archive mismatch");
                if (!File.Exists(path) && !exists) continue;
                var hash=Hash(File.ReadAllBytes(path));
                if (exists && hash==old) continue;
                Check(hash==current,"File changed since save. Restore cancelled: "+key);
                pending.Add((key,exists,current,before));
            }
        }
        foreach (var (key,exists,hash,before) in pending.AsEnumerable().Reverse()) {
            string path=Physical(key);
            Check(Hash(File.ReadAllBytes(path))==hash,"File changed during restore");
            if (!exists) File.Delete(path);
            else {
                var temp=path+"."+Guid.NewGuid()+".tmp";
                Write(temp,before);
                File.Move(temp,path,true);
            }
        }
        File.Move(journal,journal+".restored");
    }
}
