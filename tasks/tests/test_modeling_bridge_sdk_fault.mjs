import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdtempSync,readFileSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {bridgeClient,reconnectingBridge,modelingFailure} from '../copy_trading_modeling/agent/common.mjs';

// Exercise the *actual* Python bridge and pinned MCP SDK. Only HTTP I/O is
// replaced by httpx.MockTransport (no sockets, auth, model, or Docker).
const script=String.raw`
import asyncio,importlib.metadata,importlib.util,json,sys,httpx
assert importlib.metadata.version("mcp")=="1.30.0"
path,mode,attempt,bridgepath=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4]
def state():return json.load(open(path))
def save(x):
    with open(path,"w") as f:json.dump(x,f)
def status(s):
    return {"phase":"live","fit_transition":"sealed","seed":42,"size":500,"submitted":331,"paper_sample":True,
      "cutoff":"2024-10-17T14:43:57.963+00:00","fit_seconds":1800,"shared_live_seconds":15000,
      "history_cutoff":"2025-01-01T00:00:30+00:00" if s["issued"] else "2025-01-01T00:00:00+00:00",
      "history_before_block":101 if s["issued"] else 100,"remaining_seconds":4578.34-attempt}
async def transport(req):
    assert req.url.host=="mcp-server" and req.url.path=="/mcp"
    if req.method=="GET":return httpx.Response(405)
    if req.method=="DELETE":return httpx.Response(204)
    assert req.method=="POST"
    body=json.loads(req.content);method=body["method"];id=body.get("id")
    if id is None:return httpx.Response(202)
    if method=="initialize":
        result={"protocolVersion":body["params"]["protocolVersion"],"capabilities":{"tools":{}},"serverInfo":{"name":"fixture","version":"1"}}
    elif method=="tools/list":
        result={"tools":[{"name":n,"description":"","inputSchema":{"type":"object"}} for n in ("session_status","current_signal")]}
    elif method=="tools/call":
        name=body["params"]["name"];s=state()
        if name=="session_status":value=status(s)
        else:
            assert name=="current_signal"
            s["requests"]+=1;save(s)
            if attempt==0 and mode=="before":raise httpx.ReadError("fixture dropped before dispatch",request=req)
            if not s["issued"]:
                s["issued"]=True;s["issued_count"]+=1;save(s)
            if attempt==0 and mode=="after":raise httpx.RemoteProtocolError("fixture response lost after dispatch",request=req)
            value={"signal":{"ordinal":332}}
        result={"content":[{"type":"text","text":json.dumps(value)}],"structuredContent":{"result":value},"isError":False}
    else:raise AssertionError(method)
    return httpx.Response(200,json={"jsonrpc":"2.0","id":id,"result":result},
      headers={})
real=httpx.AsyncClient
class OfflineClient(real):
    def __init__(self,*a,**k):super().__init__(*a,**k,transport=httpx.MockTransport(transport))
httpx.AsyncClient=OfflineClient
spec=importlib.util.spec_from_file_location("participant_bridge",bridgepath)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
# Native test host async default executor sometimes stalls on stdin even
# without MCP. An actual readable pipe callback is used solely in this
# fixture, without changing the SDK/transport/exception path under test.
async def pipe_readline(fn,*args):
    assert fn==sys.stdin.readline and not args
    loop=asyncio.get_running_loop();future=loop.create_future()
    def ready():
        loop.remove_reader(sys.stdin.fileno())
        if not future.done():future.set_result(fn())
    loop.add_reader(sys.stdin.fileno(),ready)
    try:return await future
    finally:loop.remove_reader(sys.stdin.fileno())
asyncio.to_thread=pipe_readline
try:asyncio.run(mod.main())
except Exception:sys.exit(1)
`;
const bridgePath=fileURLToPath(new URL('../copy_trading_modeling/agent/bridge.py',import.meta.url));
for(const mode of ['before','after']){
  const dir=mkdtempSync(join(tmpdir(),'meme-modeling-mcp-sdk-')),file=join(dir,'state.json');
  writeFileSync(file,JSON.stringify({issued:false,issued_count:0,requests:0}));
  let starts=0,c;
  const events=[];
  try{
    c=await reconnectingBridge(()=>{
      const child=spawn(process.env.PYTHON||'python3',['-c',script,file,mode,String(starts++),bridgePath],{stdio:['pipe','pipe','pipe']});
      child.stderr.resume();
      return bridgeClient(child);
    },event=>events.push(event));
    assert.equal((await c.status()).submitted,331);
    try{
      const r=await c.call('current_signal',{});
      assert.equal(r.structuredContent.result.signal.ordinal,332);
    }catch(error){console.error(JSON.stringify(modelingFailure(error,'simple-agent')));throw error;}
    assert.equal(starts,2);
    assert.deepEqual(events.map(e=>e.status),['reconnecting','recovered']);
    assert.equal(events[0].fault.bridge_stage,'call_tool');
    assert.deepEqual(events[0].fault.exception_kinds,[mode==='before'?'ReadError':'RemoteProtocolError']);
    assert.deepEqual(JSON.parse(readFileSync(file,'utf8')),{issued:true,issued_count:1,requests:2});
    assert.equal((await c.status()).submitted,331);
    console.log('PASS pinned MCP1.30 native bridge '+mode+'-dispatch HTTP network fault; same outstanding ordinal, one issue, no submit',events[0].fault);
  }finally{if(c)await c.close();rmSync(dir,{recursive:true,force:true});}
}
