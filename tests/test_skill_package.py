"""Check discoverability and offline use outside the development checkout."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package_skill


class SkillPackage(unittest.TestCase):
    def test_reference_reachability(self):
        pending = [ROOT / "SKILL.md"]
        visited = set()
        while pending:
            page = pending.pop().resolve()
            if page in visited:
                continue
            visited.add(page)
            for link in re.findall(r"\]\(([^)#]+)", page.read_text(encoding="utf-8-sig")):
                if "://" not in link and link.endswith(".md"):
                    pending.append(page.parent / link)
        self.assertFalse(set((ROOT/"references").rglob("*.md")) - visited)

    def test_installed_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder) / "离线 试用"
            archive = package_skill.build(work)
            first = hashlib.sha256(archive.read_bytes()).digest()
            self.assertEqual(first, hashlib.sha256(package_skill.build(work).read_bytes()).digest())
            with ZipFile(archive) as z:
                for name in z.namelist():
                    parts = Path(name).parts
                    self.assertEqual(parts[0], "comfyui-desktop")
                    self.assertNotIn(parts[1], {"tests","tools","README.md",".git","wiki"})
                z.extractall(work)
            skill = work / "comfyui-desktop"

            def call(*args):
                result = subprocess.run([sys.executable, "-E", "-s", "-B", "-X", "utf8",
                                         skill/"scripts/comfy.py", *args],
                                        cwd=work, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout.strip()

            self.assertEqual(call("wiki"), (skill/"references/index.md").read_text(encoding="utf-8").strip())
            card = json.loads(call("show", "ref3"))["card"]
            self.assertTrue((skill/card).is_file())
            call("board", "assets/board/empty-seat.json", "--draft", "--out", "新计划")
            self.assertTrue((work/"新计划"/"board.html").is_file())
            preview = json.loads(call("plan","新计划/plan.json","--preview"))
            self.assertFalse(preview["submitted"])
            self.assertEqual(preview["delivery"]["frames"],204)
            legacy = json.loads(call("cutcheck","examples/board/fog-edit.json"))
            self.assertEqual(legacy["frames"],240)
            self.assertFalse(legacy["errors"])
