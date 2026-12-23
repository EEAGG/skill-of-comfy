"""Offline regression suite. Run in Desktop's Python with -B -m unittest discover -s tests."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import h3
import checks
import jobs
import review
import windows


def template(name):
    return json.loads(jobs.load(jobs.ASSETS / (name + ".json")))


def fill(plan):
    for step in plan["steps"]:
        if "h3" not in step:
            continue
        f = step["h3"]
        f.update(overall_soundscape="Paper rustles.", non_diegetic_music="N/A")
        labels = [k for k in step["in"] if k.startswith("image")]
        if "summary" in f:
            f.update(summary="A courier lifts a letter.", retention_analysis="Preserve the courier's jacket.")
        char = step["use"] == "cw-character"
        if "subject_definitions" in f:
            f["subject_definitions"] = "<Subject 1> is the courier in " + " and ".join(
                f"<Picture {j}>" for j in range(1, len(labels)+1)) + "."
        for k in step["in"]:
            if not k.startswith("prompt"):
                if not step["in"][k]:
                    step["in"][k] = "x.png"
                continue
            i = int(k[6:])
            body = f"Static medium shot. The courier moves {i} steps."
            if char:
                if i <= 9:
                    body = f"<Picture {i}> defines the courier's clothing."
                if i == 10:
                    body = "Flat cel animation in warm light."
            elif "subject_definitions" in f:
                body = "Warm cel animation. [Shot 1] <Subject 1> turns. " + body
            elif labels:
                body += " Preserve the jacket from <Picture 1>."
            step["in"][k] = body
    return plan


class TimelineTests(unittest.TestCase):
    def test_known_windows(self):
        result = windows.schedule(720, 124, 5, 4, [0,180,360,540,719])
        self.assertEqual(result["sampled"], 736)
        self.assertEqual(result["regions"], [1,1,2,3,3,4,4])
        self.assertEqual([w["first"] for w in result["spans"]], [0,119,238,357,476,595,612])
        self.assertEqual(result["spans"][-1]["overlap"], 107)
        self.assertEqual(result["spans"][-1]["seconds"], [25.5,30.0])
        self.assertEqual(result["spans"][2]["guides"], [360])
        self.assertEqual(result["spans"][3]["guides"], [360])
        self.assertEqual(windows.schedule(480,124,5,4)["regions"], [1,2,3,4])
        self.assertRaises(ValueError, windows.schedule, 100,124,5,4)

    def test_all_durations_against_latent_grid(self):
        for n in range(5,3593,7):
            for overlap in (5,39):
                t = windows.schedule(n,124,overlap,1)
                tokens = 2 + ((n+11)//17)*5
                start = 0
                for span in t["spans"]:
                    self.assertEqual(start//5*17, span["first"])
                    start = min(tokens-37, start+37-(2+(overlap-5)//17*5))
                self.assertEqual(t["spans"][-1]["visible_last"], n-1)

    def test_source_and_character(self):
        self.assertEqual(windows.check(template("cw-pose"))["guide_frames"], [0])
        self.assertEqual(windows.check(template("cw-drama"))["guide_frames"][-1],398)
        info = jobs.draft_info(jobs.draft(["cw-character"], "12"))["p1"]
        self.assertEqual(info["timeline"]["guide_frames"][-1],287)
        self.assertEqual(info["timeline"]["spans"][0]["slot"],"prompt11")
        g = template("cw-story")
        g["15"]["inputs"]["batch_index"] = 1
        self.assertRaises(ValueError, windows.check, g)


class PlanTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "film.json"
        from PIL import Image
        Image.new("RGB", (32,32)).save(self.root / "x.png")
        for module in (jobs, jobs.contracts, checks):
            ctx=patch.object(module, "INPUT", self.root)
            ctx.start()
            self.addCleanup(ctx.stop)
        self.plan = fill(jobs.draft(["cw-story"], "30"))
        self.step = self.plan["steps"][0]

    def check(self, plan=None):
        jobs.dump(self.path, plan or self.plan)
        return jobs.process(self.path,"check",0,False,preview=True)

    def test_scope_and_wrapping(self):
        for name in jobs.CAT:
            with self.subTest(name=name):
                g=template(name)
                form=jobs.draft([name])["steps"][0].get("h3")
                if not form:
                    self.assertFalse(h3.encoders(g))
                    continue
                step=fill(jobs.draft([name]))["steps"][0]
                for k,field in jobs.CAT[name]["inputs"].items():
                    if k.startswith("prompt"):
                        i,port=field.split(".",1)
                        g[i]["inputs"][port]=step["in"][k]
                h3.compile_fields(g,name,step["h3"])
                r=h3.audit(g,name,step["h3"],True)
                for branch in r["branches"].values():
                    p=branch["text"]
                    self.assertEqual(p.count("overall_soundscape:"),1)
                    self.assertEqual(p.count("subject_definitions:"),int(branch["mode"]=="Ref2VA"))
        for n in ("character-sheet","krea","image","keys5","pose-map","join4"):
            self.assertNotIn("h3",jobs.draft([n])["steps"][0])

    def test_compile_and_legacy(self):
        r=self.check()
        p=r["h3"]["p1"]["branches"]["prompt1"]
        self.assertEqual(p["labels"],{"<Picture 1>":"19"})
        self.assertIn("0.00 seconds",p["text"])
        self.assertEqual(r["timelines"]["p1"]["spans"][-1]["slot"],"prompt4")
        del self.step["h3"]
        self.assertEqual(self.check()["h3"]["p1"]["branches"]["prompt1"]["text"],
                         self.step["in"]["prompt1"])
        plan = jobs.draft(["krea"])
        plan["steps"][0]["in"]["prompt1"] = "A red envelope."
        self.assertNotIn("h3", self.check(plan))

    def test_ref_and_tail(self):
        for name,mode in [("identity","Ref2VA"),("cw-character","Ref2VA"),
                          ("fl2v","FL2VA"),("cw-fl","I2VA"),("t2v","T2VA")]:
            r=self.check(fill(jobs.draft([name])))
            b=next(iter(r["h3"]["p1"]["branches"].values()))
            self.assertEqual(b["mode"],mode)
            if name=="fl2v":
                self.assertIn("5.17-second",b["text"])

    def test_block_before_online(self):
        for bad in ("<Picture 2>", "<Audio 1>", "<Video 1>", "<d>broken",
                    "[Shot 3] At 00:02.000, cut", "[Shot 2] At 00:30.000, cut"):
            plan=copy.deepcopy(self.plan)
            plan["steps"][0]["in"]["prompt1"]+=bad
            jobs.dump(self.path,plan)
            with patch.object(jobs,"ensure") as start:
                self.assertRaises(ValueError,jobs.process,self.path,"submit",0,True)
                start.assert_not_called()
        self.assertFalse(review.folder(self.path).exists())

    def test_submit_resume_and_scope(self):
        # A mock queue, with all real offline compilation, state and resume logic.
        import materials
        doc = materials.inventory([self.root/"x.png"])
        doc["sources"][0].update(observation="solid frame",role="keyframe")
        doc["continuity"].update(mode="fixed",scene="Solid background.")
        doc["choice"]="Repeat the same source intentionally"
        doc["checks"]=["Solid background"]
        self.plan["materials"]=doc
        video = self.root / "out.mp4"
        from test_planning import clip
        clip(video,[(60+i%20,90,120) for i in range(720)])
        jobs.dump(self.path,self.plan)
        media=dict(frames=720,fps=24,seconds=30,width=1024,height=576,audio=["aac"])
        def finish(pid,seconds):
            return dict(id=pid,status="success",files={"18":[str(video)]},output_files=[str(video)])
        def validate(g,online=True,future=()):
            return checks.validate(g,False,future)
        with patch.object(jobs,"ensure",return_value=dict(ready=True,pid=1)), \
             patch.object(jobs,"enqueue",return_value={}) as submit, \
             patch.object(jobs,"wait",side_effect=finish), patch.object(jobs,"probe",return_value=media), \
             patch.object(jobs,"validate",side_effect=validate):
            result=jobs.process(self.path,"submit",0,True)
            self.assertEqual(result["review"]["p1"]["verdict"],"pending")
            self.assertEqual(result["review"]["p1"]["scanned"],720)
            self.assertFalse(result["delivery_ready"])
            self.assertEqual(result["review"]["p1"]["command"].split()[0],"review")
            self.assertRaises(ValueError,jobs.process,self.path,"submit",0,True)
            jobs.process(self.path,"resume",0,True)
            self.step["h3"]["review"]="all"
            jobs.dump(self.path,self.plan)
            self.assertRaisesRegex(ValueError,"scope",jobs.process,self.path,"resume",0,True)
            submit.assert_called_once()

    def test_actual_guide_bindings(self):
        check = self.check()
        info = dict(check["h3"]["p1"], timeline=check["timelines"]["p1"])
        self.assertEqual(info["branches"]["prompt2"]["sources"], {"<Picture 1>":"image1"})
        self.assertEqual(info["image_guides"][1]["slots"],["prompt2","prompt3"])
        self.assertEqual(info["image_guides"][1]["source"],"image3")
        self.assertEqual(len(review.targets(info,{"review":"all"})),720)
        self.assertTrue({0,179,180,181,359,360,361,611,612,613,719} <= review.targets(info,{}))
        raw=jobs.compile_plan(self.plan,"sample")["p1"]["graph"]
        original=copy.deepcopy(raw)
        h3.audit(raw,"custom")
        self.assertEqual(raw,original)

    def test_speech_and_reference(self):
        ref=fill(jobs.draft(["identity"]))
        ref["steps"][0]["in"]["prompt1"]+=' (S1) says <d>[Chinese] 你好。</d>'
        self.assertIn("你好。",self.check(ref)["h3"]["p1"]["branches"]["prompt1"]["text"])
        ref["steps"][0]["in"]["prompt1"]+=' <Subject 2>'
        self.assertRaisesRegex(ValueError,"undefined",self.check,ref)
        ref["steps"][0]["h3"]["overall_soundscape"]=""
        self.assertRaisesRegex(ValueError,"soundscape",self.check,ref)

    def test_cues(self):
        cue=dict(frame=180,slot="prompt2",object="letter",before="desk",after="hand")
        self.step["h3"]["cues"]=[cue]
        self.assertRaisesRegex(ValueError,"cover",self.check)
        cue["slot"]="prompt1"
        self.check()
        self.step["h3"]["cues"].append(dict(cue,frame=240,slot="prompt2"))
        self.assertRaisesRegex(ValueError,"follow state",self.check)
        self.step["h3"]["cues"][-1]["before"]="hand"
        self.check()

    def make_run(self, path, plan, run):
        import av
        video=self.root / (run+".mp4")
        with av.open(str(video),"w") as out:
            stream=out.add_stream("mpeg4",rate=24)
            stream.codec_context.width=stream.codec_context.height=32
            stream.codec_context.pix_fmt="yuv420p"
            from PIL import Image
            for i in range(24):
                frame=av.VideoFrame.from_image(Image.new("RGB",(32,32),(i+60,100,130)))
                out.mux(stream.encode(frame))
            out.mux(stream.encode())
        jobs.dump(path,plan)
        state=dict(run=run,plan=plan,h3={"p1":{"frames":24,"audio_required":False}},
                   steps={"p1":{"done":True,"artifacts":{"out1":str(video)}}})
        jobs.dump(review.folder(path)/"state.json",state)
        return video

    def test_evidence(self):
        self.step["h3"]["review"]="all"
        video=self.make_run(self.path,self.plan,"a")
        review.review(self.path,export="0,12")
        r=review.review(self.path,seen="0,0,12")
        self.assertEqual((r["decoded"],r["exported"],r["seen"]),(24,2,2))
        self.assertRaises(ValueError,review.review,self.path,seen="1")
        self.assertRaises(ValueError,review.review,self.path,passed=1,note="sample")
        review.review(self.path,export="all")
        review.review(self.path,seen="0-23")
        self.assertRaisesRegex(ValueError,"playback",review.review,self.path,passed=2,note="checked")
        review.review(self.path,played=True,via="player",note="Smooth changes from first to final frame")
        for i in (1,2,3):
            r=review.review(self.path,passed=i,note=("Reference matches","Continuous motion","Planned silence")[i-1])
        self.assertEqual(r["verdict"],"all_reviewed")
        video.write_bytes(b"changed")
        self.assertRaises(ValueError,review.review,self.path)

    def test_revision(self):
        self.step["h3"]["checks"]=["one envelope"]
        self.make_run(self.path,self.plan,"a")
        review.review(self.path,failed=4,note="double at 6",at="5-7")
        second=self.root/"b.json"
        review.revise(self.path,second,"change trajectory")
        b=review.read(second)
        self.assertRaisesRegex(ValueError,"generation change",self.check,b)
        b["steps"][0]["in"]["prompt2"]+=" Keep the letter visible."
        result=self.check(b)
        self.assertEqual(result["h3"]["p1"]["recheck"],[5,6,7])
        self.assertTrue({4,5,6,7,8} <= review.targets(result["h3"]["p1"],{}))
        self.make_run(second,b,"b")
        r=review.review(second,failed=4,note="double at 7")
        self.assertEqual(r["seen"],0)
        self.assertEqual(r["previous"][0]["note"],"double at 6")
        third=self.root/"c.json"
        self.assertRaisesRegex(ValueError,"Repeated failure",review.revise,second,third,"again")
        review.revise(second,third,"test guide","replace guide")
        c=review.read(third)
        c["seed"]+=1
        c["steps"][0]["h3"]["checks"]=[]
        self.assertRaisesRegex(ValueError,"preserve",self.check,c)


if __name__=="__main__":
    unittest.main()
