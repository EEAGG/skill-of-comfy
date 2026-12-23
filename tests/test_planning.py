"""Synthetic media only. Does not start ComfyUI or submit jobs."""
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from PIL import Image
import av
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import checks, jobs, materials, quality, review


def clip(path, colors, sound=True):
    with av.open(str(path), "w") as out:
        v=out.add_stream("mpeg4",rate=24)
        v.codec_context.width=96
        v.codec_context.height=64
        v.codec_context.pix_fmt="yuv420p"
        if sound:
            a=out.add_stream("aac",rate=24000)
            a.codec_context.layout="mono"
        for i,c in enumerate(colors):
            f=av.VideoFrame.from_image(c if isinstance(c,Image.Image) else Image.new("RGB",(96,64),c))
            out.mux(v.encode(f))
            if sound:
                samples=(.3*np.sin(np.arange(i*1000,i*1000+1000)*.1)).astype("float32")
                if sound=="silence":samples.fill(0)
                af=av.AudioFrame.from_ndarray(samples[None,:],format="flt",layout="mono")
                af.sample_rate=24000
                af.pts=i*1000
                out.mux(a.encode(af))
        out.mux(v.encode())
        if sound:out.mux(a.encode())


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        for module in (jobs,jobs.contracts,checks):
            ctx=patch.object(module,"INPUT",self.root)
            ctx.start()
            self.addCleanup(ctx.stop)
        self.path=self.root/"plan.json"

    def sources(self, count=3):
        for i in range(count):
            Image.new("RGB",(60,40),(80,100+i,122)).save(self.root/f"{i+1}.png")
        doc=materials.inventory([self.root])
        doc["continuity"].update(mode="fixed",scene="A muted blue backdrop.",forbidden=["city traffic"])
        for i,row in enumerate(doc["sources"]):
            row.update(observation=f"Frame {i} on muted blue",role="keyframe")
        doc["choice"]="Ordered poses on a fixed set"
        doc["checks"]=["Consistent blue backdrop"]
        return doc

    def plan(self,doc):
        p=jobs.draft(["guide"])
        p["materials"]=doc
        s=p["steps"][0]
        s["in"].update(image1="1.png",image2="3.png",image3="2.png",prompt1="Static medium shot. The cube turns.")
        s["h3"].update(overall_soundscape="Soft room tone.",non_diegetic_music="N/A")
        jobs.dump(self.path,p)
        return jobs.process(self.path,"check",0,False,preview=True)

    def run_file(self,colors,sound=True):
        p=self.root/"video.mp4"
        clip(p,colors,sound)
        plan=dict(seed=1,steps=[dict(id="main",use="test",**{"in":{}})])
        info=dict(frames=len(colors),continuity=dict(mode="fixed",cuts=[]))
        state=dict(run="test",plan=plan,videos={"main":info},
                   steps={"main":dict(done=True,artifacts=dict(out1=str(p)))})
        jobs.dump(self.path,plan)
        jobs.dump(review.folder(self.path)/"state.json",state)
        return p


class Planning(Fixture):
    def test_cut_cues_are_optional(self):
        self.plan(self.sources())
        p=review.read(self.path)
        p["steps"][0]["in"]["prompt1"]+=" [Shot 2] At 00:01.000, close-up of the cube."
        jobs.dump(self.path,p)
        report=jobs.process(self.path,"check",0,False)["h3"]["p1"]
        self.assertTrue(any("cut cues" in w for w in report["warnings"]))
        for marks in ([],[23],[24]):
            p["materials"]["continuity"].update(mode="cuts",cuts=marks)
            jobs.dump(self.path,p)
            result=jobs.process(self.path,"check",0,False)
            self.assertEqual(result["h3"]["p1"]["branches"]["prompt1"]["cuts"],[24])
            self.assertNotIn("blocks_submit",result["materials"])
        for marks in ([0],[23,22],[12,12],[300]):
            p["materials"]["continuity"]["cuts"]=marks
            jobs.dump(self.path,p)
            self.assertRaisesRegex(ValueError,"Invalid planned",jobs.process,self.path,"check",0,False)

    def test_directory_and_original_change(self):
        doc=self.sources()
        materials.verify_originals(doc)
        Image.new("RGB",(60,40),"gold").save(self.root/"3.png")
        self.assertRaisesRegex(ValueError,"Original changed",materials.verify_originals,doc)
        doc=self.sources()
        Image.new("RGB",(60,40),"red").save(self.root/"4.png")
        with patch.object(jobs,"ensure") as server:
            self.plan(doc)
            self.assertRaisesRegex(ValueError,"media list",jobs.process,self.path,"submit",0,True)
            server.assert_not_called()

    def test_source_background_is_advisory(self):
        doc=self.sources()
        Image.new("RGB",(60,40),"gold").save(self.root/"3.png")
        doc["sources"][2]["source"]=materials.describe(self.root/"3.png")
        doc["inventory_id"]=materials.seal(doc["sources"],doc["roots"])
        r=self.plan(doc)["materials"]
        self.assertEqual(r["background_alerts"][0]["sources"],[1,3])
        self.assertNotIn("blocks_submit",r)
        with patch.object(jobs,"ensure",return_value={"ready":False}) as server:
            self.assertRaisesRegex(ValueError,"Offline",jobs.process,self.path,"submit",0,True)
            server.assert_called_once()
        doc["continuity"]["mode"]="moving"
        self.assertFalse(materials.background_alerts(doc))

    def test_cli_workflow_choice(self):
        script=Path(jobs.__file__).with_name("comfy.py")
        def cli(*args, reject=False):
            r=subprocess.run([sys.executable,"-B","-X","utf8",script,*args],
                             capture_output=True,encoding="utf8")
            if reject:
                self.assertNotEqual(r.returncode,0)
                return r.stderr
            self.assertEqual(r.returncode,0,r.stderr)
            return json.loads(r.stdout)
        self.sources()
        inv=self.root/"清单.json"
        self.assertEqual(cli("inventory",inv,self.root)["count"],3)
        doc=review.read(inv)
        for row in doc["sources"]:
            row.update(observation="Blue field",role="keyframe")
        doc["continuity"].update(mode="fixed",scene="Blue backdrop.")
        jobs.dump(inv,doc)
        self.assertIn("guide",[r["template"] for r in cli("routes",inv)["candidates"]])
        doc["choice"]="Three distinct temporal positions"
        jobs.dump(inv,doc)
        self.assertIn("temporal slots",cli("draft",self.path,"cw-fl","--inventory",inv,reject=True))
        cli("draft",self.path,"guide","--inventory",inv)
        self.assertEqual(review.read(self.path)["materials"],doc)
        p=self.root/"cuts.mp4"
        clip(p,["navy"]*8+["gold"]*8+["navy"]*8)
        events=cli("inspect-video",p,"--mode","cuts","--cuts","8")["events"]
        self.assertEqual([(e["kind"],e["first"]) for e in events],[("abrupt_change",15)])

    def test_uninspected_and_dropped(self):
        d=self.sources(11)
        self.assertEqual(Path(d["sources"][9]["source"]["path"]).name,"10.png")
        self.assertEqual(materials.routes(d,jobs.CAT,jobs.ASSETS)["candidates"],[])
        self.assertRaisesRegex(ValueError,"Unbound required",self.plan,d)
        d["sources"][4]["observation"]=""
        self.assertRaisesRegex(ValueError,"inspect",materials.validate,d)
        d["sources"].pop()
        self.assertRaisesRegex(ValueError,"list changed",materials.validate,d)

    def test_route_and_scene(self):
        d=self.sources(4)
        d["sources"][-1]["role"]="support"
        self.assertRaisesRegex(ValueError,"explain",materials.validate,d)
        d["sources"][-1]["reason"]="Lighting reference for the final pose"
        r=self.plan(d)
        self.assertIn("guide",r["materials"]["candidates"])
        self.assertEqual(r["materials"]["support"],[4])
        self.assertIn("muted blue",r["h3"]["p1"]["branches"]["prompt1"]["text"])
        d["minimum_seconds"]=20
        self.assertRaisesRegex(ValueError,"shorter",self.plan,d)
        self.assertEqual(materials.routes(d,jobs.CAT,jobs.ASSETS)["candidates"],[])

    def test_reorder_and_wrong_role(self):
        d=self.sources()
        d["sources"][1]["role"]="reference"
        self.assertRaisesRegex(ValueError,"expected keyframe",self.plan,d)
        d["sources"][1]["role"]="keyframe"
        self.plan(d)
        plan=review.read(self.path)
        s=plan["steps"][0]["in"]
        s["image1"],s["image3"]=s["image3"],s["image1"]
        jobs.dump(self.path,plan)
        self.assertRaisesRegex(ValueError,"order differs",jobs.process,self.path,"check",0,False)

    def test_scene_conflict_and_manifest(self):
        self.plan(self.sources())
        p=review.read(self.path)
        p["steps"][0]["h3"]["overall_soundscape"]="Distant city traffic."
        jobs.dump(self.path,p)
        with patch.object(jobs,"ensure") as server:
            self.assertRaisesRegex(ValueError,"scene conflict",jobs.process,self.path,"submit",0,True)
            del p["materials"]
            jobs.dump(self.path,p)
            self.assertRaisesRegex(ValueError,"inventory",jobs.process,self.path,"submit",0,True)
            server.assert_not_called()

    def test_changed_file(self):
        d=self.sources()
        Image.new("RGB",(32,32),"green").save(self.root/"2.png")
        self.assertRaisesRegex(ValueError,"not assigned",self.plan,d)

    def test_other_models(self):
        d=self.sources(2)
        d["goal"]="image"
        for row in d["sources"]:row["role"]="reference"
        p=jobs.draft(["krea-pair"])
        p["materials"]=d
        s=p["steps"][0]
        s["in"].update(image1="1.png",image2="2.png",prompt1="Flat blue print")
        jobs.dump(self.path,p)
        r=jobs.process(self.path,"check",0,False)
        self.assertIn("krea-pair",r["materials"]["candidates"])
        self.assertNotIn("h3",r)


class Quality(Fixture):
    def test_cli_transition_review_and_release(self):
        script=Path(jobs.__file__).with_name("comfy.py")
        def cli(*args,reject=False):
            r=subprocess.run([sys.executable,"-B","-X","utf8",script,*args],
                             capture_output=True,encoding="utf8")
            if reject:
                self.assertNotEqual(r.returncode,0)
                return r.stderr
            self.assertEqual(r.returncode,0,r.stderr)
            return json.loads(r.stdout)
        path=self.run_file(["navy"]*8+["black"]*6+["gold"]*10)
        out=self.root/"交付.mp4"
        info=cli("inspect-video",path,"--mode","cuts")
        self.assertTrue(info["events"])
        self.assertFalse(info["previews"])
        self.assertTrue(all(e["advisory"] for e in info["events"]))
        r=cli("review",self.path,"--extract","targets")
        self.assertTrue(r["previews"])
        self.assertFalse(r["unresolved"])
        cli("review",self.path,"--seen",r["remaining"])
        self.assertIn("Release blocked",cli("review",self.path,"--release","--output",out,reject=True))
        self.assertFalse(out.exists())
        cli("review",self.path,"--played","--via","player","--note","蓝色画面经过短暂黑场切到金色")
        cli("review",self.path,"--listened","--via","player","--note","持续音经过黑场时保持稳定")
        for i,note in enumerate(("两处色块符合样片","黑场过渡与设计一致","测试音未中断"),1):
            cli("review",self.path,"--pass",str(i),"--note",note)
        result=cli("review",self.path,"--release","--output",out)
        self.assertTrue(result["eligible"])
        self.assertEqual(path.read_bytes(),out.read_bytes())

    def test_technical_resolution_requires_evidence(self):
        self.run_file(["navy"]*12+["gold"]*12,sound="silence")
        review.review(self.path,export="targets")
        r=review.review(self.path)
        review.review(self.path,seen=r["remaining"])
        self.assertEqual(len(r["unresolved"]),1)
        event=r["unresolved"][0]
        self.assertEqual(r["events"][0]["kind"],"possible_silence")
        self.assertRaisesRegex(ValueError,"Resolve technical",review.review,self.path,passed=1,note="Blue then gold")
        self.assertRaisesRegex(ValueError,"playback",review.review,self.path,resolve=event,note="intended silence")
        review.review(self.path,played=True,via="player",note="Flash at frame 12 matches the brief")
        self.assertRaisesRegex(ValueError,"listening",review.review,self.path,resolve=event,note="intended silence")
        review.review(self.path,listened=True,via="player",note="Silent soundtrack throughout")
        result=review.review(self.path,resolve=event,note="Silent soundtrack requested")
        self.assertFalse(result["unresolved"])
        self.assertFalse(result["eligible"])

    def test_transition_needs_judgment_not_individual_clearance(self):
        p=self.run_file(["navy"]*7+["black"]*5+["gold"]*28)
        self.assertTrue(quality.scan(p,{"mode":"cuts"})["events"])
        r=review.review(self.path)
        self.assertTrue(r["visual_hints"])
        self.assertFalse(r["unresolved"])
        self.assertTrue(0<len(r["previews"])<=12)
        self.assertTrue(all(Path(f).exists() for f in r["previews"]))
        self.assertEqual((r["seen"],r["exported"]),(0,0))
        needed=review.targets({"frames":40},{})
        self.assertEqual(review.parse(r["remaining"],40),needed)
        self.assertTrue(review.parse(r["suggestions"],40)-needed)
        review.review(self.path,export="targets")
        review.review(self.path,seen=r["remaining"])
        self.assertRaisesRegex(ValueError,"playback",review.review,self.path,passed=2,note="Gold hold")
        self.assertRaisesRegex(ValueError,"evidence",review.review,self.path,played=True,via="player",note="已播放")
        review.review(self.path,played=True,via="player",note="背景切换经黑场过渡到金色定格，符合分镜")
        review.review(self.path,listened=True,via="player",note="持续音贯穿转场")
        for i,note in enumerate(("蓝色与金色顺序符合参考","黑场后背景切换符合转场设计","持续音与画面同步"),1):
            review.review(self.path,passed=i,note=note)
        self.assertTrue(review.review(self.path,release=True)["eligible"])

    def test_cached_old_visual_hints_do_not_expand_sample(self):
        self.run_file(["navy"]*8+["gold"]*16)
        r=review.review(self.path)
        file=Path(r["file"])
        doc=review.read(file)
        doc.pop("advisory_visuals")
        doc["required"]=sorted(set(doc["required"])|set(doc["qc"]["inspect"]))
        doc["items"][1]["check"]=review.LEGACY_CONTINUITY
        jobs.dump(file,doc)
        migrated=review.review(self.path)
        self.assertEqual(migrated["remaining"],r["remaining"])
        self.assertFalse(migrated["eligible"])
        self.assertEqual(migrated["items"][1]["check"],review.DEFAULTS[1])
        extra=review.review(self.path,export="suggestions")
        self.assertTrue(extra["exported"])
        self.assertEqual(extra["seen"],0)

    def test_side_background_and_evidence(self):
        still=Image.new("RGB",(96,64),"navy")
        panel=still.copy()
        for x in (0,80):
            panel.paste("gold",(x,12,x+16,52))
        p=self.run_file([still]*12+[panel]*12)
        self.assertIn("background_drift",[e["kind"] for e in quality.scan(p,dict(mode="fixed",cuts=[]))["events"]])
        review.evidence("连续播放全片，背景没有跳变。")
        self.assertRaises(ValueError,review.evidence,"没有跳变，但未实际试听")

    def test_repeat_failure_cannot_only_reseed(self):
        graph={"main":{"graph":{"2":{"inputs":{"seed":1,"prompt":"steady"}}}}}
        first=review.graph_signature(graph,True)
        graph["main"]["graph"]["2"]["inputs"]["seed"]=23
        rev=dict(signature="old",hypothesis="test",strategy="change motion",method_id=first,
                 required={"main":dict(mode="sample",checks=[],frames=24)},
                 issues={"main":[dict(count=2)]})
        plan=dict(seed=23,steps=[dict(id="main")],revision=rev)
        reports={"main":dict(frames=24)}
        self.assertRaisesRegex(ValueError,"seed alone",review.check_revision,plan,reports,
                               review.graph_signature(graph),review.graph_signature(graph,True))
        graph["main"]["graph"]["2"]["inputs"]["prompt"]="move left"
        review.check_revision(plan,reports,review.graph_signature(graph),review.graph_signature(graph,True))

    def test_cuts_and_jump(self):
        p=self.run_file(["navy"]*12+["gold"]*12)
        self.assertFalse(quality.scan(p,dict(mode="cuts",cuts=[12]))["events"])
        report=review.review(self.path)
        self.assertEqual(report["scanned"],24)
        self.assertTrue(report["audio_seconds"])
        self.assertIn("abrupt_change",[e["kind"] for e in report["events"]])
        self.assertRaisesRegex(ValueError,"flagged",review.review,self.path,resolve=1,note="test")
        review.review(self.path,export="all")
        review.review(self.path,seen="0-23")
        review.review(self.path,passed=1,note="Both colours match the source")
        failure=review.review(self.path,failed=2,at="11-12",note="unexpected change")
        self.assertEqual(failure["items"][1]["at"],[11,12])
        out=self.root/"blocked.mp4"
        self.assertRaisesRegex(ValueError,"Release blocked",review.review,self.path,release=True,output=out)
        self.assertFalse(out.exists())

    def test_drift_pan_and_source(self):
        p=self.run_file([(40+3*i,60+3*i,90+3*i) for i in range(32)])
        self.assertEqual(quality.scan(p)["events"],[])
        qc=quality.scan(p,dict(mode="fixed",cuts=[]),references=[[[245]*3]*4])
        self.assertEqual({e["kind"] for e in qc["events"]},{"background_drift","reference_mismatch"})

    def test_reject_metadata_only(self):
        self.run_file([(70+i,80,110) for i in range(24)])
        review.review(self.path,export="all")
        review.review(self.path,seen="0-23")
        for note in ["未实际试听","存在问题，背景有跳变","仅确认音轨存在","not listened"]:
            self.assertRaisesRegex(ValueError,"contradictory",review.review,self.path,passed=3,note=note)
        self.assertRaisesRegex(ValueError,"listening",review.review,self.path,passed=3,note="AAC")
        review.review(self.path,played=True,via="player",note="Smooth ramp, no abrupt switch")
        review.review(self.path,listened=True,via="player",note="Steady tone to the end")
        for i in (1,2,3):
            review.review(self.path,passed=i,note=("Expected colour ramp","Smooth transition","Stable tone")[i-1])
        out=self.root/"released.mp4"
        self.assertTrue(review.review(self.path,release=True,output=out)["eligible"])
        self.assertEqual(out.read_bytes(),(self.root/"video.mp4").read_bytes())
        self.assertRaises(FileExistsError,review.review,self.path,release=True,output=out)

    def test_retry_graph_identity(self):
        graph={"main":{"graph":{"2":{"inputs":{"filename_prefix":"a","prompt":"one"}}}}}
        sig=review.graph_signature(graph)
        graph["main"]["graph"]["2"]["inputs"]["filename_prefix"]="b"
        renamed=review.graph_signature(graph)
        self.assertRaisesRegex(ValueError,"Already rendered",review.check_revision,
                               {"revision":{"tried":[sig]}},{},renamed)
        graph["main"]["graph"]["2"]["inputs"]["prompt"]="two"
        self.assertNotEqual(sig,review.graph_signature(graph))

    def test_audio_missing_freeze_black(self):
        self.run_file(["black"]*30,sound=False)
        r=review.review(self.path)
        self.assertEqual(r["verdict"],"failed")
        self.assertEqual({e["kind"] for e in r["events"]},{"black","possible_freeze"})
        self.assertRaisesRegex(ValueError,"No decoded",review.review,self.path,listened=True,via="player",note="ok")

    def test_old_pass_is_not_evidence(self):
        self.run_file([(70+i,80,110) for i in range(24)])
        state=review.read(review.folder(self.path)/"state.json")
        doc=review.initialize(state,"main")
        doc["seen"]=doc["required"]
        doc["decoded"]=24
        for item in doc["items"]:item.update(status="pass",note="未检查")
        jobs.dump(review.review_file(self.path,"main"),doc)
        self.assertFalse(review.review(self.path)["eligible"])
        self.assertRaises(ValueError,review.review,self.path,release=True)


if __name__=="__main__":
    unittest.main()
