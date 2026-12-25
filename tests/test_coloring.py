"""Offline checks on tiny synthetic masks and swatches."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import contracts, inkcheck, jobs, library, materials


class Coloring(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        ctx = patch.object(contracts, "INPUT", self.root)
        ctx.start()
        self.addCleanup(ctx.stop)
        self.ink = self.root/"ink.png"
        self.paint = self.root/"paint.png"
        self.draw(self.ink, 2)
        self.draw(self.paint, 2, (180, 200, 220))
        self.regions = {"lines": {"stroke": [0, 0, 12, 8]}}
        self.g = json.loads(jobs.load(jobs.ASSETS/"reink.json"))
        for i, path in enumerate([self.ink, self.paint], 1):
            self.g[str(i)]["inputs"]["image"] = path.name

    def draw(self, path, x, bg="white"):
        img = Image.new("RGB", (12, 8), bg)
        img.paste((0, 0, 0), (x, 1, x+1, 7))
        img.save(path)

    def routes(self):
        doc = materials.inventory([self.ink, self.paint], "image")
        for item in doc["sources"]:
            item.update(role="reference", observation="Vertical ink on a flat background")
        return {v["template"] for v in materials.routes(doc, jobs.CAT, jobs.ASSETS)["candidates"]}

    def test_find_and_size(self):
        self.assertIn("wiki coloring", library.find(jobs.CAT, "线稿上色")[0])
        self.assertIn("reink", self.routes())
        contracts.check("reink", self.g)
        Image.new("RGB", (10, 9)).save(self.paint)
        self.assertNotIn("reink", self.routes())
        self.assertIn("duo", self.routes())
        with self.assertRaisesRegex(ValueError, "identical size"):
            contracts.check("reink", self.g)
        with self.assertRaisesRegex(ValueError, "dimensions"):
            inkcheck.measure(self.ink, [self.paint], self.regions)

    def test_alpha(self):
        for path in (self.paint, self.ink):
            Image.new("RGBA", (12, 8), (0, 0, 0, 128)).save(path)
            with self.assertRaisesRegex(ValueError, "opaque"):
                contracts.check("reink", self.g)
            with self.assertRaisesRegex(ValueError, "transparency"):
                inkcheck.pixels(path)
            self.draw(path, 2)

    def test_kernel_and_blends(self):
        for node, key, bad in [("3", "kernel_size", (1, 4, 5.5, 1001)),
                               ("4", "blend_factor", (-0.1, 2)),
                               ("5", "blend_factor", (-1, 1.1))]:
            params = self.g[node]["inputs"]
            original = params[key]
            for v in bad:
                params[key] = v
                with self.assertRaises(ValueError):
                    contracts.check("reink", self.g)
            params[key] = original

    def test_symmetric_distance_and_color(self):
        self.regions["colors"] = {"paper": {"sample": [8, 0, 12, 8], "target": [4, 0, 7, 8]}}
        def score():
            return inkcheck.measure(self.ink, [self.paint], self.regions, self.ink)["results"][0]
        first = score()
        self.assertEqual(first["mean_rgb_mae"], 55)
        self.assertEqual(first["lines"]["stroke"]["exact_f1"], 1)
        self.draw(self.paint, 4)
        self.assertEqual(score()["lines"]["stroke"]["added_gt2"], 0)
        self.draw(self.paint, 6)
        line = score()["lines"]["stroke"]
        self.assertEqual([line[k] for k in ("exact_f1", "dark_ratio", "added_gt2", "missed_gt2")],
                         [0, 1, 6, 6])
        Image.new("RGB", (12, 8), "white").save(self.paint)
        self.assertEqual(score()["lines"]["stroke"]["missed_gt2"], 6)

    def test_invalid_regions(self):
        for obj in (None, [], {}, {"threshold": False, **self.regions},
                    {"lines": {"empty": [0, 0, 2, 2]}}, {"lines": {" ": [0, 0, 12, 8]}},
                    {"lines": {"bad": [0, 1, 13, 8]}}, {"colors": {"a": {}}}):
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                inkcheck.measure(self.ink, [self.paint], obj)

    def test_gray_color_inputs_and_controls(self):
        self.assertIn("wiki grayscale", library.find(jobs.CAT, "灰度填色")[0])
        self.assertIn("gray-color", self.routes())
        graph = json.loads(jobs.load(jobs.ASSETS/"gray-color.json"))
        for i, path in enumerate([self.ink, self.paint], 1):
            graph[str(i)]["inputs"]["image"] = path.name
        contracts.check("gray-color", graph)
        for key in ("5", "7"):
            for bad in (-0.01, 1.1):
                graph[key]["inputs"]["blend_factor"] = bad
                with self.assertRaisesRegex(ValueError, "blend_factor"):
                    contracts.check("gray-color", graph)
            graph[key]["inputs"]["blend_factor"] = 0.0
        contracts.check("gray-color", graph)
        Image.new("RGBA", (12, 8), (0, 0, 0, 64)).save(self.paint)
        with self.assertRaisesRegex(ValueError, "opaque"):
            contracts.check("gray-color", graph)
        Image.new("RGB", (10, 8)).save(self.paint)
        self.assertNotIn("gray-color", self.routes())
        with self.assertRaisesRegex(ValueError, "identical size"):
            contracts.check("gray-color", graph)

    def test_tone_metrics(self):
        areas = {"tones": {"test": [0, 0, 12, 8]}}
        def scores():
            return inkcheck.measure(self.ink, [self.paint], areas)["results"][0]["tones"]["test"]
        self.draw(self.paint, 2)
        self.assertEqual(scores()["edge_cosine"], 1)
        self.assertEqual(scores()["y_mae"], 0)
        self.assertEqual(scores()["extreme_pct"], 100)
        self.draw(self.paint, 6)
        self.assertLess(scores()["edge_cosine"], 0.1)
        Image.new("RGB", (12, 8), (160, 160, 160)).save(self.ink)
        Image.new("RGB", (12, 8), (115, 115, 115)).save(self.paint)
        self.assertEqual(scores(), dict(y_mae=45, y_bias=-45, edge_cosine=None, extreme_pct=0))
        for bad in ([], {"x": [0, 0, 14, 8]}, {"": [0, 0, 1, 1]}):
            with self.assertRaises(ValueError):
                inkcheck.measure(self.ink, [self.paint], {"tones": bad})
