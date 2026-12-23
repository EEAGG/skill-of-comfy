"""Content-checked reuse within a revision chain. Never reuse a review verdict."""
from pathlib import Path
import json
from checks import MEDIA, safe
from instance import load, require
from materials import digest
from delivery import fingerprint


def signature(graph,root,instance,native):
    normalized=json.loads(json.dumps(graph))
    for node in normalized.values():
        fields=node["inputs"]
        fields.pop("filename_prefix",None)
        key=MEDIA.get(node["class_type"])
        if key:
            file=safe(root,fields[key])
            fields[key]=[file.suffix.lower(),digest(file)]
    return fingerprint([normalized,instance.get("version"),instance.get("pid"),bool(native)])


def hashes(artifacts):
    return {slot:digest(Path(path)) for slot,path in artifacts.items()}


def parent(plan):
    rev=plan.get("revision")
    if not rev or not rev.get("parent"):
        return {}
    p=Path(rev["parent"])
    folder=p.parent/(p.name+".dsh")
    if not (folder/"state.json").is_file():
        return {}
    state=json.loads(load(folder/"state.json"))
    require(state["run"]==rev["run"],"Parent run changed")
    return state.get("steps",{})


def match(old,key,outputs,run):
    if not old or not old.get("done") or old.get("cache_key")!=key:
        return None
    saved=old.get("artifacts",{})
    if not saved or set(saved)!=set(outputs):
        return None
    try:
        if hashes(saved)!=old.get("hashes"):
            return None
    except OSError:
        return None
    return dict(id=old["id"],done=True,artifacts=saved,files=list(saved.values()),
                cache_key=key,hashes=old["hashes"],reused_from=run)
