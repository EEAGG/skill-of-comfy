"""Evidence and revision tracking. No generation, no automatic visual verdicts."""
import hashlib
import json
import re
import shutil
from pathlib import Path
from instance import load, lock, require
from jobs import dump, name_ok
import quality

LEGACY_CONTINUITY = "连续播放无跳变、重复和形变"
DEFAULTS = ["画面与参考、要求一致", "连续播放核对动作衔接、场景变化和转场是否符合创作意图", "试听音轨、同步与声音要求"]
DENIAL = re.compile(
    r"未(?:能|实际|逐段|完整|连续|全程|逐帧|进行|做|经|曾|作|直接|真正|完全|全片|全部|再|通过|核|验|检|确|复|听|看|播|试|完成|验证)|"
    r"仅(?:确认|核实|检查|验证|抽查|抽看)|没有(?:实际|完整|连续|试听|播放|验证)|无法(?:确认|核实|判断|播放|试听)|"
    r"存在问题|待(?:查|验|确认)|"
    r"\b(?:not (?:yet |actually |fully )?(?:played|reviewed|verified|checked|watched|listened)|"
    r"unverified|unchecked|failed|skipped|could not|unable to|glitches detected)\b",re.I)


def evidence(note):
    checked=re.sub(r"(?:没有|并无|未见|未发现|不存在|无)(?:明显|任何)?问题", "", note or "")
    require(note and note.strip() and not DENIAL.search(checked)
            and not re.fullmatch(r"(?:ok|pass(?:ed)?|done|通过|正常|已看|看过|已听|已播放|已检查|无问题|没问题)[.。!！]*",
                                 note.strip(),re.I),
            "Missing or contradictory evidence. Leave unverified items pending; use --fail for defects")
    return note.strip()


def observation(note,via):
    note=evidence(note)
    require(via in ("player","user"),"Use --via player or --via user for actual playback/listening. Otherwise leave pending")
    require(not re.search(r"替代|代替|仅凭|只看|无头会话|按时间顺序连续检视全部抽样帧|频谱核验|波形核验|instead of|proxy only|sampled frames only",note,re.I),
            "Technical measurements or samples cannot attest playback/listening")
    return note


def read(p):
    return json.loads(load(p))


def video_reports(state):
    return state.get("videos",state.get("h3",{}))


def folder(plan):
    return plan.parent / (plan.name + ".dsh")


def digest(media):
    with media.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def review_file(path, key):
    return folder(path) / (name_ok(key) + ".review.json")


def targets(report, form):
    n = report["frames"]
    if form.get("review") == "all" or report.get("review")=="all":
        return set(range(n))
    marks = {0, n-1, *(c["frame"] for c in form.get("cues", []))}
    marks.update(report.get("recheck", []))
    marks.update(report.get("continuity",{}).get("cuts", []))
    marks.update(report.get("guide_frames", []))
    timeline = report.get("timeline", {})
    marks.update(timeline.get("guide_frames", []))
    for row in timeline.get("spans", []):
        marks.update((row["first"], row["visible_last"]))
        marks.update(row.get("cuts",[]))
    return set(range(0, n, 12)) | {p+d for p in marks for d in (-1, 0, 1) if 0 <= p+d < n}


def parse(spec, n):
    values = set()
    for piece in spec.split(","):
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", piece.strip())
        require(m, "Use frame numbers like 0,3-7")
        lo, hi = int(m[1]), int(m[2] or m[1])
        require(0 <= lo <= hi < n, f"Expected range in 0..{n-1}")
        values.update(range(lo, hi+1))
    return values


def ranges(numbers):
    groups = []
    for i in sorted(numbers):
        if groups and groups[-1][1]+1 == i:
            groups[-1][1] = i
        else:
            groups.append([i, i])
    return ",".join(str(a) if a == b else f"{a}-{b}" for a,b in groups)


def extract(media, dest, wanted, total):
    import av
    dest.mkdir(parents=True, exist_ok=True)
    count = 0
    with av.open(str(media)) as stream:
        for frame in stream.decode(video=0):
            if count in wanted:
                frame.to_image().save(dest / f"{count:06d}.png")
            count += 1
    require(count == total, f"Decoded {count}, expected {total}. Check output before review")
    return count


def initialize(state, key):
    row = state["steps"][key]
    require(row.get("done"), "Rendering incomplete. Resume the original plan first")
    video = row["artifacts"].get("out1")
    if not video:
        files = [f for f in row["files"] if Path(f).suffix.lower() in (".mp4", ".webm", ".mov", ".mkv")]
        require(len(files)==1, "Select a plan with a single primary video")
        video = files[0]
    plan = state.get("plan") or {}
    form = next((s.get("h3", {}) for s in plan.get("steps", []) if s["id"] == key), {})
    info = video_reports(state)[key]
    checks = list(dict.fromkeys(DEFAULTS + form.get("checks", []) + info.get("checks",[])))
    for row in info.get("feedback",[]):
        checks.append("["+row["id"]+"] "+row["check"])
    return dict(run=state["run"], step=key, video=video, sha256=digest(Path(video)),binding_id=state.get("binding_id"),
                frames=info["frames"], mode=info.get("review",form.get("review", "sample")),
                required=sorted(targets(info, form)), decoded=0, exported=[], seen=[],
                items=[dict(check=s, status="pending") for s in checks], history=[])


def unresolved(qc):
    return [i for i,e in enumerate(qc.get("events",[]),1)
            if not quality.advisory(e) and not e.get("resolution")]


def summary(doc):
    missing = set(doc["required"]) - set(doc["seen"])
    failed = any(item["status"] == "fail" for item in doc["items"])
    qc = doc.get("qc",{})
    outstanding = unresolved(qc)
    failed = failed or bool(qc.get("errors"))
    att=doc.get("attestations",{})
    played=bool(att.get("playback") and doc.get("playback"))
    listened=bool(att.get("listening") and doc.get("listening"))
    audio=bool(qc.get("audio_seconds"))
    seen=len(set(doc["seen"]))
    ok = (qc and not outstanding and not missing and doc["decoded"] == doc["frames"] and
          played and (not audio or listened) and
          all(item["status"] == "pass" for item in doc["items"]))
    return dict(verdict="failed" if failed else "pending" if not ok else
                "all_reviewed" if doc["mode"] == "all" else "sample_reviewed",
                mode=doc["mode"], frames=doc["frames"], decoded=doc["decoded"],
                coverage=dict(seen=seen,required=len(doc["required"]),total=doc["frames"],
                              percent=round(100*seen/doc["frames"],2)),
                evidence=dict(technical_checked=bool(qc),sample_reviewed=not missing,
                              all_frames_reviewed=seen==doc["frames"],playback_reviewed=played,
                              audio_reviewed=listened if audio else None,self_reported=att,
                              pending_manual_review=bool(missing or not played or (audio and not listened)
                                                         or outstanding or any(i["status"]=="pending" for i in doc["items"]))),
                exported=len(doc["exported"]), seen=len(set(doc["seen"])),
                remaining=ranges(missing), next_batch=ranges(sorted(missing)[:8]),
                items=doc["items"], unresolved=outstanding, eligible=bool(ok and not failed),
                visual_hints=sum(quality.advisory(e) for e in qc.get("events",[])),
                playback=doc.get("playback"), listening=doc.get("listening"),
                errors=qc.get("errors",[]), scanned=qc.get("frames",0))


def pending(path, state):
    result = {}
    for key in video_reports(state):
        p = review_file(path, key)
        result[key] = dict(command=f'review "{path}" --step {key}', verdict="pending")
        if state.get("videos"):
            try:
                r = review(path,key)
                result[key].update({k:r[k] for k in ("verdict","eligible","scanned","errors","unresolved","next_batch","visual_hints","previews")})
            except (OSError,ValueError,KeyError,RuntimeError) as err:
                result[key].update(eligible=False, error=f"Review incomplete: {err}. Do not resubmit")
        elif p.exists():
            doc = read(p)
            if doc["run"] == state["run"] and digest(Path(doc["video"])) == doc["sha256"]:
                result[key].update(summary(doc))
    return result


def inspect(doc,info,form,preview_dir):
    if doc["items"][1]["check"]==LEGACY_CONTINUITY:
        doc["items"][1]["check"]=DEFAULTS[1]
    if "qc" in doc:
        if not doc.get("advisory_visuals"):
            # Remove only targets added by the old scanner, retaining cues, retries and full review.
            qc=doc["qc"]
            base=targets(info,form) if doc["mode"]!="all" else set(range(doc["frames"]))
            mandatory={i for e in qc["events"] if not quality.advisory(e) for i in e["inspect"]}
            doc["required"]=sorted((set(doc["required"])-set(qc.get("inspect",[]))) |
                                   base | {i for i in mandatory if i<doc["frames"]})
            doc["advisory_visuals"]=True
        return

    def preview(index,frame):
        preview_dir.mkdir(parents=True,exist_ok=True)
        image=frame.to_image()
        image.thumbnail((512,512))
        image.save(preview_dir / f"{index:06d}.png")

    qc=quality.scan(doc["video"],info.get("continuity"),doc["frames"],
                    info.get("audio_required",True),info.get("fps",24),info.get("reference_corners"),preview)
    if info.get("minimum_seconds") and (qc["seconds"] or 0)+.001 < info["minimum_seconds"]:
        qc["errors"].append("Output shorter than the recorded minimum")
    if info.get("size") and qc["size"]!=info["size"]:
        qc["errors"].append(f"Output dimensions {qc['size']} differ from {info['size']}")
    doc["qc"]=qc
    doc["decoded"]=qc["frames"]
    doc["advisory_visuals"]=True
    doc["required"]=sorted(set(doc["required"])|{i for e in qc["events"] if not quality.advisory(e)
                                                for i in e["inspect"] if i<doc["frames"]})
    # Earlier versions allowed a pass without playback evidence. Preserve old notes in history.
    for item in doc["items"]:
        if item["status"]=="pass":
            doc["history"].append(dict(item,legacy=True))
            item["status"]="pending"
    if not qc["audio_seconds"] and not info.get("audio_required",True):
        doc["items"][2]["check"]="确认计划允许无声且成片无音轨"
    if qc["errors"]:
        doc["items"][0].update(status="fail",note=" / ".join(qc["errors"]))


def review(path, step=None, export=None, seen=None, passed=None, failed=None, note=None, at=None,
           played=False, listened=False, resolve=None, release=False, output=None, final=False, via=None,
           preview=False,user_rating=None):
    import delivery
    require(not (final and step),"Use either --step or --final")
    require(not via or played or listened,"--via accompanies --played or --listened")
    require(at is None or failed is not None, "--at accompanies --fail")
    require(output is None or release or preview, "--output accompanies --release or --preview")
    require(sum(map(bool,(preview,release,user_rating)))<=1,"Choose one handoff or rating action")
    state = read(folder(path) / "state.json")
    if final:
        state=delivery.final_state(path,state)
    keys = list(video_reports(state))
    require(keys, "No video review metadata in this run")
    key = step or (keys[0] if len(keys) == 1 else None)
    require(key in keys, f"Choose --step from {keys}")
    p = review_file(path, key)
    with lock("delivery-"+state["run"]), lock("review-" + state["run"] + "-" + key):
        if final:
            require(read(delivery.active_file(path))["key"]==key,"Final binding changed, review again")
            state=delivery.final_state(path,read(folder(path)/"state.json"))
        doc = read(p) if p.exists() else initialize(state, key)
        media = Path(doc["video"])
        require(doc["run"] == state["run"] and doc.get("binding_id")==state.get("binding_id")
                and doc["sha256"] == digest(media)
                and doc["sha256"]==state["steps"][key].get("hashes",{}).get("out1",doc["sha256"])
                and media==Path(state["steps"][key]["artifacts"].get("out1",str(media))),
                "Video or run changed. Do not reuse evidence")
        scanned="qc" in doc
        preview_dir=folder(path)/(key+".previews")
        form=next((s.get("h3",{}) for s in (state.get("plan") or {}).get("steps",[]) if s["id"]==key),{})
        info=video_reports(state)[key]
        inspect(doc,info,form,preview_dir)
        qc=doc["qc"]
        if not scanned:dump(p,doc)
        att=doc.setdefault("attestations",{})
        if played or listened:
            if listened:require(qc["audio_seconds"]>0,"No decoded sound to review")
            field="playback" if played else "listening"
            doc[field]=observation(note,via)
            att[field]=via
            doc["history"].append(dict(action=field,via=via,note=doc[field],sha256=doc["sha256"]))
        if resolve is not None:
            require(1<=resolve<=len(qc["events"]),"Use a 1-based event ID")
            event=qc["events"][resolve-1]
            require(set(event["inspect"])<=set(doc["seen"]),"Inspect flagged frames and neighbours first")
            require(att.get("playback") and (event["kind"] not in ("audio_duration","possible_silence")
                    or att.get("listening")), "Record playback and relevant listening evidence first")
            event["resolution"]=evidence(note)
        n = doc["frames"]
        dest = folder(path) / (key + ".frames")
        hints={i for e in qc["events"] if quality.advisory(e) for i in e["inspect"] if i<n}
        if export:
            if export=="targets":wanted=set(doc["required"])
            elif export=="suggestions":wanted=hints
            elif export=="all":wanted=set(range(n))
            else:wanted=parse(export,n)
            doc["decoded"] = extract(media, dest, wanted, n)
            doc["exported"] = sorted(set(doc["exported"]) | wanted)
        if seen:
            actual = parse(seen, n)
            require(actual <= set(doc["exported"]) and all(
                (dest / f"{k:06d}.png").is_file() for k in actual), "Only record exported, inspected frames")
            doc["seen"] = sorted(set(doc["seen"]) | actual)
        if passed is not None or failed is not None:
            idx = passed if passed is not None else failed
            require(1 <= idx <= len(doc["items"]) and note and note.strip(),
                    "Use a 1-based item and --note with observations")
            item = doc["items"][idx-1]
            if passed is not None:
                evidence(note)
                require(not qc["errors"],"Technical checks failed. Review the errors before revising")
                require(not unresolved(qc),"Resolve technical alerts or fail affected checks")
                if idx==2:require(att.get("playback"),"Record full playback with --played --via ... --note")
                if idx==3 and qc["audio_seconds"]:
                    require(att.get("listening"),"Record listening with --listened --via ... --note")
                require(item["status"] != "fail", "Failed item stays open on this version. Use revise")
                require(set(doc["required"]) <= set(doc["seen"]), "Inspect remaining targets before passing")
                norm=lambda s:re.sub(r"[\W_]+","",s.casefold())
                require(norm(note) and not any(other is not item and other["status"]=="pass"
                        and norm(other["note"])==norm(note) for other in doc["items"]),
                        "Duplicate note. Record observations specific to this check")
            else:
                affected=parse(at,n) if at else set()
                for event in qc["events"]:
                    if not quality.advisory(event) and "resolution" not in event:affected.update(event["inspect"])
                item["at"] = sorted(set(item.get("at", [])) | affected)
            item.update(status="pass" if passed is not None else "fail", note=note.strip())
            doc["history"].append(dict(item=idx, **item))
        if release or preview or user_rating:
            delivery.project.current(path)
            submitted=read(folder(path)/"state.json")
            require(all(submitted["steps"].get(s["id"],{}).get("done") for s in submitted["plan"]["steps"]),
                    "Finish the plan before handoff")
            require(state.get("plan")==read(path),"Use the submitted plan to release")
            require(final or not (state.get("delivery") or delivery.active_file(path).exists()
                    or (folder(path)/"feedback.json").exists()),
                    "Release blocked. Bind the corrected video with finalize and use review --final")
            require(final or key==delivery.scopes(state)[0],"Only the final output can be released")
            if release:
                require(summary(doc)["eligible"],"Release blocked. See review for missing evidence or failures")
                copies=[event["output"] for event in doc["history"] if event.get("output")]
                if copies and not output:
                    last=Path(copies[-1])
                    require(last.is_file() and digest(last)==doc["sha256"],
                            "Release blocked. Previous export changed; use --output for a new verified copy")
            if preview:
                require(output and re.search(r"(?:^|[._ -])preview(?:$|[._ -])|预览",output.stem,re.I),
                        "Use --output NAME.preview.mp4 or a filename containing 预览")
                require(summary(doc)["verdict"]!="failed","Preview blocked by failed checks")
            if user_rating:
                require(user_rating in ("usable","accepted") and note and note.strip(),
                        "Quote explicit user feedback with --note")
                doc["user_rating"]=dict(rating=user_rating,note=note.strip(),sha256=doc["sha256"])
                doc["history"].append(dict(action="user_rating",**doc["user_rating"]))
            if output:
                require(output.suffix.lower()==media.suffix.lower(), "Keep the media format unchanged")
                with media.open("rb") as src,output.open("xb") as dst:
                    shutil.copyfileobj(src,dst)
                require(digest(output)==doc["sha256"], "Export checksum mismatch")
            if release:
                doc["history"].append(dict(released=doc["sha256"],mode=doc["mode"],
                                           output=str(output.resolve()) if output else None))
            if preview:
                doc["history"].append(dict(preview=str(output.resolve()),sha256=doc["sha256"]))
        dump(p, doc)
        events=[dict(e,id=i,advisory=quality.advisory(e)) for i,e in enumerate(qc["events"],1)
                if not e.get("resolution")]
        events.sort(key=lambda e:e["advisory"])
        return dict(file=str(p), video=doc["video"], sha256=doc["sha256"], directory=str(dest),
                    scope="final" if final else "step",
                    events=events[:12],suggestions=ranges(hints),continuity=info.get("continuity"),
                    previews=[str(preview_dir / f"{i:06d}.png") for i in qc.get("previews",[])],
                    preview_error=qc.get("preview_error"),
                    audio_seconds=qc["audio_seconds"],release=release,preview=preview,user_rating=doc.get("user_rating"),
                    output=str(output.resolve()) if output else None,
                    previous=(state.get("plan") or {}).get("revision",{}).get("issues",{}).get(key,[]),
                    **summary(doc))


def signature(plan):
    """Ignore bookkeeping and review-only edits when detecting identical retries."""
    steps = json.loads(json.dumps(plan["steps"]))
    for s in steps:
        for k in ("review", "checks", "cues"):
            s.get("h3", {}).pop(k, None)
        for guide in s.get("guides", []):
            guide.pop("note", None)
    policy=plan.get("materials",{}).get("continuity",{})
    scene=policy.get("scene") if policy.get("mode")=="fixed" else None
    return hashlib.sha256(json.dumps([plan["seed"],steps,scene],sort_keys=True).encode()).hexdigest()


def graph_signature(jobs, ignore_seed=False):
    """Identify an actual render independently of its plan path and output folder."""
    graphs=json.loads(json.dumps([job["graph"] for job in jobs.values()]))
    for graph in graphs:
        for node in graph.values():
            node["inputs"].pop("filename_prefix",None)
            if ignore_seed:
                for key in ("seed","noise_seed"):
                    node["inputs"].pop(key,None)
    return hashlib.sha256(json.dumps(graphs,sort_keys=True).encode()).hexdigest()


def revise(path, dest, hypothesis, strategy=None):
    import delivery
    state = read(folder(path) / "state.json")
    plan = state.get("plan")
    require(plan and video_reports(state) and plan == read(path),
            "Use the unchanged submitted plan as revision source")
    require(hypothesis.strip() and not dest.exists() and not folder(dest).exists(),
            "Provide a hypothesis and a fresh destination")
    previous = plan.get("revision", {}).get("issues", {})
    records=delivery.journal(path,state)
    active_labels={"["+r["id"]+"] "+r["check"] for r in delivery.active_feedback(records)}
    retired={"["+r["id"]+"] "+r["check"] for r in records}-active_labels
    rejected=any(x["run"]==state["run"] for x in records)
    if delivery.repeated(records,state["run"]):
        require(strategy and strategy.strip(),"Repeated user feedback requires --strategy")
    final_issues=plan.get("revision",{}).get("final_issues",[])
    if delivery.active_file(path).exists():
        binding=read(delivery.active_file(path))
        pf=review_file(path,binding["key"])
        if pf.exists():
            failures=[x for x in read(pf)["items"] if x["status"]=="fail"]
            final_issues=final_issues+failures
            rejected=rejected or bool(failures)
    final_issues=[i for i in final_issues if i["check"] not in retired]
    issues, required = {}, {}
    history=plan.get("revision",{}).get("history",{})
    rejected=rejected or any(p.exists() and any(x["status"]=="fail" for x in read(p)["items"])
                             for p in (review_file(path,k) for k in video_reports(state)))
    for key in video_reports(state):
        p = review_file(path, key)
        require(p.exists() or rejected, f"Record review results for {key} first")
        doc = read(p) if p.exists() else initialize(state,key)
        require(doc["run"] == state["run"] and digest(Path(doc["video"])) == doc["sha256"],
                "Revision source or video changed")
        old = {i["check"]:i for i in previous.get(key, [])}
        if LEGACY_CONTINUITY in old:
            old[DEFAULTS[1]]=dict(old[LEGACY_CONTINUITY],check=DEFAULTS[1])
        issues[key] = []
        seen_issues=history.setdefault(key,{})
        for index,item in enumerate(doc["items"]):
            check = item["check"]
            if check in retired:continue
            if index==1 and check==LEGACY_CONTINUITY:
                check=DEFAULTS[1]
            if item["status"] == "fail":
                count = old.get(check, {}).get("count", 0) + 1
                require(count < 2 or (strategy and strategy.strip()),
                        f"Repeated failure: {check}. Reassess the method; give --strategy before retrying")
                frames = set(old.get(check, {}).get("at", [])) | set(item.get("at", []))
                issues[key].append(dict(check=check, count=count, note=item["note"], at=sorted(frames)))
                seen_issues[check]=sorted(set(seen_issues.get(check,[]))|frames)
            elif item["status"] == "pending" and check in old:
                issues[key].append(old[check])
        require(rejected or summary(doc)["eligible"] or
                any(item["status"]=="fail" for item in doc["items"]),
                f"{key}: record a concrete failure or finish reviewing before revising")
        extra={x["check"] for x in doc["items"][3:]}
        extra-= {"["+r["id"]+"] "+r["check"] for r in records}
        extra.update(state["plan"].get("materials",{}).get("checks",[]) if key in delivery.scopes(state) else [])
        required[key] = dict(mode=doc["mode"], checks=sorted(extra),
                             frames=doc["frames"], structured=any(s["id"]==key and "h3" in s for s in plan["steps"]))
    earlier=list(plan.get("revision",{}).get("tried",[]))
    if state.get("render_id"):earlier.append(state["render_id"])
    policy=plan.get("materials",{}).get("continuity",{})
    direct=[j for j,row in enumerate(plan.get("materials",{}).get("sources",[]))
            if row["role"] not in ("support","omit")]
    plan["revision"] = dict(parent=str(path.resolve()), run=state["run"], signature=signature(plan),
                            feedback=records,feedback_id=delivery.fingerprint(records),final_issues=final_issues,
                            history=history,
                            sequence=bool(state.get("delivery")),delivery_min=(state.get("delivery") or {}).get("minimum_seconds",0),
                            delivery_size=(state.get("delivery") or {}).get("size"),
                            delivery_audio=(state.get("delivery") or {}).get("audio_required"),
                            direct=direct,
                            mode=policy.get("mode"),forbidden=policy.get("forbidden",[]),
                            method_id=state.get("method_id"),
                            tried=earlier, minimum_seconds=plan.get("materials",{}).get("minimum_seconds",0),
                            inventory_id=plan.get("materials",{}).get("inventory_id"),
                            hypothesis=hypothesis, strategy=strategy, issues=issues, required=required)
    dump(dest, plan, True)
    return dict(file=str(dest), issues=issues, feedback=delivery.active_feedback(records),
                final_issues=final_issues,submitted=False, next="Edit one factor, then plan --preview")


def check_revision(plan, reports, render_id=None, method_id=None):
    if "revision" not in plan:
        return
    rev = plan["revision"]
    if rev.get("sequence"):
        require("delivery" in plan and max(plan["delivery"].get("minimum_seconds",0),
                plan.get("materials",{}).get("minimum_seconds",0))>=rev["delivery_min"],
                "Preserve the final delivery timeline and minimum duration")
        require(not rev.get("delivery_size") or plan["delivery"].get("size")==rev["delivery_size"],
                "Preserve the requested final canvas")
        require(not rev.get("delivery_audio") or plan["delivery"].get("audio_required",True),
                "Preserve the requested final audio")
    from delivery import repeated
    if rev.get("method_id") and repeated(rev.get("feedback",[]),rev.get("run")):
        require(method_id!=rev["method_id"],"Repeated feedback: changing the seed alone is insufficient")
    require(render_id not in rev.get("tried",[]),"Already rendered in this revision chain; compare existing output")
    require(plan.get("materials",{}).get("minimum_seconds",0)>=rev.get("minimum_seconds",0),
            "Preserve the minimum duration")
    require(not rev.get("inventory_id") or rev["inventory_id"]==plan.get("materials",{}).get("inventory_id"),
            "Preserve the original inventory when revising")
    if rev.get("inventory_id"):
        policy=plan["materials"]["continuity"]
        require(all(plan["materials"]["sources"][j]["role"] not in ("support","omit")
                    for j in rev.get("direct",[])),"Keep previously bound originals in the revision")
        require(rev.get("mode",policy["mode"])==policy["mode"] and
                set(rev.get("forbidden",[]))<=set(policy["forbidden"]),
                "Preserve the original continuity mode and scene exclusions")
    require(rev["hypothesis"].strip() and rev["signature"] != signature(plan),
            "No generation change in revision. Test a specific hypothesis")
    forms = {s["id"]:s.get("h3",{}) for s in plan["steps"]}
    for key, req in rev["required"].items():
        current = forms.get(key, {})
        require(key in reports and (req["mode"] != "all" or current.get("review") == "all" or reports[key].get("review")=="all")
                and (not req.get("structured") or current)
                and set(req["checks"]) <= set(DEFAULTS + current.get("checks", [])+reports[key].get("checks",[])
                                             +plan.get("materials",{}).get("checks",[])),
                f"{key}: preserve the original review scope and checks")
        issues = rev["issues"][key]
        require(not any(i["count"] >= 2 for i in issues) or (rev.get("strategy") or "").strip(),
                "Repeated failure requires a change of strategy")
        if any(i["count"] >= 2 for i in issues) and rev.get("method_id"):
            require(method_id!=rev["method_id"],"Repeated failure: changing the seed alone is insufficient")
        frames = {f for item in issues for f in item.get("at", [])}
        frames.update(f for marks in rev.get("history",{}).get(key,{}).values() for f in marks)
        report = reports[key]
        if frames and req["frames"] != report["frames"]:
            report["warnings"].append("Duration changed. Remap previous failure frames to cues before review")
        report["recheck"] = sorted(f for f in frames if report["frames"] is None or f < report["frames"])
        if report["frames"]:report["review_targets"] = len(targets(report,current))
