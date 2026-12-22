"""Comfy Desktop workflow library and execution helper."""
import library, drama
import argparse, json, sys, subprocess
from pathlib import Path
from urllib.parse import quote
from instance import ensure, load, request, require
from jobs import (WIKI, ASSETS, CAT, item, draft, stage, dump, process, summary,
                  history, wait, probe)
from checks import schema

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
    sub("wiki").add_argument("page",choices=["models","compose","instance","parameters","20s","index","motion","styles","pose-long","drama"])
    p=sub("draft")
    p.add_argument("file",type=Path)
    p.add_argument("names",nargs="+")
    p.add_argument("--guides",help="Drama guide frames after frame zero, comma separated")
    p.add_argument("--source",type=Path,help="Drama only. Stage a 24 fps source and extract frame zero and --guides images")
    p.add_argument("--sound",choices=drama.SOUND,help="Drama audio policy, default original")
    p.add_argument("--preset",help="Pose control preset for one compatible step")
    p.add_argument("--look",choices=library.LOOKS,help="Append a consistent art direction to prompt slots")
    p.add_argument("--seconds",help="Context Windows final duration at 24 fps")
    p.add_argument("--size",help="Context Windows canvas, e.g. 1024x576")
    p=sub("export")
    p.add_argument("name")
    p.add_argument("file",type=Path)
    sub("stage").add_argument("files",nargs="+",type=Path)
    sub("probe").add_argument("file",type=Path)
    for action in ("plan","run"):
        p=sub(action)
        p.add_argument("file",type=Path)
        mode=p.add_mutually_exclusive_group()
        mode.add_argument("--submit",action="store_true")
        mode.add_argument("--resume",action="store_true")
        mode.add_argument("--live",action="store_true",help="Check against an already running instance without submitting")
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
    if c in ("status","ensure"):return ensure(c=="ensure")
    if c=="find":return library.find(CAT,a.query)
    if c=="looks":return library.LOOKS
    if c=="params":
        item(a.name)
        return load(WIKI/"cards"/(a.name+".md"))
    if c=="show":
        spec=item(a.name)
        if a.name=='cw-drama':
            spec=dict(spec,inputs=drama.plan_slots(spec),guides=[dict(frame=72,image='insert.png',note='道具静止')],sound=list(drama.SOUND))
            spec.pop('guide_nodes')
        return library.describe(a.name,spec)
    if c=="wiki":return load(WIKI/(a.page+".md"))
    if c=="draft":
        require(not a.file.exists(),"Choose a new draft file")
        plan=draft(a.names,a.seconds,a.size,a.preset,a.look,a.source,a.guides,a.sound)
        dump(a.file,plan,True)
        return {"file":str(a.file.resolve()),"steps":[s["use"] for s in plan["steps"]]}
    if c=="export":
        from notes import annotate
        spec=item(a.name)
        if a.name=='cw-drama':spec=drama.export_spec(spec)
        _,purpose,_,choice=library.family(a.name)
        g=json.loads(load(ASSETS/(a.name+".json")))
        dump(a.file,annotate(a.name,g,spec,purpose,choice),True)
        return dict(file=str(a.file.resolve()),fill=spec['inputs'],outputs=spec['outputs'])
    if c=="stage":return [stage(f) for f in a.files]
    if c=="probe":return probe(a.file)
    if c in ("run","plan"):
        return process(a.file,"submit" if a.submit else "resume" if a.resume else "check",
            max(0,a.wait),a.live or a.submit or a.resume,c=="run")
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
        if isinstance(result,dict) and result.get("status") in ("error","failed","unknown","interrupted"):
            sys.exit(2)
    except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError,RuntimeError,subprocess.SubprocessError) as e:
        sys.exit(f"{type(e).__name__}: {str(e)[:680]}")
