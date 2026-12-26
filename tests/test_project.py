"""Offline project, feedback, version and handoff regressions with synthetic silent video."""
import json
from pathlib import Path
import subprocess
import sys
import av
from PIL import Image
from test_planning import Fixture, clip
import delivery, jobs, project, review


def repeated_video(path):
    with av.open(str(path),"w") as out:
        stream=out.add_stream("mpeg4",rate=48)
        stream.codec_context.width,stream.codec_context.height=96,64
        stream.codec_context.pix_fmt="yuv420p"
        for i in range(48):
            image=Image.new("RGB",(96,64),(30+(i//2)*7,52,99))
            out.mux(stream.encode(av.VideoFrame.from_image(image)))
        out.mux(stream.encode())


class ProjectTests(Fixture):
    def setUp(self):
        super().setUp()
        self.raw=self.run_file(["navy"]*24,False)
        state_file=review.folder(self.path)/"state.json"
        state=review.read(state_file)
        state["videos"]["main"].update(audio_required=False,fps=24,guide_frames=[7])
        jobs.dump(state_file,state)

    def movie(self,color,n=24):
        path=self.root/(color+".mp4")
        clip(path,[color]*n,False)
        return path

    def part(self,alias,issue,submitted=True,strategy=None):
        child=self.root/(alias+".json")
        plan=review.read(self.path)
        jobs.dump(child,plan)
        if submitted:
            state=delivery.state_for(self.path)
            state.update(run=alias,render_id="render-"+alias,method_id="method-"+alias)
            state["steps"]["main"]["artifacts"]["out1"]=str(self.movie("orange"))
            jobs.dump(review.folder(child)/"state.json",state)
        project.manage(self.path,[alias,child],issue,strategy)
        return child

    def cli(self,*args,code=0):
        result=subprocess.run([sys.executable,"-B","-X","utf8",Path(jobs.__file__).with_name("comfy.py"),*args],
                              capture_output=True,encoding="utf8")
        self.assertEqual(result.returncode,code,result.stderr)
        return json.loads(result.stdout)

    def test_preview_rating_and_report(self):
        path=self.path
        self.cli("finalize",path,self.raw)
        preview=self.root/"cut.preview.mp4"
        self.assertRaisesRegex(ValueError,"preview",review.review,path,final=True,preview=True,output=self.root/"out.mp4")
        r=self.cli("review",path,"--final","--preview","--output",preview)
        self.assertTrue(r["preview"])
        self.assertFalse(r["release"])
        self.cli("review",path,"--final","--user-rating","usable","--note","用户称这一版大致可用")
        report=self.cli("report",path,"--brief","--verify",preview)
        self.assertTrue(report["verified_file_matches"])
        self.assertTrue(report["preview_available"])
        self.assertFalse(report["delivery_ready"])
        self.assertEqual(report["final"]["assessment"],dict(technical="passed",visual="pending",audio="pending",user="usable"))
        self.assertIn("playback_reviewed",report["missing"])
        self.assertFalse(delivery.report(path)["final"]["released_to"])
        self.assertRaisesRegex(ValueError,"blocked",review.review,path,final=True,release=True)
        preview.write_bytes(b"wrong")
        self.assertFalse(self.cli("report",path,"--brief","--verify",preview,code=2)["verified_file_matches"])
        self.assertEqual(self.cli("project",path)["versions"][0]["sha256"],r["sha256"])
        other=self.movie("blue")
        delivery.bind(path,other)
        self.assertEqual(delivery.report(path)["final"]["assessment"]["user"],"unknown")
        self.assertEqual(delivery.report(path)["final"]["version"],2)

    def test_feedback_lifecycle(self):
        path=self.path
        delivery.bind(path,self.raw)
        def add(at):
            return delivery.add_feedback(path,"dial","Blue dial",at)["feedback"]["count"]
        def issue():
            return delivery.report(path)["feedback"][0]
        self.assertEqual(add("7"),1)
        self.assertEqual(add("9"),1)
        self.assertEqual(issue()["at"],[7,9])
        self.assertEqual(issue()["status"],"open")
        self.assertRaisesRegex(ValueError,"Reuse feedback ID",delivery.add_feedback,path,"dial2","blue  dial")
        self.assertRaisesRegex(ValueError,"Same bytes",delivery.bind,path,self.raw)
        other=self.movie("green")
        delivery.bind(path,other)
        self.assertEqual(issue()["status"],"pending_review")
        result=review.review(path,final=True,export="targets")
        review.review(path,final=True,seen=result["remaining"])
        review.review(path,final=True,passed=4,note="Dial stays blue throughout the sampled frames")
        self.assertEqual(issue()["status"],"resolved")
        self.assertEqual(add("8"),2)
        self.assertEqual(issue()["status"],"regressed")
        self.assertRaisesRegex(ValueError,"strategy",review.revise,path,self.root/"rev.json","change shade")
        self.cli("feedback",path,"--id","orange","--check","Amber dial","--supersedes","dial")
        self.assertEqual(issue()["id"],"orange")
        self.assertEqual(delivery.report(path)["superseded"][0]["id"],"dial")
        self.assertRaisesRegex(ValueError,"superseded",add,"1")
        r=delivery.bind(path,self.movie("gold"))
        self.assertNotIn("[dial] Blue dial",[i["check"] for i in r["items"]])
        self.assertRaisesRegex(ValueError,"Already bound",delivery.bind,path,other)

    def test_components_sources_and_retries(self):
        delivery.add_feedback(self.path,"dial","Blue dial")
        part=self.part("insert","dial")
        review.review(part)
        self.assertEqual(delivery.report(self.path)["feedback"][0]["status"],"in_progress")
        self.assertFalse(delivery.report(part)["preview_available"])
        self.assertRaisesRegex(ValueError,"current project",review.review,part,release=True)
        self.assertRaisesRegex(ValueError,"current project",delivery.add_feedback,part,"wrong","No")
        self.part("second","dial")
        new=self.part("third","dial",False)
        self.assertRaisesRegex(ValueError,"Already rendered",project.preflight,new,{},"render-insert","new")
        self.assertRaisesRegex(ValueError,"strategy",project.preflight,new,{},"new","new")
        new=self.part("different","dial",False,"Change the viewing angle")
        self.assertRaisesRegex(ValueError,"seed alone",project.preflight,new,{},"new","method-insert")
        self.assertEqual(project.preflight(new,{},"new","new")["attempts"],2)
        edit=self.root/"edit.json"
        jobs.dump(edit,dict(clips=[dict(step="insert",end=6),dict(step="main",start=6)]))
        r=delivery.bind(self.path,self.movie("teal"),edit=edit)
        self.assertFalse(r["errors"])
        report=delivery.report(self.path)
        self.assertEqual(report["timeline"]["frames"],24)
        self.assertEqual(report["final"]["sources"]["insert"]["run"],"insert")
        self.assertEqual(project.manage(part)["current"],str(self.path))
        (self.root/"orange.mp4").write_bytes(b"changed")
        self.assertEqual(delivery.report(self.path)["final"]["verdict"],"stale")
        delivery.add_feedback(self.path,"other","No tint")
        self.assertRaisesRegex(ValueError,"feedback changed",project.preflight,new,{},"new","new")

    def test_linked_offline_plan(self):
        path=self.path
        child=self.root/"extra.json"
        plan=jobs.draft(["t2v"])
        plan["steps"][0]["in"]["prompt1"]="A static wide view of a desk clock."
        plan["steps"][0]["h3"].update(overall_soundscape="Room tone.",non_diegetic_music="N/A")
        jobs.dump(child,plan)
        delivery.add_feedback(path,"dial","Blue dial")
        self.cli("project",path,"--link","insert",child,"--issue","dial")
        result=self.cli("plan",child,"--preview")
        self.assertFalse(result["submitted"])
        self.assertEqual(result["component"]["condition"],"Blue dial")
        delivery.add_feedback(path,"dial","Blue dial under daylight")
        self.assertRaisesRegex(ValueError,"feedback changed",jobs.process,child,"check",0,False)
        self.cli("project",path,"--link","insert",child,"--issue","dial","--strategy","Use diffuse daylight")
        result=self.cli("plan",child,"--preview")
        self.assertEqual(result["component"]["condition"],"Blue dial under daylight")
        self.assertFalse((review.folder(child)/"state.json").exists())

    def test_post_production_timing(self):
        delivery.bind(self.path,self.raw)
        delivery.add_feedback(self.path,"left","Left side stays visible","16")
        edit=self.root/"edit.json"
        movie=self.root/"repeat.mp4"
        repeated_video(movie)
        jobs.dump(edit,dict(fps=48,clips=["main"]))
        self.assertRaisesRegex(ValueError,"output_frames",delivery.bind,self.path,movie,None,edit)
        jobs.dump(edit,dict(fps=48,clips=[dict(step="main",output_frames=48,method="repeat")]))
        self.assertRaisesRegex(ValueError,"changed",delivery.bind,self.path,movie,None,edit)
        r=delivery.bind(self.path,movie,"32-33",edit)
        self.assertFalse(r["errors"])
        self.assertTrue({14,32,33}<=review.parse(r["remaining"],48))
        report=delivery.report(self.path)
        self.assertEqual(report["timeline"]["clips"][0]["source_fps"],24)
        self.assertEqual(report["final"]["fps"],48)
        self.assertEqual(report["final"]["seconds"],1)
        cadence=report["final"]["cadence"]
        self.assertGreater(cadence["even_start"],cadence["odd_start"])
        self.assertTrue(report["preview_available"])
        self.assertEqual(delivery.add_feedback(self.path,"left","Left side stays visible","42")["feedback"]["count"],2)
        self.assertEqual(delivery.report(self.path)["feedback"][0]["at"],[42])

    def test_invalid_preview_and_incomplete_release(self):
        result=delivery.bind(self.path,self.movie("pink",18))
        self.assertTrue(result["errors"])
        self.assertFalse(delivery.report(self.path)["preview_available"])
        self.assertRaisesRegex(ValueError,"blocked",review.review,self.path,final=True,preview=True,
                               output=self.root/"cut.preview.mp4")
        edit=self.root/"short.json"
        jobs.dump(edit,dict(clips=[dict(step="main",end=18)]))
        corrected=delivery.bind(self.path,self.root/"pink.mp4",edit=edit)
        self.assertFalse(corrected["errors"])
        self.assertEqual(corrected["seen"],0)
        review.review(self.path,final=True,failed=1,note="Unexpected hue")
        jobs.dump(edit,dict(clips=[dict(step="main",start=1,end=19)]))
        self.assertRaisesRegex(ValueError,"manual failure",delivery.bind,self.path,self.root/"pink.mp4",None,edit)

    def test_main_revision_pointer(self):
        delivery.add_feedback(self.path,"dial","Blue dial")
        dest=self.root/"v2.json"
        review.revise(self.path,dest,"Adjust light")
        self.assertTrue(project.status(self.path)["is_current"])
        plan=review.read(dest)
        state=delivery.state_for(self.path)
        state.update(run="v2",plan=plan)
        project.start(dest,state)
        self.assertEqual(project.manage(self.path)["current"],str(dest))
        self.assertFalse(delivery.report(self.path)["project"]["is_current"])
        self.assertRaisesRegex(ValueError,"current project",delivery.bind,self.path,self.raw)
        self.assertTrue(project.status(dest)["is_current"])
