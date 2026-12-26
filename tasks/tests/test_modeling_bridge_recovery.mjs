import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdtempSync,writeFileSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {bridgeClient,reconnectingBridge,modelingFailure} from '../copy_trading_modeling/agent/common.mjs';

// Spawn a real subprocess for each transport. The synthetic trusted server
// state survives disconnect, exactly as the separate native MCP does. No
// provider, credentials, labels, clock reset or Docker network are used.
const fixture=String.raw`
import json,sys
path,mode,attempt=sys.argv[1],sys.argv[2],int(sys.argv[3])
def emit(x):print(json.dumps(x),flush=True)
def state():return json.load(open(path))
def save(x):
    with open(path,'w') as f:json.dump(x,f)
def result(id,body):emit({"id":id,"result":{"structuredContent":{"result":body},"isError":False}})
emit({"tools":[{"name":"session_status"},{"name":"current_signal"},{"name":"submit_follow"}]})
for line in sys.stdin:
    req=json.loads(line);name,id=req["name"],req["id"];s=state()
    if name=="session_status":
        value={"phase":"live","fit_transition":"sealed","seed":42,"size":500,"submitted":s["submitted"],"paper_sample":True,
          "cutoff":"2024-10-17T14:43:57.963+00:00","fit_seconds":1800,"shared_live_seconds":15000,
          "history_cutoff":"2025-01-01T00:00:30+00:00" if s["issued"] else "2025-01-01T00:00:00+00:00",
          "history_before_block":101 if s["issued"] else 100,"remaining_seconds":4578.34-attempt}
        if attempt and mode=="restart":value.update(phase="fit",submitted=0)
        if attempt and mode=="changed":value["submitted"]+=1
        if attempt and mode=="reset-clock":value["remaining_seconds"]=15000
        if attempt and mode=="expired":value.update(phase="timeout",remaining_seconds=0)
        result(id,value);continue
    if name=="submit_follow":
        s["submitted"]+=1;s["submits"]+=1;save(s)
        sys.exit(1)
    assert name=="current_signal"
    s["requests"]+=1;save(s)
    if not attempt and mode in ["before","restart","changed","reset-clock","expired","twice"]:sys.exit(1)
    if not attempt and mode=="invalid":
        emit({"id":id,"transport_error":"mcp_call_failed","fault":{"stage":"serialize_result","exception_kinds":["ValueError"]}});break
    if not attempt and mode=="malformed":print("not-json",flush=True);break
    if not s["issued"]:
        s["issued"]=True;s["issued_count"]+=1;save(s)
    if not attempt and mode=="after":
        emit({"id":id,"transport_error":"mcp_call_failed","fault":{"stage":"call_tool","exception_kinds":["ReadError","RemoteProtocolError"]}});break
    if attempt and mode=="twice":sys.exit(1)
    result(id,{"signal":{"ordinal":s["submitted"]+1}})
`;
async function exercise(mode,{noStatus=false,name='current_signal',args={}}={}){
  const dir=mkdtempSync(join(tmpdir(),'meme-modeling-recovery-')),path=join(dir,'state.json');
  writeFileSync(path,JSON.stringify({submitted:331,submits:0,issued:false,issued_count:0,requests:0}));
  let attempts=0,c;
  const events=[];
  try{
    c=await reconnectingBridge(async()=>{
      const child=spawn(process.env.PYTHON||'python3',['-c',fixture,path,mode,String(attempts++)],{stdio:['pipe','pipe','pipe']});
      return bridgeClient(child);
    },e=>events.push(e));
    if(!noStatus)await c.status();
    let result,error;
    try{result=await c.call(name,args);}catch(e){error=modelingFailure(e,'simple-agent');}
    return {result,error,attempts,events,state:JSON.parse(readFileSync(path,'utf8'))};
  }finally{if(c)await c.close();rmSync(dir,{recursive:true,force:true});}
}
for(const mode of ['before','after']){
  const r=await exercise(mode);
  assert.equal(r.attempts,2);assert.equal(r.state.requests,2);
  assert.equal(r.state.issued_count,1);assert.equal(r.state.submits,0);assert.equal(r.state.submitted,331);
  assert.equal(r.result.structuredContent.result.signal.ordinal,332);
  assert.deepEqual(r.events.map(e=>e.status),['reconnecting','recovered']);
}
for(const mode of ['restart','changed','reset-clock','expired']){
  const r=await exercise(mode);
  assert.equal(r.attempts,2);assert.equal(r.state.requests,1);assert.equal(r.state.issued_count,0);
  assert.equal(r.error.reason,'mcp_recovery_state_mismatch');assert.deepEqual(r.events.map(e=>e.status),['reconnecting','failed']);
}
for(const mode of ['invalid','malformed']){
  const r=await exercise(mode);assert.equal(r.attempts,1);assert.equal(r.events.length,0);assert.ok(r.error);
}
const twice=await exercise('twice');
assert.equal(twice.attempts,2);assert.equal(twice.state.requests,2);assert.ok(twice.error);
assert.deepEqual(twice.events.map(e=>e.status),['reconnecting','failed']);
const unknown=await exercise('before',{noStatus:true});
assert.equal(unknown.attempts,1);assert.ok(unknown.error);
const invalidArgs=await exercise('before',{args:{bad:true}});
assert.equal(invalidArgs.attempts,1);assert.ok(invalidArgs.error);
const submit=await exercise('after',{name:'submit_follow',args:{ordinal:332,follow:true}});
assert.equal(submit.attempts,1);assert.equal(submit.state.submits,1);assert.ok(submit.error);
assert.equal(submit.events.length,0);
console.log('PASS native child transport: before/after-issue disconnect, one pending claim; reject changed state, expired/reset clock, malformed/deterministic fault, replay failure, unknown checkpoint/arguments, submit never replayed (12 cases)');
