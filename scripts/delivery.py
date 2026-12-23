"""Final video timeline, user feedback journal and file-bound delivery reports."""
from pathlib import Path
import hashlib
import json
from instance import require, lock
from jobs import dump, name_ok
from review import read, folder, video_reports, targets, parse, digest, review_file, summary


def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def timeline(plan, reports):
    """All intervals are half-open. Never count intermediate renders implicitly."""
    spec=plan.get("delivery")
    if spec is None:
        require("delivery" not in plan,"Remove an empty delivery or specify clips")
        consumed={v[1:].split(".",1)[0] for s in plan["steps"] for k,v in s["in"].items()
                  if k.startswith("video") and v.startswith("@")}
        require(len(set(reports)-consumed)<=1,
                "Multiple independent videos. Declare delivery.clips in edit order (wiki production)")
        return None
    require(isinstance(spec,dict) and set(spec)<={"clips","minimum_seconds","audio_required","size"},
            "delivery accepts clips, minimum_seconds, audio_required and size")
    size=spec.get("size")
    require(size is None or isinstance(size,list) and len(size)==2 and
            all(type(v)==int and v>0 for v in size),"Use delivery.size [width,height]")
    clips=spec.get("clips")
    require(isinstance(clips,list) and clips,"Provide delivery.clips in edit order")
    minimum=spec.get("minimum_seconds",0)
    require(type(minimum) in (int,float) and 0<=minimum<float("inf"),"Invalid delivery minimum")
    minimum=max(minimum,plan.get("materials",{}).get("minimum_seconds",0))
    cursor=0
    fps=None
    spans=[]
    for clip in clips:
        if isinstance(clip,str):
            clip={"step":clip}
        require(isinstance(clip,dict) and set(clip)<={"step","start","end","overlap"},
                "Expected step, start, end and overlap")
        key=clip["step"]
        require(key in reports and reports[key].get("frames"),f"{key}: expected a video of known length")
        r=reports[key]
        rate=r.get("fps",24)
        require(rate and (not fps or rate==fps),"Sequence requires known, matching frame rates")
        fps=rate
        start,end,overlap=clip.get("start",0),clip.get("end",r["frames"]),clip.get("overlap",0)
        require(all(type(v)==int for v in (start,end,overlap)) and 0<=start<end<=r["frames"],
                f"{key}: invalid source frame bounds [start,end)")
        require(0<=overlap<end-start and (not overlap or spans and overlap<cursor-spans[-1]["first"]),
                f"{key}: invalid overlap with preceding clip")
        first=cursor-overlap
        cursor=first+end-start
        spans.append(dict(step=key,start=start,end=end,first=first,stop=cursor,overlap=overlap))
    require(cursor/fps+1e-8>=minimum,"Edited timeline shorter than requested minimum")
    audio=spec.get("audio_required",any(reports[s["step"]].get("audio_required",True) for s in spans))
    require(type(audio)==bool,"audio_required must be boolean")
    return dict(clips=spans,frames=cursor,fps=fps,seconds=cursor/fps,minimum_seconds=minimum,
                audio_required=audio,size=size)


def state_for(path):
    state=read(folder(path)/"state.json")
    require(state.get("plan")==read(path) and video_reports(state),
            "Use an unchanged submitted video plan")
    return state


def journal(path,state):
    dest=folder(path)/"feedback.json"
    entries=state["plan"].get("revision",{}).get("feedback",[])
    if dest.exists():
        saved=read(dest)
        require(saved["run"]==state["run"],"Feedback belongs to another run")
        return entries+saved["entries"]
    return entries


def scopes(state):
    seq=state.get("delivery")
    if seq:
        return list(dict.fromkeys(s["step"] for s in seq["clips"]))
    return [next(reversed(video_reports(state)))]


def add_feedback(path,issue,check,at=None,step=None):
    state=state_for(path)
    key=step or ("final" if state.get("delivery") else scopes(state)[0])
    spec=state.get("delivery") if key=="final" and state.get("delivery") else video_reports(state).get(key)
    require(spec and spec.get("frames"),"Specify a submitted video step or the sequence final")
    name_ok(issue)
    require(check.strip(),"Describe the user's acceptance condition")
    marks=sorted(parse(at,spec["frames"])) if at else []
    with lock("delivery-"+state["run"]):
        dest=folder(path)/"feedback.json"
        records=journal(path,state)
        prior=[r for r in records if r["id"]==issue]
        require(not prior or prior[-1]["step"]==key,"Keep a stable step for this feedback ID")
        current=read(dest) if dest.exists() else dict(run=state["run"],entries=[])
        event=dict(id=issue,check=check.strip(),step=key,at=marks,run=state["run"],
                   count=len(set(r["run"] for r in prior)|{state["run"]}))
        current["entries"].append(event)
        dump(dest,current)
        return dict(feedback=event,eligible=False,next="revise the plan or bind a corrected final file")


def active_feedback(records):
    active={}
    for row in records:
        old=active.get(row["id"],{})
        active[row["id"]]=dict(row,at=sorted(set(old.get("at",[]))|set(row["at"])))
    return list(active.values())


def apply_feedback(plan,reports):
    rev=plan.get("revision",{})
    records=rev.get("feedback",[])
    if not records and "feedback_id" not in rev:
        return
    require(fingerprint(records)==rev.get("feedback_id"),"Restore the inherited feedback journal")
    parent=Path(rev["parent"])
    if (folder(parent)/"state.json").exists():
        source=read(folder(parent)/"state.json")
        require(source["run"]==rev["run"] and journal(parent,source)==records,
                "Parent feedback changed. Revise again before submitting")
    if any(r["count"]>=2 and r["run"]==rev["run"] for r in records):
        require((rev.get("strategy") or "").strip(),"Repeated feedback requires a strategy")
    for row in active_feedback(records):
        key=row["step"]
        if key=="final" and "delivery" in plan:
            continue
        require(key in reports,"Missing feedback step "+key)
        info=reports[key]
        info.setdefault("feedback",[]).append(row)
        marks=set(info.get("recheck",[]))|set(row["at"])
        info["recheck"]=sorted(i for i in marks if not info["frames"] or i<info["frames"])
        if info["frames"]:
            form=next(s.get("h3",{}) for s in plan["steps"] if s["id"]==key)
            info["review_targets"]=len(targets(info,form))
    if "delivery" not in plan and reports:
        main=reports[next(reversed(reports))]
        for issue in rev.get("final_issues",[]):
            main.setdefault("checks",[]).append(issue["check"])
            main.setdefault("recheck",[]).extend(issue.get("at",[]))


def active_file(path):
    return folder(path)/"final.json"


def final_info(state,records):
    plan=state["plan"]
    reports=video_reports(state)
    materials=plan.get("materials",{})
    seq=state.get("delivery")
    if not seq:
        key=scopes(state)[0]
        r=reports[key]
        require(r.get("frames"),"No rendered frame count. Resume the original plan first")
        seq=dict(frames=r["frames"],fps=r.get("fps",24),minimum_seconds=r.get("minimum_seconds",0),
                 audio_required=r.get("audio_required",True),
                 clips=[dict(step=key,start=0,end=r["frames"],first=0,stop=r["frames"])])
    info=dict(seq,checks=list(materials.get("checks",[])),review=materials.get("review","sample"),
              continuity=materials.get("continuity"),warnings=[],kind="final")
    marks=set()
    for issue in plan.get("revision",{}).get("final_issues",[]):
        marks.update(issue.get("at",[]))
        info["checks"].append(issue["check"])
    forms={s["id"]:s.get("h3",{}) for s in plan["steps"]}
    for span in seq["clips"]:
        key=span["step"]
        r=reports[key]
        form=forms.get(key,{})
        info["checks"].extend(form.get("checks",[])+r.get("checks",[]))
        if "all" in (form.get("review"),r.get("review")):
            info["review"]="all"
        marks.update([span["first"],span["stop"]-1])
        special=set(r.get("recheck",[])+r.get("guide_frames",[])+r.get("timeline",{}).get("guide_frames",[]))
        special.update(c["frame"] for c in form.get("cues",[]))
        for window in r.get("timeline",{}).get("spans",[]):
            special.update([window["first"],window["visible_last"]])
        for row in active_feedback(records):
            if row["step"]==key:special.update(row["at"])
        marks.update(span["first"]+i-span["start"] for i in special if span["start"]<=i<span["end"])
    for row in active_feedback(records):
        info["checks"].append("["+row["id"]+"] "+row["check"])
        if row["step"]=="final":marks.update(row["at"])
    info["checks"]=list(dict.fromkeys(info["checks"]))
    info["recheck"]=sorted(i for i in marks if 0<=i<info["frames"])
    if not info["continuity"]:info.pop("continuity")
    return info


def bind(path,media,changed=None,edit=None):
    import review
    state=state_for(path)
    require(all(r.get("done") for r in state["steps"].values()) and
            set(state["steps"])=={s["id"] for s in state["plan"]["steps"]},"Finish rendering first")
    media=media.resolve(strict=True)
    require(media.is_file() and media.suffix.lower() in (".mp4",".mov",".webm",".mkv"),"Expected a finished video")
    with lock("delivery-"+state["run"]):
        sha=digest(media)
        records=journal(path,state)
        if edit:
            spec=read(edit)
            old=state.get("delivery") or final_info(state,records)
            revised=timeline(dict(state["plan"],delivery=spec),video_reports(state))
            require(revised and revised["minimum_seconds"]>=old.get("minimum_seconds",0)
                    and (not old["audio_required"] or revised["audio_required"])
                    and (not old.get("size") or revised.get("size")==old["size"]),
                    "Keep original minimum duration, required audio and canvas when editing")
            state=dict(state,delivery=revised)
        info=final_info(state,records)
        if info.get("continuity"):
            from materials import check_policy
            check_policy(info["continuity"],info["frames"])
        if changed:
            info["recheck"]=sorted(set(info["recheck"])|parse(changed,info["frames"]))
        binding=dict(run=state["run"],sha256=sha,video=str(media),info=info,
                     key="final-"+sha[:32],feedback_id=fingerprint(records))
        dest=active_file(path)
        if dest.exists():
            old=read(dest)
            if old["sha256"]==sha:
                require(old==binding,"Same bytes cannot reset a final review or clear new feedback")
            else:
                pf=review_file(path,old["key"])
                if pf.exists():
                    for item in read(pf)["items"]:
                        if item["status"]=="fail":
                            info["recheck"]=sorted(set(info["recheck"])|set(item.get("at",[])))
        existing=review_file(path,binding["key"])
        if existing.exists():
            prior=read(existing)
            require(prior.get("binding_id")==fingerprint(binding) and prior["video"]==str(media),
                    "Already reviewed under different criteria. Do not reuse prior evidence")
        if (folder(path)/"feedback.json").exists():
            require(all(sha!=read(review_file(path,k))["sha256"] for k in scopes(state)
                        if review_file(path,k).exists()),"Bind a corrected output after feedback")
        require(binding["key"] not in state["steps"],"Final review ID conflicts with a step")
        dump(dest,binding)
    return review.review(path,final=True)


def final_state(path,state):
    require(active_file(path).exists(),"Bind the edited file with finalize first")
    b=read(active_file(path))
    require(b["run"]==state["run"] and b["feedback_id"]==fingerprint(journal(path,state)),
            "Stale delivery. Review user feedback before rebinding")
    key=b["key"]
    require(digest(Path(b["video"]))==b["sha256"],"Final file changed. Bind and review the new bytes")
    return dict(state,binding_id=fingerprint(b),videos={key:b["info"]},
                steps={key:dict(done=True,artifacts={"out1":b["video"]})})


def report(path):
    state=state_for(path)
    records=journal(path,state)
    details={}
    def collect(source,key):
        p=review_file(path,key)
        if not p.exists():return dict(eligible=False,verdict="pending")
        doc=read(p)
        media=Path(doc["video"])
        valid=(doc["run"]==state["run"] and doc.get("binding_id")==source.get("binding_id")
               and media.is_file() and digest(media)==doc["sha256"]
               and str(media)==source["steps"][key]["artifacts"].get("out1",str(media)))
        s=summary(doc)
        qc=doc.get("qc",{})
        outputs=[r["output"] for r in doc["history"] if r.get("output")]
        latest=Path(outputs[-1]) if outputs else None
        matches=(latest.is_file() and digest(latest)==doc["sha256"]) if latest else None
        return dict(video=str(media),sha256=doc["sha256"],valid=valid,
                    seconds=qc.get("seconds"),audio_seconds=qc.get("audio_seconds"),fps=qc.get("fps"),
                    size=qc.get("size"),observations={k:doc.get(k) for k in doc.get("attestations",{})},
                    eligible=bool(valid and s["eligible"]),verdict=s["verdict"] if valid else "stale",
                    coverage=s["coverage"],evidence=s["evidence"],errors=s["errors"],unresolved=s["unresolved"],
                    remaining=s["remaining"],next_batch=s["next_batch"],
                    released_to=outputs,latest_export_matches=matches,
                    open_items=[i["check"] for i in doc["items"] if i["status"]!="pass"])
    for key in video_reports(state):
        details[key]=collect(state,key)
    ready=False
    final=None
    pending=(folder(path)/"feedback.json").exists()
    edit=state.get("delivery")
    if active_file(path).exists():
        try:
            bound=final_state(path,state)
            info=next(iter(bound["videos"].values()))
            edit={k:info[k] for k in ("clips","frames","fps","seconds","minimum_seconds","audio_required","size") if k in info}
            final=collect(bound,next(iter(bound["videos"])))
            ready=final["eligible"]
        except (OSError,ValueError) as exc:
            final=dict(eligible=False,verdict="stale",reason=str(exc))
    elif not state.get("delivery") and not pending:
        final=details[scopes(state)[0]]
        ready=final["eligible"]
    incomplete=[s["id"] for s in state["plan"]["steps"] if not state["steps"].get(s["id"],{}).get("done")]
    stale_copy=final and final.get("latest_export_matches") is False
    if stale_copy:ready=False
    return dict(run=state["run"],timeline=edit,steps=details,final=final,
                incomplete=incomplete,checks=state["plan"].get("materials",{}).get("checks",[]),
                hypothesis=state["plan"].get("revision",{}).get("hypothesis"),
                feedback=active_feedback(records),previous=state["plan"].get("revision",{}).get("issues",{}),
                prior_final_issues=state["plan"].get("revision",{}).get("final_issues",[]),
                reused=[k for k,r in state["steps"].items() if r.get("reused_from")],
                delivery_ready=ready and not incomplete,next="resume" if incomplete else "export a new verified copy" if stale_copy
                else "release" if ready else "revise or bind corrected output" if pending
                else "finalize edited output" if final is None else "review outstanding evidence")
