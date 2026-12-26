"""No queue or GPU. Exercise final delivery and revision state with synthetic local data."""
from pathlib import Path
import json
import subprocess
import sys
from unittest.mock import patch
from test_planning import Fixture,clip
import jobs, review, delivery, reuse, checks


class DeliveryTests(Fixture):
    def test_patch_and_chain(self):
        d=self.sources(2)
        d["goal"]="image"
        for row in d["sources"]:row["role"]="reference"
        p=jobs.draft(["patch"])
        p["materials"]=d
        s=p["steps"][0]
        s["in"].update(image1="1.png",image2="2.png")
        s["set"]={"3.width":60,"3.height":40,"4.width":20,"4.height":20,"6.x":5,"6.y":5,
                  **{"5."+k:3 for k in ("top","bottom","left","right")}}
        jobs.dump(self.path,p)
        self.assertIn("patch",jobs.process(self.path,"check",0,False)["materials"]["candidates"])
        s["set"]["6.x"]=55
        jobs.dump(self.path,p)
        self.assertRaisesRegex(ValueError,"rectangle",jobs.process,self.path,"check",0,False)
        p=jobs.draft(["asset-action"])
        p["steps"][0]["in"].update(image1="1.png",image2="2.png",prompt1="A red clock on the shelf.")
        p["steps"][1]["in"]["prompt1"]="Turn the hands."
        p["steps"][2]["in"]["prompt1"]="Locked shot. Clock hands turn clockwise."
        p["steps"][2]["h3"].update(overall_soundscape="A steady tick.",non_diegetic_music="N/A")
        d["goal"]="video"
        p["materials"]=d
        jobs.dump(self.path,p)
        self.assertIn("p3",jobs.process(self.path,"check",0,False)["h3"])

    def test_explicit_delivery_for_independent_outputs(self):
        reports={"a":dict(frames=24),"b":dict(frames=24)}
        plan=dict(steps=[{"id":key,"in":{}} for key in reports])
        self.assertRaisesRegex(ValueError,"independent",delivery.timeline,plan,reports)
        plan["steps"][1]["in"]["video1"]="@a.out1"
        self.assertIsNone(delivery.timeline(plan,reports))

    def test_old_attestations_and_new_feedback(self):
        self.prepare()
        self.finish()
        output=review.review_file(self.path,"main")
        doc=review.read(output)
        doc.pop("attestations")
        jobs.dump(output,doc)
        self.assertFalse(delivery.report(self.path)["delivery_ready"])
        self.assertRaisesRegex(ValueError,"Release blocked",review.review,self.path,release=True)

    def test_real_feedback_survives_a_pass(self):
        self.prepare()
        delivery.add_feedback(self.path,"clock","Clock remains blue","6")
        dest=self.root/"b.json"
        review.revise(self.path,dest,"correct clock")
        plan=review.read(dest)
        state=review.read(self.state_path)
        state.update(plan=plan,run="second")
        delivery.apply_feedback(plan,state["videos"])
        jobs.dump(review.folder(dest)/"state.json",state)
        self.path=dest
        self.finish()
        third=self.root/"c.json"
        review.revise(dest,third,"test different background")
        p=review.read(third)
        reports={"main":dict(frames=24)}
        delivery.apply_feedback(p,reports)
        self.assertEqual(reports["main"]["feedback"][0]["check"],"Clock remains blue")
        self.assertIn(6,reports["main"]["recheck"])

    def prepare(self):
        p=self.run_file([(40+i,60,120) for i in range(24)])
        self.state_path=review.folder(self.path)/"state.json"
        return p

    def finish(self,final=False):
        def do(**kw):return review.review(self.path,final=final,**kw)
        r=do(export="targets")
        do(seen=r["remaining"])
        do(played=True,via="player",note="Ramp proceeds smoothly")
        do(listened=True,via="player",note="Tone continuous to end")
        for i,item in enumerate(r["items"],1):
            do(passed=i,note="Verified: "+item["check"])
        return do()

    def test_sequence_preflight(self):
        plan=jobs.draft(["cw-t2v","cw-t2v"],seconds="20")
        for s in plan["steps"]:
            s["in"]["prompt1"]="A wide shot of a clock."
            s["h3"].update(overall_soundscape="Ticking clock.",non_diegetic_music="N/A")
        doc=self.sources(1)
        doc["sources"][0].update(role="support",reason="Reference for written scene")
        doc["minimum_seconds"]=30
        plan.update(materials=doc,delivery={"clips":["p1",{"step":"p2","start":12,"end":468,"overlap":24}]})
        jobs.dump(self.path,plan)
        result=jobs.process(self.path,"check",0,False,preview=True)
        self.assertEqual(result["delivery"]["frames"],912)
        self.assertEqual(result["delivery"]["seconds"],38)
        self.assertNotIn("minimum_seconds",result["h3"]["p2"])
        doc["minimum_seconds"]=39
        jobs.dump(self.path,plan)
        self.assertRaisesRegex(ValueError,"shorter",jobs.process,self.path,"check",0,False)
        for bad in (["p3"],[{"step":"p1","overlap":1}],[{"step":"p1","end":500}]):
            plan["delivery"]["clips"]=bad
            self.assertRaises(ValueError,delivery.timeline,plan,result["h3"])

    def test_binding_and_replacement(self):
        self.prepare()
        self.finish()
        self.assertTrue(delivery.report(self.path)["delivery_ready"])
        movie=self.root/"edited.mp4"
        clip(movie,[(50,90+i,70) for i in range(24)])
        initial=delivery.bind(self.path,movie,"5-7")
        self.assertEqual(initial["seen"],0)
        self.assertTrue({4,5,6,7,8}<=review.parse(initial["remaining"],24))
        self.assertFalse(delivery.report(self.path)["delivery_ready"])
        self.assertRaisesRegex(ValueError,"Release blocked",review.review,self.path,release=True)
        r=self.finish(True)
        self.assertTrue(r["eligible"])
        outfile=self.root/"out.mp4"
        review.review(self.path,final=True,release=True,output=outfile)
        self.assertEqual(outfile.read_bytes(),movie.read_bytes())
        self.assertTrue(delivery.report(self.path)["delivery_ready"])
        outfile.write_bytes(b"modified export")
        self.assertFalse(delivery.report(self.path)["delivery_ready"])
        self.assertRaisesRegex(ValueError,"Previous export",review.review,self.path,final=True,release=True)
        self.assertTrue(delivery.report(self.path,True)["repair_export"])
        fixed=self.root/"fixed.mp4"
        review.review(self.path,final=True,release=True,output=fixed)
        self.assertTrue(delivery.report(self.path,True,fixed)["delivery_ready"])
        self.assertFalse(delivery.report(self.path,True,outfile)["delivery_ready"])
        clip(movie,[(60,40,80+i) for i in range(24)])
        self.assertFalse(delivery.report(self.path)["delivery_ready"])
        self.assertRaisesRegex(ValueError,"changed",review.review,self.path,final=True,release=True)
        r=delivery.bind(self.path,movie)
        self.assertFalse(r["eligible"])
        self.assertNotEqual(initial["file"],r["file"])

    def test_full_track_comparison(self):
        from compare_media import compare
        p=self.prepare()
        q=self.root/"other.mp4"
        q.write_bytes(p.read_bytes())
        self.assertTrue(compare(p,q)["same_primary_decode"])
        colors=[(40+i,60,120) for i in range(24)]
        clip(q,colors,sound="silence")
        diff=compare(p,q)
        self.assertTrue(diff["same_rgb24"])
        self.assertFalse(diff["same_audio"])
        colors[7]="gold"
        clip(q,colors)
        diff=compare(p,q)
        self.assertTrue(diff["same_audio"])
        self.assertFalse(diff["same_rgb24"])

    def test_final_length_and_required_audio(self):
        self.prepare()
        movie=self.root/"wrong.mp4"
        clip(movie,["pink"]*12,False)
        r=delivery.bind(self.path,movie)
        self.assertEqual(r["verdict"],"failed")
        self.assertEqual(len(r["errors"]),2)
        self.assertRaisesRegex(ValueError,"blocked",review.review,self.path,final=True,release=True)

    def test_recuts_without_resubmission(self):
        self.prepare()
        video=self.root/"shorter.mp4"
        clip(video,[(110+i,70,90) for i in range(18)])
        edit=self.root/"edit.json"
        spec=dict(clips=[dict(step="main",start=3,end=21)],audio_required=False)
        jobs.dump(edit,spec)
        self.assertRaisesRegex(ValueError,"required audio",delivery.bind,self.path,video,None,edit)
        spec.update(audio_required=True,size=[96,64])
        jobs.dump(edit,spec)
        r=delivery.bind(self.path,video,edit=edit)
        self.assertFalse(r["errors"])
        self.assertEqual(delivery.report(self.path)["timeline"]["frames"],18)
        self.assertFalse(r["eligible"])
        other=self.root/"wrong-size.mp4"
        clip(other,[(50+i,70,90) for i in range(18)])
        spec["size"]=[128,64]
        jobs.dump(edit,spec)
        self.assertTrue(delivery.bind(self.path,other,edit=edit)["errors"])

    def test_evidence_and_feedback(self):
        self.prepare()
        self.assertRaisesRegex(ValueError,"via",review.review,self.path,played=True,note="Checked whole clip")
        self.assertRaisesRegex(ValueError,"measurements",review.review,self.path,listened=True,via="player",
                               note="以波形和频谱替代试听")
        r=self.finish()
        self.assertTrue(r["evidence"]["sample_reviewed"])
        self.assertFalse(r["evidence"]["all_frames_reviewed"])
        self.assertRaisesRegex(ValueError,"Duplicate",review.review,self.path,passed=2,note=r["items"][0]["note"])
        delivery.add_feedback(self.path,"clock","Check the clock face","4-7")
        self.assertFalse(delivery.report(self.path)["delivery_ready"])
        self.assertRaisesRegex(ValueError,"blocked",review.review,self.path,release=True)
        dest=self.root/"second.json"
        review.revise(self.path,dest,"change angle")
        plan=review.read(dest)
        reports={"main":dict(frames=24)}
        delivery.apply_feedback(plan,reports)
        self.assertEqual(reports["main"]["recheck"],[4,5,6,7])
        self.assertEqual(reports["main"]["feedback"][0]["id"],"clock")
        delivery.add_feedback(self.path,"light","Check left light")
        self.assertRaisesRegex(ValueError,"feedback changed",delivery.apply_feedback,plan,reports)

    def test_cli_recovery(self):
        p=self.prepare()
        def run(*args):
            result=subprocess.run([sys.executable,"-B","-X","utf8",Path(jobs.__file__).with_name("comfy.py"),
                                   args[0],self.path,*args[1:]],capture_output=True,encoding="utf8")
            self.assertEqual(result.returncode,0,result.stderr)
            return json.loads(result.stdout)
        r=run("finalize",p,"--changed","4-6")
        self.assertEqual(run("review","--final")["sha256"],r["sha256"])
        self.assertTrue(run("report")["final"]["evidence"]["pending_manual_review"])
        run("feedback","--id","shade","--check","Match the blue","--at","4-6")
        r=run("report")
        self.assertEqual(r["feedback"][0]["at"],[4,5,6])
        self.assertEqual(r["final"]["verdict"],"stale")

    def test_cache_inputs_and_output(self):
        p=self.prepare()
        graph={"1":dict(class_type="LoadVideo",inputs=dict(file=p.name))}
        key=reuse.signature(graph,self.root,{},False)
        artifact={"out1":str(p)}
        old=dict(done=True,cache_key=key,id="a",artifacts=artifact,hashes=reuse.hashes(artifact))
        self.assertIsNotNone(reuse.match(old,key,artifact,"a"))
        p.write_bytes(b"broken")
        self.assertNotEqual(reuse.signature(graph,self.root,{},False),key)
        self.assertIsNone(reuse.match(old,key,artifact,"a"))

    def test_sibling_reuse_in_queue(self):
        plan=jobs.draft(["t2v","t2v"])
        plan["delivery"]={"clips":["p1","p2"]}
        for s in plan["steps"]:
            s["in"]["prompt1"]="Static shot of an abstract ramp."
            s["h3"].update(overall_soundscape="Room tone.",non_diegetic_music="N/A")
        jobs.dump(self.path,plan)
        node=jobs.CAT["t2v"]["outputs"]["out1"][0]
        p=self.root/"clip.mp4"
        clip(p,[(70+i%20,60,90) for i in range(107)])
        def finish(pid,seconds):
            return dict(id=pid,status="success",files={node:[str(p)]},output_files=[str(p)])
        with patch.object(jobs,"ensure",return_value=dict(ready=True,pid=4)), \
             patch.object(jobs,"enqueue",return_value={}) as enqueue, \
             patch.object(jobs,"wait",side_effect=finish),patch.object(jobs,"probe",return_value={"frames":107}), \
             patch.object(jobs,"validate",side_effect=lambda g,*a:checks.validate(g,False)):
            r=jobs.process(self.path,"submit",0,True)
            self.assertFalse(r["delivery_ready"])
            delivery.add_feedback(self.path,"clock","Read dial","52-53")
            dest=self.root/"rev.json"
            review.revise(self.path,dest,"change colour")
            b=review.read(dest)
            b["steps"][0]["in"]["prompt1"]+=" Blue lighting."
            jobs.dump(dest,b)
            r=jobs.process(dest,"submit",0,True)
            self.assertEqual(delivery.report(self.path)["project"]["current"],str(dest))
            self.assertFalse(delivery.report(self.path)["project"]["is_current"])
            self.assertEqual(r["reused"],["p2"])
            self.assertEqual(enqueue.call_count,3)
            self.assertFalse(delivery.report(dest)["delivery_ready"])
            self.assertRaisesRegex(ValueError,"blocked",review.review,dest,"p2",release=True)
            edited=self.root/"final.mp4"
            clip(edited,[(80+i%20,60,90) for i in range(214)])
            r=delivery.bind(dest,edited)
            self.assertTrue(any("clock" in item["check"] for item in r["items"]))
            self.assertTrue({52,53,106,107,108}<=review.parse(r["remaining"],214))
            delivery.add_feedback(dest,"clock","Dial still unclear","52-53")
            self.assertRaisesRegex(ValueError,"strategy",review.revise,dest,self.root/"next.json","test")
