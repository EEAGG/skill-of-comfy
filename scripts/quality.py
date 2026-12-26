"""Full-stream measurements. Only timing and audio events need individual resolution."""
from instance import require

VISUAL = frozenset(("abrupt_change","background_drift","reference_mismatch","black","possible_freeze"))


def advisory(event):
    return event["kind"] in VISUAL


def scan(path, policy=None, expected=None, audio_required=False, fps=None, references=None, preview=None):
    import av
    import numpy as np
    policy = policy or {"mode":"moving","cuts":[]}
    cuts = policy.get("cuts",[])
    mode = policy["mode"]
    require(mode in ("fixed","moving","cuts") and cuts==sorted(set(cuts))
            and all(type(i)==int and i>0 for i in cuts) and (not cuts or mode=="cuts"),
            "Use ordered positive frame numbers only in cuts mode")
    events, errors = [], []
    prev = base = None
    last_time = None
    first_time = None
    still = 0
    audio_seconds = 0
    peak = 0
    count = 0
    similar = pairs_even = pairs_odd = 0
    previous_thumbnail = None
    active = {}
    previews=[]
    preview_until=-1
    previous_frame=None
    preview_error=None
    sample=None
    if references and mode=="fixed":
        ref=np.asarray([[(v if v is not None else [np.nan]*3) for v in row] for row in references],dtype=float)
        stable=np.isfinite(ref).all(axis=(0,2)) & (np.ptp(ref,axis=0).max(axis=1)<25)
        if stable.sum()>=2:
            sample=ref.mean(axis=0)[stable]

    def flag(kind, start, end, score):
        row = active.get(kind)
        if row and start <= row["last"]+1:
            row.update(last=end, score=max(row["score"],round(float(score),2)))
        else:
            row = dict(kind=kind,first=start,last=end,score=round(float(score),2),advisory=kind in VISUAL)
            events.append(row)
            active[kind]=row

    with av.open(str(path)) as m:
        require(m.streams.video,"No video track")
        v = m.streams.video[0]
        size=[v.codec_context.width,v.codec_context.height]
        rate = float(v.average_rate or 0)
        if fps and abs(rate-fps)>.01:errors.append(f"fps {rate:.4f}, expected {fps}")
        audio = m.streams.audio[0] if m.streams.audio else None
        streams = [v] + ([audio] if audio else [])
        for pkt in m.demux(*streams):
            for frame in pkt.decode():
                if isinstance(frame,av.AudioFrame):
                    audio_seconds += frame.samples/frame.sample_rate
                    buf = frame.to_ndarray()
                    scale = 1 if buf.dtype.kind=="f" else 2**(8*buf.itemsize-1)
                    samples = buf.astype(np.float32)
                    if buf.dtype.kind=="u":samples-=scale
                    peak=max(peak,float(np.abs(samples).max()/scale))
                    continue
                i = count
                count += 1
                before=len(events)
                t = frame.time
                if t is not None:
                    if first_time is None:first_time=t
                    if last_time is not None and (t<=last_time or (fps and abs(t-last_time-1/fps)>.5/fps)):
                        flag("timestamp",i-1,i,abs(t-last_time))
                    last_time=t
                # 4 corner patches and a global thumbnail. Ignore anchor positions and prompt windows.
                a = frame.reformat(width=80,height=48,format="rgb24").to_ndarray().astype(np.float32)
                # Descriptive only. Still shots and compression also affect this measurement.
                if previous_thumbnail is not None and np.abs(a-previous_thumbnail).mean()<.15:
                    similar += 1
                    if i%2: pairs_even += 1
                    else: pairs_odd += 1
                previous_thumbnail = a
                corners = np.stack([a[:8,:14],a[:8,-14:],a[-8:,:14],a[-8:,-14:]])
                # Check the rest of the border independently of corners, e.g. inside a letterbox.
                bands = (a[:8,14:-14],a[-8:,14:-14],a[8:-8,:14],a[8:-8,-14:])
                if sample is not None:
                    # Inventory patches use TL, BL, TR, BR. Compare only stable opaque margins.
                    current=corners[[0,2,1,3]].mean(axis=(1,2))[stable]
                    discrepancy=np.sort(np.abs(current-sample).mean(axis=1))[-2]
                    if discrepancy>45:flag("reference_mismatch",i,i,discrepancy)
                if i in cuts:
                    prev = None
                    active.clear()
                    still=0
                if prev is None:
                    base=corners
                    base_bands=bands
                else:
                    delta = np.abs(a-prev).mean()
                    edge = np.abs(corners-old).mean(axis=(1,2,3))
                    if delta>52 or np.sort(edge)[-2]>55:
                        flag("abrupt_change",i-1,i,max(delta,np.sort(edge)[-2]))
                    if mode=="fixed":
                        drift = np.sort(np.abs(corners-base).mean(axis=(1,2,3)))[-2]
                        band_drift=sorted(np.abs(x-y).mean() for x,y in zip(bands,base_bands))[-2]
                        drift=max(drift,band_drift)
                        if drift>35:flag("background_drift",i,i,drift)
                    still = still+1 if delta<.15 else 0
                    if still>=max(2,round(rate)):
                        flag("possible_freeze",i-still,i,still)
                if a.mean()<5 and a.std()<5:flag("black",i,i,255-a.mean())
                # Bounded optional context, captured in this pass. Never count a preview as seen.
                if preview and len(previews)<12 and preview_error is None:
                    if any(advisory(e) for e in events[before:]):
                        preview_until=i+1
                    if i<=preview_until:
                        try:
                            for j,f in ((i-1,previous_frame),(i,frame)):
                                if f is not None and j not in previews and len(previews)<12:
                                    preview(j,f)
                                    previews.append(j)
                        except (OSError,ValueError,RuntimeError) as exc:
                            preview_error=str(exc)
                    previous_frame=frame
                prev,old=a,corners
    require(count and (not cuts or cuts[-1]<count),"Empty video or cut outside video")
    if expected is not None and count!=expected:errors.append(f"decoded {count}, expected {expected}")
    duration=(last_time-first_time+1/rate if first_time is not None and rate else count/rate if rate else None)
    if audio_required and not audio_seconds:errors.append("required audio missing or undecodable")
    if audio_seconds and duration and abs(audio_seconds-duration)>max(.12,2/(rate or 24)):
        flag("audio_duration",0,count-1,abs(audio_seconds-duration))
    if audio_seconds and peak<.0001:flag("possible_silence",0,count-1,peak)
    probes=set()
    for event in events:
        lo,hi=event["first"],event["last"]
        points={lo,hi,(lo+hi)//2}
        event["inspect"]=sorted({f+d for f in points for d in (-1,0,1) if 0<=f+d<count})
        probes.update(event["inspect"])
    return dict(mode=mode,cuts=cuts,frames=count,fps=rate,seconds=duration,size=size,
                cadence=dict(adjacent_pairs=count-1,near_static_pairs=similar,
                             even_start=pairs_even,odd_start=pairs_odd,thumbnail_mae_below=.15),
                audio_seconds=round(audio_seconds,4),peak=round(peak,6),
                errors=errors,events=events,inspect=sorted(probes),previews=previews,preview_error=preview_error)
