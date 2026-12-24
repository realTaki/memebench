"""Disposable, job-owned MCP server and network."""
import contextlib,subprocess,time,shutil,json
if __package__:
    from .network import bridge_egress
else:
    from network import bridge_egress
from pathlib import Path

@contextlib.contextmanager
def start_mcp(env, job_name, *, real, task="copy_trading_zeroshot"):
    """No published ports or extra persistent infrastructure: one trusted MCP
    on a job-only Docker network; real native Agents use its outbound route."""
    if env.get("MEME_SHARED_MCP_NAME"):
        with start_shared_lane(env,job_name,real=real,task=task):
            yield
        return
    network=job_name+"-evidence"
    name=job_name+"-mcp"
    def docker(*args, **kw):
        return subprocess.run(["docker",*args],check=True,text=True,stdout=subprocess.PIPE,**kw).stdout.strip()
    docker("network","create",*([] if real else ["--internal"]),network)
    try:
        opts=["run","-d","--name",name,"--network",network,"--network-alias","mcp-server",
              "--log-driver","json-file","--log-opt","max-size=8m","--log-opt","max-file=2",
              "--cpus","2","--memory","8g","--memory-swap","8g",
              "--user",env["MEME_UID"]+":"+env["MEME_GID"]]
        for key in ("MEME_INPUT_MODE","MEME_ROSTER_SHA256","MEME_SEED","MEME_SIZE","MEME_PAPER_SAMPLE"):
            opts+=["-e",key+"="+env[key]]
        if task=="copy_trading_zeroshot":
            for key in ("MEME_EVIDENCE_PROJECTION","MEME_EVIDENCE_PROJECTION_SHA256"):
                if key in env:opts+=["-e",key+"="+env[key]]
        opts+=["-e","MEME_TASK="+task,"-e","MEME_PERSISTENT="+("1" if task=="copy_trading_zeroshot" else "0")]
        if env.get("MEME_QUERY_ARTIFACTS")=="1" or task=="copy_trading_modeling":
            query_root=Path(env["MEME_QUERY_ROOT"])
            query_root.mkdir(mode=0o700,exist_ok=True)
            if task=="copy_trading_zeroshot":
                for i in range(1,int(env["MEME_SIZE"])+1):(query_root/f"case-{i:03d}").mkdir(mode=0o700)
            opts+=["-e","MEME_QUERY_ARTIFACTS="+env.get("MEME_QUERY_ARTIFACTS","0"),"--mount",f"type=bind,source={query_root},target=/queries"]
        for key,dst in (("MEME_SHARED","shared"),("MEME_EXAMPLES","examples"),("MEME_ROSTER","roster")):
            opts+=["--mount",f"type=bind,source={env[key]},target=/input/{dst},readonly"]
        evidence=Path(env["MEME_JOB_EVIDENCE"])
        evidence.mkdir(mode=0o700,exist_ok=True)
        opts+=["--mount",f"type=bind,source={evidence},target=/evidence"]
        docker(*opts,"memebench-mcp:local","python","tasks/_harbor/serve.py")
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            p=subprocess.run(["docker","exec",name,"python","-c",
              "import urllib.request; urllib.request.urlopen('http://localhost:8000/health',timeout=2)"],
              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            if p.returncode==0:break
            time.sleep(.5)
        else:raise RuntimeError("Persistent MCP did not become ready")
        env.update(MEME_MCP_CONTAINER=name,MEME_EVIDENCE_NETWORK=network,MEME_TASK_MODE=task)
        with bridge_egress(network,json.loads(env.get("MEME_PROVIDER_ROUTES","{}")),evidence/"egress.json"):
            yield
    finally:
        subprocess.run(["docker","rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        subprocess.run(["docker","network","rm",network],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if task=="copy_trading_zeroshot" and env.get("MEME_QUERY_ARTIFACTS")=="1":shutil.rmtree(env["MEME_QUERY_ROOT"],ignore_errors=True)


def _docker(*args, **kwargs):
    return subprocess.run(["docker",*args],check=True,text=True,stdout=subprocess.PIPE,**kwargs).stdout.strip()


def shared_lane_command(config, command):
    """The job's trusted control command addresses only its own MCP process."""
    from shlex import quote
    prefix="python tasks/_harbor/serve.py"
    if not command.startswith(prefix):raise ValueError("Unknown MCP control command")
    return prefix+" --lane "+quote(config)+command[len(prefix):]


def launch_lane(container, config):
    from shlex import quote
    # The job log is separate from other lanes and remains in trusted storage.
    script=shared_lane_command(config,"python tasks/_harbor/serve.py")
    _docker("exec","-d",container,"sh","-c","exec "+script+" >>"+quote(str(Path(config).parent/"server.log"))+" 2>&1")


def stop_lane(container, config):
    pid_file=str(Path(config).parent/"server.pid")
    # Never signal PID1, which is the shared container's idle owner. Check the
    # process command line still names this exact trusted lane before signalling.
    script='''p=$(cat "$1" 2>/dev/null) || exit 0
[ "$p" -gt 1 ] || exit 1
if [ -r "/proc/$p/cmdline" ] && tr '\\000' '\\n' < "/proc/$p/cmdline" | grep -Fxq "$2"; then
  kill "$p" 2>/dev/null || :
  for i in 1 2 3 4 5 6 7 8 9 10; do
    [ -e "/proc/$p" ] || exit 0
    sleep .2
  done
  if [ -r "/proc/$p/cmdline" ] && tr '\\000' '\\n' < "/proc/$p/cmdline" | grep -Fxq "$2"; then kill -KILL "$p"; fi
fi'''
    subprocess.run(["docker","exec",container,"sh","-c",script,"sh",pid_file,config],check=True,stdout=subprocess.DEVNULL)


def wait_lane(container, ip, timeout=120):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        p=subprocess.run(["docker","exec",container,"python","-c",
            "import urllib.request,sys;urllib.request.urlopen('http://'+sys.argv[1]+':8000/health',timeout=2)",ip],
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if p.returncode==0:return
        time.sleep(.5)
    raise RuntimeError("Shared MCP lane did not become ready")


@contextlib.contextmanager
def start_shared_lane(env, job_name, *, real, task):
    """One container/cgroup, independent native service per active job.

    The owner supplies an explicit shared run root/container name. Each lane
    has its own network, process, private roster and output. The common source
    release is mounted once. No model provider traffic is handled here.
    """
    import fcntl,json,re
    root=Path(env["MEME_SHARED_MCP_JOB_ROOT"]).resolve(strict=True)
    name=env["MEME_SHARED_MCP_NAME"]
    if not re.fullmatch(r"memebench-[a-z0-9-]+-mcp",name):
        raise ValueError("Expected an explicit MEMEBench shared MCP name")
    network=job_name+"-evidence"
    common_shared=Path(env.get("MEME_SHARED_MCP_COMMON_SHARED",env["MEME_SHARED"])).resolve(strict=True)
    common_examples=Path(env["MEME_EXAMPLES"]).resolve(strict=True)
    def path_in_root(path,*,readonly=False):
        return str(Path("/input/jobs" if readonly else "/jobs")/Path(path).resolve().relative_to(root))
    evidence=Path(env["MEME_JOB_EVIDENCE"]);evidence.mkdir(mode=0o700,exist_ok=True)
    query_root=Path(env["MEME_QUERY_ROOT"]) if "MEME_QUERY_ROOT" in env else evidence.parent/"query-files"
    query_root.mkdir(mode=0o700,exist_ok=True)
    if task=="copy_trading_zeroshot" and env.get("MEME_QUERY_ARTIFACTS")=="1":
        for i in range(1,int(env["MEME_SIZE"])+1):(query_root/f"case-{i:03d}").mkdir(mode=0o700,exist_ok=True)
    config=evidence/"lane-config.json"
    lane=path_in_root(config)
    # Creation/build is serialized, not Agent execution. The outer coordinator
    # owns the shared container and removes it only after both queues finish.
    with (root/".shared-mcp.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        p=subprocess.run(["docker","inspect","--format","{{.State.Running}}",name],capture_output=True,text=True)
        _docker("network","create",*([] if real else ["--internal"]),network)
        anchor=name+"-anchor"
        try:
            if p.returncode:
                # Docker records the initial network in HostConfig.NetworkMode.
                # Removing that first lane prevents future network.connect even
                # while other lanes run. Give the shared container its own
                # inert primary bridge for its entire lifetime.
                _docker("network","create","--internal",anchor)
                try:
                    _docker("run","-d","--name",name,"--network",anchor,"--init",
                "--label","org.memebench.shared-mcp-root="+str(root),
                "--cpus","2","--memory","8g","--memory-swap","8g",
                "--user",env["MEME_UID"]+":"+env["MEME_GID"],
                "--log-driver","json-file","--log-opt","max-size=8m","--log-opt","max-file=2",
                "--mount",f"type=bind,source={common_shared},target=/input/shared,readonly",
                "--mount",f"type=bind,source={common_examples},target=/input/examples,readonly",
                "--mount",f"type=bind,source={root},target=/jobs",
                "--mount",f"type=bind,source={root},target=/input/jobs,readonly",
                "memebench-mcp:local","sleep","infinity")
                except Exception:
                    subprocess.run(["docker","network","rm",anchor],check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    raise
            else:
                info=json.loads(_docker("inspect",name))[0]
                mounts={m["Destination"]:Path(m["Source"]).resolve() for m in info["Mounts"]}
                if (p.stdout.strip()!="true" or info["Config"]["Labels"].get("org.memebench.shared-mcp-root")!=str(root)
                    or info["Image"]!=_docker("image","inspect","--format","{{.Id}}","memebench-mcp:local")
                    or mounts.get("/input/shared")!=common_shared or mounts.get("/input/examples")!=common_examples):
                    raise RuntimeError("Shared MCP container differs from this run's source or mounts")
            _docker("network","connect","--alias","mcp-server",network,name)
        except Exception:
            subprocess.run(["docker","network","rm",network],check=False)
            raise
    try:
        ip=json.loads(_docker("inspect",name))[0]["NetworkSettings"]["Networks"][network]["IPAddress"]
        data={k:env[k] for k in ("MEME_INPUT_MODE","MEME_ROSTER_SHA256","MEME_SEED","MEME_SIZE","MEME_PAPER_SAMPLE")}
        data.update(MEME_TASK=task,MEME_PERSISTENT="1" if task=="copy_trading_zeroshot" else "0",
            MEME_QUERY_ARTIFACTS=env.get("MEME_QUERY_ARTIFACTS","0"),
            MEME_MCP_EVIDENCE_DIR=path_in_root(evidence),
            MEME_MCP_QUERY_DIR=path_in_root(query_root),
            MEME_MCP_ROSTER_DIR=path_in_root(env["MEME_ROSTER"],readonly=True) if real or task=="copy_trading_modeling" else "/input/examples",
            MEME_MCP_SHARED_DIR="/input/shared" if Path(env["MEME_SHARED"]).resolve()==common_shared else path_in_root(env["MEME_SHARED"],readonly=True),
            MEME_MCP_EXAMPLES_DIR="/input/examples",MEME_MCP_LISTEN=ip,
            MEME_MCP_PID_FILE=path_in_root(evidence/"server.pid"))
        if task=="copy_trading_zeroshot":
            data.update({k:env[k] for k in ("MEME_EVIDENCE_PROJECTION","MEME_EVIDENCE_PROJECTION_SHA256") if k in env})
        config.write_text(json.dumps(data)+"\n")
        launch_lane(name,lane)
        wait_lane(name,ip)
        env.update(MEME_MCP_CONTAINER=name,MEME_EVIDENCE_NETWORK=network,MEME_MCP_LANE=lane,
            MEME_MCP_LANE_IP=ip,MEME_TASK_MODE=task)
        with bridge_egress(network,json.loads(env.get("MEME_PROVIDER_ROUTES","{}")),evidence/"egress.json"):
            yield
    finally:
        # Other trials may still be running in the same cgroup.
        if config.exists():stop_lane(name,lane)
        subprocess.run(["docker","network","disconnect",network,name],check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        subprocess.run(["docker","network","rm",network],check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if task=="copy_trading_zeroshot" and env.get("MEME_QUERY_ARTIFACTS")=="1":
            shutil.rmtree(query_root,ignore_errors=True)
