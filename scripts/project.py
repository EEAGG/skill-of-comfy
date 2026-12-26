"""Explicit video project membership. Plans remain immutable and independently resumable."""
from pathlib import Path
from instance import lock, require
from jobs import dump, name_ok
from review import read, folder, digest, video_reports


def member(path):
    ref = folder(path) / "member.json"
    return read(ref) if ref.exists() else {}


def registry(path):
    path = path.resolve()
    ref = member(path)
    root = Path(ref.get("root", path))
    dest = folder(root) / "project.json"
    if not dest.exists():
        require(not ref, "Missing project registry. Restore the original project")
        return dest, dict(root=str(root), current=str(root), components={}, revisions=[])
    data = read(dest)
    require(Path(data["root"]) == root, "Project moved. Restore its original path")
    if ref:
        row = (data["components"].get(ref["alias"]) if "alias" in ref else
               next((r for r in data["revisions"] if Path(r["plan"]) == path), None))
        require(row and Path(row["plan"]) == path, "Incomplete project membership")
    return dest, data


def status(path):
    _, data = registry(path)
    return dict(root=data["root"], current=data["current"], is_current=path.resolve()==Path(data["current"]),
                component=member(path).get("alias"), components=list(data["components"]),
                revisions=len(data["revisions"]))


def current(path):
    context = status(path)
    require(context["is_current"], "Use the current project plan for delivery and feedback: "+context["current"])


def manage(path, link=None, issue=None, strategy=None):
    import delivery
    require(link or not (issue or strategy), "Use --issue or --strategy with --link")
    dest, data = registry(path)
    if not link:
        state = delivery.state_for(Path(data["current"]))
        active = delivery.active_file(Path(data["current"]))
        binding = read(active) if active.exists() else {}
        return dict(**data, run=state["run"], versions=delivery.versions(binding),
                    report=delivery.report(Path(data["current"]), brief=True))
    state = delivery.state_for(path)
    alias, child = name_ok(link[0]), Path(link[1]).resolve(strict=True)
    require(alias not in state["steps"] and alias!="final" and alias not in video_reports(state), "Alias conflicts with a step")
    require(child != path.resolve() and read(child).get("steps"), "Link a separate component plan")
    with lock("delivery-"+state["run"]):
        current(path)
        dest, data = registry(path)
        ref = folder(child)/"member.json"
        previous = data["components"].get(alias)
        refresh = (previous and Path(previous["plan"])==child and ref.exists()
                   and read(ref)==dict(root=data["root"],alias=alias) and not (folder(child)/"state.json").exists())
        require(refresh or (not (folder(child)/"project.json").exists() and not ref.exists()
                and alias not in data["components"]), "Already linked or alias in use")
        require(not (folder(child)/"feedback.json").exists() and not delivery.active_file(child).exists(),
                "Do not demote a plan with its own delivery or feedback")
        records = delivery.journal(path,state)
        active = {i["id"]:i for i in delivery.active_feedback(records)}
        require(not issue or issue in active, "Choose an active feedback ID from report")
        row = dict(plan=str(child),parent=str(path.resolve()),run=state["run"],issue=issue,
                   strategy=(strategy or "").strip(),feedback_id=delivery.fingerprint(records))
        if (folder(child)/"state.json").exists():
            row["existing_run"] = delivery.state_for(child)["run"]
        data["components"][alias] = row
        dump(dest,data)
        if not refresh:dump(ref,dict(root=data["root"],alias=alias),True)
        return dict(alias=alias, **row, next="Review the component; bind the assembled video on the current plan")


def preflight(path,plan,render_id,method_id):
    """Compare independent attempts on the same issue before starting ComfyUI."""
    import delivery
    rev = plan.get("revision",{})
    ref = member(path)
    if "alias" not in ref:
        if rev.get("parent"):
            parent = Path(rev["parent"])
            if (folder(parent)/"state.json").exists():
                current(parent)
        return None
    _, data = registry(path)
    row = data["components"][ref["alias"]]
    main = Path(data["current"])
    state = delivery.state_for(main)
    records = delivery.journal(main,state)
    require(row["run"]==state["run"] and row["feedback_id"]==delivery.fingerprint(records),
            "Project feedback changed. Review and link the draft again on the current plan")
    issue = row["issue"]
    if not issue:
        return row
    check = next(r for r in delivery.active_feedback(records) if r["id"]==issue)
    attempts = []
    for other in data["components"].values():
        prior = Path(other["plan"])
        file = folder(prior)/"state.json"
        if prior!=path.resolve() and other["issue"]==issue and file.exists():
            attempts.append(read(file))
    require(all(s.get("render_id")!=render_id for s in attempts),
            "Already rendered for this issue. Compare the existing component")
    if check["count"]>=2 or len(attempts)>=2:
        require(row["strategy"], "Repeated component retry requires --strategy when linking")
        require(all(s.get("method_id")!=method_id for s in attempts),
                "Repeated component retry: changing the seed alone is insufficient")
    return dict(row,attempts=len(attempts),condition=check["check"])


def start(path,state):
    """Publish the submitted state before pointing the project at it."""
    import delivery
    rev = state["plan"].get("revision",{})
    file = folder(path)/"state.json"
    ref = member(path)
    if ref.get("alias"):
        # Serialize competing component submissions and check for late feedback again.
        _, data = registry(path)
        row = data["components"][ref["alias"]]
        with lock("delivery-"+row["run"]):
            preflight(path,state["plan"],state["render_id"],state["method_id"])
            return dump(file,state,True)
    if not rev.get("parent") or ref:
        return dump(file,state,True)
    parent = Path(rev["parent"])
    if not (folder(parent)/"state.json").exists():
        return dump(file,state,True)
    with lock("delivery-"+rev["run"]):
        current(parent)
        source = delivery.state_for(parent)
        require(source["run"]==rev["run"] and delivery.journal(parent,source)==rev.get("feedback",[]),
                "Parent changed before submission")
        dest, data = registry(parent)
        data["current"] = str(path.resolve())
        data["revisions"].append(dict(plan=data["current"],run=state["run"],parent=str(parent.resolve()),
                                      parent_run=source["run"]))
        dump(file,state,True)
        dump(folder(path)/"member.json",dict(root=data["root"]),True)
        dump(dest,data)


def sources(path,aliases):
    """Pin linked raw video outputs. No component automatically contributes to duration."""
    import delivery
    _, data = registry(path)
    result = {}
    for alias in sorted(set(aliases)):
        require(alias in data["components"], "Unknown component "+alias)
        row = data["components"][alias]
        child = Path(row["plan"])
        require(member(child)==dict(root=data["root"],alias=alias), "Component membership changed")
        state = delivery.state_for(child)
        require(state["run"]==row.get("existing_run",state["run"]), "Linked run changed")
        require(not state.get("delivery") and len(delivery.scopes(state))==1,
                "Link a component with one primary video output")
        key = delivery.scopes(state)[0]
        step = state["steps"][key]
        require(step.get("done"), "Finish the component first")
        file = Path(step["artifacts"]["out1"])
        sha = digest(file)
        require(step.get("hashes",{}).get("out1",sha)==sha,"Component output changed")
        info = video_reports(state)[key]
        result[alias] = dict(plan=str(child),run=state["run"],step=key,video=str(file),sha256=sha,
                             frames=info["frames"],fps=info.get("fps",24),issue=row["issue"])
    return result
