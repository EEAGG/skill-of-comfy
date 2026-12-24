"""Validate editorial shot data and build 24 fps text with the native H3 alignment."""
import re
from h3 import alignment

MEDIA = ("Picture", "Video", "Audio")
LABEL = re.compile(r"<(Picture|Video|Audio|Subject) ([1-9]\d*)>")
BASE = {"T2VA": 0, "I2VA": 1, "FL2VA": 2, "L2VA": 1}
REF_FIELDS = ("subject_definitions", "summary", "retention_analysis", "style")

def require(test, message):
    if not test:
        raise ValueError(message)

def text(value):
    require(isinstance(value, str) and value.strip(), "需要非空字符串")
    return value.strip()

def compile_take(take):
    mode, frames = take["mode"], take["frames"]
    require(mode in (*BASE, "Ref2VA"), "模式不匹配")
    require(type(frames) is int and frames >= 5 and (frames - 5) % 17 == 0, "生成帧数应为 17k+5")
    keep = take.get("keep", [0, frames])
    require(len(keep) == 2 and all(type(k) is int for k in keep) and
            0 <= keep[0] < keep[1] <= frames, "保留区间越界")
    assets = take.get("assets", {})
    require(isinstance(assets, dict) and set(assets) <= set(MEDIA), "只接收 Picture、Video、Audio")
    slots = {}
    for kind, paths in assets.items():
        require(isinstance(paths, list), "素材按类型写成列表")
        for index, path in enumerate(paths, 1):
            path = text(path)
            slots[f"<{kind} {index}>"] = path
    shots = take["shots"]
    require(isinstance(shots, list) and shots, "缺镜头")
    lines, prev = [], -1
    for n, shot in enumerate(shots, 1):
        start, body = shot["ms"], text(shot["body"])
        require(type(start) is int and prev < start and start * 24 < frames * 1000
                and (n > 1 or start == 0), "首镜须从 0 起，切点严格递增且小于段长")
        require("[Shot " not in body, "镜号由工具生成")
        speech = re.findall(r"<d>\[[^]\n]+\]\s*([^<>]*(?:<(?:scenetrans|cutoff)>[^<>]*)*)</d>", body)
        require(len(speech) == body.count("<d>") == body.count("</d>") and
                all(s.strip() for s in speech), "检查对白标签和语言")
        if speech:
            require(re.search(r"\(S[1-9]\d*(?:,S[1-9]\d*)*\)", body), "缺说话人编号")
        prev = start
        prefix = "" if n == 1 else f"At {start//60000:02}:{start//1000%60:02}.{start%1000:03}, "
        lines.append(f"[Shot {n}] {prefix}{body}")
    timeline = "\n".join(lines)
    parts = []
    if mode in BASE:
        require(not any(k in take for k in REF_FIELDS), "基础模式混入全参考字段")
        require(len(slots) == BASE[mode] and set(assets) <= {"Picture"}, "基础模式首尾图数量或类型错误")
        header = alignment(mode, frames/24, n).strip()
        if header:
            parts.append(header)
        parts.append("integrated_multimodal_description: " + timeline)
    else:
        require(slots, "Ref2VA 缺参考")
        definitions, summary, retention, style = (text(take[k]) for k in REF_FIELDS)
        require(re.match(r"^\[[a-z +]+\] ", summary), "缺任务类型")
        declared = {m.group() for line in definitions.splitlines() if (m := LABEL.match(line.strip()))}
        retained = {m.group() for line in retention.splitlines() if (m := LABEL.match(line.strip()))}
        require(declared and declared == retained, "独立定义与保留行未对应")
        require(all(k in definitions for k in slots), "有素材未在定义中说明")
        require(all(1 <= int(k) <= n for k in re.findall(r"\[Shot (\d+)\]", definitions + retention + summary)), "引用镜号越界")
        parts.extend([f"subject_definitions:\n{definitions}", f"summary:\n{summary}",
                      f"retention_analysis:\n{retention}", f"detailed_description:\n{style}\n{timeline}"])
    parts.extend(["overall_soundscape: " + text(take["sound"]), "non_diegetic_music: " + text(take["music"])])
    result = "\n\n".join(parts) + "\n"
    require(not re.search(r"<(?:Subject|Video|Picture|Audio)\b", LABEL.sub("", result)), "引用标签格式错误")
    for match in LABEL.finditer(result):
        label = match.group()
        if match[1] == "Subject":
            require(mode == "Ref2VA" and label in declared, f"未定义 {label}")
        else:
            require(label in slots, f"未绑定 {label}")
    return result, slots, keep
