"""Build one reference-guided narrative from a neutralized ComfyUI graph."""
from pathlib import Path
from tempfile import TemporaryDirectory
from instance import require
import windows

SOUND=('original','guide','generate')

def ordered(marks):
    require(marks and all(type(i)==int and i>0 for i in marks) and marks==sorted(set(marks)),
            "guides need positive, strictly increasing integer frames. image1 already anchors frame 0")

def prepare(steps,source,marks,sound,stage):
    targets=[s for s in steps if s['use']=='cw-drama']
    if not targets and not (source or marks is not None or sound):return
    if source or marks is not None or sound:
        require(len(targets)==1,"--source, --guides and --sound require a single cw-drama step")
    if marks is not None:
        marks=[int(k.strip()) for k in marks.split(',')]
        ordered(marks)
    for target in targets:
        target['sound']=sound or 'original'
        if sound=='generate':del target['in']['audio1']
        target['guides']=[dict(frame=k,image='',note='') for k in (marks or [None])]
    if source:
        require(marks and len(steps)==2 and steps[0]['use']=='pose-map' and targets[0] is steps[1],
                "Use draft FILE drama --source VIDEO --guides 48,92,... for automatic frame extraction")
        import av
        source=Path(source).resolve(strict=True)
        wanted={0,*marks}
        with TemporaryDirectory() as tmp,av.open(str(source)) as clip:
            require(clip.streams.video and abs(float(clip.streams.video[0].average_rate or 0)-24)<.01,
                    "Prepare a constant 24 fps source first")
            count=0
            for f in clip.decode(video=0):
                if count==0:start=f.time
                require(f.time is not None and abs((f.time-start)*24-count)<.5,"Normalize source timestamps to constant 24 fps")
                if count in wanted:f.to_image().save(Path(tmp)/f'{count}.png')
                count+=1
            windows.pose_timing(count)
            require(marks[-1]<count,f"Last source frame is {count-1}")
            require(target['set'].get('45.length',count)==count,"--seconds must match source length")
            steps[0]['in']['video1']=stage(source)
            target['in']['image1']=stage(Path(tmp)/'0.png')
            for row in target['guides']:row['image']=stage(Path(tmp)/(str(row['frame'])+'.png'))

def bind(step,spec,g):
    """Return per-plan slots. Keep catalog and original graph IDs stable for a C replay."""
    args=step['in'].copy()
    slots=plan_slots(spec)
    mode=step.get('sound','original')
    require(mode in SOUND,'sound must be original, guide or generate')
    if mode=='generate':
        del slots['audio1'],g['70']
        for k in ('audio','audio_vae'):del g['32']['inputs'][k]
    if mode!='original':
        g['14']=dict(class_type='VAEDecodeAudio',inputs={'samples':['44',0],'vae':['3',0]})
        g['46']['inputs']['audio']=['14',0]
    for n in (3,2):
        slot=f'image{n}'
        if slot not in args:
            require(n==3 or 'image3' not in args,"Use image2 for the first portrait")
            del slots[slot],g[str(n+31)],g['7']['inputs'][f'ref_images.ref_image_{n-1}']
    require(args.keys()==slots.keys(),f"cw-drama {mode} needs {list(slots)}")
    rows=step.get('guides')
    require(isinstance(rows,list) and rows and all(isinstance(z,dict) and set(z)<={'frame','image','note'}
            and 'frame' in z and 'image' in z and isinstance(z.get('note',''),str) for z in rows),
            "Each guide needs frame and image, optionally note. For pose only use cw-pose")
    ordered([z['frame'] for z in rows])
    old=spec['guide_nodes']
    for i,a,_ in old[len(rows):]:del g[i],g[a]
    prev='32'
    for j,z in enumerate(rows):
        if j<len(old):i,a,_=old[j]
        else:i,a=str(101+2*j),str(100+2*j)
        g[a]=dict(class_type='LoadImage',inputs={'image':''})
        g[i]=dict(class_type='MiniMaxH3AddGuide',inputs=dict(positive=[prev,0],image=[a,0],
            vae=['2',0],latent=['7',1],frame_idx=z['frame']))
        slot='image'+str(4+j)
        slots[slot]=a+'.image'
        args[slot]=z['image']
        prev=i
    for i in ('9','43'):g[i]['inputs']['conditioning']=[prev,0]
    return slots,args

def verify(g,media):
    x=lambda i:g[str(i)]['inputs']
    n=x(45)['length']
    marks=[]
    i=x(9)['conditioning'][0]
    require(x(43)['conditioning']==[i,0],"Both samplers must share the same guides")
    while i!='32':
        marks.append(x(i)['frame_idx'])
        i=x(i)['positive'][0]
    ordered(marks[::-1])
    require(marks[0]<n,f"Last guide at {marks[0]} exceeds final visible frame {n-1}")
    if '70' in media:
        length=media['70'].get('audio')
        require(length and abs(length-n/24)<=1/24,
                f"Use a complete synchronized audio1 track of {n/24:.4f} seconds, including pauses. Got {length}")
    if '70' in g:
        require(x(32).get('audio')==['70',0] and x(32).get('audio_vae')==['3',0],"Missing sound guide")
    require(x(46)['audio']==(['14',0] if '14' in g else ['70',0]),"Unexpected audio routing")

def report(g):
    marks=sorted(n['inputs']['frame_idx'] for n in g.values() if n['class_type']=='MiniMaxH3AddGuide')
    mode='generate' if '70' not in g else 'guide' if '14' in g else 'original'
    return dict(guide_frames=marks,sound=mode,portraits=sum(i in g for i in ('33','34')))

def plan_slots(spec):
    images={a+'.image' for _,a,_ in spec['guide_nodes']}
    return {k:v for k,v in spec['inputs'].items() if v not in images}

def export_spec(spec):
    s=dict(spec,inputs=spec['inputs'].copy(),params=spec['params'].copy())
    for j,(i,a,t) in enumerate(s['guide_nodes'],4):
        s['params'][i+'.frame_idx']=t
    return s
