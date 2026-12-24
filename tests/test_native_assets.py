"""Offline tests of the native-only gate, shot wiring and review policy."""
import json
from unittest.mock import patch
from test_planning import Fixture
import checks, instance, jobs, materials, review


class NativeAssets(Fixture):
    def test_origins(self):
        graphs=[{"1":{"class_type":"A"}},{"2":{"class_type":"B"}}]
        ok={"python_module":"nodes"}
        with patch.object(checks,"schema",side_effect=[ok,{"python_module":"comfy_extras.nodes_audio"}]):
            self.assertEqual(checks.native_modules(iter(graphs)),{"A":"nodes","B":"comfy_extras.nodes_audio"})
        for bad in (dict(ok,api_node=True),{"python_module":"custom_nodes.foo"},{"python_module":"comfy_extras_other"},{}):
            with patch.object(checks,"schema",side_effect=[ok,bad]):
                self.assertRaisesRegex(ValueError,"only: B",checks.native_modules,graphs)

    def test_desktop_exception_never_added_at_launch(self):
        args="--listen 0.0.0.0 --port 8188 --cuda-device 1 --offline --disable-all-custom-nodes"
        white=" --whitelist-custom-nodes "
        expected=instance.launch_args(args)
        self.assertEqual(expected[1],"127.0.0.1")
        self.assertEqual(instance.launch_args(args+white+"tela-comfyui"),expected)
        for tail in ("unknown","tela-comfyui unknown","tela-comfyui"+white+"tela-comfyui"):
            self.assertRaises(ValueError,instance.launch_args,args+white+tail)
        with patch.object(instance,"request",return_value={"system":{"argv":["main.py",*expected,
                "--whitelist-custom-nodes","tela-comfyui","other"]}}):
            self.assertRaisesRegex(ValueError,"whitelist",instance.inspect,1,expected)

    def test_all_steps_checked_before_first_enqueue(self):
        p=jobs.draft(["image-awq","image-sakura"])
        for s in p["steps"]:s["in"]["prompt1"]="A single ceramic jar."
        jobs.dump(self.path,p)
        def reject(graphs):
            self.assertEqual(len(list(graphs)),2)
            raise ValueError("unsupported origin")
        with patch.object(jobs,"ensure",return_value={"ready":True,"custom_whitelist":["tela-comfyui"]}), \
                patch.object(jobs,"native_modules",side_effect=reject), patch.object(jobs,"enqueue") as enqueue:
            self.assertRaisesRegex(ValueError,"unsupported origin",jobs.process,self.path,"submit",0,True)
            enqueue.assert_not_called()
            self.assertFalse((review.folder(self.path)/"state.json").exists())

    def test_asset_routes_and_holds(self):
        doc=self.sources(2)
        for r in doc["sources"]:r["role"]="reference"
        def candidates():
            return {c["template"] for c in materials.routes(doc,jobs.CAT,jobs.ASSETS)["candidates"]}
        for name,frames in (("asset-action",[56]),("asset-action-late",[32,56])):
            self.assertIn(name,candidates())
            plan=jobs.draft([name])
            plan["materials"]=doc
            a,b,c=plan["steps"]
            a["in"].update(image1="1.png",image2="2.png",prompt1="Woman on right, switch on left.")
            b["in"]["prompt1"]="Press the switch and hold."
            c["in"]["prompt1"]="The woman presses the switch once and holds it."
            c["h3"].update(overall_soundscape="One click.",non_diegetic_music="N/A")
            jobs.dump(self.path,plan)
            result=jobs.process(self.path,"check",0,False,preview=True)
            self.assertEqual(result["materials"]["bound"],{1:["p1.image1"],2:["p1.image2"]})
            self.assertEqual(result["h3"]["p3"]["guide_frames"],frames)
            self.assertEqual(result["h3"]["p3"]["frames"],124)
            self.assertEqual(c["in"]["image2"],"@p2.out1")
            self.assertEqual(c["in"]["image"+str(2+len(frames))],"@p2.out1")
            if len(frames)==2:self.assertEqual(c["in"]["image3"],"@p1.out1")
        doc["minimum_seconds"]=6
        self.assertNotIn("asset-action",candidates())
        self.assertNotIn("asset-action-late",candidates())

    def test_silent_primary_video(self):
        plan=jobs.draft(["fl2v"])
        plan["materials"]=self.sources(2)
        s=plan["steps"][0]
        s["in"].update(image1="1.png",image2="2.png",prompt1="A blue cube rolls.")
        s["h3"].update(overall_soundscape="N/A",non_diegetic_music="N/A")
        jobs.dump(self.path,plan)
        report=jobs.process(self.path,"check",0,False,preview=True)["h3"]["p1"]
        self.assertFalse(report["audio_required"])
        self.assertTrue(any("Silent" in w for w in report["warnings"]))

    def test_patch_geometry(self):
        g=json.loads(jobs.load(jobs.ASSETS/"patch.json"))
        for k,v in (("5.top",262),("6.y",-2),("6.x",1.5)):
            i,key=k.split(".")
            with patch.dict(g[i]["inputs"],{key:v}):
                self.assertRaisesRegex(ValueError,"patch",jobs.contracts.check,
                                       "patch",g,("{{image1}}","{{image2}}"))
