using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using HKSK.Behavior;
using HKSK.Havok;
using HKX2;

// Instrument an authoring copy, never a loaded template. A bake always
// starts from the same uninstrumented graph and adds no laboratory inputs.
static class GraphTuning
{
    record Profile(string sourceSha256, Knob[] inputs);
    record Knob(string name, string node, string member, float initial, float low, float high,
                float step, string? assignment=null, int? index=null, float? value=null);
    static readonly CultureInfo Numeric=CultureInfo.InvariantCulture;
    // Signs remain operators: changing 0.25 in "-0.25" produces "-hleTuneBrake".
    static readonly Regex Number=new(@"(?<![\w.])(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?![\w.])");

    static void Check(bool ok,string message)
    {
        if(!ok) throw new InvalidDataException(message);
    }

    static string Literal(float v)
    {
        var text=v.ToString("R",Numeric);
        // Havok literals use decimal notation. Expand exponents without
        // rounding a binary32 that needs more than seven significant digits.
        if(!text.Contains('E')) return text;
        var parts=text.Split('E');
        var digits=parts[0].Replace(".","");
        int point=1+int.Parse(parts[1],Numeric);
        if(point<=0) return "0."+new string('0',-point)+digits;
        return point>=digits.Length ? digits.PadRight(point,'0') : digits.Insert(point,".");
    }

    public static void Export(string source,string profile,string target,bool preview)
    {
        var original=File.ReadAllBytes(source);
        var plan=JsonSerializer.Deserialize<Profile>(File.ReadAllBytes(profile),
            new JsonSerializerOptions {UnmappedMemberHandling=JsonUnmappedMemberHandling.Disallow,
                                       RespectRequiredConstructorParameters=true,
                                       RespectNullableAnnotations=true})
            ?? throw new InvalidDataException("Missing tuning profile");
        Check(plan.sourceSha256==Convert.ToHexStringLower(SHA256.HashData(original)),"Stale source graph");
        Check(plan.inputs.Length is >0 and <=32 && plan.inputs.All(x=>x!=null),"Expected 1..32 inputs");
        var edit=new GraphEditor(HavokFile.Of((hkRootLevelContainer)Util.ReadHKX(original)));
        var nodes=edit.Reachable().ToArray();
        Check(!nodes.OfType<hkbBehaviorReferenceGenerator>().Any(),"Expected a single behavior owner");
        var symbols=edit.Strings.m_variableNames.Concat(edit.Strings.m_eventNames)
            .Concat(edit.Strings.m_characterPropertyNames ?? []).ToHashSet(StringComparer.OrdinalIgnoreCase);
        Check(edit.Strings.m_variableNames.Count+plan.inputs.Length<=256,"Live graph variable limit");
        var destinations=new HashSet<(string,string,string?,int?)>();
        foreach(var k in plan.inputs) {
            Check(Regex.IsMatch(k.name,@"\AhleTune[A-Z][A-Za-z0-9_]{0,55}\z") && symbols.Add(k.name),
                  "Invalid or occupied input: "+k.name);
            Check(!string.IsNullOrWhiteSpace(k.node) && destinations.Add((k.node,k.member,k.assignment,k.index)),
                  "Missing or duplicate target: "+k.name);
            var value=k.value ?? k.initial;
            Check(float.IsFinite(k.low) && float.IsFinite(k.high) && k.low<k.high &&
                  k.step>0 && float.IsFinite(k.step) && k.initial>=k.low && k.initial<=k.high &&
                  value>=k.low && value<=k.high,"Invalid bounds: "+k.name);
            if(preview) edit.RealVariable(k.name,k.initial);
        }
        var expressions=new Dictionary<(string,string),string>();
        // Resolve all literals against the original expression, then replace
        // right to left so a previous knob cannot shift later token indices.
        foreach(var group in plan.inputs.GroupBy(k=>(k.node,k.member,k.assignment))) {
            var (node,member,assignment)=group.Key;
            if(member=="literal") {
                var modifier=nodes.OfType<hkbEvaluateExpressionModifier>().Single(m=>m.m_name==node);
                Check(modifier.m_enable && !string.IsNullOrWhiteSpace(assignment),"Expected enabled assignment");
                var match=new Regex(@"^\s*"+Regex.Escape(assignment!)+@"\s*=(?!=)");
                var row=modifier.m_expressions!.m_expressionsData.Single(x=>
                    match.IsMatch(x.m_expression) && x.m_assignmentEventIndex<0);
                var variable=edit.VariableIndex(assignment!);
                Check(variable>=0 && (row.m_assignmentVariableIndex==-1 || variable==row.m_assignmentVariableIndex),
                      "Wrong assignment target");
                string text=row.m_expression;
                var matches=Number.Matches(text);
                foreach(var k in group.OrderByDescending(x=>x.index)) {
                    Check(k.index>=0 && k.index<matches.Count && k.low>=0,"Expected a magnitude token: "+k.name);
                    var token=matches[k.index!.Value];
                    Check(float.Parse(token.Value,Numeric)==k.initial,"Changed literal: "+k.name);
                    string replacement=preview?k.name:Literal(k.value ?? k.initial);
                    if(!preview) Check(float.Parse(replacement,Numeric)==(k.value ?? k.initial),"Literal precision");
                    text=text.Remove(token.Index,token.Length).Insert(token.Index,replacement);
                }
                row.m_expression=text;
                expressions.Add((node,assignment!),text);
                continue;
            }
            foreach(var k in group) {
                Check(assignment==null,"Unexpected assignment");
                hkbBindable owner;
                float current;
                Action<float> bake;
                if(member=="duration" && k.index==null && k.low>0) {
                    var effect=nodes.OfType<hkbBlendingTransitionEffect>().Single(x=>x.m_name==node);
                    owner=effect; current=effect.m_duration; bake=v=>effect.m_duration=v;
                } else if(member=="weight" && k.index>=0 && k.low>=0 && k.high<=1) {
                    var blend=nodes.OfType<hkbBlenderGenerator>().Single(x=>x.m_name==node);
                    Check((blend.m_flags&16)==0 && k.index<blend.m_children.Count,"Not a direct blend weight");
                    var child=blend.m_children[k.index.Value];
                    Check(blend.m_children.Count(c=>ReferenceEquals(child,c))==1 &&
                          nodes.OfType<hkbBlenderGenerator>().Count(b=>b.m_children.Contains(child))==1,
                          "Shared child");
                    owner=child; current=child.m_weight; bake=v=>child.m_weight=v;
                } else throw new InvalidDataException("Unsupported target: "+k.name);
                Check(current==k.initial && owner.m_variableBindingSet==null,"Changed or bound member: "+k.name);
                // Bind on the child itself. Never use children:N/weight.
                if(preview) edit.Bind(owner,member,k.name);
                else bake(k.value ?? k.initial);
            }
        }
        var bytes=Util.WriteHKX(edit.File.Root,HKXHeader.SkyrimSE());
        var check=new GraphEditor(HavokFile.Of((hkRootLevelContainer)Util.ReadHKX(bytes)));
        Check(Util.WriteHKX(check.File.Root,HKXHeader.SkyrimSE()).SequenceEqual(bytes),"Unstable HKX round trip");
        var loaded=check.Reachable().ToArray();
        foreach(var k in plan.inputs) {
            int i=check.VariableIndex(k.name);
            Check(preview ? i>=0 && check.Data.m_variableInfos[i].m_type==(sbyte)VariableType.VARIABLE_TYPE_REAL &&
                check.Data.m_variableInitialValues!.m_wordVariableValues[i].m_value==BitConverter.SingleToInt32Bits(k.initial)
                : i<0,"Input readback: "+k.name);
            if(k.member=="literal") {
                var modifier=loaded.OfType<hkbEvaluateExpressionModifier>().Single(m=>m.m_name==k.node);
                var expected=expressions[(k.node,k.assignment!)];
                Check(modifier.m_expressions!.m_expressionsData.Count(x=>x.m_expression==expected)==1,
                      "Expression readback: "+k.name);
                continue;
            }
            hkbBindable owner=k.member=="duration"
                ? loaded.OfType<hkbBlendingTransitionEffect>().Single(x=>x.m_name==k.node)
                : loaded.OfType<hkbBlenderGenerator>().Single(x=>x.m_name==k.node).m_children[k.index!.Value];
            var actual=owner is hkbBlendingTransitionEffect e ? e.m_duration : ((hkbBlenderGeneratorChild)owner).m_weight;
            Check(actual==(preview?k.initial:k.value??k.initial),"Member readback: "+k.name);
            if(preview) {
                var binding=owner.m_variableBindingSet!.m_bindings.Single();
                Check(binding.m_variableIndex==i && binding.m_memberPath==k.member && binding.m_bindingType==0,
                      "Binding readback: "+k.name);
            } else Check(owner.m_variableBindingSet==null,"Unexpected bake binding");
        }
        using(var file=new FileStream(target,FileMode.CreateNew)) file.Write(bytes);
        Console.WriteLine(JsonSerializer.Serialize(new {plan.sourceSha256,preview,
            sha256=Convert.ToHexStringLower(SHA256.HashData(bytes)),plan.inputs}));
    }
}
