"""Offline H3 staging and audit for comfy.cmd. No network or model calls."""
import argparse
import base64
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from board_take import compile_take

ROOT = Path(__file__).resolve().parent.parent
DIALOGUE = re.compile(r"<d>\[[^\]\n]+\]\s*(.*?)</d>", re.S)
SUBJECT = re.compile(r"<Subject ([1-9]\d*)>")

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()

def arr(seq, label):
    if not isinstance(seq, list):
        raise ValueError(f"{label} 应为列表")
    return seq

def index(seq, label):
    result = {}
    for item in arr(seq, label):
        key = item["id"]
        if not isinstance(key, str) or not key.strip() or key in result:
            raise ValueError(f"{label} 编号重复或为空 {key}")
        result[key] = item
    return result

def read_lines(body):
    cursor, lines = 0, []
    for m in DIALOGUE.finditer(body):
        ids = re.findall(r"\((S\d+(?:,S\d+)*)\)", body[cursor:m.start()])
        lines.append((ids[-1] if ids else None, m[1]))
        cursor = m.end()
    return lines

def audit(doc, media=None, embed=False, previous=None, compare=None):
    issues, manifest, previews, prompts, rows = [], [], {}, {}, []
    def issue(level, where, msg):
        issues.append(dict(level=level, where=where, message=msg))
    def error(where, msg):
        issue("error", where, msg)
    def review(where, msg):
        issue("review", where, msg)
    def get_index(key):
        return index(doc.get(key, []), key)
    objects, files, stages, beats, takes = map(get_index, ("objects","files","stages","beats","takes"))
    if not any((objects, files, stages, beats, takes)):
        raise ValueError("请至少提供一项场面、资产、节拍或生成段")
    past = index(previous.get("stages", []), "旧版 stages") if previous else {}
    modified = set()
    layouts = {}
    for sid, stage in stages.items():
        nodes = index(stage["nodes"], sid)
        for key, point in nodes.items():
            if key not in objects:
                error(sid, f"站位对象未登记 {key}")
            for axis in ("x", "y", "angle"):
                val = point.get(axis, 0 if axis == "angle" else None)
                if type(val) not in (int,float) or not math.isfinite(val) or (axis != "angle" and not 0 <= val <= 100):
                    raise ValueError(f"{sid}/{key} 的 {axis} 不是有效坐标或角度")
            layout = stage.get("layout")
            if layout and objects.get(key,{}).get("kind") != "camera":
                origin, x, y = layouts.setdefault((layout,key), (sid,point["x"],point["y"]))
                if (x,y) != (point["x"],point["y"]):
                    review(sid, f"与 {origin} 共用现场 {layout}，{key} 位置不同。确认走位或同步两张图")
            if point.get("look") and point["look"] not in nodes:
                review(sid, f"{key} 的视线目标 {point['look']} 未在这张图定位，确认是否在画外")
        if stage.get("changed") or (sid in past and any(stage.get(k) != past[sid].get(k) for k in ("nodes", "note", "layout"))):
            modified.add(sid)
            review(sid, "站位有修改，核对受影响镜头的左右、视线和提示词")
    bypath = defaultdict(list)
    impacts = defaultdict(set)
    reasons = defaultdict(list)
    users = defaultdict(set)
    children = defaultdict(set)
    checks = {}
    old = index(previous.get("files", []), "旧版 files") if previous is not None else {}
    for fid, file in files.items():
        if file.get("changed"):
            reasons[fid].append("资产记录已修改")
        name = file.get("file", "")
        if name:
            bypath[name].append(fid)
        for obj in arr(file.get("objects", []), fid):
            if obj not in objects:
                error(fid, f"未登记对象 {obj}")
        for parent in arr(file.get("parents", []), fid):
            if parent not in files:
                error(fid, f"找不到来源 {parent}")
            else:
                children[parent].add(fid)
        if fid in old and any(old[fid].get(k) != file.get(k) for k in ("rev","sha256","file","parents","objects","state","role")):
            reasons[fid].append("相对旧版有变更")
        status, hashval = "未查文件", None
        if not name:
            status = "待补文件"
            reasons[fid].append(status)
        elif media is not None:
            path = (media / name).resolve()
            if not path.is_relative_to(media.resolve()):
                raise ValueError(f"{fid} 文件不在指定素材目录内")
            if not path.is_file():
                status = "缺文件"
                reasons[fid].append(status)
            else:
                hashval = digest(path)
                status = "文件存在"
                if file.get("sha256"):
                    if hashval != file["sha256"].lower():
                        status = "版本不符"
                        reasons[fid].append(status)
                    else:
                        status = "摘要一致"
                if embed and path.suffix.lower() in (".png",".jpg",".jpeg",".webp"):
                    fmt = path.suffix.lower()[1:].replace("jpg","jpeg")
                    previews[fid] = f"data:image/{fmt};base64," + base64.b64encode(path.read_bytes()).decode()
        checks[fid] = dict(status=status, sha256=hashval)
    # Dependencies may branch and recombine. Never infer lineage from a shared face.
    visiting, done = set(), set()
    def walk(key):
        if key in visiting:
            error(key, "派生关系成环")
            return
        if key in done:
            return
        visiting.add(key)
        for child in children[key]:
            walk(child)
            impacts[key].add(child)
            impacts[key].update(impacts[child])
        visiting.remove(key)
        done.add(key)
    for key in files:
        walk(key)
    previous_takes = index(previous.get("takes", []), "旧版 takes") if previous else {}
    dialogue = []
    counts = Counter()
    order = []
    last = {}
    total = 0
    for tid, take in takes.items():
        try:
            result, slots, keep = compile_take(take)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            error(tid, f"H3 格式错误 {exc}")
            continue
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",tid):
            error(tid, "段号不适合作为 H3 导出文件名，请使用英文字母、数字、横线或下划线")
            continue
        if tid.lower() in {s.lower() for s in prompts}:
            error(tid, "段号仅大小写不同，导出文件会重名")
            continue
        if compare is not None:
            path = compare/f"H3-{tid}.txt"
            if not path.is_file():
                error(tid, "缺少对照稿 " + path.name)
            elif path.read_text(encoding="utf-8-sig").strip() != result.strip():
                error(tid, "已有模型稿与项目不同，核对改动或更新旧稿")
        prompts[tid] = result
        total += keep[1]-keep[0]
        if take["mode"] in ("L2VA","FL2VA") and keep[1] < take["frames"]:
            review(tid, "将裁掉尾部参考帧，确认是否只用作引导")
        if take["mode"] in ("I2VA","FL2VA") and keep[0] > 0:
            review(tid, "将裁掉首部参考帧，确认接点或保留范围")
        bindings = take.get("bindings", {})
        prior = previous_takes.get(tid)
        if prior:
            old_shots = prior.get("shots", [])
            for pos, shot in enumerate(take["shots"],1):
                if pos <= len(old_shots):
                    earlier = old_shots[pos-1]
                    if earlier.get("body") != shot["body"] and earlier.get("beats") == shot.get("beats") and shot.get("beats"):
                        review(f"{tid} · 镜 {pos}", "正文已改，节拍登记未变。对照观看意图复核遗漏或提前揭示")
        if prior and any(take.get(k) != prior.get(k) for k in ("assets", "bindings", "subjects")):
            review(tid, "相对旧版的输入、端口或主体映射有变，核对真实连线和取材用途")
        for tag in bindings:
            if tag not in slots:
                error(tid, f"绑定表多出 {tag}")
        for tag, path in slots.items():
            fid = bindings.get(tag)
            if fid is None and len(bypath[path]) == 1:
                fid = bypath[path][0]
            if fid is None and not files:
                if media is not None:
                    f = (media/path).resolve()
                    if not f.is_relative_to(media.resolve()) or not f.is_file():
                        error(tid, f"{tag} 素材不存在或越界 {path}")
            elif fid not in files:
                error(tid, f"{tag} 无法唯一匹配资产 {path}")
            else:
                users[fid].add(tid)
                if files[fid].get("file") != path:
                    error(tid, f"{tag} 应挂 {files[fid].get('file')}，当前为 {path}")
                if checks[fid]["status"] in ("待补文件","缺文件","版本不符"):
                    error(tid, f"{tag} {fid} {checks[fid]['status']}")
            manifest.append(dict(take=tid, slot=tag, file=path, asset=fid))
        shots = take["shots"]
        if "locked_ms" in take and [s["ms"] for s in shots] != take["locked_ms"]:
            error(tid, f"切点与已锁时间表不同 {take['locked_ms']}")
        if "final_prompt" in take and result.strip() != take["final_prompt"].strip():
            error(tid, "导出的模型正文与当前计划不一致，请核对后再更新")
        subjects = take.get("subjects", {})
        if len(set(subjects.values())) != len(subjects):
            review(tid, "多个主体共用对象，确认是否为分身或同一对象的多种状态")
        defs = {}
        for line in take.get("subject_definitions","").splitlines():
            match = SUBJECT.match(line.strip())
            if match:
                tag = match[0]
                if tag in defs:
                    error(tid, f"重复定义 {tag}")
                defs[tag] = line
        for tag, obj in subjects.items():
            if tag not in defs or obj not in objects:
                error(tid, f"主体未定义或未登记 {tag} → {obj}")
                continue
            if all("visible" in shot for shot in shots):
                actual = {k for k,shot in enumerate(shots,1) if obj in shot["visible"]}
                line = next((v for v in take.get("retention_analysis","").splitlines() if v.lstrip().startswith(tag)), "")
                listed = set(map(int,re.findall(r"\[Shot (\d+)\]",line)))
                if listed and listed != actual:
                    review(tid, f"{tag} 在保留分析中列出 {sorted(listed)}，画内登记为 {sorted(actual)}，检查是否只作声音或风格参考")
            for ref in re.findall(r"<(?:Picture|Video) \d+>", defs[tag]):
                key = bindings.get(ref)
                if not key and len(bypath[slots.get(ref)]) == 1:
                    key = bypath[slots[ref]][0]
                allowed = files.get(key,{}).get("objects", [])
                if allowed and obj not in allowed:
                    review(tid, f"{tag} 的来源 {ref} 没有登记 {obj}，检查是否只借用了外观")
        for pos, shot in enumerate(shots,1):
            label = f"{tid} · 镜 {pos}"
            scene = shot.get("stage")
            if scene and scene not in stages:
                error(label, f"未知站位图 {scene}")
            if scene in modified:
                review(label, f"复核站位 {scene} 与正文的对应关系")
            beat_ids = arr(shot.get("beats", []), label)
            counts.update(beat_ids)
            order.extend(beat_ids)
            for beat in beat_ids:
                if beat not in beats:
                    error(label, f"未登记节拍 {beat}")
            visible = arr(shot.get("visible", []), label)
            for key in visible:
                if key not in objects:
                    error(label, f"画内对象未登记 {key}")
            for tag, obj in subjects.items():
                if obj in visible and tag not in shot["body"]:
                    review(label, f"{obj} 在画内但正文未显式引用 {tag}，确认是否沿用上一镜")
            lines = read_lines(shot["body"])
            dialogue.extend(lines)
            if "lines" in shot:
                expected = [(v["speaker"], v["text"]) for v in arr(shot["lines"], label)]
                if lines != expected:
                    error(label, f"锁定的说话人或原句有变化。应为 {expected}，实际 {lines}")
            elif lines and "locked_lines" not in doc:
                review(label, "有对白，未提供逐句校对底稿")
            for key, value in shot.get("in",{}).items():
                if key in last and last[key] != value and not shot.get("transition"):
                    review(label, f"{key} 上一记录为 {last[key]}，本镜为 {value}，确认是否省略了变化")
            last.update(shot.get("in",{}))
            last.update(shot.get("out",{}))
            start = shot["ms"]
            if pos>1 and not keep[0] < round(start*24/1000) < keep[1]:
                review(label,"计划剪辑区间不含此切点")
            rows.append(dict(where=label, ms=start, stage=scene, beats=beat_ids, visible=visible,
                             intent=shot.get("intent",""), transition=shot.get("transition",""),
                             body=shot["body"], lines=lines, entry=shot.get("in",{}),
                             exit=shot.get("out",{}), check=shot.get("check","")))
    for key, beat in beats.items():
        n = counts[key]
        if "count" in beat:
            if type(beat["count"]) is not int or beat["count"]<0:
                raise ValueError(f"{key} count 需是非负整数")
            if n != beat["count"]:
                error(key, f"约定出现 {beat['count']} 次，分镜登记 {n} 次")
        elif n == 0 and not beat.get("optional"):
            review(key, "未分配镜头，确认删减、转画外或补拍")
        elif n > 1 and not beat.get("repeat"):
            review(key, f"出现 {n} 次，确认是有意重复还是重复拍摄")
    if "locked_lines" in doc:
        expected = [(v["speaker"], v["text"]) for v in arr(doc["locked_lines"], "locked_lines")]
        if dialogue != expected:
            diff = next((i for i, pair in enumerate(zip(expected, dialogue)) if pair[0]!=pair[1]),
                        min(len(expected), len(dialogue)))
            error("全片", f"对白底稿第 {diff+1} 句起有差异。应为 {expected[diff:diff+1]}，实际 {dialogue[diff:diff+1]}")
    if "locked_order" in doc and doc["locked_order"] != order:
        error("全片", "镜头认领顺序与项目锁定的节拍序列不符")
    if "target_frames" in doc and total != doc["target_frames"]:
        error("全片", f"保留 {total} 帧，与锁定的 {doc['target_frames']} 帧不符")
    for key in files:
        affected = set(users[key])
        for child in impacts[key]:
            affected.update(users[child])
        checks[key].update(direct=sorted(users[key]),derived=sorted(impacts[key]),
                           affected=sorted(affected),changes=reasons[key])
        if reasons[key]:
            review(key, "、".join(reasons[key]) + "。需复查的派生文件 " +
                   ("、".join(sorted(impacts[key])) or "无") + "，生成段 " + ("、".join(sorted(affected)) or "无"))
    if media is None and (files or manifest):
        review("文件", "未指定素材目录，仅核对声明，不代表文件已就绪")
    return dict(issues=issues, assets=checks, slots=manifest, shots=rows,
                frames=total, media_checked=media is not None, coverage=dict(counts)), previews, prompts

def render(doc, report, images):
    payload = json.dumps([doc,report,images],ensure_ascii=False,allow_nan=False)
    return (ROOT/"assets/board/template.html").read_text(encoding="utf-8").replace(
        "__BOARD_DATA__",payload.replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026"))

def example_path(path):
    """Resolve bundled examples from any working directory, preferring a local project."""
    if not path.is_file() and path.parent in (Path("examples/board"), Path("assets/board")):
        sample = ROOT/"assets"/"board"/path.name
        if sample.suffix == ".json" and sample.is_file():
            return sample
    return path

def configure(cli):
    cli.add_argument("plan",type=Path)
    cli.add_argument("--media",type=Path,help="Check files beneath this directory")
    cli.add_argument("--previous",type=Path,help="Prior plan for revision comparison")
    cli.add_argument("--embed",action="store_true",help="Include registered local images in HTML")
    cli.add_argument("--out",type=Path,help="New folder for board and audit JSON")
    cli.add_argument("--compare",type=Path,help="Compare existing H3-<id>.txt files against this plan")
    cli.add_argument("--prompts",action="store_true",help="Also export checked prompts in the new folder")
    cli.add_argument("--draft",action="store_true",help="Build plan.json for comfy plan --preview from staged inputs")
    cli.add_argument("--inventory",type=Path,help="Attach classified inventory after matching source digests")

def run(args, cli):
    def load(f):
        return json.loads(example_path(f).read_text(encoding="utf-8-sig"))
    try:
        if (args.prompts or args.draft) and not args.out:
            cli.error("--prompts 或 --draft 需提供 --out")
        if args.embed and (not args.media or not args.out):
            cli.error("--embed 需提供 --media 和 --out")
        if args.media and not args.media.is_dir():
            cli.error("素材目录不存在")
        if args.inventory and not args.draft:
            cli.error("--inventory 用于 --draft")
        doc = load(args.plan)
        report, images, prompts = audit(doc,args.media,args.embed,load(args.previous) if args.previous else None,args.compare)
        if (args.prompts or args.draft) and report["slots"] and not args.media:
            report["issues"].append(dict(level="error",where="导出",message="带素材导出请指定 --media 核对实际文件"))
        plan = None
        if args.draft and not any(i["level"]=="error" for i in report["issues"]):
            from board_draft import build
            try:
                plan = build(doc, report, prompts, args.media, load(args.inventory) if args.inventory else None)
            except (ValueError, OSError, KeyError, TypeError, IndexError, AttributeError) as exc:
                report["issues"].append(dict(level="error",where="任务草稿",message=str(exc)))
        errors = [i for i in report["issues"] if i["level"]=="error"]
        if args.out:
            page = render(doc,report,images)
            args.out.mkdir(parents=True,exist_ok=False)
            if plan is not None and not errors:
                from jobs import dump
                dump(args.out/"plan.json",plan,True)
                print("任务草稿", (args.out/"plan.json").resolve(), "待用 plan --preview 预检")
            if args.prompts and not errors:
                for key, body in prompts.items():
                    (args.out/f"H3-{key}.txt").write_text(body,encoding="utf-8")
            (args.out/"board.html").write_text(page,encoding="utf-8")
            (args.out/"audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        for i in report["issues"]:
            print(i["level"].upper(), i["where"], i["message"])
        print(f"{len(report['shots'])} 个镜头记录 / {len(errors)} 个错误 / {len(report['issues'])-len(errors)} 项复核")
        return int(bool(errors))
    except (ValueError, OSError, TypeError, AttributeError, KeyError, IndexError) as err:
        cli.error(str(err))

if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    configure(cli)
    sys.exit(run(cli.parse_args(),cli))
