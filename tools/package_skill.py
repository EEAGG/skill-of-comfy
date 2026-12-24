"""Build a standalone Codex skill from the repository's single source tree."""
import json
from pathlib import Path
import re
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def files():
    # Never bundle project folders, render outputs, inventories or machine-local settings.
    yield from ("SKILL.md", "LICENSE", "comfy.cmd", "agents/openai.yaml", "references/catalog.json")
    for pattern in ("scripts/*.py", "references/*.md"):
        for path in sorted(ROOT.glob(pattern)):
            yield path.relative_to(ROOT).as_posix()
    catalog = json.loads((ROOT / "references/catalog.json").read_text(encoding="utf-8-sig"))
    for name in sorted(catalog):
        if not re.fullmatch("[a-z0-9-]+", name):
            raise ValueError(f"Invalid workflow name {name}")
        yield f"assets/{name}.json"
        yield f"references/cards/{name}.md"
    for name in ("template.html", "empty-seat.json", "fog-board.json", "fog-edit.json", "fog.json"):
        yield "assets/board/" + name


def build(out):
    entry = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    name = re.search(r"^name: ([a-z0-9-]+)$", entry.split("---", 2)[1], re.M)[1]
    members = set(files())
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{name}.zip"
    with tempfile.TemporaryDirectory(dir=out) as temp:
        archive = Path(temp) / target.name
        with ZipFile(archive, "w") as z:
            for rel in sorted(members):
                path = (ROOT / rel).resolve(strict=True)
                if not path.is_relative_to(ROOT):
                    raise ValueError(f"Unexpected external resource {rel}")
                data = path.read_bytes()
                if rel.endswith(".md"):
                    for href in re.findall(r"\]\(([^)#]+)", data.decode("utf-8")):
                        if "://" not in href:
                            ref = (path.parent / href).resolve().relative_to(ROOT).as_posix()
                            if ref not in members:
                                raise ValueError(f"Missing link in {rel}: {href}")
                z.writestr(ZipInfo(f"{name}/{rel}"), data, compress_type=ZIP_DEFLATED, compresslevel=9)
        with ZipFile(archive) as z:
            if z.testzip() is not None:
                raise ValueError("Archive integrity check failed")
        archive.replace(target)
    return target


if __name__ == "__main__":
    print(build(ROOT / "dist"))
