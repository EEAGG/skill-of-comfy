"""Final video timeline, user feedback journal and file-bound delivery reports."""
from pathlib import Path
import hashlib
import json
import project
from instance import require, lock
from jobs import dump, name_ok
from review import read, folder, video_reports, targets, parse, digest, review_file, summary


def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def timeline(plan, reports, post=False):
    """All intervals are half-open. Never count intermediate renders implicitly."""
    spec=plan.get("delivery")
    if spec is None:
        require("delivery" not in plan,"Remove an empty delivery or specify clips")
        consumed={v[1:].split(".",1)[0] for s in plan["steps"] for k,v in s["in"].items()
                  if k.startswith("video") and v.startswith("@")}
        require(len(set(reports)-consumed)<=1,
                "Multiple independent videos. Declare delivery.clips in edit order (wiki production)")
        return None
    allowed={"clips","minimum_seconds","audio_required","size"}
    if post:allowed.update(("fps","cuts"))
    require(isinstance(spec,dict) and set(spec)<=allowed, "Unexpected delivery field")
    size=spec.get("size")
    require(size is None or isinstance(size,list) and len(size)==2 and
            all(type(v)==int and v>0 for v in size),"Use delivery.size [width,height]")
    clips=spec.get("clips")
    require(isinstance(clips,list) and clips,"Provide delivery.clips in edit order")
    minimum=spec.get("minimum_seconds",0)
    require(type(minimum) in (int,float) and 0<=minimum<float("inf"),"Invalid delivery minimum")
    minimum=max(minimum,plan.get("materials",{}).get("minimum_seconds",0))
    cursor=0
    fps=spec.get("fps")
    require("fps" not in spec or type(fps) in (int,float) and 0<fps<float("inf"),"Invalid output fps")
    spans=[]
    for clip in clips:
        if isinstance(clip,str):
            clip={"step":clip}
        keys={"step","start","end","overlap"}
        if post:keys.update(("output_frames","method"))
        require(isinstance(clip,dict) and set(clip)<=keys, "Invalid clip fields")
        key=clip["step"]
        require(key in reports and reports[key].get("frames"),f"{key}: expected a video of known length")
        r=reports[key]
        rate=r.get("fps",24)
        require(rate and (not fps or rate==fps or "fps" in spec),"Sequence requires known, matching frame rates")
        fps=fps or rate
        start,end,overlap=clip.get("start",0),clip.get("end",r["frames"]),clip.get("overlap",0)
        require(all(type(v)==int for v in (start,end,overlap)) and 0<=start<end<=r["frames"],
                f"{key}: invalid source frame bounds [start,end)")
        length=clip.get("output_frames",end-start)
        method=clip.get("method","native")
        require(type(length)==int and length>0 and method in ("native","repeat","interpolate","retime","mixed"),
                "Invalid output_frames or method")
        if rate!=fps or length!=end-start:
            require("output_frames" in clip and method!="native","Specify output_frames and method for retimed clips")
        require(0<=overlap<length and (not overlap or spans and overlap<cursor-spans[-1]["first"]),
                f"{key}: invalid overlap with preceding clip")
        first=cursor-overlap
        cursor=first+length
        spans.append(dict(step=key,start=start,end=end,first=first,stop=cursor,overlap=overlap))
        if post:spans[-1].update(source_fps=rate,output_frames=length,method=method)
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


def add_feedback(path,issue,check,at=None,step=None,supersedes=None):
    state=state_for(path)
    name_ok(issue)
    require(check.strip(),"Describe the user's acceptance condition")
    with lock("delivery-"+state["run"]):
        project.current(path)
        dest=folder(path)/"feedback.json"
        records=journal(path,state)
        prior=[r for r in records if r["id"]==issue]
        active={r["id"]:r for r in active_feedback(records)}
        require(not prior or issue in active,"This ID was superseded. Use the replacement ID")
        if supersedes:
            require(supersedes in active and not prior,"Replace an active ID with a new one")
        binding=read(active_file(path)) if active_file(path).exists() else {}
        key=step or ("final" if binding or state.get("delivery") else scopes(state)[0])
        if prior:
            require(prior[-1]["step"]==key or key=="final" and not step,
                    "Keep a stable feedback scope or create a new ID")
        spec=(binding.get("info") or state.get("delivery")) if key=="final" else video_reports(state).get(key)
        require(spec and spec.get("frames"),"Specify a submitted video step or the sequence final")
        marks=sorted(parse(at,spec["frames"])) if at else []
        norm=lambda value:"".join(value.casefold().split())
        for row in active.values():
            same_scope=row["step"]==key or (key=="final" and not state.get("delivery") and row["step"]==scopes(state)[0])
            if row["id"] not in (issue,supersedes) and same_scope and norm(row["check"])==norm(check):
                raise ValueError("Reuse feedback ID "+row["id"]+" for this condition")
        version=binding.get("sha256") if key=="final" else state["steps"].get(key,{}).get("hashes",{}).get("out1")
        if not version and key!="final":
            file=state["steps"].get(key,{}).get("artifacts",{}).get("out1")
            if file and Path(file).is_file():version=digest(Path(file))
        version=version or state["run"]
        current=read(dest) if dest.exists() else dict(run=state["run"],entries=[])
        event=dict(id=issue,check=check.strip(),step=key,at=marks,run=state["run"],
                   version=version,frames=spec["frames"],fps=spec.get("fps",24),
                   count=len({r.get("version",r["run"]) for r in prior}|{version}))
        if supersedes:event["supersedes"]=supersedes
        current["entries"].append(event)
        dump(dest,current)
        return dict(feedback=event,eligible=False,next="revise the plan or bind a corrected final file")


def active_feedback(records):
    active={}
    for row in records:
        active.pop(row.get("supersedes"),None)
        old=active.get(row["id"],{})
        if any(old.get(k)!=row.get(k) for k in ("step","frames","fps")):old={}
        active[row["id"]]=dict(row,at=sorted(set(old.get("at",[]))|set(row["at"])))
    return list(active.values())


def repeated(records,run):
    return any(r["count"]>=2 and r["run"]==run for r in active_feedback(records))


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
    if repeated(records,rev["run"]):
        require((rev.get("strategy") or "").strip(),"Repeated feedback requires a strategy")
    for row in active_feedback(records):
        key=row["step"]
        if key=="final":
            if "delivery" in plan:continue
            key=next(reversed(reports))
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


def final_info(state,records,components=None):
    plan=state["plan"]
    reports={**video_reports(state),**(components or {})}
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
            special.update(window.get("cuts",[]))
        for row in active_feedback(records):
            if row["step"]==key:special.update(row["at"])
        length=span["stop"]-span["first"]
        marks.update(span["first"]+(i-span["start"])*length//(span["end"]-span["start"])
                     for i in special if span["start"]<=i<span["end"])
    for row in active_feedback(records):
        info["checks"].append("["+row["id"]+"] "+row["check"])
        if row["step"]=="final" and row.get("frames",info["frames"])==info["frames"] and row.get("fps",info["fps"])==info["fps"]:
            marks.update(row["at"])
    info["checks"]=list(dict.fromkeys(info["checks"]))
    info["recheck"]=sorted(i for i in marks if 0<=i<info["frames"])
    if not info["continuity"]:info.pop("continuity")
    return info


def versions(binding):
    if not binding:return []
    info=binding["info"]
    row={k:binding[k] for k in ("run","key","sha256","video","feedback_id")}
    row.update(frames=info["frames"],fps=info["fps"],clips=info["clips"],sources=binding.get("sources",{}))
    return binding.get("history",[])+[row]


def bind(path,media,changed=None,edit=None,sources=None):
    import review
    state=state_for(path)
    require(all(r.get("done") for r in state["steps"].values()) and
            set(state["steps"])=={s["id"] for s in state["plan"]["steps"]},"Finish rendering first")
    media=media.resolve(strict=True)
    require(media.is_file() and media.suffix.lower() in (".mp4",".mov",".webm",".mkv"),"Expected a finished video")
    with lock("delivery-"+state["run"]):
        project.current(path)
        sha=digest(media)
        records=journal(path,state)
        original=final_info(state,records)
        dest=active_file(path)
        previous=read(dest) if dest.exists() else {}
        spec=read(edit) if edit else {}
        aliases=set(sources or [])
        if edit:
            aliases.update((c if isinstance(c,str) else c["step"]) for c in spec["clips"])
            require(not set(sources or []) & set(video_reports(state)),"Use linked aliases for --source")
            aliases.difference_update(video_reports(state))
        pinned=project.sources(path,aliases)
        components={}
        for alias,row in pinned.items():
            child=state_for(Path(row["plan"]))
            components[alias]=final_info(child,[])
        if edit:
            spec.setdefault("minimum_seconds",original.get("minimum_seconds",0))
            spec.setdefault("audio_required",original["audio_required"])
            spec.setdefault("size",original.get("size"))
            revised=timeline(dict(state["plan"],delivery=spec),{**video_reports(state),**components},post=True)
            require(revised and revised["minimum_seconds"]>=original.get("minimum_seconds",0)
                    and (not original["audio_required"] or revised["audio_required"])
                    and (not original.get("size") or revised.get("size")==original["size"]),
                    "Keep original minimum duration, required audio and canvas when editing")
            state=dict(state,delivery=revised)
        info=final_info(state,records,components)
        info["checks"]=list(dict.fromkeys(original["checks"]+info["checks"]))
        if original["review"]=="all":info["review"]="all"
        if "cuts" in spec:
            require(info.get("continuity",{}).get("mode")=="cuts","Only remap cuts in cuts mode")
            info["continuity"]=dict(info["continuity"],cuts=spec["cuts"])
        elif edit and info.get("continuity",{}).get("cuts") and info["clips"]!=original["clips"]:
            raise ValueError("Remap planned cuts on the output timeline with edit.cuts")
        if info.get("continuity"):
            from materials import check_policy
            check_policy(info["continuity"],info["frames"])
        if (previous.get("sha256")!=sha or edit) and any(r["step"]=="final" and r["at"] and (r.get("frames",info["frames"])!=info["frames"]
               or r.get("fps",info["fps"])!=info["fps"]) for r in active_feedback(records)):
            require(changed,"Map prior feedback to the new output frames with --changed")
        if changed:
            info["recheck"]=sorted(set(info["recheck"])|parse(changed,info["frames"]))
        binding=dict(run=state["run"],sha256=sha,video=str(media),info=info,
                     key="final-"+sha[:32],feedback_id=fingerprint(records))
        if pinned:binding["sources"]=pinned
        if previous:
            old=previous
            require(old["run"]==state["run"],"Final belongs to another run")
            if old["sha256"]==sha:
                require(old["feedback_id"]==binding["feedback_id"] and old["video"]==binding["video"],
                        "Same bytes cannot reset a final review or clear new feedback")
                if not (changed or edit or sources) or (old["info"]==info and old.get("sources",{})==pinned):
                    binding=old
                else:
                    # A mistaken first timeline can be corrected without re-encoding the file.
                    pf=review_file(path,old["key"])
                    failed=read(pf) if pf.exists() else {}
                    require(edit and (not failed or failed.get("qc",{}).get("errors") and
                            not failed["history"] and not failed["seen"]),
                            "Same bytes cannot reset review evidence or a manual failure")
                    binding["history"]=versions(old)
                    binding["key"]+="-edit"+str(len(binding["history"]))
            else:
                binding["history"]=versions(old)
                require(all(v["sha256"]!=sha for v in binding["history"]),
                        "Already bound this candidate. Compare prior versions before retrying")
                pf=review_file(path,old["key"])
                if pf.exists():
                    for item in read(pf)["items"]:
                        if item["status"]=="fail":
                            if item.get("at") and (old["info"]["frames"],old["info"]["fps"])!=(info["frames"],info["fps"]):
                                require(changed,"Remap failed frames with --changed")
                            else:
                                info["recheck"]=sorted(set(info["recheck"])|set(item.get("at",[])))
        existing=review_file(path,binding["key"])
        if existing.exists():
            prior=read(existing)
            require(prior.get("binding_id")==fingerprint(binding) and prior["video"]==str(media),
                    "Already reviewed under different criteria. Do not reuse prior evidence")
        if (folder(path)/"feedback.json").exists():
            require(all(sha!=r.get("version") for r in active_feedback(records))
                    and all(sha!=read(review_file(path,k))["sha256"] for k in scopes(state)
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
    if b.get("sources"):
        require(project.sources(path,b["sources"])==b["sources"],"Bound component sources changed")
    require(digest(Path(b["video"]))==b["sha256"],"Final file changed. Bind and review the new bytes")
    return dict(state,binding_id=fingerprint(b),videos={key:b["info"]},
                steps={key:dict(done=True,artifacts={"out1":b["video"]})})


def feedback_status(path,state,records,final):
    active=active_feedback(records)
    _,data=project.registry(path)
    working={c["issue"] for c in data["components"].values()
             if c["run"]==state["run"] and c["feedback_id"]==fingerprint(records)}
    for row in active:
        label="["+row["id"]+"] "+row["check"]
        item=(final or {}).get("items",{}).get(label)
        if item=="pass":status="resolved"
        elif item=="fail":status="regressed"
        elif item=="pending":status="pending_review"
        elif row["id"] in working or row["run"]!=state["run"]:status="in_progress"
        elif row["count"]>1:status="regressed"
        else:status="open"
        row["status"]=status
    return active


def assessments(doc,s):
    qc=doc.get("qc",{})
    ev=s["evidence"]
    technical=("failed" if s["errors"] else "pending" if not qc or s["unresolved"] else "passed")
    def result(items,complete):
        if any(i["status"]=="fail" for i in items):return "failed"
        return "passed" if complete and all(i["status"]=="pass" for i in items) else "pending"
    auto_failure=s["errors"] and doc["items"][0].get("note")==" / ".join(s["errors"])
    return dict(technical=technical,
                visual="pending" if auto_failure else result(doc["items"][:2],ev["sample_reviewed"] and ev["playback_reviewed"]),
                audio="failed" if any("required audio" in e for e in s["errors"]) else
                      result(doc["items"][2:3],bool(qc) and ev["audio_reviewed"] is not False),
                user=doc.get("user_rating",{}).get("rating","unknown"))


def report(path,brief=False,verify=None):
    state=state_for(path)
    records=journal(path,state)
    context=project.status(path)
    details={}
    def collect(source,key):
        p=review_file(path,key)
        if not p.exists():return dict(eligible=False,verdict="pending")
        doc=read(p)
        media=Path(doc["video"])
        step=source["steps"].get(key,{})
        valid=(step.get("done") and doc["run"]==state["run"] and doc.get("binding_id")==source.get("binding_id")
               and media.is_file() and digest(media)==doc["sha256"]
               and doc["sha256"]==step.get("hashes",{}).get("out1",doc["sha256"])
               and str(media)==step["artifacts"].get("out1",str(media)))
        if not valid:return dict(eligible=False,verdict="stale",reason="Video or run changed",video=str(media))
        s=summary(doc)
        qc=doc.get("qc",{})
        outputs=[r["output"] for r in doc["history"] if r.get("output")]
        latest=Path(outputs[-1]) if outputs else None
        matches=(latest.is_file() and digest(latest)==doc["sha256"]) if latest else None
        previews=[r["preview"] for r in doc["history"] if r.get("preview")]
        return dict(video=str(media),sha256=doc["sha256"],valid=valid,
                    frames=qc.get("frames"),cadence=qc.get("cadence"),assessment=assessments(doc,s),
                    user_rating=doc.get("user_rating"),preview_outputs=previews,
                    items={i["check"]:i["status"] for i in doc["items"]},
                    seconds=qc.get("seconds"),audio_seconds=qc.get("audio_seconds"),fps=qc.get("fps"),
                    size=qc.get("size"),observations={k:doc.get(k) for k in doc.get("attestations",{})},
                    eligible=bool(valid and s["eligible"]),verdict=s["verdict"] if valid else "stale",
                    coverage=s["coverage"],evidence=s["evidence"],errors=s["errors"],unresolved=s["unresolved"],
                    remaining=s["remaining"],next_batch=s["next_batch"],
                    released_to=outputs,latest_export_matches=matches,
                    open_items=[i["check"] for i in doc["items"] if i["status"]!="pass"])
    bound_file=active_file(path).exists()
    if not brief:
        for key in video_reports(state):
            details[key]=collect(state,key)
    ready=False
    final=None
    pending=(folder(path)/"feedback.json").exists()
    edit=state.get("delivery")
    if bound_file:
        binding=read(active_file(path))
        try:
            bound=final_state(path,state)
            info=next(iter(bound["videos"].values()))
            edit={k:info[k] for k in ("clips","frames","fps","seconds","minimum_seconds","audio_required","size") if k in info}
            final=collect(bound,next(iter(bound["videos"])))
            final.update(version=len(versions(binding)),sources=binding.get("sources",{}))
            ready=final["eligible"]
        except (OSError,ValueError) as exc:
            final=dict(eligible=False,verdict="stale",reason=str(exc),video=binding["video"],
                       sha256=binding["sha256"],version=len(versions(binding)))
    elif not state.get("delivery") and not pending:
        key=scopes(state)[0]
        final=collect(state,key) if brief else details[key]
        ready=final["eligible"]
    incomplete=[s["id"] for s in state["plan"]["steps"] if not state["steps"].get(s["id"],{}).get("done")]
    stale_copy=final and final.get("latest_export_matches") is False
    target=final or {}
    feedback=feedback_status(path,state,records,final)
    match=None
    if verify:
        match=bool(context["is_current"] and target.get("valid") and verify.is_file() and digest(verify)==target["sha256"])
    can_export=bool(ready and not incomplete and context["is_current"])
    ready=bool(can_export and not stale_copy and match is not False)
    preview=bool(context["is_current"] and match is not False and not incomplete and target.get("valid")
                 and target.get("evidence",{}).get("technical_checked") and target["verdict"]!="failed")
    evidence=target.get("evidence",{})
    missing=[k for k in ("sample_reviewed","playback_reviewed","audio_reviewed") if evidence.get(k) is False]
    if not context["is_current"]:action="report current project plan"
    elif incomplete:action="resume"
    elif target.get("verdict")=="stale" or (pending and not final):action="revise or bind corrected output"
    elif not final:action="finalize edited output"
    elif match is False:action="verify the current file or finalize the edited output"
    elif stale_copy and can_export:action="export a new verified copy"
    elif ready:action="release"
    elif target.get("verdict")=="failed":action="fix failed checks before retrying"
    elif not evidence.get("technical_checked"):action="review video"
    elif missing:action="review missing evidence or provide a labelled preview"
    elif target.get("unresolved"):action="review unresolved technical events"
    else:action="review outstanding items"
    result=dict(delivery_ready=ready,preview_available=preview,next=action,run=state["run"],
                repair_export=bool(stale_copy and can_export),
                project=context,verified_file_matches=match,missing=missing,review_final=bound_file)
    if brief:
        result.update(final={k:target[k] for k in ("video","sha256","version","verdict","reason","frames","seconds",
                      "fps","size","assessment","coverage","next_batch","errors","unresolved","open_items",
                      "latest_export_matches") if k in target},
                      feedback=[{k:r[k] for k in ("id","count","status","check")} for r in feedback],
                      incomplete=incomplete)
        return result
    return dict(**result,timeline=edit,steps=details,final=final,
                incomplete=incomplete,checks=state["plan"].get("materials",{}).get("checks",[]),
                hypothesis=state["plan"].get("revision",{}).get("hypothesis"),
                feedback=feedback,previous=state["plan"].get("revision",{}).get("issues",{}),
                superseded=[dict(id=r["supersedes"],status="superseded",by=r["id"]) for r in records if "supersedes" in r],
                prior_final_issues=state["plan"].get("revision",{}).get("final_issues",[]),
                reused=[k for k,r in state["steps"].items() if r.get("reused_from")])
