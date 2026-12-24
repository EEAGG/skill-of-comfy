"""Validate measured source events in one 24 fps edit. Standard library, Python 3.9+."""
import argparse
import hashlib
import json
from pathlib import Path

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def integer(value):
    check(type(value) is int and value >= 0, "帧号和余量须为非负整数")
    return value

def file_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()

def inspect(doc, media=None):
    check(doc["fps"] == 24, "此检查器只处理原生 24 fps 时间线")
    target = integer(doc["target_frames"])
    check(target and isinstance(doc["clips"], list) and doc["clips"], "缺少镜头或目标片长")
    offset, rows, errors = 0, [], []
    for clip in doc["clips"]:
        src = clip["file"]
        check(isinstance(src, str) and src.strip(), "缺少源文件名")
        if media is not None:
            path = (media / src).resolve()
            check(path.is_relative_to(media.resolve()), f"{src} 不在指定素材目录内")
            check(path.is_file(), f"找不到 {src}")
            if clip.get("sha256"):
                check(file_digest(path) == clip["sha256"], f"{src} 版本变化，请重新定位事件")
        n = integer(clip["frames"])
        left, right = map(integer, clip["keep"])
        check(left < right <= n, f"{src} 入出帧越界")
        markers = clip["events"]
        check(isinstance(markers, list) and markers, f"{src} 需要至少一个实测事件")
        row = {"file": src, "source": [left, right], "edit": [offset, offset + right-left], "events": []}
        for event in markers:
            label = event["name"]
            check(isinstance(label, str) and label.strip(), "缺事件名")
            f = integer(event["frame"])
            check(f < n, f"{src} 事件 {label} 超出源片")
            pre = integer(event.get("pre", 0))
            post = integer(event.get("post", 0))
            missing = []
            if not left <= f < right:
                missing.append("事件被裁掉")
            else:
                if f-left < pre:
                    missing.append(f"前方少 {pre-(f-left)} 帧")
                if right-1-f < post:
                    missing.append(f"后方少 {post-(right-1-f)} 帧")
            at = offset + f - left if left <= f < right else None
            row["events"].append({"name": label, "source_frame": f, "edit_frame": at,
                                  "seconds": round(at/24, 4) if at is not None else None})
            if missing:
                errors.append(f"{src} {label} " + "，".join(missing))
        rows.append(row)
        offset += right-left
    if offset != target:
        errors.append(f"目标 {target} 帧，实际保留 {offset} 帧")
    return {"frames": offset, "seconds": offset/24, "cuts": [r["edit"][0] for r in rows[1:]],
            "clips": rows, "errors": errors, "media_supplied": media is not None}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edit", type=Path)
    parser.add_argument("--media", type=Path, help="Check files and optional SHA-256 values")
    args = parser.parse_args()
    try:
        result = inspect(json.loads(args.edit.read_text(encoding="utf-8-sig")), args.media)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(result["errors"]))

if __name__ == "__main__":
    raise SystemExit(main())
