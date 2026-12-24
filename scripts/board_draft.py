"""Translate a checked storyboard into the same structured plan as comfy draft."""
import delivery
import h3
import jobs
import materials
from checks import safe
from instance import require


def template(take):
    mode = take["mode"]
    if mode != "Ref2VA":
        return {"T2VA":"t2v", "I2VA":"i2v", "L2VA":"l2v", "FL2VA":"fl2v"}[mode]
    assets = take["assets"]
    count = len(assets.get("Picture", []))
    require(not assets.get("Audio") and not assets.get("Video") and 1 <= count <= 3,
            f"{take['id']} 的全参考输入没有直接匹配的单分支模板。保留分镜，使用 routes 和 wiki compose 选图")
    return {1:"identity", 2:"ref2", 3:"ref3"}[count]


def staged(media, name, expected):
    # Resolve an existing input by content. No copying or writing into ComfyUI.
    path = safe(media, name)
    sha = materials.digest(path)
    require(not expected or sha == expected, f"{name} 校验后文件变化，请重新检查")
    require(materials.TYPES.get(path.suffix.lower()) == "image", f"{name} 需要图片输入")
    for candidate in (path.name, "dsh_" + sha[:32] + path.suffix.lower()):
        if candidate.startswith("@"):
            continue
        existing = safe(jobs.INPUT, candidate)
        if existing.is_file() and materials.digest(existing) == sha:
            return candidate
    raise ValueError(f"{name} 尚未暂存或内容不同。请先用 comfy.cmd stage 暂存此文件")


def build(doc, report, prompts, media, inventory):
    takes = doc.get("takes", [])
    require(takes, "--draft 需要至少一个生成段")
    plan = jobs.draft([template(take) for take in takes])
    if inventory is not None:
        materials.validate(inventory)
        materials.verify_originals(inventory)
        plan["materials"] = inventory
    size = doc.get("size")
    if size is not None:
        require(isinstance(size,list) and len(size)==2 and all(
            type(v)==int and 32<=v<=16384 and v%32==0 for v in size),
            "size 需要按 32 对齐的 [宽,高]")
    clips = []
    info = jobs.draft_info(plan)
    for step, take in zip(plan["steps"], takes):
        key = take["id"]
        branch = info[step["id"]]["branches"]["prompt1"]
        step["id"] = key
        require(branch["mode"] == take["mode"], f"{key} 编码器模式与分镜不一致")
        step["set"][branch["node"]+".length"] = take["frames"]
        if size:
            for field, value in zip(("width","height"),size):
                step["set"][branch["node"]+"."+field] = value
        slots = {row["slot"]:row for row in report["slots"] if row["take"] == key}
        require(slots.keys() == branch["sources"].keys(), f"{key} 素材与编码器接线不一致")
        for tag, row in slots.items():
            field = branch["sources"][tag]
            expected = report["assets"].get(row["asset"], {}).get("sha256")
            step["in"][field] = staged(media, row["file"], expected)
            row.update(input=field, staged=step["in"][field])

        # Split at actual H3 field headers. compile_fields adds the alignment only once.
        sections = list(h3.FIELD.finditer(prompts[key]))
        fields = {m[1]: prompts[key][m.end():sections[i+1].start() if i+1<len(sections) else None].strip()
                  for i,m in enumerate(sections)}
        require(len(fields) == len(sections), f"{key} 重复的 H3 字段")
        visual = "detailed_description" if take["mode"]=="Ref2VA" else "integrated_multimodal_description"
        step["in"]["prompt1"] = fields.pop(visual)
        form = step["h3"]
        form.update(fields)
        form["checks"] = [f"镜 {j} · {s['check'].strip()}" for j,s in enumerate(take["shots"],1)
                          if s.get("check","").strip()]
        form["cues"] = take.get("cues", [])
        form["review"] = take.get("review", "sample")
        start, end = take.get("keep", [0,take["frames"]])
        clips.append(dict(step=key,start=start,end=end))
    plan["delivery"] = {"clips":clips}

    if size:
        plan["delivery"]["size"] = size
    compiled = jobs.compile_plan(plan,"board")
    reports = {}
    for step in plan["steps"]:
        key = step["id"]
        check = h3.audit(compiled[key]["graph"],step["use"],step["h3"],True)
        reports[key] = check
        for message in check["warnings"]:
            report["issues"].append(dict(level="review",where=key,message=message))
    sequence = delivery.timeline(plan,reports)
    require(sequence["frames"] == report["frames"], "任务剪辑帧数与分镜不一致")
    mapping = materials.preflight(plan,compiled,reports,jobs.CAT,jobs.ASSETS,jobs.INPUT,False,sequence)
    if mapping and mapping.get("blocks_submit"):
        report["issues"].append(dict(level="review",where="提交前",message=mapping["blocks_submit"]))
    report["draft"] = dict(templates={s["id"]:s["use"] for s in plan["steps"]},
                           delivery=sequence, materials=mapping)
    return plan
