"""One H3-Dual launch gate for all DSH workspaces on this Windows account."""
import contextlib, json, msvcrt, os, shlex, subprocess, time, re, socket
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.parse import quote

DESK = Path(os.environ["APPDATA"]) / "Comfy Desktop"
LOCAL = Path(os.environ["LOCALAPPDATA"]) / "Comfy-Desktop"
SHARED = LOCAL / "ComfyUI-Shared"
INPUT, OUTPUT = SHARED / "input", SHARED / "output"
STATE = Path.home() / ".dsh" / "state" / "comfyui-desktop"
PORT = 8188
BASE = "http://127.0.0.1:8188"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

http = build_opener(ProxyHandler({}), NoRedirect())

def request(route, body=None, timeout=20):
    data = None if body is None else json.dumps(body).encode()
    req = Request(BASE + route, data=data, headers={"Content-Type": "application/json"})
    with http.open(req, timeout=timeout) as response:
        return json.load(response)

def load(file):
    return Path(file).read_text(encoding="utf-8-sig")

def require(ok, why):
    if not ok:
        raise ValueError(why)

@contextlib.contextmanager
def lock(name, seconds=100):
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / (name+".lock")).open("a+b") as f:
        f.seek(0)
        until = time.monotonic()+seconds
        while True:
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                require(time.monotonic()<until, "Another DSH process owns "+name+"; do not start a second copy")
                time.sleep(.4)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)

def launch_args(raw):
    args = shlex.split(raw, posix=False)
    # Desktop may already be running with its single configured exception.
    # Only the configured Mie-Tela integration starts locally with H3-Dual.
    require(args.count("--whitelist-custom-nodes")<=1, "Unexpected custom node whitelist")
    if args[-2:]==["--whitelist-custom-nodes","tela-comfyui"]:
        args=args[:-2]
    mie = args[-2:] == ["--whitelist-custom-nodes","ComfyUI-Mie-Tela"]
    if mie: args=args[:-2]
    require(len(args)==8 and args[0]=="--listen" and args[1] in ("0.0.0.0","127.0.0.1")
            and args[2:]==["--port","8188","--cuda-device","1","--offline","--disable-all-custom-nodes"],
            "Desktop launch profile changed; review once before using this skill")
    args[1]="127.0.0.1"
    return args + (["--whitelist-custom-nodes","ComfyUI-Mie-Tela"] if mie else [])

def profile():
    entries = [x for x in json.loads(load(DESK/"installations.json")) if x["name"]=="H3-Dual"]
    require(len(entries)==1 and entries[0]["status"]=="installed","Expected exactly one installed H3-Dual record")
    x = entries[0]
    root = Path(x["installPath"]).resolve()
    require(root==(LOCAL/"ComfyUI-Installs/H3-Dual").resolve(), "Desktop installation location changed")
    py = root/"ComfyUI/.venv/Scripts/python.exe"
    require(re.fullmatch(r"inst-[\w-]+", x["id"]), "Invalid installation id")
    yaml = DESK/"instance-model-paths"/(x["id"]+".yaml")
    for p in [py,yaml,root/"ComfyUI/main.py",INPUT,OUTPUT]:
        require(p.exists(), f"Desktop path missing: {p}")
    maps = load(yaml).casefold().replace("/", "\\")
    for d in x["modelDirs"]:
        require(Path(d).is_dir() and d.casefold().replace("/", "\\") in maps, f"Desktop model mapping missing: {d}")
    args = launch_args(x["launchArgs"])
    return root, py, args+["--extra-model-paths-config",str(yaml),"--input-directory",str(INPUT),"--output-directory",str(OUTPUT)]

def processes():
    # Use process ancestry: a Windows venv launcher can have a second python.exe child.
    code = r"""
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$ErrorActionPreference='Stop'
$ps=Get-CimInstance Win32_Process -Filter "Name LIKE 'python%.exe'" | Where-Object { $_.CommandLine -match '(?i)(?:^|[\\/\s"])main\.py(?:["\s]|$)|-m\s+comfyui' } | Select-Object ProcessId,ParentProcessId,ExecutablePath,CommandLine
ConvertTo-Json -InputObject @($ps) -Compress
"""
    ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    rows=json.loads(subprocess.check_output([str(ps),"-NoProfile","-NonInteractive","-Command",code],
        creationflags=subprocess.CREATE_NO_WINDOW,timeout=15,encoding="utf-8-sig"))
    tree = subprocess.check_output([str(Path(os.environ["SystemRoot"])/"System32/netstat.exe"),"-ano","-p","TCP"],
        creationflags=subprocess.CREATE_NO_WINDOW,timeout=10).decode(errors="replace")
    owners=set()
    for line in tree.splitlines():
        p=line.split()
        if len(p)==5 and p[1].endswith(":8188") and p[2].endswith(":0") and p[4].isdigit():
            owners.add(int(p[4]))
    return rows, owners

def identity(py):
    rows,owners=processes()
    procs={r["ProcessId"]:r for r in rows}
    def chain(pid):
        seen=set()
        while pid in procs and pid not in seen:
            seen.add(pid)
            pid=procs[pid]["ParentProcessId"]
        return seen
    candidates={pid for pid,r in procs.items() if "comfy" in (r["CommandLine"]+" "+(r["ExecutablePath"] or "")).lower()
                or "--cuda-device" in r["CommandLine"] or "--port 8188" in r["CommandLine"]}
    if not owners:
        require(not candidates, f"ComfyUI detected without a ready 8188 listener: {sorted(candidates)}. Startup pending or different port; no second launch")
        return None
    require(len(owners)==1, f"Conflicting listeners: {owners}")
    pid=next(iter(owners))
    lineage=chain(pid)
    require(lineage and not candidates-lineage, f"Unverified listener or additional ComfyUI process: {owners}, {candidates-lineage}")
    require(any(Path(procs[k]["ExecutablePath"] or ".")==py for k in lineage),
            f"Port 8188 pid {pid} does not use H3-Dual .venv. No restart or submission")
    return pid

def inspect(pid, expected):
    stats=request("/system_stats",timeout=6)
    argv=stats["system"]["argv"]
    require(str(argv[0]).replace("\\","/").split("/")[-1].lower()=="main.py","Unexpected service entry")
    white="--whitelist-custom-nodes"
    require(not any(s.startswith(white+"=") for s in argv),"Unexpected custom node whitelist")
    exceptions=[]
    if white in argv:
        j=argv.index(white)
        require(argv.count(white)==1 and argv[j+1:j+2] in (["tela-comfyui"],["ComfyUI-Mie-Tela"]) and
                (len(argv)==j+2 or argv[j+2].startswith("--")), "Unexpected custom node whitelist")
        exceptions=argv[j+1:j+2]
    for i,key in enumerate(expected):
        if not key.startswith("--"):
            continue
        require(argv.count(key)==1,"H3-Dual missing or duplicate "+key)
        if i+1<len(expected) and not expected[i+1].startswith("--"):
            j=argv.index(key)+1
            value=argv[j] if j<len(argv) else ""
            ok=(value in ("0.0.0.0","127.0.0.1")) if key=="--listen" else (
                Path(value)==Path(expected[i+1]) if key.endswith(("directory","config")) else value==expected[i+1])
            require(ok,f"Different Desktop setting for {key}: {value}")
    require("--disable-dynamic-vram" not in argv,"Temporary VRAM workaround detected. Expected Desktop profile")
    queue=request("/queue")
    # profile() already verified Desktop mappings. validate() checks the specific
    # loaders used by this plan, including jobs with no diffusion or text model.
    return dict(instance="H3-Dual", ready=True, pid=pid,version=stats["system"]["comfyui_version"],
        custom_whitelist=exceptions,
        devices=[dict(name=d["name"],free_mib=d["vram_free"]//2**20) for d in stats["devices"]],
        running=[j[1] for j in queue["queue_running"]],pending=[j[1] for j in queue["queue_pending"]])

def ensure(start=False):
    with lock("instance"):
        root,py,expected=profile()
        pid=identity(py)
        if pid:
            return inspect(pid,expected)
        if not start:
            return dict(instance="H3-Dual",ready=False,reason="offline",next="ensure")
        # Do not race a Desktop startup or silently switch to its auto-selected port.
        require(not (DESK/"port-locks/port-8188.json").exists(),"Desktop holds port lock. Wait for Desktop")
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            s.bind(("127.0.0.1",PORT))
        log=STATE/("startup-"+time.strftime("%Y%m%d-%H%M%S")+".log")
        with log.open("ab") as f:
            env=os.environ.copy()
            for k in ("PYTHONPATH","PYTHONHOME","VIRTUAL_ENV","CUDA_VISIBLE_DEVICES","PYTHONSTARTUP"):
                env.pop(k,None)
            env["PYTHONUTF8"]="1"
            child=subprocess.Popen([str(py),"-s",r"ComfyUI\main.py","--enable-assets",*expected],cwd=root,
                stdin=subprocess.DEVNULL,stdout=f,stderr=f,env=env,close_fds=True,
                creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP)
        for _ in range(90):
            require(child.poll() is None, f"H3-Dual exited. See {log}")
            try:
                request("/system_stats",timeout=2)
            except (URLError,TimeoutError,ConnectionError):
                time.sleep(1)
                continue
            pid=identity(py)
            require(pid,"Lost 8188 while starting")
            return dict(inspect(pid,expected),started=True,launcher_pid=child.pid,log=str(log))
        raise ValueError(f"Startup unconfirmed. Do not restart. See {log}")
