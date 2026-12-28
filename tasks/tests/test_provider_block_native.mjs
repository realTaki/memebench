// Offline native callback/SDK event fixtures, never request a model.
import assert from 'node:assert/strict';
import {mkdtemp,readFile,rm,mkdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import {responseBlock,httpBlock,sdkBlock,BLOCK_POLICY} from '../_harbor/provider-block.mjs';
import {observePiProvider} from '../../benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/provider-observation.mjs';
import {nativeMeter} from '../../benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/native-meter.mjs';
import {orchestrate,harborFaultReceipt} from '../../benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/orchestrate.mjs';
import {toolsByRole} from '../../benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/adapter.mjs';
const e={type:'error',error:{code:'invalid_request_error',type:'invalid_request_error',message:'Request blocked.'}};
const expected={policy:BLOCK_POLICY,kind:'exact_message',message:'Request blocked.'};
assert.deepEqual(responseBlock(e),expected);
for(const message of ['Request blocked','Request blocked. extra','request blocked.','invalid_request_error','SYNTHETIC_PRIVATE'])assert.equal(responseBlock({type:'error',error:{code:'invalid_request_error',message}}),null);
assert.equal(responseBlock({type:'assistant_message',error:e.error}),null);
assert.equal(responseBlock({type:'error',error:{code:'rate_limit_exceeded',message:'Request blocked.'}}),null);
assert.equal(responseBlock({type:'error',error:{code:'invalid_request_error',type:'rate_limit_exceeded',message:'Request blocked.'}}),null);
assert.equal(httpBlock(429,e.error),null);
assert.deepEqual(responseBlock({type:'error',error:{code:'request_blocked'}}),{policy:BLOCK_POLICY,kind:'request_blocked'});
assert.equal(sdkBlock({type:'error',error:{message:'Request blocked.'}}),null);
assert.equal(sdkBlock({type:'turn.failed',error:{message:'SYNTHETIC_PRIVATE'}}),null);
assert.deepEqual(sdkBlock({type:'turn.failed',error:{message:'Request blocked.'}}),expected);
assert.deepEqual(responseBlock({type:'response.incomplete',response:{status:'incomplete',incomplete_details:{reason:'content_filter'}}}),{policy:BLOCK_POLICY,kind:'content_filter'});
assert.equal(responseBlock({type:'response.incomplete',response:{status:'incomplete',incomplete_details:{reason:'max_output_tokens'}}}),null);
const dir=await mkdtemp(join(tmpdir(),'memebench-block-test-'));
try {
  const pi=join(dir,'pi.jsonl');const obs=observePiProvider({path:pi,enabled:true,requestedModel:'gpt-6-luna',role:'main'});
  obs.response({status:200,headers:{}});obs.event(e);assert.equal(obs.blocked,true);
  const prows=(await readFile(pi,'utf8')).trim().split('\n').map(JSON.parse);assert.equal(prows.length,2);assert.deepEqual(prows[1].provider_block,expected);assert.equal(prows[0].request,prows[1].request);
  let requests=0;const codex=join(dir,'codex.jsonl');const thread={async runStreamed(){requests++;return {events:(async function*(){yield {type:'turn.failed',error:{message:'Request blocked.'}};})()};}};
  const wrapped=nativeMeter(thread,{model:'gpt-6-luna',role:'parent',webSearchMode:'disabled',path:codex});
  for await(const _ of (await wrapped.runStreamed('invented')).events){};
  const rows=(await readFile(codex,'utf8')).trim().split('\n').map(JSON.parse);assert.equal(requests,1);assert.equal(rows.length,2);assert.deepEqual(rows[1].provider_block,expected);assert.equal(rows[1].usage,undefined);assert.equal(rows[1].web_search_mode,'disabled');
  console.log('PASS exact native Pi/SDK terminal evidence, absent usage, no literal substring/unknown/rate-limit/body confusion');
  for(const [message,reason] of [['Request blocked.','provider_blocked'],['synthetic generic SDK failure','sdk_turn_failed']]){
    const work=join(dir,reason);await mkdir(work);let sends=0,accepted=0;
    const binding='fixture-binding';const inventory={binding,parent_observation:'\nObservation: fixture',max_page_bytes:8192,
      roles:Object.fromEntries(Object.entries(toolsByRole).map(([role,names])=>[role,{system:'fixture',user:'fixture',tools:names.map(name=>({name}))}]))};
    const prompt='Invented case';const digest=createHash('sha256').update(prompt).digest('hex');
    const opts={inventory,binding,work,taskInstruction:prompt,taskInstructionSha256:digest,socket:join(work,'broker.sock'),receiptJournal:join(work,'journal.jsonl'),
      row:{sample_id:'1'.repeat(32)},treatment:{model:'gpt-6-luna',effort:'medium'},deadlineMs:10000,canonical:{python:'/usr/bin/python3',pyPath:dir,rolesConfig:dir,home:dir},
      launchRole:async role=>nativeMeter({async runStreamed(){sends++;return {events:(async function*(){yield {type:'turn.failed',error:{message}};})()};}},
        {model:'gpt-6-luna',role,webSearchMode:'disabled',path:join(work,'native.jsonl')}),onParentCompleted(){accepted++;}};
    await assert.rejects(orchestrate(opts),err=>{
      assert.equal(err.code,reason);const receipt=harborFaultReceipt(err,{requests:1,metered_requests:0},{mode:'subscription_oauth'});
      assert.equal(receipt.reason,reason);assert.equal(receipt.follow,null);
      assert.equal(receipt.task_instruction_sha256,reason==='provider_blocked'?digest:undefined);return true;
    });
    assert.equal(sends,1);assert.equal(accepted,0);
  }
  console.log('PASS production Codex orchestrator explicit block versus generic SDK failure, one native request, bound original prompt and no submitted Boolean');
}finally{await rm(dir,{recursive:true,force:true});}
