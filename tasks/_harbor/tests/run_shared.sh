#!/bin/sh
# Native Harbor paired-task topology qualification: no credentials/models.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)
cd "$root"
jobroot=${1:?Supply a new, empty shared qualification output directory}
mkdir -p "$jobroot"
jobroot=$(realpath "$jobroot")
test -z "$(ls -A "$jobroot")"
export MEME_SHARED_MCP_JOB_ROOT="$jobroot"
export MEME_SHARED_MCP_NAME="memebench-shared-smoke-$$-mcp"
export MEME_SHARED_MCP_COMMON_SHARED="$root/tasks/_harbor/fixture/shared"
export PYTHONDONTWRITEBYTECODE=1
trap 'docker rm -f "$MEME_SHARED_MCP_NAME" >/dev/null 2>&1 || :; docker network rm "$MEME_SHARED_MCP_NAME-anchor" >/dev/null 2>&1 || :' EXIT
tasks/_harbor/tests/copy_trading_zeroshot/run.sh --size 3 --jobs-dir "$jobroot/zero" > "$jobroot/zero.log" 2>&1 &
zero=$!
tasks/_harbor/tests/copy_trading_modeling/run.sh --size 20 --jobs-dir "$jobroot/modeling" > "$jobroot/modeling.log" 2>&1 &
modeling=$!
# Observe the actual simultaneous main containers and both lane addresses.
python3 - "$jobroot" "$MEME_SHARED_MCP_NAME" <<'PY' &
import json, subprocess, time, sys
from pathlib import Path
root=Path(sys.argv[1]);mcp=sys.argv[2]
def call(*args):
    return subprocess.check_output(["docker",*args],text=True,stderr=subprocess.DEVNULL)
deadline=time.monotonic()+95
while time.monotonic()<deadline:
    try:
        i=json.loads(call("inspect",mcp))[0]
        cfg=[json.loads(p.read_text()) for p in root.glob("*/*/private/mcp-evidence/lane-config.json")]
        mains=[]
        for cid in call("ps","-q","--filter","label=com.docker.compose.service=main").splitlines():
            c=json.loads(call("inspect",cid))[0]
            nets=c["NetworkSettings"]["Networks"]
            matches=[n for n,v in i["NetworkSettings"]["Networks"].items() if n in nets]
            if len(matches)==1:mains.append((cid,matches[0],i["NetworkSettings"]["Networks"][matches[0]]["IPAddress"]))
        if len(cfg)==2 and len(mains)==2 and mains[0][1]!=mains[1][1]:
            # Try each native main against the other lane. The native model
            # route is not used. Source release and labels remain MCP-only.
            probe="import socket,sys;s=socket.socket();s.settimeout(.5);s.connect((sys.argv[1],8000));s.close()"
            other_probe=[]
            for a,b in (mains,mains[::-1]):
                own=subprocess.run(["docker","exec",a[0],"python3","-c",probe,a[2]],capture_output=True)
                other=subprocess.run(["docker","exec",a[0],"python3","-c",probe,b[2]],capture_output=True)
                if own.returncode!=0:break
                other_probe.append(other.returncode!=0)
            if other_probe==[True,True]:
                (root/"shared-topology.json").write_text(json.dumps({"container":i["Id"],"mcp_cpus":i["HostConfig"]["NanoCpus"]/1e9,"mcp_memory_bytes":i["HostConfig"]["Memory"],"two_main_ids":[x[0] for x in mains],"lane_processes":len({p.read_text().strip() for p in root.glob("*/*/private/mcp-evidence/server.pid")}),"separate_networks":True,"cross_lane_connection_denied":other_probe},indent=2))
                break
    except (subprocess.CalledProcessError,OSError,ValueError,KeyError): pass
    if all(list((root/k).glob("*/batch-result.json")) for k in ("zero","modeling")):break
    time.sleep(.2)
PY
observer=$!
zstatus=0;wait "$zero" || zstatus=$?
mstatus=0;wait "$modeling" || mstatus=$?
wait "$observer"
test "$zstatus" = 0 && test "$mstatus" = 0
test -s "$jobroot/shared-topology.json"
python3 - "$jobroot" <<'PY'
from pathlib import Path
import json,sys
root=Path(sys.argv[1])
z,=root.glob("zero/*/batch-result.json")
m,=root.glob("modeling/*/batch-result.json")
zero=json.loads(z.read_text());model=json.loads(m.read_text())
assert zero["status_counts"]=={"answered":2,"timeout":1,"no_answer":0},zero["status_counts"]
assert model["receipt"]["decisions"]==20
mcp=json.loads((root/"shared-topology.json").read_text())
assert mcp["mcp_cpus"]==2 and mcp["mcp_memory_bytes"]==8*1024**3 and mcp["lane_processes"]==2
print("Shared native Harbor: ZeroShot 3/3 (one intentional timeout), Modeling 20/20, one MCP, two native Agents, cross-lane denied, 0 model calls")
PY
