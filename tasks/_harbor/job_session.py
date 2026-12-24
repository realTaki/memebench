"""Disposable, job-owned MCP server and network."""
import contextlib,subprocess,time,shutil
from pathlib import Path

@contextlib.contextmanager
def start_mcp(env, job_name, *, real):
    """No published ports or extra persistent infrastructure: one trusted MCP
    on a job-only internal network, plus outbound access for its fixed relay."""
    network=job_name+"-evidence"
    name=job_name+"-mcp"
    def docker(*args, **kw):
        return subprocess.run(["docker",*args],check=True,text=True,stdout=subprocess.PIPE,**kw).stdout.strip()
    docker("network","create","--internal",network)
    try:
        opts=["run","-d","--name",name,"--network",network,"--network-alias","mcp-server",
              "--log-driver","json-file","--log-opt","max-size=8m","--log-opt","max-file=2",
              "--cpus","2","--memory","8g","--memory-swap","8g",
              "--user",env["MEME_UID"]+":"+env["MEME_GID"]]
        for key in ("MEME_INPUT_MODE","MEME_ROSTER_SHA256","MEME_SEED","MEME_SIZE"):
            opts+=["-e",key+"="+env[key]]
        opts+=["-e","MEME_TASK=copy_trading_zeroshot","-e","MEME_PERSISTENT=1"]
        if real:
            store=env["MEME_PROVIDER_AUTH"]
            opts+=["-e","MEME_PROVIDER=subscription","-e","MEME_PROVIDER_AUTH="+store,"--mount",
                   f"type=bind,source={env['MEME_AUTH_FILE']},target=/run/memebench/provider-auth.json,readonly"]
        if env.get("MEME_QUERY_ARTIFACTS")=="1":
            query_root=Path(env["MEME_QUERY_ROOT"])
            query_root.mkdir(mode=0o700)
            for i in range(1,int(env["MEME_SIZE"])+1):(query_root/f"case-{i:03d}").mkdir(mode=0o700)
            opts+=["-e","MEME_QUERY_ARTIFACTS=1","--mount",f"type=bind,source={query_root},target=/queries"]
        for key,dst in (("MEME_SHARED","shared"),("MEME_EXAMPLES","examples"),("MEME_ROSTER","roster")):
            opts+=["--mount",f"type=bind,source={env[key]},target=/input/{dst},readonly"]
        evidence=Path(env["MEME_JOB_EVIDENCE"])
        evidence.mkdir(mode=0o700)
        opts+=["--mount",f"type=bind,source={evidence},target=/evidence"]
        docker(*opts,"memebench-mcp:local","python","tasks/_harbor/serve.py")
        if real:docker("network","connect","bridge",name)
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            p=subprocess.run(["docker","exec",name,"python","-c",
              "import urllib.request; urllib.request.urlopen('http://localhost:8000/health',timeout=2)"],
              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            if p.returncode==0:break
            time.sleep(.5)
        else:raise RuntimeError("Persistent MCP did not become ready")
        env.update(MEME_MCP_CONTAINER=name,MEME_EVIDENCE_NETWORK=network)
        yield
    finally:
        subprocess.run(["docker","rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        subprocess.run(["docker","network","rm",network],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if env.get("MEME_QUERY_ARTIFACTS")=="1":shutil.rmtree(env["MEME_QUERY_ROOT"],ignore_errors=True)
