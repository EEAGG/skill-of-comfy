"""Offline checks for the complete installed catalog, including legacy templates."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import drama, jobs, library, notes


class Catalog(unittest.TestCase):
    def test_assets_and_parameter_cards(self):
        self.assertEqual(set(jobs.CAT),{f.stem for f in jobs.ASSETS.glob("*.json")})
        self.assertEqual(set(jobs.CAT),{f.stem for f in (jobs.WIKI/"cards").glob("*.md")})
        for name,spec in jobs.CAT.items():
            with self.subTest(template=name):
                graph=json.loads(jobs.load(jobs.ASSETS/(name+".json")))
                self.assertEqual(len(graph),spec["nodes"])
                for slot,field in spec["inputs"].items():
                    node,key=field.split(".",1)
                    self.assertEqual(graph[node]["inputs"][key],"{{"+slot+"}}")
                for field,default in spec["params"].items():
                    node,key=field.split(".",1)
                    self.assertEqual(graph[node]["inputs"][key],default)
                for node in graph.values():
                    for value in node["inputs"].values():
                        if isinstance(value,list):
                            self.assertIn(value[0],graph)
                card=library.describe(name,spec)
                if name=="cw-drama":
                    spec=drama.export_spec(spec)
                annotated=notes.annotate(name,graph,spec,card["purpose"],card["choice"])
                for node,kind in spec["outputs"].values():
                    self.assertIn("title",annotated[node]["_meta"])
                    self.assertIn(kind,("image","video","audio"))

    def test_drafts_and_shortcuts(self):
        listed=[n for names,*_ in library.FAMILIES for n in names.split()]
        self.assertCountEqual(listed,[n for n,s in jobs.CAT.items() if not s.get("legacy")])
        for name in [*jobs.CAT,"20s","motion-long","drama","motion-reuse","style-motion","cast-talk","asset-action"]:
            with self.subTest(template=name):
                plan=jobs.draft([name])
                available={}
                for step in plan["steps"]:
                    for slot,value in step["in"].items():
                        if value.startswith("@"):
                            key,port=value[1:].split(".")
                            self.assertTrue(slot.startswith(available[key][port][1]))
                    available[step["id"]]=jobs.CAT[step["use"]]["outputs"]
                self.assertEqual(set(jobs.draft_info(plan)),{s["id"] for s in plan["steps"] if "h3" in s})

    def test_local_links_and_example(self):
        pages=[*jobs.WIKI.rglob("*.md"),jobs.ROOT/"SKILL.md",jobs.ROOT/"README.md"]
        for page in pages:
            for target in re.findall(r"\]\(([^)#]+)",jobs.load(page)):
                if "://" not in target:
                    self.assertTrue((page.parent/target).is_file(),(page,target))
        example=re.search(r"```json\s+(.+?)```",jobs.load(jobs.WIKI/"compose.md"),re.S)[1]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"shot.json"
            jobs.dump(path,json.loads(example))
            result=jobs.process(path,"check",0,False,preview=True)
            self.assertFalse(result["submitted"])
            self.assertIn("motion",result["h3"])
