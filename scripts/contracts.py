"""Cross-node and real-media contracts. No model loading or queue requests."""
from functools import lru_cache
from checks import safe, MEDIA
from instance import require, INPUT
import math

import drama
LONG_POSE={'cw-pose','cw-drama'}
POSE={'pose','pose-hd','pose-map','pose-cast','pose-replay'} | LONG_POSE
PRESETS={
 'gentle':({'pose'},{'30.strength':0.72}),
 'solo':({'pose','pose-map','pose-cast'},{'23.max_detections':1}),
 'footwork':({'pose','pose-map','pose-cast'},{'26.draw_feet':True,'26.draw_face':False}),
 'base20':({'pose-hd'},{'30.strength':0.70,'8.steps':20}),
 'body':({'pose','pose-map','pose-cast'},{'26.draw_face':False,'26.draw_hands':False,'26.draw_feet':False})
}

def configure(name,step,g):
    choice=step.get('preset')
    if choice is not None:
        require(choice in PRESETS and name in PRESETS[choice][0],f"{name}: unknown preset {choice}")
        if choice=='base20':
            del g['5']
            g['30']['inputs']['model']=['4',0]
        for path,v in PRESETS[choice][1].items():
            i,k=path.split('.',1)
            g[i]['inputs'][k]=v
    if 'motion_audio' in step:
        require(name in ('pose','pose-cast') and type(step['motion_audio'])==bool,
                "motion_audio is a boolean option for pose and pose-cast")
        if not step['motion_audio']:
            for k in ('audio','audio_vae'):g['32']['inputs'].pop(k,None)

@lru_cache(maxsize=128)
def metadata(path,mtime,size,kind):
    if kind=='image':
        from PIL import Image
        with Image.open(path) as img:
            size=img.size
            img.verify()
        with Image.open(path) as img:
            if img.getexif().get(274) in (5,6,7,8):
                size=size[::-1]
        return dict(size=size)
    import av
    with av.open(str(path)) as m:
        aud=m.streams.audio[0] if m.streams.audio else None
        audio=float(aud.duration*aud.time_base) if aud and aud.duration else None
        if kind=='audio':
            require(aud is not None,"Expected audio")
            return dict(audio=audio or (m.duration/1e6 if m.duration else None))
        require(m.streams.video,"Expected video")
        v=m.streams.video[0]
        rate=float(v.average_rate or 0)
        frames=v.frames or (round(rate*float(v.duration*v.time_base)) if v.duration else 0)
        return dict(frames=frames,fps=rate,size=(v.codec_context.width,v.codec_context.height),audio=audio,has_audio=aud is not None)

def parameter(field,v,default):
    key=field.split('.',1)[1]
    if type(default) in (str,bool):
        require(type(v)==type(default),field+" needs "+type(default).__name__)
        return
    require(type(v) in (int,float) and math.isfinite(v),field+" needs a finite number")
    if key in ('width','height','steps','seed','noise_seed','length','batch_index','frame_idx','max_detections','batch_size','stick_width','face_point_size','context_length','context_overlap','sequential_steps','carry_frames'):
        require(type(v)==int,field+" needs an integer")
    if key in ('width','height','steps','length','batch_size','max_detections','fps','duration'):
        require(v>0,field+" must be positive")
    if key in ('denoise','threshold','score_threshold','start_percent','end_percent'):
        require(0<=v<=1,field+" outside 0..1")
    if key in ('seed','noise_seed','start_index','batch_index'):
        require(v>=0,field+" cannot be negative")

def pose_frames(g,jobs):
    rel=g["20"]["inputs"]["file"]
    if rel.startswith("@"):
        job=jobs[rel[1:].split(".",1)[0]]
        if job["use"] in ("pose","pose-cast"):return job["graph"]["7"]["inputs"]["length"]
        if job["use"]!="pose-map":return None
        rel=job["graph"]["20"]["inputs"]["file"]
        if rel.startswith("@"):return None
    path=safe(INPUT,rel)
    st=path.stat()
    return metadata(path,st.st_mtime_ns,st.st_size,"video")["frames"]

def links(name,g,jobs,refs):
    for slot,ref in refs.items():
        src,port=ref[1:].split('.',1)
        job=jobs[src]
        if job['outputs'][port][1]!='video':continue
        skeleton=(job['use'],port) in {('pose-map','out1'),('pose','out2'),('pose-cast','out2')}
        wants_pose=(name in ('pose-hd','pose-replay') and slot=='35.file') or (name in LONG_POSE and slot=='20.file')
        if name in POSE or name=='cut-foley':
            require(skeleton==wants_pose, f"{ref}: expected "+("skeleton out1 of pose-map or out2 of pose/pose-cast" if wants_pose else "ordinary footage, not a skeleton"))
        if name not in POSE or '7' not in g:continue
        source=job['graph']
        count=None
        if job['use']=='pose-map':
            rel=source['20']['inputs']['file']
            if rel not in job['refs'].values():
                p=safe(INPUT,rel)
                st=p.stat()
                count=metadata(p,st.st_mtime_ns,st.st_size,'video')['frames']
        elif job['use'] in LONG_POSE:
            count=source['45']['inputs']['length']
        elif job['use'].startswith('cw-') or job['use'] in ('ending','segment'):
            count=source['15']['inputs']['length']
        else:
            for n in source.values():
                if n['class_type'] in ('MiniMaxH3ImageToVideo','MiniMaxH3ReferenceToVideo'):
                    length=n['inputs']['length']
                    count=length+(5-length)%17
        if count is not None:
            require(count==g['45' if name in LONG_POSE else '7']['inputs']['length'],f"{ref}: {count} frames. Match the pose timeline to the source at 24 fps")

def check(name,g,future=(),expected=None):
    if name=='custom':return
    def x(i):return g[str(i)]['inputs']
    media={}
    for k,n in g.items():
        cls=n['class_type']
        if cls not in MEDIA:continue
        rel=n['inputs'][MEDIA[cls]]
        if rel in future:continue
        p=safe(INPUT,rel)
        require(p.is_file(),f"{name} {k}: missing input {rel}")
        try:
            st=p.stat()
            media[k]=metadata(p,st.st_mtime_ns,st.st_size,cls[4:].lower())
        except Exception as e:
            raise ValueError(f"{name} {k} expected {cls[4:]} for {rel}: {str(e)[:135]}") from None
    if name in ("reink","gray-color"):
        require(len({m["size"] for m in media.values()})<=1, f"{name} requires aligned images of identical size")
        if name=="reink":
            k=x(3)["kernel_size"]
            require(type(k)==int and 3<=k<=999 and k%2==1, "reink requires an odd kernel size from 3 to 999")
        controls=(4,5) if name=="reink" else (5,7)
        for i in controls:
            require(0<=x(i)["blend_factor"]<=1, f"{name} blend_factor must be in [0,1]")
        from PIL import Image
        for node in media:
            with Image.open(safe(INPUT,x(node)["image"])) as img:
                require(getattr(img, "n_frames", 1)==1, f"{name} requires still images")
                if "A" in img.getbands() or "transparency" in img.info:
                    require(img.convert("RGBA").getchannel("A").getextrema()==(255,255),
                            f"{name} image{node} must be opaque. Flatten transparency first")
    if name=="patch":
        canvas=(x(3)["width"],x(3)["height"])
        require(all(m["size"]==canvas for m in media.values()),"patch needs two aligned images matching mask canvas 3")
        for axis,dim,a,b in (("x","width","left","right"),("y","height","top","bottom")):
            start,lo,hi=x(6)[axis],x(5)[a],x(5)[b]
            require(all(type(v)==int and v>=0 for v in (start,lo,hi)), "patch offsets and feather must be nonnegative integers")
            require(start+x(4)[dim]<=x(3)[dim],"patch rectangle outside canvas")
            require(lo+hi<x(4)[dim],"patch needs an unfeathered center")
    for k,n in g.items():
        cls=n["class_type"]
        v=n['inputs']
        if cls=='LoraLoaderModelOnly' and 'turbo_' in v['lora_name'].lower():
            count=4 if '4step' in v['lora_name'].lower() else 8
            require(all(t['inputs']['steps']==count for t in g.values() if t['class_type']=='BasicScheduler'),
                    f"{name}: Turbo expects {count} steps. Use a matching non-Turbo template or export")
        if cls=='EmptyLatentImage':
            require(v['batch_size']==1,"Each image port returns one artifact. Use separate steps for multiple images")
        if cls=='ModelSamplingFlux':
            sizes=[(t['inputs']['width'],t['inputs']['height']) for t in g.values() if t['class_type']=='EmptyLatentImage']
            require((v['width'],v['height']) in sizes,"Match Krea2 ModelSamplingFlux and EmptyLatentImage width/height")
        if cls=='MiniMaxH3AddGuide':
            src=x(v['latent'][0])
            length=src['length']+(5-src['length'])%17
            require(-length<=v['frame_idx']<length,f"{name} {k} guide frame outside timeline")
            if 'audio' in v:
                require(v['frame_idx']>=0,f"{name} {k} audio guide must start inside the shot")
                if name=='dialogue':require(v['frame_idx']==0,"dialogue audio passthrough starts at zero")
        if cls in ('MiniMaxH3ImageToVideo','MiniMaxH3ReferenceToVideo'):
            require(v['width']%32==v['height']%32==0, f"{name} H3 canvas needs multiples of 32")
    guides=[v['inputs']['frame_idx'] for v in g.values() if v['class_type']=='MiniMaxH3AddGuide' and 'image' in v['inputs']]
    if name in ('guide','guide2','contact','guide-audio'):
        length=next(v['inputs']['length'] for v in g.values() if v['class_type']=='MiniMaxH3ImageToVideo')
        require(guides==sorted(set(guides)) and all(0<i<length-1 for i in guides),name+" intermediate images must be ordered between endpoints")
    if name=='cw-drama':drama.verify(g,media)
    if name in POSE:
        if '26' in g:
            require(any(x(26)[k] for k in ('draw_body','draw_hands','draw_face','draw_head','draw_feet')),"Enable at least one pose layer")
        if '30' in g:
            require(x(32)['frame_idx']==0,"Pose image1 is anchored at frame zero")
            require(0<=x(30)['start_percent']<x(30)['end_percent']<=1 and x(30)['strength']>0,"ControlNet needs positive strength and start_percent < end_percent")
            require(x(7)['length']%17==5,"Set reference length to 17k+5, matching the pose clip")
            require(x(15)['fps']==24,"H3 source and output must be 24 fps")
            if '37' in g:
                require(all(x(7)[p]==x(37)[p] for p in ('width','height')),"Match node 37 pose scaling to node 7")
        if '27' in g:require(x(27)['fps']==24,"Skeleton export must be 24 fps")
        for k,m in media.items():
            if 'frames' not in m:continue
            require(abs(m['fps']-24)<0.01, f"{name} {k}: normalize motion to 24 fps first")
            if '7' in g:
                target=x(45 if name in LONG_POSE else 7)['length']
                require(m["frames"]==target, f"{name} {k}: source {m['frames']} frames vs target {target}. Align at 24 fps before sampling")
                if k=='20' and 'audio' in x(32) and name!='cw-drama' and not m['has_audio']:
                    require(name in ('pose','pose-cast'),"pose-hd video1 needs audio; use pose-replay for skeleton only")
                    require(expected is not True,"motion_audio requested but video1 has no audio")
                    for key in ('audio','audio_vae'): x(32).pop(key,None)
    if name=='dialogue' and '205' in media:
        length=x(7)['length']
        require(length%17==5 and x(15)['fps']==24,'dialogue needs 17k+5 frames at 24 fps')
        require(abs((media['205']['audio'] or 0)-length/24)<=0.06,'Match audio1 to the dialogue shot length before submission')
    if name in ('cut-master','cut-foley','join4'):
        vids=[m for m in media.values() if 'frames' in m]
        require(len({(m['size'],round(m['fps'],2)) for m in vids})<=1, "Use videos of matching canvas and fps")
        if name=='join4':return
        require(all(abs(m['fps']-24)<0.01 for m in vids) and x(27 if name=='cut-master' else 23)['fps']==24, "Edit list uses 24 fps")
        total=0
        for k,n in g.items():
            y=n['inputs']
            if n['class_type'] not in ('ImageFromBatch','TrimAudioDuration'):continue
            video=n['class_type']=='ImageFromBatch'
            src=x(y['image' if video else 'audio'][0])['video'][0]
            if video:
                total+=y['length']
                require(y['batch_index']>=0 and (src not in media or y['length']+y['batch_index']<=media[src]['frames']), f"{k}: selected frames outside input")
            else:
                require(y['start_index']>=0 and (src not in media or y['start_index']+y['duration']<=(media[src]['audio'] or 0)+.05),f"{k}: audio range outside input")
        if name=='cut-master' and '26' not in media:return
        dur=media['26']['audio'] if name=='cut-master' else x(30)['duration']+x(31)['duration']
        if name=='cut-foley':
            require(x(33)['duration']+x(34)['duration']<=dur+.05,'Delayed effect exceeds the master track')
        require(abs(total/24-(dur or 0))<=.05,'Reconcile selected frames and master soundtrack')
