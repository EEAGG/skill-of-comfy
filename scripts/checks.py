"""Bounded API graph checks using only the actual node classes in the job."""
from instance import INPUT, OUTPUT, request, require
from pathlib import Path, PureWindowsPath
from urllib.parse import quote
from functools import lru_cache
import re, math, ntpath

MEDIA={"LoadImage":"image","LoadVideo":"file","LoadAudio":"audio"}

def safe(base, rel):
    require(isinstance(rel,str) and rel.strip() and not PureWindowsPath(rel).anchor
            and not any(c in rel for c in ':*?"<>|') and '..' not in PureWindowsPath(rel).parts
            and not (ntpath.isreserved(rel) if hasattr(ntpath,"isreserved") else PureWindowsPath(rel).is_reserved()),
            f"Use a relative path: {str(rel)[:100]}")
    p=(base/rel).resolve()
    require(p.is_relative_to(base.resolve()),"Path outside "+str(base))
    return p

@lru_cache(maxsize=160)
def schema(cls):
    require(re.fullmatch(r"[\w. :+-]+",cls),"Invalid class name")
    info=request('/object_info/'+quote(cls,safe=''))
    require(cls in info,"Unavailable node "+cls)
    return info[cls]

def fields(defs, x, label, prefix=""):
    for section in ("required","optional"):
        for key,spec in defs.get(section,{}).items():
            name=prefix+key
            kind=spec[0]
            opts=spec[1] if len(spec)>1 else {}
            if kind=="COMFY_AUTOGROW_V3":
                t=opts['template']
                sub=name+"."+t['prefix']
                ids=[v for v in x if v.startswith(sub)]
                nums=sorted(int(v[len(sub):]) for v in ids if v[len(sub):].isdigit())
                require(len(ids)==len(nums) and t.get("min",0)<=len(ids)<=t.get("max",100),label+" invalid "+name)
                if nums:
                    require(nums[0] in ([0] if name=="videos" else [0,1]) and nums==list(range(nums[0],nums[0]+len(nums))),label+" wrong numbering: "+sub)
                for v in ids:
                    yield v,next(iter(t["input"]["required"].values()))
                continue
            if name=="format.codec" and "codec" in x and name not in x:
                continue
            if section=="required":
                require(name in x,label+" missing "+name)
            if name not in x:
                continue
            if kind=="COMFY_DYNAMICCOMBO_V3" and not isinstance(x[name],list):
                option=next((q for q in opts["options"] if q["key"]==x[name]),None)
                require(option is not None,label+" invalid "+name)
                yield from fields(option.get("inputs",{}),x,label,name+".")
            yield name,spec

def native_modules(graphs, *, mie=False):
    """Check every class before the first enqueue, including later plan steps."""
    modules={}
    for cls in sorted({n["class_type"] for g in graphs for n in g.values()}):
        s=schema(cls)
        module=s.get("python_module") or ""
        allowed = (module=="nodes" or module.startswith("comfy_extras."))
        if mie:
            allowed = (module=="custom_nodes.ComfyUI-Mie-Tela" if cls.startswith("MieTela") else allowed)
        policy = "Mie-Tela and native nodes only" if mie else "Native nodes only"
        require(not s.get("api_node") and allowed, f"{policy}: {cls} from {module or 'unknown module'}")
        modules[cls]=module
    return modules

def validate(g,online=True,future=()):
    require(isinstance(g,dict) and g and all(isinstance(n,dict) and isinstance(n.get("class_type"),str)
        and isinstance(n.get("inputs"),dict) for n in g.values()),"Expected API graph, not canvas JSON")
    visiting,done=set(),set()
    def visit(i):
        if i in done:return
        require(i not in visiting, "Cycle at node "+i)
        visiting.add(i)
        for k,v in g[i]["inputs"].items():
            if isinstance(v,list):
                require(len(v)==2 and isinstance(v[0],str) and v[0] in g and type(v[1])==int and v[1]>=0, i+"."+k+" bad link")
                visit(v[0])
        visiting.remove(i)
        done.add(i)
    for i in g:visit(i)
    outputs=[]
    for i,n in g.items():
        cls,x=n["class_type"],n["inputs"]
        label=i+" "+cls
        if "filename_prefix" in x:
            safe(OUTPUT,x["filename_prefix"])
        if cls in MEDIA:
            val=x.get(MEDIA[cls])
            if val not in future:
                file=safe(INPUT,val)
                require(file.is_file() and file.stat().st_size>0, label+" missing shared input "+str(val))
        require(not any(isinstance(v,str) and re.fullmatch(r"\{\{\w+\}\}",v) for v in x.values()),label+" has unfilled slots")
        if not online:continue
        s=schema(cls)
        if s.get("output_node"):outputs.append(i)
        known=dict(fields(s['input'],x,label))
        require(not set(x)-known.keys(),label+" unknown inputs "+str(sorted(set(x)-known.keys())[:5]))
        for k,spec in known.items():
            kind=spec[0]
            opts=spec[1] if len(spec)>1 else {}
            v=x[k]
            desc=label+"."+k
            if isinstance(v,list):
                out=schema(g[v[0]]['class_type'])['output']
                require(v[1]<len(out),desc+" output index out of range")
                got=out[v[1]]
                if isinstance(kind,str) and isinstance(got,str) and '*' not in (got,kind) and kind not in ('COMBO','COMFY_DYNAMICCOMBO_V3'):
                    require(set(kind.split(',')) & set(got.split(',')),desc+f" needs {kind}, got {got}")
            elif k==MEDIA.get(cls):
                continue
            elif isinstance(kind,list) or kind=='COMBO':
                choices=kind if isinstance(kind,list) else opts.get("options")
                require(choices is None or v in choices,desc+" unavailable: "+str(v)[:140])
            elif kind in ("FLOAT","INT"):
                require(type(v) in (float,int) and math.isfinite(v) and (kind!="INT" or int(v)==v)
                    and opts.get("min",-math.inf)<=v<=opts.get("max",math.inf),desc+" out of range")
            elif kind=='STRING':
                require(isinstance(v,str),desc+" requires string")
            elif kind=='BOOLEAN':
                require(isinstance(v,bool),desc+" requires boolean")
            elif kind=='BOUNDING_BOX' and opts.get('socketless'):
                require(isinstance(v,dict) and set(v)=={'x','y','width','height'}
                        and all(type(a)==int and a>=0 for a in v.values())
                        and min(v['width'],v['height'])>0,desc+" invalid crop rectangle")
            elif kind not in ('*','COMFY_DYNAMICCOMBO_V3'):
                raise ValueError(desc+" needs a link of type "+str(kind))
    require(not online or outputs, "No output node")
    return {"nodes":len(g),"outputs":outputs,"check":"live schema" if online else "local links and files"}
