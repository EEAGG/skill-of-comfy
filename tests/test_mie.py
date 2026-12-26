"""Exercise the catalog and plugin gating without a GPU or server."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"scripts"),str(ROOT/"tools")]
import checks, comfy, instance, jobs, mie, package_mie, review


def graph(name):
    return json.loads(jobs.load(jobs.ASSETS/(name+".json")))


def nodes(g, cls):
    return [n["inputs"] for n in g.values() if n["class_type"]==cls]


class Mie(unittest.TestCase):
    def test_every_workflow(self):
        for name,spec in jobs.CAT.items():
            with self.subTest(name=name):
                src=graph(name)
                route=comfy.mie_route(name)
                if route["backend"]=="native" and not route.get("segmented"):
                    self.assertRaises(ValueError,mie.convert,name,src,{})
                    continue
                g,info=mie.convert(name,src,{"segments":True} if route.get("segmented") else {})
                self.assertEqual(src,graph(name))
                self.assertEqual(mie.slots(g).keys(),spec["inputs"].keys())
                for output,kind in spec["outputs"].values():
                    self.assertEqual(g[output]["class_type"],"Save"+kind.title())
                self.assertFalse(any(nodes(g,c) for c in ("KSampler","SamplerCustomAdvanced","VAEDecode",
                    "MiniMaxH3AddGuide","MiniMaxH3ImageConditioning","MiniMaxH3ContextWindows")))
                self.assertEqual(info["precision"],"int8" if info["control"] else "nvfp4")
                self.assertEqual(info["text_encoder"],nodes(src,"CLIPLoader")[0]["clip_name"])
                package_mie.check_template(g,False,True)

    def test_bundle(self):
        with tempfile.TemporaryDirectory() as d:
            r=package_mie.build(Path(d))
            self.assertEqual(r["counts"],{"native":54,"default":43,"nvfp4-sakura":37,"int8-sakura":43})
            with ZipFile(r["archive"]) as z:
                doc=json.loads(z.read("mie-tela-workflows/manifest.json"))
                self.assertEqual(set(doc),set(jobs.CAT))
                self.assertNotIn("nvfp4-sakura",doc["pose"]["variants"])
                self.assertTrue(doc["cw-story"]["variants"]["default"]["segments"])

    def test_locks_and_pins(self):
        for name,indices in (("cw-fl",[479]),("cw-keys",[120,240,360,479]),("guide2",[26,69]),("contact",[34,66,92,136])):
            g,info=mie.convert(name,graph(name),{})
            self.assertEqual(info["pins"],indices)
            self.assertEqual(info["steps"],4)
            refs=nodes(g,"MieTelaRef2VAReferencesV2")[0]
            link=refs["frame_pins"]
            for frame in reversed(indices):
                pin=g[link[0]]["inputs"]
                self.assertEqual(pin["frame_indices.start"],frame)
                link=pin.get("frame_pins")
            self.assertIsNone(link)
            self.assertIn("lock_first_frame",refs)
            if name.startswith("cw-"):
                self.assertNotIn("lock_last_frame",refs)
                self.assertEqual(nodes(g,"ImageFromBatch")[0]["length"],480)
                self.assertEqual(nodes(g,"MieTelaWindowSettings")[0]["window_overlap"],5)
            else:
                self.assertIn("lock_last_frame",refs)

    def test_audio(self):
        for name,mode in (("fl2v","none"),("dialogue","forced"),("guide-audio","forced"),
                          ("audio-fl","generate"),("audio-i2v","generate")):
            g,info=mie.convert(name,graph(name),{})
            self.assertEqual(info["audio_mode"],mode)
            if mode=="forced":
                self.assertEqual(nodes(g,"CreateVideo")[0]["audio"],["205",0])
                self.assertEqual(info["audio_input"],"source_audio")
            if mode=="generate":
                self.assertEqual(info["audio_input"],"reference_audio")
        src=graph("audio-i2v")
        src["31"]["inputs"]["frame_idx"]=1
        self.assertRaisesRegex(ValueError,"frame 0",mie.convert,"audio-i2v",src,{})

    def test_multi_image_and_sheet(self):
        g,_=mie.convert("keys5",graph("keys5"),{})
        self.assertEqual(len(nodes(g,"MieTelaImageV2")),5)
        g,_=mie.convert("character-sheet",graph("character-sheet"),{})
        self.assertEqual(len(nodes(g,"MieTelaRef2VASamplerV2")),2)
        self.assertEqual(len(nodes(g,"SaveImage")),11)
        self.assertEqual(nodes(g,"MieTelaRef2VAReferencesV2")[1]["reference_images.ref_image_8"],["74",0])

    def test_control(self):
        src=graph("pose")
        self.assertRaisesRegex(ValueError,"requires int8",mie.convert,"pose",src,{"precision":"nvfp4"})
        g,info=mie.convert("pose",src,{"encoder":"sakura"})
        self.assertEqual(nodes(g,"MieTelaControlNetSettings")[0]["control"],["26",0])
        self.assertEqual(info["text_encoder"],mie.ENCODERS["sakura"])
        self.assertFalse(nodes(g,"MieTelaWindowSettings"))
        self.assertEqual(len(nodes(g,"SaveVideo")),2)
        self.assertRaises(ValueError,mie.settings,{"precision":"bf16"})
        self.assertRaises(ValueError,mie.settings,{"unknown":1})

    def test_chain_choices(self):
        for names,backends in ((["20s"],["mie-tela","mie-tela"]),(["motion-reuse"],["native","mie-tela"]),
                (["style-motion"],["native","mie-tela"]),(["cast-talk"],["mie-tela"]*2),
                (["asset-action-late"],["mie-tela"]*3),(["character-sheet","cw-character"],["mie-tela","native"])):
            p=jobs.draft(names)
            mie.configure(p,comfy.mie_route,{})
            self.assertEqual([s.get("backend","native") for s in p["steps"]],backends)
        self.assertEqual(jobs.draft(["keys5","cw-keys"])["steps"][1]["in"]["image5"],"@keys.out5")
        self.assertEqual(jobs.draft(["character-sheet","ref3"])["steps"][1]["in"]["image3"],"@p1.out5")
        self.assertRaises(ValueError,mie.configure,jobs.draft(["cw-drama"]),comfy.mie_route,{})

    def test_module_origins(self):
        g={"1":{"class_type":"MieTelaImageV2"}}
        for origin,api in (("custom_nodes.other",False),("nodes",False),("",False),
                           ("custom_nodes.ComfyUI-Mie-Tela",True)):
            with patch.object(checks,"schema",return_value=dict(python_module=origin,api_node=api)):
                self.assertRaises(ValueError,checks.native_modules,[g],mie=True)
        with patch.object(checks,"schema",return_value=dict(python_module="custom_nodes.ComfyUI-Mie-Tela")):
            checks.native_modules([g],mie=True)
            self.assertRaises(ValueError,checks.native_modules,[g])
        args="--listen 0.0.0.0 --port 8188 --cuda-device 1 --offline --disable-all-custom-nodes"
        enabled=args+" --whitelist-custom-nodes ComfyUI-Mie-Tela"
        self.assertEqual(instance.launch_args(enabled)[-1],"ComfyUI-Mie-Tela")
        self.assertRaises(ValueError,instance.launch_args,enabled+" other")

    def test_preflight_and_no_enqueue(self):
        with tempfile.TemporaryDirectory() as d, patch.object(jobs,"enqueue") as queue:
            file=Path(d)/"plan.json"
            p=jobs.draft(["image-awq"])
            p["steps"][0]["in"]["prompt1"]="Blue lake."
            mie.configure(p,comfy.mie_route,dict(encoder="sakura"))
            jobs.dump(file,p)
            r=jobs.process(file,"check",0,False)
            self.assertFalse(r["submitted"])
            self.assertEqual(r["mie_tela"]["p1"]["text_encoder"],mie.ENCODERS["sakura"])
            self.assertRaisesRegex(ValueError,"native-only",jobs.process,file,"submit",0,True,native_only=True)
            with patch.object(jobs,"ensure",return_value={"ready":True,"custom_whitelist":["tela-comfyui"]}):
                self.assertRaisesRegex(ValueError,"whitelist",jobs.process,file,"submit",0,True)
            self.assertFalse(review.folder(file).exists())
            jobs.dump(file,{"1":{"class_type":"MieTelaImageV2","inputs":{}}})
            self.assertRaisesRegex(ValueError,"--mie-tela",jobs.process,file,"check",0,False,raw=True)
            queue.assert_not_called()
