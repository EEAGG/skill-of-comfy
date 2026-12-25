"""Read-only, local checks for aligned coloring candidates. No model calls."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import distance_transform_edt, sobel
from instance import require


def pixels(path):
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img)
        if "A" in img.getbands() or "transparency" in img.info:
            require(img.convert("RGBA").getchannel("A").getextrema() == (255, 255),
                    f"{path}: flatten transparency first")
        return np.array(img.convert("RGB"))


def box(arr, rect):
    h, w = arr.shape[:2]
    require(isinstance(rect, list) and len(rect) == 4 and all(type(n) is int for n in rect),
            "Each region needs [left, top, right, bottom] in pixels")
    x, y, right, bottom = rect
    require(0 <= x < right <= w and 0 <= y < bottom <= h, f"Invalid region {rect} for {w}x{h}")
    return arr[y:bottom, x:right]


def luma(arr):
    return arr.astype(np.float32) @ np.array([.299, .587, .114], dtype=np.float32)


def dark(arr, threshold):
    return luma(arr) < threshold


def tone_stats(original, candidate):
    """Compare tone and edge placement separately. Apply edge checks before compositing."""
    a, b = luma(original), luma(candidate)
    delta = b - a
    # Cosine similarity of oriented gradients. A flat patch has no alignment signal.
    u, v = (np.stack([sobel(y, axis=i) for i in (0, 1)]) for y in (a, b))
    norm = float(np.linalg.norm(u)) * float(np.linalg.norm(v))
    similarity = float(np.sum(u * v)) / norm if norm > 0 else None
    return dict(y_mae=round(float(np.abs(delta).mean()), 3),
                y_bias=round(float(delta.mean()), 3),
                edge_cosine=round(max(-1., min(1., similarity)), 4) if similarity is not None else None,
                extreme_pct=round(float(((candidate == 0) | (candidate == 255)).any(axis=2).mean()) * 100, 3))


def measure(ink, candidates, regions, reference=None):
    """Paired regions expressed in original pixels. Reference may have a different pose."""
    require(isinstance(regions, dict), "Regions must be a JSON object")
    lines = regions.get("lines", {})
    colors = regions.get("colors", {})
    tones = regions.get("tones", {})
    limit = regions.get("threshold", 100)
    require(type(limit) is int and 0 < limit < 255, "threshold must be an integer in 1..254")
    require(all(isinstance(group, dict) for group in (lines, colors, tones)) and (lines or colors or tones),
            "Mark line, color or tone regions first")
    require(not colors or reference, "Color regions need --reference")
    require(all(key.strip() for key in (*lines, *colors, *tones)), "Each region needs a name")
    src = pixels(ink)
    h, w = src.shape[:2]
    masks = {key: dark(box(src, rect), limit) for key,rect in lines.items()}
    for key, mask in masks.items():
        require(mask.any() and not mask.all(), f"{key}: choose a mix of ink and white background")
    ref = pixels(reference) if colors else None
    targets = {}
    for key, spec in colors.items():
        require(isinstance(spec,dict) and "sample" in spec and "target" in spec,
                f"{key}: use sample and target rectangles")
        targets[key] = np.median(box(ref,spec["target"]),axis=(0,1))
    rows = []
    for path in candidates:
        rgb = pixels(path)
        require(rgb.shape == src.shape, f"{path}: image dimensions differ from the drawing")
        row = dict(file=Path(path).name, lines={}, colors={})
        if tones:
            row["tones"] = {key: tone_stats(box(src, rect), box(rgb, rect))
                            for key, rect in tones.items()}
        for key, mask in masks.items():
            actual = dark(box(rgb,lines[key]),limit)
            # Symmetric checks distinguish a missing stroke from an added one.
            intersection = np.count_nonzero(mask & actual)
            count, found = int(mask.sum()), int(actual.sum())
            row["lines"][key] = dict(source=count, output=found,
                exact_f1=round(2*intersection/(count+found),4),
                dark_ratio=round(found/count,4),
                missed_gt2=int(np.count_nonzero(distance_transform_edt(~actual)[mask]>2)) if found else count,
                added_gt2=int(np.count_nonzero(distance_transform_edt(~mask)[actual]>2)))
        for key,spec in colors.items():
            median = np.median(box(rgb,spec["sample"]),axis=(0,1))
            row["colors"][key] = dict(rgb=median.tolist(), target=targets[key].tolist(),
                rgb_mae=round(float(np.abs(median-targets[key]).mean()),3))
        if targets:
            row["mean_rgb_mae"] = round(float(np.mean([d["rgb_mae"] for d in row["colors"].values()])),3)
        rows.append(row)
    return dict(size=[w,h],threshold=limit,results=rows,
                note="Compare only marked regions. Shadows, dark fills and highlights can change scores. Inspect details at full scale.")
