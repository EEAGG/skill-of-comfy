"""Export API templates and verify node schemas without queueing prompts."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import checks, jobs, mie
from instance import ensure, require


def check_template(graph, live, plugin):
    # Survey class/port/model availability only. No fabricated inputs reach the queue.
    test = deepcopy(graph)
    for node in test.values():
        for key, value in node["inputs"].items():
            if isinstance(value, str) and value.startswith("{{"):
                node["inputs"][key] = "survey"
    checks.validate(test, live, ("survey",))
    if live:
        checks.native_modules([test], mie=plugin)


def build(out, live=False):
    if live:
        server = ensure()
        require(server["ready"] and server.get("custom_whitelist")==["ComfyUI-Mie-Tela"],
                "Use the running H3-Dual with the single Mie-Tela whitelist")
    manifest = {}
    files = {}
    count = Counter()
    for name, spec in jobs.CAT.items():
        source = json.loads(jobs.load(jobs.ASSETS/(name+".json")))
        info = mie.route(name, source)
        row = manifest[name] = dict(title=spec["title"], **info)
        check_template(source, live, False)
        count["native"] += 1
        if info["backend"] != mie.BACKEND and not info.get("segmented"):
            continue
        row["variants"] = {}
        for variant, opts in (("default", {}), ("nvfp4-sakura", dict(precision="nvfp4", encoder="sakura")),
                              ("int8-sakura", dict(precision="int8", encoder="sakura"))):
            if info["control"] and variant == "nvfp4-sakura":
                continue
            if info.get("segmented"):opts=dict(opts,segments=True)
            graph, effective = mie.convert(name,source,opts)
            check_template(graph, live, True)
            slots = mie.slots(graph)
            require(slots.keys()==spec["inputs"].keys(), name+" missing slots")
            path = f"{variant}/{name}.api.json"
            row["variants"][variant] = dict(file=path, fill=slots, outputs=spec["outputs"], **effective)
            files[path] = json.dumps(graph,ensure_ascii=False,indent=2)
            count[variant] += 1
    files["manifest.json"] = json.dumps(manifest,ensure_ascii=False,indent=2)
    files["README.md"] = """# ComfyUI-Mie-Tela API 模板

三组模板按模型选一份使用。default 保留原配方文本编码器，另两组明确指定 Sakura。ControlNet 只提供 INT8。
每个文件是 Comfy API 图，需要替换所有双花括号占位符，包括保存前缀。manifest.json 列出每个模板的输入、输出、模型、重映射与原生保留项。
推荐用配套技能 draft 和 plan 处理素材、生成结构化提示词和审核。直接提交填好的 API 图前用 run 文件 --mie-tela --live 检查。
详见 mie-tela.md。文件不含权重、原始输入或用户历史。
"""
    files["mie-segments.md"] = jobs.load(jobs.WIKI/"mie-segments.md")
    files["mie-tela.md"] = jobs.load(jobs.WIKI/"mie-tela.md")
    out.mkdir(exist_ok=True, parents=True)
    path = out/"mie-tela-workflows.zip"
    with ZipFile(path.with_suffix(".tmp"),"w") as z:
        for key, text in sorted(files.items()):
            z.writestr(ZipInfo("mie-tela-workflows/"+key),text.encode("utf8"),compress_type=ZIP_DEFLATED)
    with ZipFile(path.with_suffix(".tmp")) as z:
        require(z.testzip() is None,"Archive failed integrity check")
    path.with_suffix(".tmp").replace(path)
    return dict(archive=str(path),check="live schema" if live else "offline links",counts=dict(count))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true")
    print(json.dumps(build(ROOT/"dist",parser.parse_args().live),ensure_ascii=False))
