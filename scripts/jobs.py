"""Reproducible graph composition, bounded status reports and resumable execution."""
import hashlib, json, time, uuid, shutil, secrets, sys, subprocess
from urllib.parse import quote
from urllib.error import HTTPError
from pathlib import Path
from instance import STATE, INPUT, OUTPUT, ensure, lock, load, profile, require, request
from checks import safe, validate, native_modules
import windows, contracts, drama, h3, mie
from library import LOOKS

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/"assets"
WIKI=ROOT/"references"
CAT=json.loads(load(WIKI/"catalog.json"))

def dump(path, obj, exclusive=False):
    path.parent.mkdir(exist_ok=True,parents=True)
    data=json.dumps(obj,ensure_ascii=False,indent=2)+"\n"
    if exclusive:
        with path.open("x",encoding="utf8") as f:f.write(data)
    else:
        tmp=path.with_suffix(".writing")
        tmp.write_text(data,encoding="utf8")
        tmp.replace(path)

def name_ok(s):
    import re
    require(isinstance(s,str) and re.fullmatch("[A-Za-z0-9_-]{1,60}",s),f"Invalid step id {s}")
    return s

def item(name):
    require(name in CAT,"Unknown template "+str(name)+". Use find")
    return CAT[name]

def draft(names, seconds=None, size=None, preset=None, look=None, source=None, guides=None, sound=None):
    chain=names[0] if len(names)==1 else None
    names={"drama":["pose-map","cw-drama"],"motion-long":["pose-map","cw-pose"],"motion-reuse":["pose-map","pose-replay"],"cast-talk":["duo","dialogue"],
           "style-motion":["krea-pair","pose"],"asset-action":["duo","edit-awq","guide"],
           "asset-action-late":["duo","edit-awq","guide2"]}.get(chain,names)
    if names==["20s"]:
        require(seconds is None or windows.frame_count(seconds)==480,"For custom durations use keys5 cw-story --seconds N")
        names=["keys5","cw-story"]
    if names in (["keys5","cw-story"],["keys5","cw-keys"]):
        keys=["keys","film"]
    else:
        keys=["p"+str(i+1) for i in range(len(names))]
    require(seconds is None or any(name.startswith("cw-") for name in names),"--seconds needs a cw-* video step")
    if size is not None:
        require(any(name.startswith("cw-") for name in names),"--size needs a cw-* video step")
        width,height=map(int,size.lower().split('x'))
        require(all(32<=v<=16384 and v%32==0 for v in (width,height)), "Use WxH in multiples of 32")
    steps=[]
    for i,(key,name) in enumerate(zip(keys,names)):
        info=item(name)
        fields=drama.plan_slots(info) if name=='cw-drama' else info['inputs']
        args={slot:"" for slot in fields}
        if key=="film":
            args.update({f"image{n}":f"@keys.out{n}" for n in range(1,6)})
        edits=windows.timing(name,seconds) if seconds is not None and name.startswith("cw-") else {}
        if size and (name.startswith("cw-") or key=="keys"):
            for field in info["params"]:
                if field.endswith(".width"): edits[field]=width
                if field.endswith(".height"): edits[field]=height
        step={"id":key,"use":name,"in":args,"set":edits}
        form=h3.draft(json.loads(load(ASSETS/(name+".json"))),name)
        if form is not None:step["h3"]=form
        steps.append(step)
    if names==["character-sheet","ref3"]:
        # Full turn, portrait sheet and three-quarter view. Still editable in the draft.
        steps[1]["in"].update(image1="@p1.out1",image2="@p1.out2",image3="@p1.out5")
    if names==["character-sheet","cw-character"]:
        # Both rows, three-quarter view and the three expressive portraits.
        for i,out in enumerate((1,2,5,9,10,11),1):
            steps[1]["in"][f"image{i}"]=f"@p1.out{out}"
    if chain in ("motion-reuse","motion-long","drama"):
        steps[1]["in"]["video1"]="@p1.out1"
    if chain in ("style-motion","cast-talk"):
        steps[1]["in"]["image1"]="@p1.out1"
        w,h=(960,1216) if chain=="style-motion" else (1792,1024)
        for field in item(names[0])["params"]:
            if field.endswith(".width"):steps[0]["set"][field]=w
            if field.endswith(".height"):steps[0]["set"][field]=h
    if chain in ("asset-action","asset-action-late"):
        # Prepare a two-reference staging image, then edit a held state.
        # Use the same target at the action cue and the end only when it should persist.
        for s in steps[:2]:
            s["set"].update({"5.width":1152,"5.height":640})
        steps[1]["in"]["image1"]="@p1.out1"
        steps[2]["in"].update(image1="@p1.out1",image2="@p2.out1",image3="@p2.out1")
        steps[2]["set"].update({"7.width":576,"7.height":320,"7.length":124,"19.frame_idx":56})
        if chain=="asset-action-late":
            steps[2]["in"].update(image3="@p1.out1",image4="@p2.out1")
            steps[2]["set"].update({"19.frame_idx":32,"21.frame_idx":56})
    if preset:
        targets=[s for s in steps if preset in contracts.PRESETS and s["use"] in contracts.PRESETS[preset][0]]
        require(len(targets)==1,"Preset needs one matching step. Use params NAME or put preset on a specific step")
        targets[0]["preset"]=preset
    if look:
        targets=[s for s in steps if 'prompt1' in s['in']]
        require(look in LOOKS and targets,"Use looks to choose an art direction for steps with prompts")
        for s in targets:s['look']=look
    drama.prepare(steps,source,guides,sound,stage)
    return {"seed":secrets.randbelow(2**42),"steps":steps}

def draft_info(plan):
    """Show encoder and window assignments before prompts or media are filled."""
    info={}
    for step in plan["steps"]:
        if "h3" not in step:continue
        name=step["use"]
        g=json.loads(load(ASSETS/(name+".json")))
        for field,value in step["set"].items():
            i,k=field.split(".",1)
            g[i]["inputs"][k]=value
        if name in contracts.LONG_POSE:
            # Pose lengths and optional guides depend on the source, not the template example.
            info[step["id"]]=h3.describe(g,"pose")
            info[step["id"]]["timeline_pending"]="plan resolves the source duration and guides"
        else:
            retained=None
            if name in mie.segments.ROUTES and step.get("backend")==mie.BACKEND:
                _,effective=mie.convert(name,g,step.get("tela",{}))
                retained=mie.segments.timeline(effective)
            info[step["id"]]=h3.describe(g,name,retained)
        h3.sources(info[step["id"]],name,item(name)["inputs"])
    return info

def compile_plan(plan, runid):
    require(set(plan)<= {"seed","steps","revision","materials","delivery"} and plan.get("steps"),"Expected seed and nonempty steps")
    seed=plan.get("seed")
    require(type(seed)==int and 0<=seed<2**63,"Use integer seed in [0,2^63)")
    jobs={}
    for si,step in enumerate(plan["steps"]):
        extra={"guides","sound"} if step.get('use')=='cw-drama' else set()
        require(set(step)<=({"id","use","in","set","preset","motion_audio","look","h3","backend","tela"}|extra),"Unknown step field")
        key=name_ok(step["id"])
        require(key not in jobs, "Duplicate step "+key)
        name=step["use"]
        spec=item(name)
        require(step.get("backend","native") in ("native",mie.BACKEND), "Unknown backend")
        require("tela" not in step or step.get("backend")==mie.BACKEND, "tela needs backend mie-tela")
        args=step["in"]
        if 'look' in step:
            require(step['look'] in LOOKS and "prompt1" in args,key+" needs a valid look and prompt slot")
        g=json.loads(load(ASSETS/(name+".json")))
        slots=spec["inputs"]
        if name=="cw-drama":slots,args=drama.bind(step,spec,g)
        require(args.keys()==slots.keys(),key+" requires "+str(list(slots)))
        refs={}
        for slot,field in slots.items():
            v=args[slot]
            require(isinstance(v,str) and v.strip(),f"{key} fill {slot}")
            node,k=field.split(".",1)
            if slot.startswith("prompt"):
                style_slot={"character-sheet":"prompt9","cw-character":"prompt10"}.get(name)
                if 'look' in step and style_slot in (None,slot):v=v.rstrip()+" "+LOOKS[step['look']][1]
            else:
                if v.startswith("@"):
                    src,port=v[1:].split(".",1)
                    require(src in jobs and port in jobs[src]['outputs'],f"{key} unknown earlier output {v}")
                    require(slot.startswith(jobs[src]['outputs'][port][1]),f"{key} wrong media type {v}")
                    refs[field]=v
                else:
                    require(safe(INPUT,v).is_file(),f"{key} missing shared input: {v}. Use stage")
            g[node]["inputs"][k]=v
        for out,(node,kind) in spec["outputs"].items():
            g[node]['inputs']['filename_prefix']=f"DSH/{runid}/{key}_{out}"
        for ni,n in enumerate(g.values()):
            for k in ("seed","noise_seed"):
                if k in n['inputs']:n['inputs'][k]=seed+si*1000+ni
        contracts.configure(name,step,g)
        if name in contracts.LONG_POSE:
            frames=contracts.pose_frames(g,jobs)
            if frames is not None:
                for field,v in windows.pose_timing(frames).items():
                    i,k=field.split(".",1)
                    g[i]["inputs"][k]=v
            else:
                require("45.length" in step.get("set",{}),"Specify --seconds when the source duration is not known")
        for field,v in step.get("set",{}).items():
            node,k=field.split(".",1)
            require(field in spec["params"] and node in g,key+" unavailable parameter "+field+"; use params "+name)
            contracts.parameter(field,v,spec["params"][field])
            g[node]["inputs"][k]=v
        if "h3" in step:
            policy=plan.get("materials",{}).get("continuity",{})
            clips=plan.get("delivery",{}).get("clips",[plan["steps"][-1]["id"]])
            if key in [c if isinstance(c,str) else c["step"] for c in clips] and policy.get("mode")=="fixed":
                h3.scene(g,name,policy["scene"])
            h3.compile_fields(g,name,step["h3"])
        contracts.check(name,g,tuple(refs.values()),step.get("motion_audio"))
        contracts.links(name,g,jobs,refs)
        if name.startswith("cw-"):
            windows.check(g)
        if name in ["ending","segment"]:
            length=g["15"]["inputs"]["length"]
            require(length<=g["7"]["inputs"]["length"] and abs(g["16"]["inputs"]["duration"]-length/g["17"]["inputs"]["fps"])<.0001,key+" inconsistent frame/audio trim")
        jobs[key]={"graph":g,"outputs":spec["outputs"],"refs":refs,"use":name}
    return jobs

def stage(file):
    p=Path(file).resolve(strict=True)
    require(p.is_file() and p.stat().st_size>0,"Missing/empty media")
    ext=p.suffix.lower()
    require(ext in ('.png','.jpg','.jpeg','.webp','.bmp','.gif','.tif','.tiff','.mp4','.mov','.mkv','.webm','.wav','.mp3','.ogg','.m4a','.flac','.aac'),"Unsupported input type")
    if p.parent==INPUT.resolve():return p.name
    with p.open('rb') as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
    dest=safe(INPUT,'dsh_'+digest[:32]+ext)
    with lock('stage'):
        if not dest.exists():
            tmp=dest.with_name(dest.name+"."+uuid.uuid4().hex+".part")
            shutil.copyfile(p,tmp)
            tmp.rename(dest)
        with dest.open('rb') as f:require(hashlib.file_digest(f,"sha256").hexdigest()==digest,"Staged content changed")
    return dest.name

def summary(pid,r):
    files={}
    for key,node in r.get("outputs",{}).items():
        for entries in node.values():
            if not isinstance(entries,list):continue
            for x in entries:
                if not isinstance(x,dict) or x.get("type")!="output" or not x.get("filename"):continue
                f=safe(OUTPUT,str(Path(x.get("subfolder",""))/x["filename"]))
                if f.is_file() and f.stat().st_size:files.setdefault(str(key),[]).append(str(f))
    st=r.get("status",{})
    result=dict(id=pid,status=st.get("status_str"),nodes=len(r["prompt"][2]),files=files,
                output_files=[p for paths in files.values() for p in paths])
    for typ,detail in st.get("messages",[]):
        if typ in ("execution_error","execution_interrupted"):
            result["error"]={k:str(detail[k])[:350] for k in ("node_id","node_type","exception_type","exception_message") if k in detail}
    return result

def history(pid):
    if pid!="latest":
        require(str(uuid.UUID(pid))==pid,"Use the complete prompt UUID")
    records=request("/history?max_items=1" if pid=="latest" else "/history/"+quote(pid,safe=""))
    return next(iter(records.items()),(pid,None))

def wait(pid,seconds):
    end=time.monotonic()+seconds
    while True:
        _,r=history(pid)
        if r:return summary(pid,r)
        q=request("/queue")
        status=next((s for s in ["running","pending"] if any(row[1]==pid for row in q["queue_"+s])),"unknown")
        if status=="unknown":
            _,r=history(pid)
            if r:return summary(pid,r)
        if status=="unknown" or time.monotonic()>=end:
            return dict(id=pid,status=status,next="wait with this ID; do not submit again")
        time.sleep(min(5,max(0,end-time.monotonic())))

def enqueue(g,pid):
    try:
        r=request("/prompt",{"prompt":g,"prompt_id":pid})
    except HTTPError as e:
        raw=e.read()
        file=STATE/(pid+".error.json")
        file.write_bytes(raw)
        try:
            data=json.loads(raw)
        except ValueError:
            raise ValueError(f"HTTP {e.code} {file}") from None
        errors=[(k,v.get("class_type"),err.get("details",err.get("message",""))[:200])
            for k,v in data.get("node_errors",{}).items() for err in v["errors"]]
        raise ValueError(f"HTTP {e.code} {errors[:3] or str(data.get('error'))[:240]} details={file}") from None
    except (OSError,ValueError) as e:
        raise ValueError(f"Unconfirmed request {pid}. Use wait; do not resend. {e}") from None
    require(r.get("prompt_id")==pid,f"Unexpected server id: {r.get('prompt_id')}. Check queue before retry")
    return r

def resolve(job,results):
    g=json.loads(json.dumps(job["graph"]))
    for field,ref in job["refs"].items():
        src,port=ref[1:].split(".",1)
        node,k=field.split(".",1)
        g[node]["inputs"][k]=stage(results[src][port])
    return g

def process(path, mode, seconds, online, raw=False, preview=False, native_only=False, no_reuse=False, mie_raw=False):
    require(not native_only or online, "Native node verification needs live schemas")
    data=json.loads(load(path))
    graph=data.get("prompt",data) if raw else None
    key=hashlib.sha256(str(path.resolve()).casefold().encode()).hexdigest()[:24]
    folder=path.parent/(path.name+".dsh")
    statefile=folder/"state.json"
    with lock("plan-"+key,1):
        runid=uuid.uuid4().hex[:12]
        if mode=="resume":
            state=json.loads(load(statefile))
            runid=state["run"]
            native_only=native_only or state.get("native_only",False)
        jobs={"job":{"graph":graph,"outputs":{},"refs":{},"use":"custom"}} if raw else compile_plan(data,runid)
        source_jobs = jobs.copy()
        routing = {}
        require(not mie_raw or raw, "Use backend on plan steps")
        if raw:
            mie_raw = mie_raw or (mode=="resume" and state.get("mie_raw", False))
            if isinstance(graph,dict):
                require(mie_raw or not any(isinstance(n,dict) and str(n.get("class_type","")).startswith("MieTela")
                                          for n in graph.values()), "Use run --mie-tela for a Mie-Tela API graph")
        else:
            for step in data["steps"]:
                if step.get("backend")==mie.BACKEND:
                    key=step["id"]
                    original=source_jobs[key]
                    for field,value in step.get("set",{}).items():
                        if step["use"] in mie.segments.ROUTES and field.endswith(".carry_frames"):
                            require(value==item(step["use"])["params"][field],
                                    "Use tela.overlap_cap to limit inherited frames")
                        if field.endswith((".fuse_method",".sequential_steps")):
                            require(value==item(step["use"])["params"][field],
                                    "Custom native window fusion or sequential steps require native backend")
                    actual,routing[key]=mie.convert(step["use"],original["graph"],step.get("tela",{}))
                    if routing[key]["remap"] and routing[key]["steps"]==4:
                        require(not any(k.endswith(".steps") and v not in (4, item(step["use"])["params"][k])
                                        for k,v in step.get("set",{}).items()),
                                "Converted Ref2V Turbo uses 4 steps. Remove custom FL2V step overrides")
                    jobs[key]=dict(original,graph=actual)
                    validate(actual,False,tuple(original["refs"].values()))
        use_mie=bool(routing or mie_raw)
        require(not (native_only and use_mie), "--native-only excludes Mie-Tela")
        fingerprint=hashlib.sha256(json.dumps(jobs,ensure_ascii=False).encode()).hexdigest()
        if mode=="resume":
            require(fingerprint==state["fingerprint"] and (state.get("plan") is None or state["plan"]==data),
                    "Plan, review scope or template changed. Keep the original for resume")
        if mode=="submit":
            require(not statefile.exists(),"Already started. Use --resume, or create a new plan/file for a fresh run")
        forms={} if raw else {s["id"]:s.get("h3") for s in data["steps"]}
        reports={}
        for step,job in source_jobs.items():
            validate(job["graph"],False,tuple(job["refs"].values()))
            if h3.encoders(job["graph"]) and not (mode=="resume" and forms.get(step) is None):
                segmented=routing.get(step,{}).get("segments")
                retained=mie.segments.timeline(routing[step]) if segmented else None
                reports[step]=h3.audit(job["graph"],job["use"],forms.get(step),preview,retained)
                if segmented:
                    # Prompt cuts use the segment clock. Material checks use the final film clock.
                    for slot,branch in reports[step]["branches"].items():
                        branch["cuts"]=[f for span in retained["spans"] if span["slot"]==slot for f in span["cuts"]]
                    reports[step]["segment_seams"]=[r["visible_start"] for r in segmented[1:]]
                    if preview:
                        reports[step]["segment_prompts"]=[
                            h3.string_value(jobs[step]["graph"],jobs[step]["graph"][r["sampler"]]["inputs"]["prompt"])
                            for r in segmented]
                if not raw:
                    from review import targets
                    h3.sources(reports[step],job["use"],item(job["use"])["inputs"])
                    # Inspect out1 only. Pose workflows also export a silent skeleton.
                    sink=job["graph"][job["outputs"]["out1"][0]]
                    video=sink["inputs"].get("video")
                    if isinstance(video,list):
                        writer=job["graph"][video[0]]
                        if writer["class_type"]=="CreateVideo" and "audio" not in writer["inputs"]:
                            reports[step]["audio_required"]=False
                            reports[step]["warnings"].append("Silent video output. Verify silence is intended or plan a separate soundtrack.")
                    reports[step]["review_targets"]=len(targets(reports[step], forms[step] or {}))
        material_report=sequence=None
        if not raw and mode!="resume":
            import materials
            final_key = data["steps"][-1]["id"]
            last_job = jobs[final_key]
            if (final_key not in reports and last_job["outputs"]["out1"][1]=="video"
                    and last_job["use"]!="pose-map"):
                # Edited footage has its own timing. For joins we only know the count after rendering.
                cuts = [v["inputs"]["length"] for v in last_job["graph"].values()
                        if v["class_type"]=="ImageFromBatch"]
                reports[final_key]=dict(frames=sum(cuts) or None, fps=24 if cuts else None,
                    audio_required=bool(cuts),warnings=[],kind="edit")
            import delivery
            sequence=delivery.timeline(data,reports)
            material_report=materials.preflight(data,source_jobs,reports,CAT,ASSETS,INPUT,mode=="submit",sequence)
        for key,info in routing.items():
            if key in reports:
                reports[key]["warnings"].extend(info["warnings"])
                reports[key]["backend"]=mie.BACKEND
                if info["window"]:
                    reports[key]["timeline"]["basis"]="native planning estimate, verify Tela seams"
                for branch in reports[key]["branches"].values():
                    branch["sampler"]=info["model"]
                    branch["source_node"]=branch["node"]
        component=None
        if not raw and mode!="resume":
            from review import check_revision, graph_signature
            render_id=graph_signature(jobs)
            method_id=graph_signature(jobs,ignore_seed=True)
            check_revision(data,reports,render_id,method_id)
            delivery.apply_feedback(data,reports)
            if reports:
                import project
                component=project.preflight(path,data,render_id,method_id)
        modules=None
        if online:
            instance=ensure(mode=="submit")
            require(instance["ready"],"Offline. Live node origins unavailable. Use --preview alone for offline planning."
                    if mode=="check" else "Offline. Check status and previous IDs before resuming.")
            if use_mie:
                require(instance.get("custom_whitelist")==["ComfyUI-Mie-Tela"],
                        "H3-Dual must whitelist only ComfyUI-Mie-Tela")
                modules=native_modules((job["graph"] for job in jobs.values()),mie=True)
            else:
                native_only=native_only or bool(instance.get("custom_whitelist"))
                if native_only:
                    modules=native_modules(job["graph"] for job in jobs.values())
            for job in jobs.values():
                validate(job["graph"],True,tuple(job["refs"].values()))
        if mode=="check":
            details={k:dict(v) for k,v in reports.items() if v.get("kind")!="edit"}
            edits={k:v for k,v in reports.items() if v.get("kind")=="edit"}
            timelines={k:v.pop("timeline") for k,v in details.items() if "timeline" in v}
            return dict(submitted=False,check="live schema" if online else "offline",steps=list(jobs),
                        **({"component":component} if component else {}),
                        **({("local_modules" if use_mie else "native_modules"):modules} if modules else {}),
                        **({"mie_tela":routing or {"raw":True}} if use_mie else {}),
                        **({"delivery":sequence} if sequence else {}),
                        **({"materials":material_report} if material_report else {}),
                        **({"video":edits} if edits else {}),
                        timelines=timelines,nodes=sum(len(j["graph"]) for j in jobs.values()),
                        **({"h3":details} if details else {}))
        require(online,"Live checks required")
        if mode=="submit":
            state={"run":runid,"fingerprint":fingerprint,"steps":{}}
            if use_mie:
                state.update(mie_tela=routing,mie_raw=mie_raw,local_modules=modules)
            if native_only:
                state.update(native_only=True,native_modules=modules)
            if not raw and (reports or material_report):
                state["videos"]=reports
                if sequence:state["delivery"]=sequence
                state["render_id"]=render_id
                state["method_id"]=method_id
                state["plan"]=data
                if material_report:state["materials"]=material_report
            if reports and not raw:
                project.start(path,state)
            else:
                dump(statefile,state,True)
        if mode=="resume" and native_only and not state.get("native_only"):
            state.update(native_only=True,native_modules=modules)
            dump(statefile,state)
        import reuse
        if no_reuse and not raw:
            state["no_reuse"]=True
            dump(statefile,state)
        reusable={} if raw or state.get("no_reuse") else reuse.parent(data)
        previous={}
        for name,job in jobs.items():
            row=state['steps'].get(name)
            if row and row.get("done"):
                if row.get("hashes"):
                    require(reuse.hashes(row["artifacts"])==row["hashes"],"Completed output changed. Do not resume")
                previous[name]=row["artifacts"]
                continue
            if row is None:
                g=resolve(source_jobs[name],previous)
                contracts.check(job["use"],g,expected=next((s.get("motion_audio") for s in data.get("steps",[]) if s["id"]==name),None) if not raw else None)
                if name in routing:
                    options=next(s.get("tela",{}) for s in data["steps"] if s["id"]==name)
                    g,actual=mie.convert(job["use"],g,options)
                    require(actual==routing[name], "Resolved media changed Tela routing. Set motion_audio explicitly")
                validate(g)
                live=ensure()
                require(live.get("pid")==instance["pid"],"Server changed. Resume only after checking previous IDs")
                pid=str(uuid.uuid4())
                dump(folder/(name+".api.json"),g)
                cache_key=None
                if not raw:
                    cache_key=reuse.signature(g,INPUT,instance,native_only)
                    cached=reuse.match(reusable.get(name),cache_key,job["outputs"],data.get("revision",{}).get("run"))
                    if cached:
                        state["steps"][name]=cached
                        previous[name]=cached["artifacts"]
                        dump(statefile,state)
                        continue
                row=state["steps"][name]={"id":pid}
                if cache_key:row["cache_key"]=cache_key
                dump(statefile,state)
                response=enqueue(g,pid)
                if response.get('node_errors'):
                    raise ValueError(f"Partial validation {pid}. Check history before continuing")
                if raw and not seconds:return response
            r=wait(row["id"],seconds)
            if r["status"]!="success":
                return dict(step=name,state=str(statefile),**r)
            artifacts={}
            for slot,(node,kind) in job["outputs"].items():
                paths=r['files'].get(node,[])
                require(len(paths)==1, f"{name} missing or ambiguous {slot} in history {r['id']}")
                artifacts[slot]=paths[0]
            row.update(done=True,artifacts=artifacts,files=r["output_files"])
            if not raw:row["hashes"]=reuse.hashes(artifacts)
            dump(statefile,state)
            previous[name]=artifacts
        final=list(state["steps"].values())[-1]
        result=dict(status="success",id=final["id"],state=str(statefile.resolve()),steps=len(jobs),output_files=final["files"])
        if routing:result["mie_tela"]=routing
        result["reused"]=[k for k,row in state["steps"].items() if row.get("reused_from")]
        for file in final["files"]:
            p=Path(file)
            require(p.is_file() and p.stat().st_size, "Missing completed output: "+file)
            if p.suffix.lower() in (".mp4",".mov",".webm",".mkv"):
                media=probe(p)
                result.setdefault("media",{})[p.name]=media
                last=list(jobs.values())[-1]
                if last["use"].startswith("cw-"):
                    graph=source_jobs[name]["graph"]
                    timeline=windows.check(graph)
                    canvas=graph["7" if last["use"] in contracts.LONG_POSE else "30"]["inputs"]
                    require(media["frames"]==timeline["frames"] and abs(media["fps"]-24)<0.001
                            and media["seconds"] is not None and abs(media["seconds"]-timeline["frames"]/24)<0.042
                            and (media["width"],media["height"])==(canvas["width"],canvas["height"])
                            and media["audio"],f"Output mismatch. Inspect saved file {file}: {media}")
                    if routing.get(name,{}).get("segments"):
                        timeline=mie.segments.timeline(routing[name])
                    elif name in routing:
                        timeline["basis"]="native planning estimate, verify Tela seams"
                    result["timeline"]=timeline
        if state.get("videos") or state.get("h3"):
            from review import pending
            for k,info in state.get("videos",{}).items():
                if info.get("frames") is None:
                    f=Path(state["steps"][k]["artifacts"]["out1"])
                    info["frames"]=result["media"][f.name]["frames"]
                    if not info.get("fps") and result["media"][f.name].get("fps"):
                        info["fps"]=result["media"][f.name]["fps"]
                    require(info["frames"],"Video has no frame count. Use inspect-video")
                    dump(statefile,state)
            result["review"]=pending(path,state)
            if state.get("plan"):
                import delivery
                result["delivery_ready"]=delivery.report(path)["delivery_ready"]
                if state.get("delivery"):result["delivery"]=state["delivery"]
            else:
                result["delivery_ready"]=False
            result["warnings"]={k:list(dict.fromkeys(r["warnings"]+r.get("timeline",{}).get("warnings",[])))
                                for k,r in state.get("videos",state.get("h3",{})).items()}
        return result

def probe(path):
    code = """import av,json,sys
with av.open(sys.argv[1]) as m:
 v=m.streams.video[0]
 print(json.dumps(dict(width=v.codec_context.width,height=v.codec_context.height,fps=float(v.average_rate or 0),
 frames=v.frames,seconds=float(v.duration*v.time_base) if v.duration else None,audio=[a.codec_context.name for a in m.streams.audio])))
"""
    py=profile()[1]
    return json.loads(subprocess.check_output([str(py),"-I","-B","-c",code,str(path.resolve(strict=True))],
        timeout=30,creationflags=subprocess.CREATE_NO_WINDOW))
