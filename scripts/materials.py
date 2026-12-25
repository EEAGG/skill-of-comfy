"""Model-independent source inventory, route comparison and binding checks."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from checks import safe
from instance import load, require

EXT = {"image": ".png .jpg .jpeg .webp .bmp .gif .tif .tiff",
       "video": ".mp4 .mov .mkv .webm", "audio": ".wav .mp3 .ogg .m4a .flac .aac"}
TYPES = {e: k for k, extensions in EXT.items() for e in extensions.split()}
ROLES = {"image": {"keyframe", "reference"}, "video": {"motion", "skeleton", "clip"},
         "audio": {"soundtrack"}}
POLICIES = ("fixed", "moving", "cuts")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def natural(p):
    return re.sub(r"\d+", lambda m:m[0].zfill(20), str(p).casefold())


def describe(path):
    kind = TYPES[path.suffix.lower()]
    row = dict(path=str(path), kind=kind, sha256=digest(path))
    if kind == "image":
        from PIL import Image, ImageOps
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            row["size"] = list(im.size)
            small = im.convert("RGBA").resize((48,48))
            # Only a diagnostic. Transparent margins have no defined background colour.
            corners = [small.crop((x,y,x+6,y+6)).resize((1,1)).getpixel((0,0))
                       for x in (0,42) for y in (0,42)]
            row["corners"] = [list(c[:3]) if c[3] >= 250 else None for c in corners]
    else:
        import av
        with av.open(str(path)) as m:
            require(getattr(m.streams,kind), f"No {kind} stream in {path}")
            row["seconds"] = m.duration / 1e6 if m.duration else None
            if kind == "video":
                v = m.streams.video[0]
                row.update(size=[v.codec_context.width,v.codec_context.height],
                           fps=float(v.average_rate or 0), audio=bool(m.streams.audio))
    return row


def seal(rows, roots=None):
    data = [r["source"] for r in rows]
    if roots is not None:
        data = [roots,data]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def collect(paths):
    files, ignored = {}, []
    for path in paths:
        p = Path(path).resolve(strict=True)
        for f in sorted(p.rglob("*"),key=natural) if p.is_dir() else [p]:
            if not f.is_file():
                continue
            if f.suffix.lower() not in TYPES:
                ignored.append(str(f))
                continue
            files[f.resolve()] = None
    return list(files),ignored


def inventory(paths, goal="video"):
    roots = [str(p.resolve(strict=True)) for p in paths]
    files,ignored = collect(roots)
    require(files, "No supported media in the supplied paths")
    rows = [dict(source=describe(f), observation="", role="", reason="") for f in files]
    return dict(goal=goal, roots=roots, sources=rows, inventory_id=seal(rows,roots), other_files=ignored,
                minimum_seconds=0, review="sample", checks=[],
                choice="", continuity=dict(mode="", scene="", cuts=[], forbidden=[]))


def verify_originals(doc):
    sources = [r["source"] for r in doc["sources"]]
    paths = [Path(s["path"]) for s in sources]
    if "roots" in doc:
        require(collect(doc["roots"])[0]==paths, "Original media list changed. Rebuild inventory")
    for path,src in zip(paths,sources):
        require(digest(path)==src["sha256"], f"Original changed: {path}. Rebuild inventory")


def background_alerts(doc):
    """Use only temporal anchors. Appearance references may use an unrelated backdrop."""
    if doc["goal"]!="video" or doc["continuity"]["mode"]!="fixed":
        return []
    anchors = [(j,r["source"]["corners"]) for j,r in enumerate(doc["sources"],1)
               if r["role"]=="keyframe"]
    alerts = []
    for j,row in anchors[1:]:
        diff = [sum(abs(a-b) for a,b in zip(x,y))/3 for x,y in zip(anchors[0][1],row)
                if x is not None and y is not None]
        if sum(v>45 for v in diff)>=2:
            alerts.append(dict(sources=[anchors[0][0],j],reason="Two or more corners differ. Check setting, crop and occlusion"))
    return alerts


def filled(value):
    return isinstance(value,str) and bool(value.strip())


def validate(doc):
    rows = doc["sources"]
    require(rows and seal(rows,doc.get("roots"))==doc["inventory_id"], "Source list changed. Rebuild inventory")
    require(doc["goal"] in ("image","video"), "Choose image or video")
    require(type(doc["minimum_seconds"]) in (int,float) and 0<=doc["minimum_seconds"]<float("inf"),
            "minimum_seconds must be a nonnegative number")
    require(doc["review"] in ("all","sample") and isinstance(doc["checks"],list)
            and all(filled(c) for c in doc["checks"]), "Use sample/all and named checks")
    for idx,r in enumerate(rows,1):
        s = r["source"]
        label = f"Source {idx} ({Path(s['path']).name})"
        require(filled(r["observation"]), label+": inspect and record visible/audible facts")
        require(r["role"] in ROLES[s["kind"]]|{"support","omit"}, label+": invalid role; see wiki planning")
        if r["role"] in ("support","omit"):
            require(filled(r["reason"]), label+": explain where represented or why excluded")
    if doc["goal"]=="video":
        check_policy(doc["continuity"])


def check_policy(policy, frames=None):
    require(isinstance(policy,dict) and policy.get("mode") in POLICIES and filled(policy.get("scene")),
            "Choose fixed/moving/cuts and describe the scene from the brief and sources")
    cuts = policy.get("cuts",[])
    require(isinstance(cuts,list) and all(type(f)==int and f>0 for f in cuts)
            and cuts==sorted(set(cuts)) and (not cuts or policy["mode"]=="cuts")
            and (not cuts or frames is None or cuts[-1]<frames), "Invalid planned cut frames")
    require(isinstance(policy["forbidden"],list) and all(filled(v) for v in policy["forbidden"]),
            "forbidden must be a list of conflicting scene descriptions")


def bindings(g):
    """Dispatch model-specific temporal wiring. Other images are reference inputs."""
    import h3
    return h3.temporal_inputs(g) if h3.encoders(g) else {}


def routes(doc, catalog, assets):
    import library, h3
    validate(doc)
    counts = Counter(r["role"] for r in doc["sources"])
    options = []
    for name,spec in catalog.items():
        if spec.get("legacy") or spec["outputs"]["out1"][1]!=doc["goal"]:
            continue
        g = json.loads(load(assets/(name+".json")))
        caps = Counter(re.sub(r"\d+$","",k) for k in spec["inputs"])
        temporal = len(bindings(g))
        seconds=h3.default_seconds(g)
        if seconds is not None and not name.startswith("cw-") and seconds<doc["minimum_seconds"]:
            continue
        if name=="pose-map":
            continue  # A control signal, not a finished video.
        if name in ("patch","reink","gray-color") and len({tuple(r["source"]["size"]) for r in doc["sources"]
                                  if r["role"]=="reference"})>1:
            continue
        if name=="cw-drama":
            if not counts["skeleton"] and not counts["motion"]:
                continue
            # Generated guides and optional portraits have variable counts.
            if counts["clip"] or counts["reference"]>2 or counts["soundtrack"]>1 or counts["motion"]+counts["skeleton"]!=1:
                continue
            if counts["skeleton"] and counts["keyframe"]<2:
                continue
            options.append(dict(template="drama" if counts["motion"] else name,
                                guides="variable", note="Verify guide frames, audio policy and source alignment"))
            continue
        if caps["image"]!=counts["keyframe"]+counts["reference"] or temporal!=counts["keyframe"]:
            continue
        if caps["audio"]!=counts["soundtrack"] or caps["video"]!=sum(counts[r] for r in ROLES["video"]):
            continue
        if caps["video"]:
            if name in ("pose-replay","cw-pose"):
                if counts["skeleton"]!=1:continue
            elif name=="pose-hd":
                if counts["skeleton"]!=1 or counts["motion"]!=1:continue
            elif name in ("pose","pose-cast","pose-map"):
                if counts["motion"]!=1:continue
            elif counts["clip"]!=caps["video"]:continue
        options.append(dict(template=name, keyframes=temporal, prompts=caps["prompt"],default_seconds=seconds,
                            timing="source" if name=="cw-pose" else "adjustable" if name.startswith("cw-") else "template",
                            note=library.family(name)[3]))
    if (doc["goal"]=="video" and counts["reference"]==2 and doc["minimum_seconds"]<=124/24
            and not any(counts[k] for k in ("motion","skeleton","clip","keyframe","soundtrack"))
            and {"duo","edit-awq","guide","guide2"}<=catalog.keys()):
        for name,guide,note in (("asset-action","guide","双图合成，事件后保持目标姿态"),
                                ("asset-action-late","guide2","增加起手前的等待图，检查动作是否过急")):
            options.append(dict(template=name,steps=["duo","edit-awq",guide],timing="chain",
                                default_seconds=124/24,note=note+"。见 wiki assets"))
    return dict(roles=dict(counts), candidates=options,background_alerts=background_alerts(doc),
                next="Compare timing, guide roles and mood before choosing" if options else
                "No direct fit. Evaluate a chain or custom graph. Never drop sources to fill a preset.")


def external(plan):
    for step in plan["steps"]:
        for slot,value in step["in"].items():
            if not slot.startswith("prompt") and value and not value.startswith("@"):
                yield step["id"],slot,value
        for j,row in enumerate(step.get("guides", [])):
            if row["image"] and not row["image"].startswith("@"):
                yield step["id"],f"guides[{j}]",row["image"]


def derived(doc,plan,path):
    """Record frames extracted by draft --source without counting them as extra originals."""
    from instance import INPUT
    sha = digest(path)
    require(any(r["source"]["sha256"]==sha and r["role"]=="motion" for r in doc["sources"]),
            "Inventory the motion source before extracting guides")
    step = plan["steps"][1]
    slots = {"image1":step["in"]["image1"], **{f"guides[{j}]":r["image"]
             for j,r in enumerate(step["guides"])}}
    doc["derived"] = dict(source=sha, frames={f"{step['id']}.{k}":digest(safe(INPUT,v))
                                          for k,v in slots.items()})


def preflight(plan, jobs, reports, catalog, assets, root, submit, sequence=None):
    doc = plan.get("materials")
    used = list(external(plan))
    if doc is None:
        if len(used)<2:
            return None
        message = "Multiple external inputs: run inventory and routes, attach materials. See wiki planning"
        require(not submit, message)
        return dict(blocks_submit=message)
    validate(doc)
    require(filled(doc["choice"]), "Explain workflow choice and any departures from route candidates")
    last = plan["steps"][-1]["use"]
    require(doc["goal"]==catalog[last]["outputs"]["out1"][1],"Inventory goal differs from output")
    comparison = routes(doc,catalog,assets)
    candidates = comparison["candidates"]
    blockers=[]
    if doc["goal"]=="video" and not doc["checks"]:
        blockers.append("Record the task-specific acceptance checks before submitting")
    if submit:
        require(not blockers,". ".join(blockers))
        verify_originals(doc)
    mapping, roles, order = {}, {}, {}
    for idx,r in enumerate(doc["sources"],1):
        if r["role"] in ("support","omit"):
            continue
        src = r["source"]
        mapping.setdefault(src["sha256"],[]).append(idx)
        roles[idx]=r["role"]
    bound = {}
    for key,slot,value in used:
        p = safe(root,value)
        sha = digest(p)
        if doc.get("derived",{}).get("frames",{}).get(f"{key}.{slot}")==sha:
            require(doc["derived"]["source"] in mapping and jobs[key]["use"]=="cw-drama",
                    "Derived frame lost its motion source")
            continue
        ids = mapping.get(sha,[])
        require(ids,f"{key}.{slot}: input not assigned to a source in inventory")
        job = jobs[key]
        g = job["graph"]
        if slot.startswith("image") or slot.startswith("guides"):
            if slot.startswith("guides"):
                frame=next(s for s in plan["steps"] if s["id"]==key)["guides"][int(slot[7:-1])]["frame"]
            else:
                node = catalog[job["use"]]["inputs"][slot].split(".")[0]
                frame = bindings(g).get(node)
            role = "keyframe" if frame is not None else "reference"
        elif slot.startswith("video"):
            role = {"pose":"motion","pose-cast":"motion","pose-map":"motion",
                    "pose-replay":"skeleton","cw-pose":"skeleton","cw-drama":"skeleton"}.get(job["use"],"clip")
            if job["use"]=="pose-hd":role="skeleton" if slot=="video2" else "motion"
        else:
            role = "soundtrack"
        match = [i for i in ids if roles[i]==role]
        require(match, f"{key}.{slot}: expected {role}, found source(s) {ids}. Check workflow choice")
        idx = next((i for i in match if i not in bound), match[0])
        bound.setdefault(idx,[]).append(f"{key}.{slot}")
        if role=="keyframe":
            order.setdefault(key,[]).append((frame,idx))
    missing=sorted(set(roles)-bound.keys())
    require(not missing, f"Unbound required sources {missing}. Reassess workflow or document exclusions")
    for key,points in order.items():
        ids=[idx for _,idx in sorted(points)]
        require(ids==sorted(ids), f"{key}: keyframe order differs from inventory {ids}")
    policy=doc["continuity"]
    if doc["goal"]=="video":
        main=plan["steps"][-1]["id"]
        if sequence:
            check_policy(policy,sequence["frames"])
            for key in {span["step"] for span in sequence["clips"]}:
                if policy["mode"]=="fixed":
                    reports[key]["continuity"]=policy
                    reports[key]["reference_corners"]=[doc["sources"][i-1]["source"]["corners"]
                        for _,i in order.get(key,[])]
                if doc["review"]=="all":reports[key]["review"]="all"
        elif main in reports:
            report=reports[main]
            check_policy(policy,report["frames"])
            explicit={f for branch in report.get("branches",{}).values() for f in branch.get("cuts",[])}
            if explicit and (policy["mode"]!="cuts" or
                             (policy.get("cuts") and not explicit<=set(policy["cuts"]))):
                report["warnings"].append(
                    f"Prompt cut cues near frames {sorted(explicit)} differ from the scene plan. "
                    "Check the intended transition and timing visually.")
            if report["frames"] is not None:
                require(report["frames"] >= doc["minimum_seconds"]*24,
                        "Final timeline shorter than materials.minimum_seconds")
            report["minimum_seconds"]=doc["minimum_seconds"]
            report["continuity"]=policy
            report["checks"]=doc["checks"]
            if doc["review"]=="all":report["review"]="all"
            if policy["mode"]=="fixed":
                report["reference_corners"]=[doc["sources"][i-1]["source"]["corners"]
                    for _,i in order.get(main,[])]
            from review import targets
            if report["frames"]:
                report["review_targets"]=len(targets(report,plan["steps"][-1].get("h3",{})))
        for step in plan["steps"]:
            if step["id"] not in reports:continue
            prompt=policy["scene"]+" "+" ".join(v for k,v in step["in"].items() if k.startswith("prompt"))
            form=step.get("h3",{})
            if reports[step["id"]].get("branches"):
                require(form,"Use the structured H3 fields for a new inventory-based video plan")
            prompt+=" "+" ".join(v for v in form.values() if isinstance(v,str))
            if step.get("look"):
                from library import LOOKS
                prompt+=" "+LOOKS[step["look"]][1]
            if step["id"]==main and policy["mode"]=="fixed" and form:
                from h3 import encoders, string_value
                for node in encoders(jobs[main]["graph"]).values():
                    assembled=string_value(jobs[main]["graph"],node["inputs"]["prompt"])
                    visual=assembled.split("overall_soundscape:")[0]
                    require(policy["scene"].strip().casefold() in visual.casefold(),
                            "Fixed scene must appear in every visual branch")
            for term in policy["forbidden"]:
                require(not re.search(r"(?<![a-z0-9])"+re.escape(term.strip())+r"(?![a-z0-9])",prompt,re.I),
                        f"{step['id']}: scene conflict {term!r} in visual or sound description")
    return dict(inventory_id=doc["inventory_id"], bound=bound,background_alerts=comparison["background_alerts"],
                omitted=[j for j,r in enumerate(doc["sources"],1) if r["role"]=="omit"],
                support=[j for j,r in enumerate(doc["sources"],1) if r["role"]=="support"],
                candidates=[c["template"] for c in candidates], choice=doc["choice"],
                **({"blocks_submit":". ".join(blockers)} if blockers else {}))
