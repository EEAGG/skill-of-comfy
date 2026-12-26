"""Exercise the final, retained timeline and graph bindings without a GPU."""
import tempfile
import unittest
from pathlib import Path

from test_h3 import fill, template
from test_mie import nodes
import comfy, drama, h3, instance, jobs, mie, review, windows


class Segments(unittest.TestCase):
    def test_story_and_discarded_cue(self):
        p=fill(jobs.draft(["20s"],size="576x320"))
        keys,film=p["steps"]
        for i in range(1,6):
            keys["in"][f"prompt{i}"]="A courier holds a letter."
        mie.configure(p,comfy.mie_route,dict(encoder="sakura"))
        film["in"]["prompt2"]+=" [Shot 2] At 00:01.000, close-up on the letter."
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"story.json"
            jobs.dump(path,p)
            r=jobs.process(path,"check",0,False,preview=True)
            info=r["mie_tela"]["film"]
            self.assertEqual(info["segments"][-1]["marks"],{"479":122})
            self.assertEqual(r["timelines"]["film"]["frames"],480)
            self.assertEqual(r["h3"]["film"]["segment_seams"],[124,243,362])
            prompts=r["h3"]["film"]["segment_prompts"]
            self.assertEqual([s.startswith(h3.alignment("I2VA",0,1)) for s in prompts],[True,False,False,False])
            self.assertEqual(r["h3"]["film"]["branches"]["prompt2"]["cuts"],[143])
            report=dict(r["h3"]["film"],timeline=r["timelines"]["film"])
            self.assertIn(142,review.targets(report,film["h3"]))
            film["in"]["prompt2"]=film["in"]["prompt2"].replace("00:01.000","00:00.100")
            jobs.dump(path,p)
            self.assertRaisesRegex(ValueError,"discarded",jobs.process,path,"check",0,False)
            film["in"]["prompt2"]=film["in"]["prompt2"].replace("00:00.100","00:01.000")
            film["h3"]["cues"]=[dict(frame=120,slot="prompt2",object="letter",before="desk",after="hand")]
            jobs.dump(path,p)
            self.assertRaisesRegex(ValueError,"does not cover frame",jobs.process,path,"check",0,False)

    def test_character_pins(self):
        g,info=mie.convert("cw-character",template("cw-character"),dict(segments=True,hold=148,overlap_cap=5))
        self.assertEqual(len(info["pins"]),5)
        self.assertEqual(nodes(g,"RepeatImageBatch")[0]["amount"],5)
        self.assertTrue(any(r["marks"].get("146")==61 and r["inherited"]==5 and r["overlap"]==39
                            for r in info["segments"]))
        for ref in nodes(g,"MieTelaRef2VAReferencesV2"):
            self.assertEqual(sum(k.startswith("reference_images.") for k in ref),9)
        for hold in (0,148.5,147):
            self.assertRaises(ValueError,mie.convert,"cw-character",template("cw-character"),dict(segments=True,hold=hold))
        self.assertRaisesRegex(ValueError,"crosses",mie.convert,"cw-story",template("cw-story"),dict(hold=479))

    def test_pose_controls_and_shared_slot(self):
        for name in ("cw-pose","cw-drama"):
            src=template(name)
            self.assertRaisesRegex(ValueError,"--segments",mie.convert,name,src,{})
            self.assertRaisesRegex(ValueError,"int8",mie.convert,name,src,dict(segments=True,precision="nvfp4"))
            g,info=mie.convert(name,src,dict(segments=True,control_end=.75,ram=20))
            frames=480 if name=="cw-pose" else 449
            self.assertEqual(info["frames"],frames)
            self.assertEqual(nodes(g,"MieTelaRuntimeSettingsV2")[0]["ram_budget.amount"],20)
            self.assertEqual(len(nodes(g,"MieTelaJoinH3Segments")),3)
            slot,field=mie.slots(g)["prompt1"].split(".",1)
            self.assertEqual(g[slot]["inputs"][field],"{{prompt1}}")
            self.assertEqual([x["prompt"] for x in nodes(g,"MieTelaRef2VASamplerV2")],[[slot,0]]*4)
            controls=nodes(g,"MieTelaControlNetSettings")
            self.assertEqual([x["end"] for x in controls],[.75]*4)
            crops=[g[x["control"][0]]["inputs"] for x in controls]
            self.assertEqual([c["batch_index"] for c in crops],[r["start"] for r in info["segments"]])
            self.assertEqual(crops[-1]["length"]+crops[-1]["batch_index"],frames)
            g["dup"]=g[slot]
            self.assertRaisesRegex(ValueError,"Ambiguous",mie.slots,g)

    def test_drama_local_prompts_and_audio(self):
        for sound in drama.SOUND:
            src=template("cw-drama")
            step=fill(jobs.draft(["cw-drama"],guides="32,72,107",sound=sound))["steps"][0]
            drama.bind(step,jobs.CAT["cw-drama"],src)
            for field,value in windows.pose_timing(124).items():
                node,key=field.split(".")
                src[node]["inputs"][key]=value
            src["7"]["inputs"]["prompt"]=step["in"]["prompt1"]
            h3.compile_fields(src,"cw-drama",step["h3"])
            opts=dict(segments=True,prompts=["The courier rises.","The courier bows."])
            g,info=mie.convert("cw-drama",src,opts)
            self.assertEqual(info["pins"],[0,32,72,107])
            self.assertEqual(g["46"]["inputs"]["audio"]==["70",0],sound=="original")
            refs=nodes(g,"MieTelaRef2VAReferencesV2")
            self.assertEqual(len(refs),2)
            for ref in refs:
                self.assertEqual("source_audio" in ref,sound=="original")
                self.assertEqual("reference_audio" in ref,sound=="guide")
            for j,x in enumerate(nodes(g,"MieTelaRef2VASamplerV2")):
                self.assertIn(opts["prompts"][j],x["prompt"])
                self.assertIn("Warm cel animation.",x["prompt"])
                self.assertIn("Paper rustles.",x["prompt"])
            opts["prompts"].pop()
            self.assertRaisesRegex(ValueError,"one local",mie.convert,"cw-drama",src,opts)

    def test_explicit_options(self):
        plan=jobs.draft(["cw-story","cw-pose"])
        mie.configure(plan,comfy.mie_route,dict(segments=True,control_end=.5))
        self.assertNotIn("control_end",plan["steps"][0]["tela"])
        self.assertEqual(plan["steps"][1]["tela"]["control_end"],.5)
        args="--listen 127.0.0.1 --port 8188 --cuda-device 1 --offline --disable-all-custom-nodes"
        self.assertRaisesRegex(ValueError,"whitelist",instance.launch_args,args+
            " --whitelist-custom-nodes ComfyUI-Mie-Tela --whitelist-custom-nodes tela-comfyui")
