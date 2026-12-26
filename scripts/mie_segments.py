"""Compile local H3 long shots as successive Ref2VA V2 passes, with explicit overlap."""
import math
import h3
import windows
from instance import require

ROUTES = {
    "cw-story": "四条提示词分段生成，检查切镜、关键帧和声音接缝。",
    "cw-character": "角色构图可能偏离引导。连续镜头优先原生，允许切镜时可尝试加强关键帧。",
    "cw-pose": "分段骨架控制会改变局部动作，逐段检查姿态。",
    "cw-drama": "严格重演优先原生。分段控制缺少全片联合精修，检查引导帧之间的动作。"
}
POSE = {"cw-pose","cw-drama"}


def compile_segments(name, g, add, model, runtime, info):
    timeline=windows.check(g)
    frames=timeline["frames"]
    padded=timeline["sampled"]
    pose=name in POSE
    cfg=info["settings"]
    overlap_cap=cfg.get("overlap_cap",39)
    hold=cfg.get("hold")
    control_end=cfg.get("control_end")
    prompts=cfg.get("prompts")
    def x(i):return g[str(i)]["inputs"]
    def port(link,k):return [link[0],k]
    shape=x(7 if pose else 30)
    info["warnings"].extend([ROUTES[name],"尾帧接续仅继承画面。检查重叠裁切后的动作与音轨。"])
    if hold is not None:
        info["warnings"].append("五帧重复引导可能产生硬切或短暂停顿。")
    if pose and not prompts:
        info["warnings"].append("各段共用提示词。剧情时码从每段起点重计，可用 tela.prompts 分别描述。")
    marks={}
    if "first_frame" in shape: marks[0]=shape["first_frame"]
    for n in g.values():
        if n["class_type"]=="MiniMaxH3AddGuide" and "image" in n["inputs"]:
            t=n["inputs"]["frame_idx"]
            if t<0:t+=padded
            require(0<=t<frames and t not in marks,"Bad guide position")
            marks[t]=n["inputs"]["image"]
    require(0 in marks, "First guide required")
    refs={k.replace("ref_images.","reference_images."):v for k,v in shape.items() if k.startswith("ref_images.")}
    require(shape.get("ref_image_size","match") in ("match","max"), "Use reference size match or max")
    if shape.get("ref_image_size")=="max":
        refs.update({f"size_mode_{i}":"max" for i in range(len(refs))})
    if not refs: refs["reference_images.ref_image_0"]=marks[0]
    spans=[(s['first'],s['last']+1,s['region']) for s in timeline["spans"]]
    if pose:
        # Distribute 17-frame blocks evenly. Avoid a 90-frame overlap for a 124-frame motion.
        limit=x(40)["context_length"]
        blocks=(padded-5)//17
        count=math.ceil(blocks/((limit-5)//17))
        spans=[(17*(j*blocks//count),17*((j+1)*blocks//count)+5,1) for j in range(count)]
    if hold is not None:
        require(hold in marks and hold>0,"--hold requires a positive existing guide frame")
        require(all(t==hold or abs(t-hold)>2 for t in marks),"Hold conflicts with adjacent guides")
    if prompts is not None:
        require(pose and isinstance(prompts,list) and len(prompts)==len(spans)
                and all(isinstance(p,str) and p.strip() for p in prompts),
                "tela.prompts needs one local description per pose or drama segment")
    steps=4 if name=="cw-story" else x(8)["steps"]
    if pose:
        require(x(40)["context_overlap"]==5,"Segmented pose uses a five-frame overlap")
    sound=timeline.get("sound","generate")
    result=[]; joined=None; prev=None; end=0
    used_marks=[]
    shared_prompts={}
    for j,(s,e,region) in enumerate(spans):
        require(s<=end<e and (e-s)%17==5,"Non-contiguous sampling")
        # For a long native overlap, retain the original time spans but pin only the
        # last cap frames of A to the end of B's discarded prefix.
        overlap=end-s
        keep=min(overlap,overlap_cap)
        pin=None; ref=refs.copy()
        if j==0:ref['lock_first_frame']=marks[0]
        elif keep==overlap:
            pin=add("MieTelaRef2VATailPins",images=prev,overlap_frames=overlap)
        else:
            tail=add("ImageFromBatch",image=prev,batch_index=end-spans[j-1][0]-keep,length=keep)
            pin=add("MieTelaRef2VAFramePinsV2",images=tail,frame_indices="Consecutive",**{"frame_indices.start":overlap-keep})
        new_marks={}
        for f,v in sorted(marks.items()):
            if end<=f<e:
                new_marks[f]=f-s
                used_marks.append(f)
                if f==0:continue
                start=f
                if f==hold:
                    require(end<=f-2 and f+2<min(frames,e),"5-frame hold crosses a segment boundary")
                    start=f-2
                    v=add("RepeatImageBatch",image=v,amount=5)
                    new_marks.update({q:q-s for q in range(start,start+5)})
                pin=add("MieTelaRef2VAFramePinsV2",images=v,frame_indices="Consecutive",frame_pins=pin,
                        **{"frame_indices.start":start-s})
        opt=runtime
        if pose:
            c=x(30)
            skeleton=add("ImageFromBatch",image=c["control_video"],batch_index=s,length=min(frames,e)-s)
            finish=min(c["end_percent"],x(41)["step"]/4) if control_end is None else control_end
            require(c["start_percent"]<finish<=1,"Invalid control interval")
            opt=add("MieTelaControlNetSettings",options=opt,model=x(c["model_patch"][0])["name"],
                    control=skeleton,strength=c["strength"],start=c["start_percent"],end=finish)
        if sound!="generate":
            track=add("TrimAudioDuration",audio=["70",0],start_index=s/24,duration=(min(e,frames)-s)/24)
            ref["source_audio" if sound=="original" else "reference_audio"]=track
        references=add("MieTelaRef2VAReferencesV2",video_audio="Ignore",frame_pins=pin,**ref)
        size=add("EmptyMiniMaxH3LatentAV",width=shape["width"],height=shape["height"],length=e-s)
        p=x(7 if pose else 29+region)["prompt"]
        if prompts:
            # Keep the audited identity, scene and audio sections of the source plan.
            require("detailed_description:" in p and "overall_soundscape:" in p and "[Shot 1]" in p,
                    "tela.prompts requires a structured h3 plan")
            action=prompts[j].strip()
            require(not h3.FIELD.search(action),"Write local shot prose only")
            heading,body=p.split("detailed_description:",1)
            p=heading+"detailed_description:"+body.split("[Shot 1]",1)[0]+h3.shot_body(action)+"\n\noverall_soundscape:"+p.rsplit("overall_soundscape:",1)[1]
        # The source I2VA alignment asserts an opening lock, valid only for the first pass.
        if name=="cw-story" and j and isinstance(p,str):
            p=p.removeprefix(h3.alignment("I2VA",0,1))
        if isinstance(p,str) and p.startswith("{{") and p.endswith("}}"):
            # A reused template prompt must have exactly one fill location.
            if p not in shared_prompts:
                shared_prompts[p]=add("PrimitiveStringMultiline",value=p)
            p=shared_prompts[p]
        branch=g[str(7 if pose else 29+region)]
        cuts=[]
        text=h3.string_value(g,p)
        if text and "{{" not in text:
            cuts=h3.validate_prompt(branch,text,"segment "+str(j+1),bool(prompts),info["warnings"],(min(e,frames)-s)/24)
            require(all(overlap<=t<min(e,frames)-s for t in cuts),"Cut falls in discarded segment frames")
        sam=add("MieTelaRef2VASamplerV2",model=model,prompt=p,samples=size,options=opt,references=references,
                start_from="empty latent",sampler=x(10)["sampler_name"],scheduler=x(8)["scheduler"],denoise=x(8)["denoise"],
                seed=(x(11)["noise_seed"]+j)%2**63,steps=steps,video_shift=6.,audio_shift=3.,
                audio_mode="forced" if sound=="original" else "generate")
        prev=port(sam,2)
        audio=port(sam,1)
        if joined is None:joined=(prev,audio)
        else:
            join=add("MieTelaJoinH3Segments",images_a=joined[0],audio_a=joined[1],images_b=prev,audio_b=audio,overlap_frames=overlap)
            joined=(join,port(join,1))
        result.append(dict(start=s,stop=e,visible_start=end,visible_stop=min(e,frames),overlap=overlap,
                           inherited=keep,region=region,cuts=[s+t for t in cuts],
                           marks={str(k):v for k,v in new_marks.items()},sampler=sam[0]))
        end=e
    require(sorted(marks)==used_marks and end==padded,"Lost guide or invalid final length")
    x(45 if pose else 15)["image"]=joined[0]
    x(46 if pose else 16)["audio"]=["70",0] if sound=="original" else joined[1]
    info.update(segments=result,steps=steps,latent_frames=padded,frames=frames,sound=sound,
                pins=sorted(marks),audio_mode="forced" if sound=="original" else "generate")
    if pose:info["control_end"]=finish


def timeline(info):
    """Use the kept intervals for cue validation and for review, after overlap removal."""
    spans=[]
    for r in info["segments"]:
        first,last=r["visible_start"],r["visible_stop"]-1
        spans.append(dict(first=first,last=last,visible_last=last,region=r["region"],
                          guides=sorted(map(int,r["marks"])),overlap=r["overlap"],cuts=r.get("cuts",[]),
                          seconds=[round(first/24,4),round((last+1)/24,4)]))
    return dict(basis="Mie-Tela retained segments",frames=info["frames"],sampled=info["latent_frames"],
                regions=[s["region"] for s in spans],windows=len(spans),spans=spans,
                warnings=list(info["warnings"]),guide_frames=[f for s in spans for f in s["guides"]],
                sound=info["sound"])
