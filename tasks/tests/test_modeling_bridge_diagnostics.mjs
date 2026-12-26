import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdtempSync,writeFileSync,mkdirSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createSessionLog} from '../_harbor/session-log.mjs';
import {bridgeClient,modelingFailure} from '../copy_trading_modeling/agent/common.mjs';

const fixture=String.raw`
import sys,json
mode=sys.argv[1]
secret="PRIVATE_TOOL_OUTPUT"
def emit(value):print(json.dumps(value),flush=True)
emit({"tools":[{"name":"session_status"},{"name":"current_signal"}]})
for line in sys.stdin:
    id=json.loads(line)["id"]
    if mode=="disconnect":sys.exit(1)
    elif mode=="decode":print(secret,flush=True)
    elif mode=="mismatch":emit({"id":id+1,"result":{"raw":secret}})
    elif mode=="remote":emit({"id":id,"transport_error":"mcp_call_failed","fault":{"stage":"call_tool","exception_kinds":["ReadError","RemoteProtocolError",secret],"raw":secret}})
    else:emit({"id":id,"result":{"structuredContent":{"result":{"phase":"live","size":500,"submitted":331}}}})
`;
const child=mode=>spawn(process.env.PYTHON||'python3',['-c',fixture,mode],{stdio:['pipe','pipe','pipe']});

for(const [mode,stage,reason] of [['remote','bridge_reported_error','mcp_transport_error'],['decode','decode_response','mcp_transport_error'],['disconnect','read_response','mcp_transport_closed'],['mismatch','response_id_mismatch','mcp_transport_error']]){
  const c=await bridgeClient(child(mode));
  try{
    await assert.rejects(c.call('current_signal',{private:'PRIVATE_TOOL_OUTPUT'}),error=>{
      const d=modelingFailure(error,'simple-agent');
      assert.equal(d.reason,reason);assert.equal(d.fault.stage,stage);
      assert.equal(d.fault.tool,'current_signal');assert.equal(d.fault.request_number,1);
      if(mode==='remote'){
        assert.equal(d.fault.bridge_stage,'call_tool');assert.deepEqual(d.fault.exception_kinds,['ReadError','RemoteProtocolError','other']);
        const tmp=mkdtempSync(join(tmpdir(),'modeling-bridge-log-'));
        try{
          const file=join(tmp,'session.jsonl'),files=join(tmp,'session-files');
          writeFileSync(file,'',{mode:0o600});mkdirSync(files,{mode:0o700});
          const log=createSessionLog(file,files);
          log.append('modeling_native_error',d);log.close('failed');
          const rows=readFileSync(file,'utf8').trim().split('\n').map(JSON.parse);
          assert.equal(rows[0].event,'modeling_native_error');assert.deepEqual(rows[0].fault,d.fault);
          assert.equal(rows[1].event,'harness_end');assert.equal(rows[1].status,'failed');
          assert.ok(!JSON.stringify(rows).includes('PRIVATE_TOOL_OUTPUT'));
        }finally{rmSync(tmp,{recursive:true,force:true});}
      }
      if(mode==='decode')assert.equal(d.fault.exception_kind,'SyntaxError');
      assert.ok(!JSON.stringify(d).includes('PRIVATE_TOOL_OUTPUT'));
      return true;
    });
  }finally{await c.close();}
}
const c=await bridgeClient(child('normal'));
try{assert.deepEqual(await c.status(),{phase:'live',size:500,submitted:331});}finally{await c.close();}
console.log('PASS actual child pipe: MCP reported read fault, malformed JSON, EOF/disconnect, response id mismatch, unchanged successful status, all safe diagnostics');
