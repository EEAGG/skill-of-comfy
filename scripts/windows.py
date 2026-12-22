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

def schedule(n,length,overlap,count):
    require(type(length)==int and type(overlap)==int and length>=22 and 5<=overlap<length
            and length%17==overlap%17==5, "H3 lengths must be 17k+5 with overlap below window")
    end=padded(n)
    length=min(end,length)
    positions=[0]
    while positions[-1]+length<end:
        positions.append(min(positions[-1]+length-overlap,end-length))
    # get_region_index uses the center of the latent indices, not pixel time.
    def latent(t):return 2+5*((t-5)//17)
    regions=[int(((s//17)*5+(latent(length)-1)/2)*count/latent(end))+1 for s in positions]
    require(set(regions)==set(range(1,count+1)), "Some prompts would be skipped. Use fewer prompts, longer duration or shorter windows")
    return {"frames":n,"sampled":end,"windows":len(positions),"regions":regions}

def timing(name,seconds):
    n=frame_count(seconds)
    if name in ("cw-pose","cw-drama"):return pose_timing(n)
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
        timeline=dict(schedule(n,w["context_length"],w["context_overlap"],1),
                      full_pose_steps=x(41)["step"],window_steps=4-x(41)["step"])
        if "50" in g:
            from drama import report
            timeline.update(report(g))
        return timeline
    n=x(15)["length"]
    require(type(n)==int and 5<=n<=3592 and x(17)["fps"]==24 and abs(x(16)["duration"]-n/24)<.00001,
            "Mismatch in H3 video/audio trim. Use draft --seconds")
    count=4 if "33" in g else 1
    w=x(21)
    require(w["split_conds_to_windows"]==(count>1), "Unexpected split_conds_to_windows")
    require(type(w['sequential_steps'])==int and 0<=w['sequential_steps']<=x(8)['steps']
            and w['carry_frames']>=5 and w['carry_frames']%17==5, "Invalid sequential steps or carry frames")
    for i in range(30,30+count):
        require(x(i)["length"]==padded(n) and all(x(i)[k]==x(30)[k] and type(x(i)[k])==int
            and x(i)[k]>0 and x(i)[k]%32==0 for k in ("width","height")),
            "All prompt branches must share aligned duration and canvas, dimensions in multiples of 32")
    marks=[x(i)['frame_idx'] for i in range(50,54) if str(i) in g]
    require(all(type(m)==int and 0<m<n for m in marks) and marks==sorted(set(marks)),
            "Invalid or unordered guide positions")
    return schedule(n,w['context_length'],w['context_overlap'],count)
