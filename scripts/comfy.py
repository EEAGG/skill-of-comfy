"""Comfy Desktop workflow library and execution helper."""
import library, drama, materials, mie
import argparse, json, sys, subprocess
from pathlib import Path
from urllib.parse import quote
from instance import ensure, load, request, require
from jobs import (WIKI, ASSETS, CAT, item, draft, draft_info, stage, dump, process, summary,
                  history, wait, probe)
from checks import schema

def mie_route(name):
    item(name)
    return mie.route(name,json.loads(load(ASSETS/(name+".json"))))

def backend_args(p, adapt=False):
    if not adapt:
        p.add_argument("--backend",choices=("native",mie.BACKEND),default="native")
    p.add_argument("--segments",action="store_true",help="Opt in to segmented Ref2VA for long H3 workflows")
    p.add_argument("--ram",type=int,help="Tela RAM budget in GB, 0 for auto")
    p.add_argument("--overlap-cap",type=int,help="Maximum inherited frames per seam (1..39)")
    p.add_argument("--hold",type=int,help="Repeat one visible guide across five frames")
    p.add_argument("--control-end",type=float,help="Fraction of steps under segmented pose control")
    for key,values in mie.CHOICES.items():
        p.add_argument("--"+key,choices=values)

def backend_options(a):
    opts={key:getattr(a,key) for key in mie.CHOICES if getattr(a,key)}
    opts.update({k:getattr(a,k) for k in mie.EXTRA-{"prompts","segments"} if getattr(a,k) is not None})
    if a.segments:opts["segments"]=True
    require(not opts or getattr(a,"backend",mie.BACKEND)==mie.BACKEND,"Tela options need --backend mie-tela")
    return opts

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_subparsers(dest="action",required=True)
    sub=actions.add_parser
    sub("status")
    sub("ensure")
    sub("find").add_argument("query",nargs="?",default="")
    sub("show").add_argument("name")
    sub("params").add_argument("name")
    sub("looks")
    pages=sorted(p.stem for p in WIKI.glob("*.md") if p.is_file())
    sub("wiki",help="Read a topic from references (default: index)").add_argument(
        "page",nargs="?",default="index",choices=pages)
    import board
    board_cli=sub("board",help="Offline staging, asset lineage, shot audit and optional H3 plan")
    board.configure(board_cli)
    p=sub("inkcheck",help="Measure selected lines, tones and swatches without changing the images")
    p.add_argument("ink",type=Path)
    p.add_argument("images",nargs="+",type=Path)
    p.add_argument("--regions",required=True,type=Path)
    p.add_argument("--reference",type=Path)
    p=sub("cutcheck",help="Check measured source events against retained edit ranges")
    p.add_argument("edit",type=Path)
    p.add_argument("--media",type=Path)
    p=sub("inventory",help="Inventory files or source directories before selecting templates")
    p.add_argument("file",type=Path)
    p.add_argument("sources",nargs="+",type=Path)
    p.add_argument("--goal",choices=("image","video"),default="video")
    p=sub("routes",help="Compare classified media roles to template inputs")
    p.add_argument("file",type=Path)
    p=sub("compare-video",help="Compare complete primary tracks and file contents")
    p.add_argument("left",type=Path)
    p.add_argument("right",type=Path)
    p=sub("inspect-video",help="Read-only continuity scan for any video")
    p.add_argument("file",type=Path)
    p.add_argument("--mode",choices=materials.POLICIES,default="moving")
    p.add_argument("--cuts",help="Optional known cuts, e.g. 48,96. Leave out for transitions without exact frames")
    sub("mie",help="Show Mie-Tela coverage and native exceptions").add_argument("name",nargs="?")
    p=sub("adapt",help="Copy a native plan to a new Mie-Tela or mixed plan")
    p.add_argument("source",type=Path)
    p.add_argument("file",type=Path)
    backend_args(p,True)
    p=sub("draft")
    backend_args(p)
    p.add_argument("file",type=Path)
    p.add_argument("names",nargs="+")
    p.add_argument("--inventory",type=Path,help="Completed inventory with source roles and workflow choice")
    p.add_argument("--sequence",help="Final edit order of video steps, e.g. p1,p2")
    p.add_argument("--guides",help="Drama guide frames after frame zero, comma separated")
    p.add_argument("--source",type=Path,help="Drama only. Stage a 24 fps source and extract frame zero and --guides images")
    p.add_argument("--sound",choices=drama.SOUND,help="Drama audio policy, default original")
    p.add_argument("--preset",help="Pose control preset for one compatible step")
    p.add_argument("--look",choices=library.LOOKS,help="Append a consistent art direction to prompt slots")
    p.add_argument("--seconds",help="Context Windows final duration at 24 fps")
    p.add_argument("--size",help="Context Windows canvas, e.g. 1024x576")
    p=sub("export")
    backend_args(p)
    p.add_argument("name")
    p.add_argument("file",type=Path)
    sub("stage").add_argument("files",nargs="+",type=Path)
    sub("probe").add_argument("file",type=Path)
    p=sub("report",help="Recover the current plan, feedback, evidence and release status")
    p.add_argument("file",type=Path)
    p.add_argument("--brief",action="store_true",help="Show current file, checks, feedback and next action")
    p.add_argument("--verify",type=Path,help="Check the proposed handoff against the current video")
    p=sub("project",help="List project versions or link a separate component plan")
    p.add_argument("file",type=Path)
    p.add_argument("--link",nargs=2,metavar=("ALIAS","PLAN"))
    p.add_argument("--issue",help="Existing feedback ID addressed by this component")
    p.add_argument("--strategy",help="Changed approach for a repeated issue")
    p=sub("feedback",help="Record a user rejection or new requirement before revising")
    p.add_argument("file",type=Path)
    p.add_argument("--id",required=True)
    p.add_argument("--check",required=True)
    p.add_argument("--supersedes",help="Retire a previous requirement by ID")
    p.add_argument("--step")
    p.add_argument("--at",help="Affected frame intervals, e.g. 10-24,30")
    p=sub("finalize",help="Bind and inspect an edited video before final review")
    p.add_argument("file",type=Path)
    p.add_argument("media",type=Path)
    p.add_argument("--changed",help="Changed frame ranges requiring visual review")
    p.add_argument("--edit",type=Path,help="Revised delivery specification JSON for post-production only")
    p.add_argument("--source",action="append",help="Linked component alias used in this edit (repeatable)")
    p=sub("review",help="Track video quality, playback and release separately from generation")
    p.add_argument("file",type=Path)
    p.add_argument("--step")
    p.add_argument("--final",action="store_true",help="Review the file bound by finalize")
    p.add_argument("--via",choices=("player","user"),help="Playback/listening source, self-reported")
    entry=p.add_mutually_exclusive_group()
    entry.add_argument("--extract",metavar="targets|suggestions|all|0,3-7")
    entry.add_argument("--seen",help="Actually reviewed frames, e.g. 0,3-7")
    entry.add_argument("--played",action="store_true",help="Attest full continuous playback and describe observations")
    entry.add_argument("--listened",action="store_true",help="Attest actual listening and describe sync")
    entry.add_argument("--resolve",type=int,metavar="EVENT",help="Explain a checked technical alert. Visual cues are optional")
    entry.add_argument("--release",action="store_true",help="Verify all evidence before handoff")
    entry.add_argument("--preview",action="store_true",help="Export a labelled, unapproved preview")
    entry.add_argument("--user-rating",choices=("usable","accepted"),help="Record explicit user feedback with --note")
    entry.add_argument("--pass",dest="passed",type=int,metavar="ITEM")
    entry.add_argument("--fail",dest="failed",type=int,metavar="ITEM")
    p.add_argument("--note")
    p.add_argument("--at",help="Failed frame numbers/ranges to recheck on the next version")
    p.add_argument("--output",type=Path,help="New file for --release or --preview")
    p=sub("revise",help="Copy a reviewed video plan, carrying its criteria and unresolved issues")
    p.add_argument("file",type=Path)
    p.add_argument("dest",type=Path)
    p.add_argument("--hypothesis",required=True)
    p.add_argument("--strategy")
    for action in ("plan","run"):
        p=sub(action)
        p.add_argument("file",type=Path)
        if action=="run":
            p.add_argument("--mie-tela",action="store_true",help="Allow this local plugin plus native nodes only")
        mode=p.add_mutually_exclusive_group()
        mode.add_argument("--submit",action="store_true")
        mode.add_argument("--resume",action="store_true")
        mode.add_argument("--live",action="store_true",help="Check against an already running instance without submitting")
        p.add_argument("--preview",action="store_true",help="Include assembled H3 branch text in checks")
        if action=="plan":
            p.add_argument("--no-reuse",action="store_true",help="Skip reuse from parent plan, e.g. after model changes")
        p.add_argument("--native-only",action="store_true",help="Require live local node origins. Never submit API or custom nodes.")
        p.add_argument("--wait",type=int,default=5400 if action=="plan" else 0,metavar="SECONDS")
    p=sub("wait")
    p.add_argument("id")
    p.add_argument("--seconds",type=int,default=3600)
    p=sub("history")
    p.add_argument("id",nargs="?",default="latest")
    p.add_argument("--export",type=Path)
    sub("workflows").add_argument("filter",nargs="?",default="")
    sub("models").add_argument("folder",nargs="?")
    sub("node").add_argument("name")
    a=parser.parse_args()
    c=a.action
    if c=="board":
        raise SystemExit(board.run(a,board_cli))
    if c=="inkcheck":
        from inkcheck import measure
        return measure(a.ink,a.images,json.loads(load(a.regions)),a.reference)
    if c=="cutcheck":
        import cutcheck
        try:
            result=cutcheck.inspect(json.loads(load(board.example_path(a.edit))),a.media)
        except (ValueError,KeyError,TypeError,OSError,AttributeError) as exc:
            parser.error(str(exc))
        print(json.dumps(result,ensure_ascii=False))
        raise SystemExit(int(bool(result["errors"])))
    if c=="review":
        flags=[part.split("=",1)[0] for part in sys.argv[2:] if part.startswith("--")]
        require(len(flags)==len(set(flags)),"Use one review action and one note per call")
    if c in ("status","ensure"):return ensure(c=="ensure")
    if c=="find":
        if a.query.lower().strip() in ("mie","tela","mie-tela","comfyui-mie-tela"):
            return ["wiki mie-tela · draft 文件 模板 --backend mie-tela"]+[
                n+" "+CAT[n]["title"] for n in CAT if mie_route(n)["backend"]==mie.BACKEND or mie_route(n).get("segmented")]
        return library.find(CAT,a.query)
    if c=="looks":return library.LOOKS
    if c=="params":
        item(a.name)
        card=load(WIKI/"cards"/(a.name+".md"))
        import h3
        if mie_route(a.name).get("segmented"):
            card="分段选项 "+mie_route(a.name)["option"]+"。先看 wiki mie-segments。\n\n"+card
        elif mie_route(a.name)["backend"]==mie.BACKEND:
            card="Mie-Tela 可用。计划参数沿用本卡的原生编号，实际接线与限制见 wiki mie-tela。\n\n"+card
        if h3.encoders(json.loads(load(ASSETS/(a.name+".json")))):
            return "H3 视频使用 wiki h3 的新草稿字段。提交前用 plan 文件 --preview，成片用 wiki review。\n\n"+card
        return card
    if c=="mie":return {n:mie_route(n) for n in ([a.name] if a.name else CAT)}
    if c=="adapt":
        plan=json.loads(load(a.source))
        require(all(s.get("backend","native")=="native" and "tela" not in s for s in plan["steps"]),
                "adapt needs a native plan. Edit existing tela options directly")
        report=mie.configure(plan,mie_route,backend_options(a))
        dump(a.file,plan,True)
        return dict(file=str(a.file.resolve()),routing=report)
    if c=="show":
        spec=item(a.name)
        if a.name=='cw-drama':
            spec=dict(spec,inputs=drama.plan_slots(spec),guides=[dict(frame=72,image='insert.png',note='道具静止')],sound=list(drama.SOUND))
            spec.pop('guide_nodes')
        return dict(library.describe(a.name,spec),mie_tela=mie_route(a.name))
    if c=="wiki":return load(WIKI/(a.page+".md"))
    if c=="inventory":
        doc=materials.inventory(a.sources,a.goal)
        dump(a.file,doc,True)
        return dict(file=str(a.file.resolve()),count=len(doc["sources"]),other_files=doc["other_files"],
                    next="Inspect each file, fill roles and continuity, then use routes. See wiki planning")
    if c=="routes":return materials.routes(json.loads(load(a.file)),CAT,ASSETS)
    if c=="compare-video":
        from compare_media import compare
        return compare(a.left,a.right)
    if c=="inspect-video":
        import quality
        cuts=[int(n) for n in a.cuts.split(",")] if a.cuts else []
        return quality.scan(a.file,dict(mode=a.mode,cuts=cuts))
    if c=="draft":
        opts=backend_options(a)
        require(not a.file.exists(),"Choose a new draft file")
        doc=json.loads(load(a.inventory)) if a.inventory else None
        if doc is not None:
            comparison=materials.routes(doc,CAT,ASSETS)
            require(materials.filled(doc["choice"]),"Record workflow choice after comparing routes")
            if a.names[-1] in CAT:
                require(doc["goal"]==item(a.names[-1])["outputs"]["out1"][1],"Inventory goal differs from output")
            if len(a.names)==1 and a.names[0] in CAT and a.names[0]!="cw-drama":
                graph=json.loads(load(ASSETS/(a.names[0]+".json")))
                slots=len(materials.bindings(graph))
                required=comparison["roles"].get("keyframe",0)
                require(required<=slots,
                        f"{required} keyframes cannot fit {slots} temporal slots. Compare routes or compose steps")
        plan=draft(a.names,a.seconds,a.size,a.preset,a.look,a.source,a.guides,a.sound)
        if a.sequence is not None:
            keys=[k.strip() for k in a.sequence.split(",")]
            require(set(keys)<={s["id"] for s in plan["steps"] if item(s["use"])["outputs"]["out1"][1]=="video"},
                    "Use video step IDs in --sequence")
            plan["delivery"]={"clips":keys}
        if doc is not None:
            if a.source:
                materials.derived(doc,plan,a.source)
            plan["materials"]=doc
        routing=mie.configure(plan,mie_route,opts) if a.backend==mie.BACKEND else None
        info=draft_info(plan)
        dump(a.file,plan,True)
        return {"file":str(a.file.resolve()),"steps":[s["use"] for s in plan["steps"]],
                **({"routing":routing} if routing else {}),
                **({"comparison":comparison} if doc is not None else {}),
                **({"h3":info} if info else {})}
    if c=="export":
        from notes import annotate
        spec=item(a.name)
        if a.name=='cw-drama':spec=drama.export_spec(spec)
        _,purpose,_,choice=library.family(a.name)
        g=json.loads(load(ASSETS/(a.name+".json")))
        opts=backend_options(a)
        if a.backend==mie.BACKEND:
            graph,info=mie.convert(a.name,g,opts)
            fields=mie.slots(graph)
            require(fields.keys()==spec["inputs"].keys(),"Mie-Tela export lost input slots")
            dump(a.file,graph,True)
            return dict(file=str(a.file.resolve()),fill=fields,outputs=spec["outputs"],mie_tela=info)
        dump(a.file,annotate(a.name,g,spec,purpose,choice),True)
        return dict(file=str(a.file.resolve()),fill=spec['inputs'],outputs=spec['outputs'])
    if c=="stage":return [stage(f) for f in a.files]
    if c=="probe":return probe(a.file)
    if c=="project":
        import project
        return project.manage(a.file,a.link,a.issue,a.strategy)
    if c in ("feedback","report","finalize"):
        import delivery
        if c=="feedback":return delivery.add_feedback(a.file,a.id,a.check,a.at,a.step,a.supersedes)
        if c=="finalize":return delivery.bind(a.file,a.media,a.changed,a.edit,a.source)
        return delivery.report(a.file,a.brief,a.verify)
    if c=="review":
        from review import review
        return review(a.file,a.step,a.extract,a.seen,a.passed,a.failed,a.note,a.at,
                      a.played,a.listened,a.resolve,a.release,a.output,a.final,a.via,a.preview,a.user_rating)
    if c=="revise":
        from review import revise
        return revise(a.file,a.dest,a.hypothesis,a.strategy)
    if c in ("run","plan"):
        require(not a.preview or not (a.submit or a.resume),"--preview is for checks only")
        return process(a.file,"submit" if a.submit else "resume" if a.resume else "check",
            max(0,a.wait),a.live or a.submit or a.resume or a.native_only,c=="run",a.preview,a.native_only,
            getattr(a,"no_reuse",False),getattr(a,"mie_tela",False))
    require(ensure()["ready"],"H3-Dual offline. Use ensure for authorized execution")
    if c=="wait":return wait(a.id,a.seconds)
    if c=="history":
        pid,r=history(a.id)
        require(r is not None,"No record. Check queue with the full prompt ID")
        if a.export:dump(a.export,r["prompt"][2],True)
        return summary(pid,r)
    if c=="node":return schema(a.name)
    if c=="models":return request("/models"+("/"+quote(a.folder,safe="") if a.folder else ""))
    if c=="workflows":return [n for n in request("/userdata?dir=workflows&recurse=true") if a.filter.casefold() in n.casefold()]

if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        result=main()
        print(result if isinstance(result,str) else json.dumps(result,ensure_ascii=False))
        if isinstance(result,dict) and (result.get("status") in ("error","failed","unknown","interrupted")
                                        or result.get("verified_file_matches") is False):
            sys.exit(2)
    except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError,RuntimeError,subprocess.SubprocessError) as e:
        sys.exit(f"{type(e).__name__}: {str(e)[:680]}")
