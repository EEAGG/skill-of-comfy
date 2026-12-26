"""MiniMax H3 video only. Build plain-text prompts from the actual encoder wiring."""
import re
from instance import require
import windows

BASE = "MiniMaxH3ImageToVideo"
REF = "MiniMaxH3ReferenceToVideo"
SOUND = ("overall_soundscape", "non_diegetic_music")
REF_FIELDS = ("subject_definitions", "summary", "retention_analysis", "detailed_description")
FIELDS = ("integrated_multimodal_description", *REF_FIELDS, *SOUND)
FIELD = re.compile(r"^[ \t]*(" + "|".join(FIELDS) + r")\s*:", re.M)
SHOT = re.compile(r"\[Shot (\d+)\]")
LABEL = re.compile(r"<(Picture|Video|Audio|Subject) (\d+)>")
CUT = re.compile(r"\s*At (\d{2}):([0-5]\d)\.(\d{3}),")
DIALOGUE = re.compile(r"<d>(.*?)</d>", re.S)


def encoders(g):
    if not any(n["class_type"] == "SaveVideo" for n in g.values()):
        return {}
    return {i: n for i, n in g.items() if n["class_type"] in (BASE, REF)}


def temporal_inputs(g):
    """Map image loaders to temporal order. Last-frame slots sort after positive offsets."""
    ordered = {}
    for node in g.values():
        x = node["inputs"]
        if node["class_type"]==BASE:
            for port, pos in (("first_frame",0),("last_frame",10**9)):
                if port in x:
                    ordered[x[port][0]] = pos
        if node["class_type"]=="MiniMaxH3AddGuide" and "image" in x:
            ordered[x["image"][0]] = x["frame_idx"] if x["frame_idx"]>=0 else 10**9
    return ordered


def default_seconds(g):
    nodes=encoders(g)
    if not nodes:
        return None
    first=next(iter(nodes.values()))
    frames=next((n["inputs"]["length"] for n in g.values() if n["class_type"]=="ImageFromBatch"),
                windows.padded(first["inputs"]["length"]))
    return frames/24


def binding(node):
    x = node["inputs"]
    if node["class_type"] == REF:
        pictures = [k for k in x if k.startswith("ref_images.ref_image_")]
        videos = [k for k in x if k.startswith("ref_videos.ref_video_")]
        tracks = ["ref_video_audios.ref_video_audio_" + k.rsplit("_", 1)[1] for k in videos]
        audio = [k for k in tracks if k in x] + [k for k in x if k.startswith("ref_audios.ref_audio_")]
        return "Ref2VA", dict(Picture=pictures, Video=videos, Audio=audio)
    keys = [k for k in ("first_frame", "last_frame") if k in x]
    mode = "FL2VA" if len(keys) == 2 else "I2VA" if "first_frame" in x else "L2VA" if keys else "T2VA"
    return mode, dict(Picture=keys, Video=[], Audio=[])


def draft(g, name):
    nodes = encoders(g)
    if not nodes:
        return None
    form = {}
    if any(n["class_type"] == REF for n in nodes.values()):
        if name != "cw-character":
            form["subject_definitions"] = ""
        form.update(summary="", retention_analysis="")
    form.update(overall_soundscape="", non_diegetic_music="", cues=[], checks=[], review="sample")
    return form


def describe(g, name, retained=None):
    nodes = encoders(g)
    if not nodes:
        return {}
    info = {"guide": "wiki h3", "branches": {}}
    if name.startswith("cw-") and len(nodes)>1:
        # Follow ConditioningCombine order even when JSON keys have been reordered.
        def chain(i):
            n=g[i]
            if n["class_type"]=="MiniMaxH3AddGuide":
                return chain(n["inputs"]["positive"][0])
            if n["class_type"]=="ConditioningCombine":
                return chain(n["inputs"]["conditioning_1"][0]) + chain(n["inputs"]["conditioning_2"][0])
            return [i]
        ids=chain(g["9"]["inputs"]["conditioning"][0])
        require(ids==[str(30+j) for j in range(len(nodes))],"Unexpected H3 condition order")
        nodes={i:nodes[i] for i in ids}
    for j, (i, n) in enumerate(nodes.items()):
        mode, keys = binding(n)
        slot = f"prompt{j + (11 if name == 'cw-character' else 1)}"
        x = n["inputs"]
        info["branches"][slot] = dict(node=i, mode=mode, labels={
            f"<{kind} {index}>": x[key][0] for kind, values in keys.items()
            for index, key in enumerate(values, 1)})
    if name.startswith("cw-"):
        timeline = retained or windows.check(g)
        slots = list(info["branches"])
        for span in timeline["spans"]:
            span["slot"] = slots[span["region"] - 1]
        info["timeline"] = timeline
        for slot,branch in info["branches"].items():
            branch["windows"]=[j for j,span in enumerate(timeline["spans"],1) if span["slot"]==slot]
            if len(branch["windows"])>1 and len(slots)>1:
                timeline["warnings"].append(f"{slot} reused in windows {branch['windows']}; check action continuity")
    return info


def sources(report, name, slots):
    images = {v.split(".")[0]:k for k,v in slots.items() if k.startswith("image")}
    for branch in report["branches"].values():
        branch["sources"] = {label:images.get(i,"node "+i) for label,i in branch["labels"].items()}
    for j,guide in enumerate(report.get("image_guides", [])):
        i = guide["image_node"]
        guide["source"] = f"guides[{j-1}]" if name=="cw-drama" and j else images.get(i,"node "+i)


def text(value, field):
    require(isinstance(value, str) and value.strip() and "{{" not in value,
            f"Fill {field}. See wiki h3")
    return value.strip()


def shot_body(body):
    return body if body.startswith("[Shot ") else "[Shot 1] " + body


def alignment(mode, duration, last):
    if mode == "T2VA":
        return ""
    if mode == "I2VA":
        return ("For the target video, at 0.00 seconds into the target video, "
                "<Picture 1> (from [Shot 1]) is fully referenced.\n\n")
    prefix = "How the reference pictures align with the target video — "
    if mode == "FL2VA":
        prefix += "Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot "
        return prefix + f"{last}) aligns with the {duration:.2f}-second mark of the target video.\n\n"
    return prefix + f"<Picture 1> (from [Shot {last}]) aligns with the {duration:.2f}-second mark of the target video.\n\n"


def string_value(g, value, path=()):
    """Read only the two literal string nodes used by our templates. Never execute a graph."""
    if isinstance(value, str):
        return value
    i = value[0]
    if i in path or len(path) >= 32:
        return None
    node = g[i]
    x = node["inputs"]
    if node["class_type"] == "PrimitiveStringMultiline":
        return x["value"] if isinstance(x["value"], str) else None
    if node["class_type"] == "StringConcatenate":
        parts = [string_value(g, x[k], path + (i,)) for k in ("string_a", "string_b")]
        if None not in parts:
            return x.get("delimiter", "").join(parts)
    return None


def scene(g, name, description):
    """Apply one shared, user-grounded scene fact to every visual branch."""
    line=text(description,"continuity.scene")
    if name=="cw-character":
        x=g["58"]["inputs"]
        x["value"]=line+" "+x["value"]
        return
    for node in encoders(g).values():
        x=node["inputs"]
        body=x["prompt"].strip()
        if node["class_type"]==REF:
            x["prompt"]=line+" "+body
        else:
            x["prompt"]="[Shot 1] "+line+" "+body.removeprefix("[Shot 1]").lstrip()


def compile_fields(g, name, form):
    """Mutate only the new plan's in-memory copy. Keep the character graph and node IDs intact."""
    schema = draft(g, name)
    require(schema and isinstance(form, dict) and set(form) == set(schema),
            f"{name}: expected h3 fields {list(schema or {})}")
    require(form["review"] in ("sample", "all"), "h3.review must be sample or all")
    checks = form["checks"]
    require(isinstance(checks, list) and all(text(v, "h3.checks") == v for v in checks)
            and len(set(checks)) == len(checks), "h3.checks needs unique nonempty strings")
    values = {k: text(form[k], "h3." + k) for k in schema if k not in ("review", "checks", "cues")}
    def sections(fields):
        return "\n\n".join(k + ": " + values[k] for k in fields)
    suffix = "\n\n" + sections(SOUND)
    if name == "cw-character":
        # 1–9 captions, 10 common style, 11–13 branch actions. Preserve original string links.
        x = lambda k: g[str(k)]["inputs"]
        first = re.sub(r"^subject_definitions:\s*", "", x(40)["value"].strip())
        x(40)["value"] = "subject_definitions:\n" + first
        x(58)["value"] = ("\n" + sections(REF_FIELDS[1:3]) +
                          "\n\ndetailed_description: " + x(58)["value"].strip())
        for i in (60, 61, 62):
            x(i)["value"] = shot_body(x(i)["value"].strip()) + suffix
        return
    for i, node in encoders(g).items():
        x = node["inputs"]
        body = text(x["prompt"], i + ".prompt")
        require(not FIELD.search(body), "Use shot prose in structured plans. Remove duplicated field headings")
        mode, _ = binding(node)
        if mode == "Ref2VA":
            require("[Shot 1]" in body and body.split("[Shot 1]")[0].strip(),
                    f"{i}: write style and lighting before [Shot 1] for Ref2VA")
            x["prompt"] = sections(REF_FIELDS[:3]) + "\n\ndetailed_description: " + body + suffix
        else:
            body = shot_body(body)
            last = len(SHOT.findall(body))
            header = alignment(mode, windows.padded(x["length"]) / 24, last)
            x["prompt"] = header + "integrated_multimodal_description: " + body + suffix


def validate_prompt(node, p, key, structured, warnings, duration):
    mode, keys = binding(node)
    def check(ok, why):
        require(ok, f"{key} {mode}: {why}")
    def warn(why):
        warnings.append(f"{key}: {why}")
    check(p.strip() and "{{" not in p, "empty or unfilled prompt")
    lines = list(FIELD.finditer(p))
    expected = (*REF_FIELDS, *SOUND) if mode == "Ref2VA" else (FIELDS[0], *SOUND)
    complete = [m[1] for m in lines] == list(expected)
    if structured:
        check(complete, "missing, duplicate or unordered H3 fields")
    if not complete:
        warn("legacy/free text; see wiki h3 for structured prompts")
    fields = {m[1]: p[m.end():lines[j+1].start() if j+1 < len(lines) else None].strip()
              for j, m in enumerate(lines)}
    if structured:
        check(all(fields.values()), "empty H3 section")
    body = fields.get(expected[-3], p)
    clean = DIALOGUE.sub("", p)
    check("<d>" not in clean and "</d>" not in clean
          and all(re.fullmatch(r"\[[^]\n]+\]\s*\S.*", d, re.S) and "<d>" not in d
                  for d in DIALOGUE.findall(p)), "use <d>[Language] original words</d>")
    if "<d>" in p and not re.search(r"\(S\d+", p):
        warn("add a stable speaker ID, e.g. (S1)")
    clean = re.sub(r'"[^"\n]*"', "", clean)
    labels = LABEL.findall(clean)
    if structured:
        check(not re.search(r"<(?:Picture|Video|Audio|Subject)\b[^>]*>", LABEL.sub("",clean), re.I),
              "use exact numbered labels such as <Picture 1>")
    for kind, number in labels:
        if kind != "Subject":
            check(1 <= int(number) <= len(keys[kind]), f"unbound <{kind} {number}>; AddGuide/pose inputs do not create labels")
    if structured:
        subjects = set(re.findall(r"(?m)^\s*<Subject (\d+)>", fields.get("subject_definitions", "")))
        for kind, number in labels:
            if kind == "Subject":
                check(number in subjects and int(number) > 0, f"undefined <Subject {number}>")
        if mode == "Ref2VA":
            for kind, ports in keys.items():
                for j in range(1, len(ports)+1):
                    check((kind, str(j)) in labels, f"describe the input <{kind} {j}>")
        if mode == "I2VA" and "<Picture 1>" not in body:
            warn("describe the opening from <Picture 1>")
    shots = list(SHOT.finditer(re.sub(r'"[^"\n]*"', "", DIALOGUE.sub("", body))))
    cuts=[]
    if structured or shots:
        check([int(m[1]) for m in shots] == list(range(1, len(shots)+1)) and shots,
              "use consecutive [Shot 1], [Shot 2], ... only at real cuts")
        t = 0
        for m in shots:
            cut = CUT.match(m.string, m.end())
            if m[1] == "1":
                check(not cut, "omit cut time on [Shot 1]")
                continue
            check(cut, "use [Shot N] At MM:SS.mmm, ...")
            ts = int(cut[1])*60 + int(cut[2]) + int(cut[3])/1000
            check(t < ts < duration, f"cut must increase and fall within {duration:.3f}s")
            cuts.append(round(ts*24))
            t = ts
    prose = re.sub(r'"[^"]*"', "", DIALOGUE.sub("", body))
    if re.search(r"[\u4e00-\u9fff]{3}", prose):
        warn("prefer English shot prose; keep speech and visible text verbatim")
    if len(re.findall(r"\b(?:never|no|must not|do not)\b|禁止|绝不|不要", prose, re.I)) >= 3:
        warn("review repeated negatives; describe visible motion and resulting state")
    if not re.search(r"\b(?:camera|shot|framing|close-up|view)\b", SHOT.sub("", prose), re.I):
        warn("check composition, camera or shot size")
    return cuts


def validate_cues(cues, info, frames, warnings):
    require(isinstance(cues, list), "h3.cues must be a list")
    spans = info.get("timeline", {}).get("spans", [])
    state = {}
    last = -1
    for j, cue in enumerate(cues):
        key = f"h3.cues[{j}]"
        require(isinstance(cue, dict) and set(cue) == {"frame", "slot", "object", "before", "after"},
                key + " needs frame, slot, object, before, after")
        f = cue["frame"]
        require(type(f) == int and last <= f < frames and f >= 0, key + " unordered or outside visible frames")
        last = f
        slot, obj, before, after = (text(cue[k], key+"."+k) for k in ("slot", "object", "before", "after"))
        require(slot in info["branches"] and (not spans or any(
            r["slot"] == slot and r["first"] <= f <= r["visible_last"] for r in spans)),
            f"{key}: {slot} does not cover frame {f}")
        if obj in state:
            prev, pos = state[obj]
            require(pos < f and before == prev, f"{key}: {obj} at {f} must follow state {prev} at {pos}")
        state[obj] = after, f
        if before != after and sum(r["slot"] == slot for r in spans) > 1:
            warnings.append(f"{key}: {slot} reused; check one-time transition of {obj} at {f}")


def audit(g, name, form=None, preview=False, retained=None):
    info = describe(g, name, retained)
    if not info:
        return {}
    warnings = []
    spans = info.get("timeline", {}).get("spans", [])
    if name == "custom":
        # A raw graph may compute time dynamically or combine unrelated videos.
        warnings.append("Custom graph: verify timing, trim and output selection manually")
        for slot, b in info["branches"].items():
            node = g[b["node"]]
            p = string_value(g, node["inputs"]["prompt"])
            if p is None:
                warnings.append(slot + ": dynamic prompt unavailable for review")
            else:
                validate_prompt(node, p, slot, False, warnings, float("inf"))
                if preview:b["text"] = p
        info["warnings"] = warnings
        return info
    frames = info["timeline"]["frames"] if spans else next(
        (n["inputs"]["length"] for n in g.values() if n["class_type"] == "ImageFromBatch"),
        windows.padded(next(iter(encoders(g).values()))["inputs"]["length"]))
    info["frames"] = frames
    if not spans:
        info["guide_frames"]=windows.image_guides(g)
        require(all(0<=f<frames for f in info["guide_frames"]), "Image guide outside visible range")
    if form is not None:
        validate_cues(form["cues"], info, frames, warnings)
        info["review"] = form["review"]
        if len(info["branches"]) > 1 and not form["cues"]:
            warnings.append("No cues: verify handoffs against guides and repeated windows")
    info["image_guides"]=[]
    for i,n in g.items():
        if n["class_type"]=="MiniMaxH3AddGuide" and "image" in n["inputs"]:
            f=n["inputs"]["frame_idx"]
            if f<0:f+=info.get("timeline",{}).get("sampled",frames)
            info["image_guides"].append(dict(node=i, image_node=n["inputs"]["image"][0],
                frame=f,slots=sorted({s["slot"] for s in spans if s["first"]<=f<=s["visible_last"]})
                or list(info["branches"])))
    info["image_guides"].sort(key=lambda guide:guide["frame"])
    previous = {}
    for slot, b in info["branches"].items():
        node = g[b["node"]]
        p = string_value(g, node["inputs"]["prompt"])
        if p is None:
            require(form is None, "Cannot inspect structured prompt wiring")
            warnings.append(slot + ": dynamic prompt unavailable for review")
            continue
        b["cuts"]=validate_prompt(node, p, slot, form is not None, warnings, frames / 24)
        if p in previous:
            warnings.append(f"{slot} duplicates {previous[p]}; check repeated action")
        previous[p] = slot
        if preview:
            b["text"] = p
    info["warnings"] = warnings
    return info
