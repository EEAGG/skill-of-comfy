"""Offline editorial checks and handoff to the actual comfy plan compiler."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
import board, board_draft, checks, cutcheck, jobs, materials


def example(name):
    return json.loads(jobs.load(ROOT/"assets"/"board"/(name+".json")))


class BoardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.doc = example("fog-board")
        self.media = self.home/"media"
        self.media.mkdir()
        self.shared = self.home/"shared"
        self.shared.mkdir()
        for module in (jobs, jobs.contracts, checks):
            ctx = patch.object(module, "INPUT", self.shared)
            ctx.start()
            self.addCleanup(ctx.stop)
        for i, row in enumerate(self.doc["files"]):
            path = self.media/row["file"]
            Image.new("RGB",(64,64),(i*50,0,0)).save(path)
            row["sha256"] = materials.digest(path)
            (self.shared/path.name).write_bytes(path.read_bytes())

    def draft(self, doc, inventory=None):
        report, _, prompts = board.audit(doc,self.media)
        self.assertFalse([i for i in report["issues"] if i["level"]=="error"], report)
        plan = board_draft.build(doc,report,prompts,self.media,inventory)
        dest = self.home/"plan.json"
        jobs.dump(dest,plan)
        with patch.object(jobs,"enqueue",side_effect=AssertionError("unexpected render")):
            preview = jobs.process(dest,"check",0,False,preview=True)
        self.assertFalse(preview["submitted"])
        return plan, report, preview

    def test_replay_and_flexible_cuts(self):
        doc = example("empty-seat")
        doc["takes"][0]["shots"][1]["ms"] += 100
        plan, report, preview = self.draft(doc)
        self.assertEqual(report["coverage"]["fold"],2)
        self.assertEqual(preview["delivery"]["frames"],204)
        self.assertEqual(len(plan["steps"][0]["h3"]["checks"]),3)
        self.assertFalse(report["issues"])
        doc["stages"][0]["nodes"][0]["x"] += 1
        issues = board.audit(doc)[0]["issues"]
        self.assertTrue(any(i["where"]=="table_replay" and i["level"]=="review" for i in issues))

    def test_all_basic_modes_and_edit_order(self):
        doc = example("fog")
        doc["takes"] = doc["takes"][:3]
        doc["size"] = [576,320]
        plan, report, preview = self.draft(doc)
        self.assertEqual([s["use"] for s in plan["steps"]],["i2v","fl2v","l2v"])
        self.assertEqual(preview["delivery"]["frames"],240)
        self.assertEqual(preview["delivery"]["size"],doc["size"])
        self.assertEqual([c["first"] for c in preview["delivery"]["clips"]],[0,90,168])
        self.assertEqual(preview["h3"]["A3"]["branches"]["prompt1"]["mode"],"L2VA")
        self.assertIn("blocks_submit",report["draft"]["materials"])

    def test_inventory_and_staged_inputs(self):
        inv = materials.inventory([self.media])
        for row in inv["sources"]:
            row.update(role="reference",observation="synthetic input")
            if row["source"]["path"].endswith("Touch-2.png"):
                row.update(role="support",reason="review only")
        inv.update(continuity=dict(mode="cuts",scene="cut to shore",cuts=[84,156],forbidden=[]),
                   choice="three pictures",checks=["light after contact"])
        plan, report, preview = self.draft(self.doc,inv)
        self.assertEqual(report["draft"]["templates"],{"B":"ref3"})
        self.assertNotIn("blocks_submit",preview["materials"])
        self.assertEqual(len(preview["materials"]["bound"]),3)
        branch = preview["h3"]["B"]["branches"]["prompt1"]
        self.assertEqual(branch["cuts"],[84,156])
        self.assertEqual(branch["sources"]["<Picture 2>"],"image2")
        self.assertEqual(plan["steps"][0]["in"]["image2"],"Pair-1.png")
        self.assertEqual(branch["text"].count("subject_definitions:"),1)
        (self.shared/"Pair-1.png").write_bytes(b"different")
        with self.assertRaises(ValueError):
            self.draft(self.doc,inv)

    def test_two_references_and_one_shared_object(self):
        take = self.doc["takes"][0]
        take["assets"]["Picture"].pop()
        del take["bindings"]["<Picture 3>"]
        take["subject_definitions"] = take["subject_definitions"].replace("<Picture 3>","<Picture 2>")
        plan, report, preview = self.draft(self.doc)
        self.assertEqual(plan["steps"][0]["use"], "ref2")
        self.assertEqual(len(preview["h3"]["B"]["branches"]["prompt1"]["labels"]),2)
        self.assertTrue(any(i["level"]=="review" for i in report["issues"]))

    def test_lineage_and_version(self):
        past = copy.deepcopy(self.doc)
        self.doc["files"][0]["rev"] = "new"
        report = board.audit(self.doc,self.media,previous=past)[0]
        self.assertEqual(report["assets"]["portrait"]["derived"],["pair","pressed"])
        self.assertEqual(report["assets"]["portrait"]["affected"],["B"])
        self.assertTrue(report["assets"]["portrait"]["changes"])
        self.assertFalse(report["assets"]["beam"]["changes"])
        self.doc["files"][0]["parents"] = ["pressed"]
        self.assertTrue(any(i["level"]=="error" for i in board.audit(self.doc)[0]["issues"]))

    def test_locks_and_files(self):
        for change in [
            lambda d,t,s: s[0].update(body=s[0]["body"].replace("回答。","回答！")),
            lambda d,t,s: s[0].update(body=s[0]["body"].replace("(S1)","(S2)")),
            lambda d,t,s: s[1].update(ms=3900),
            lambda d,t,s: s[1]["beats"].remove("press"),
            lambda d,t,s: t["assets"]["Picture"].reverse(),
            lambda d,t,s: d["files"][0].update(sha256="0"*64),
        ]:
            doc = copy.deepcopy(self.doc)
            take = doc["takes"][0]
            change(doc,take,take["shots"])
            self.assertTrue(any(i["level"]=="error" for i in board.audit(doc,self.media)[0]["issues"]))

    def test_cli_no_assets_or_server(self):
        doc = example("empty-seat")
        path = self.home/"board.json"
        doc["title"] = "</script><script>unexpected()</script>"
        for n in (0,1):
            if n:
                doc["takes"][0]["shots"][0]["lines"] = []
            jobs.dump(path,doc)
            out = self.home/str(n)
            call = subprocess.run([sys.executable,"-X","utf8",ROOT/"scripts/comfy.py",
                                   "board",path,"--draft","--prompts","--out",out],
                                  cwd=self.home,capture_output=True)
            self.assertEqual(call.returncode,n,call.stderr)
            self.assertTrue((out/"audit.json").is_file())
            self.assertNotIn(doc["title"],jobs.load(out/"board.html"))
            self.assertEqual((out/"plan.json").exists(), not n)
            self.assertEqual((out/"H3-Seat-A.txt").exists(), not n)

    def test_measured_events(self):
        doc = example("fog-edit")
        self.assertFalse(cutcheck.inspect(doc)["errors"])
        doc["clips"][0]["keep"][1] = 90
        self.assertTrue(cutcheck.inspect(doc)["errors"])
