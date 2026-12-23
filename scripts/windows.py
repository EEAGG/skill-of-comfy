"""H3 Context Windows timeline math, using the ComfyUI 0.49.2 static schedule."""
from decimal import Decimal, InvalidOperation
from instance import require

def frame_count(seconds):
    try:
        value=Decimal(str(seconds))*24
    except InvalidOperation:
        raise ValueError("Use a duration in seconds") from None
    require(value.is_finite() and 5<=value<=3592 and value==int(value),
            "Use a duration giving an integer number of frames at 24 fps, up to 3592 frames")
    return int(value)

def padded(n):
    return n+(5-n)%17

def schedule(n,length,overlap,count,marks=()):
    require(type(n)==int and 5<=n<=3592 and type(count)==int and count>0,"Invalid timeline")
    require(type(length)==int and type(overlap)==int and length>=22 and 5<=overlap<length
            and length%17==overlap%17==5, "H3 lengths must be 17k+5 with overlap below window")
    end=padded(n)
    length=min(end,length)
    positions=[0]
    while positions[-1]+length<end:
        positions.append(min(positions[-1]+length-overlap,end-length))
    # get_region_index uses the center of the latent indices, not pixel time.
    def latent(t):return 2+5*((t-5)//17)
    regions=[(10*(s//17)+latent(length)-1)*count//(2*latent(end))+1 for s in positions]
    require(set(regions)==set(range(1,count+1)), "Some prompts would be skipped. Use fewer prompts, longer duration or shorter windows")
    spans=[]
    warnings=[]
    for i,(start,region) in enumerate(zip(positions,regions)):
        stop=start+length
        shared=positions[i-1]+length-start if i else 0
        if shared>overlap:
            warnings.append(f"Window {i+1} right-aligned: actual overlap {shared}, configured {overlap}")
        spans.append(dict(first=start,last=stop-1,visible_last=min(n,stop)-1,
                          seconds=[round(start/24,4),round(min(n,stop)/24,4)],
                          overlap=shared,region=region,
                          guides=[m for m in marks if start<=m<stop]))
    return dict(frames=n,sampled=end,windows=len(positions),regions=regions,
                spans=spans,guide_frames=list(marks),warnings=warnings)

def image_guides(g):
    return sorted(node["inputs"]["frame_idx"] for node in g.values()
                  if node["class_type"]=="MiniMaxH3AddGuide" and "image" in node["inputs"])

def timing(name,seconds):
    n=frame_count(seconds)
    if name in ("cw-pose","cw-drama"):return pose_timing(n)
    if name=="cw-character":
        schedule(n,124,39,3)
        params={"15.length":n,"16.duration":n/24,"53.frame_idx":n-1}
        for i,mark in enumerate((104,148,189)):
            params[f"{30+i}.length"]=padded(n)
            params[f"{50+i}.frame_idx"]=round(mark*(n-1)/293)
        return params
    multi=name=="cw-story"
    schedule(n,124,5,4 if multi else 1)
    params={"15.length":n,"16.duration":n/24}
    for j in range(4 if multi else 1):
        params[f"{30+j}.length"]=padded(n)
    if name in ("cw-story","cw-keys"):
        for i in range(3):
            params[f"{50+i}.frame_idx"]=round((i+1)*n/4)
    if name in ("cw-story","cw-keys","cw-fl"):
        params["53.frame_idx"]=n-1
    return params

def pose_timing(n):
    require(type(n)==int and 108<=n<=3592,"Use a 24 fps pose clip longer than 107 frames. For short clips use pose-replay")
    return {"7.length":padded(n),"45.length":n,"46.duration":n/24,
            "40.context_length":107 if n<=209 else 124,"41.step":2 if n<=209 else 3}

def check(g):
    x=lambda k:g[str(k)]["inputs"]
    if "41" in g and g["41"]["class_type"]=="SplitSigmas":
        n=x(45)["length"]
        w=x(40)
        require(x(7)["length"]==pose_timing(n)["7.length"] and x(15)["fps"]==24 and
                abs(x(46)["duration"]-n/24)<.00001 and x(45)["batch_index"]==x(46)["start_index"]==0,
                "Inconsistent pose trim, use the source duration")
        require(x(8)["steps"]==4 and type(x(41)["step"])==int and x(41)["step"] in (2,3)
                and w["sequential_steps"]==0 and not w["freenoise"] and not w["split_conds_to_windows"],
                "Use 2+2 or 3+1 and joint-only refinement")
        require(x(30)["model"]==w["model"]==["5",0] and x(9)["model"]==["30",0] and x(43)["model"]==["40",0],
                "ControlNet and Context Windows must use separate branches")
        require(w["context_length"]<padded(n),"Choose a window shorter than the pose timeline")
        marks=image_guides(g)
        require(marks and marks[0]==0 and marks[-1]<n and marks==sorted(set(marks)),
                "Pose image guides must be unique, visible and start at 0")
        timeline=dict(schedule(n,w["context_length"],w["context_overlap"],1,marks),
                      full_pose_steps=x(41)["step"],window_steps=4-x(41)["step"])
        if "50" in g:
            from drama import report
            timeline.update(report(g))
        return timeline
    n=x(15)["length"]
    require(type(n)==int and 5<=n<=3592 and x(17)["fps"]==24 and abs(x(16)["duration"]-n/24)<.00001
            and x(15)["batch_index"]==x(16)["start_index"]==0,
            "Mismatch in H3 video/audio trim. Use draft --seconds")
    count=sum(str(i) in g for i in range(30,34))
    w=x(21)
    require(w["split_conds_to_windows"]==(count>1), "Unexpected split_conds_to_windows")
    require(type(w['sequential_steps'])==int and 0<=w['sequential_steps']<=x(8)['steps']
            and w['carry_frames']>=5 and w['carry_frames']%17==5, "Invalid sequential steps or carry frames")
    for i in range(30,30+count):
        require(x(i)["length"]==padded(n) and all(x(i)[k]==x(30)[k] and type(x(i)[k])==int
            and x(i)[k]>0 and x(i)[k]%32==0 for k in ("width","height")),
            "All prompt branches must share aligned duration and canvas, dimensions in multiples of 32")
    marks=[x(i)['frame_idx'] for i in range(50,54) if str(i) in g]
    if count==3:
        require(x(49)['frame_idx']==0 and marks[-1] in (-1,n-1) and
                (marks[-1]!=-1 or n==padded(n)), "Anchor the last guide on the last visible frame")
        marks[-1]=n-1
    require(all(type(m)==int and 0<m<n for m in marks) and marks==sorted(set(marks)),
            "Invalid or unordered guide positions")
    if count==3 or "first_frame" in x(30):marks.insert(0,0)
    return schedule(n,w['context_length'],w['context_overlap'],count,marks)
