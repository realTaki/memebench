// Offline, accelerated native fit-deadline tests. No real model or credentials.
import assert from 'node:assert/strict';
import {mkdtemp,rm,writeFile,readFile} from 'node:fs/promises';
import {existsSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {zstdDecompressSync} from 'node:zlib';
import {fitTransition,FIT_DEADLINE_REASON,FIT_STEER,meter} from '../copy_trading_modeling/agent/common.mjs';
import {run as simpleRun,shell} from '../../benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/agent.mjs';
import {createSessionLog} from '../_harbor/session-log.mjs';
import {nativeMeter} from '../../benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/native-meter.mjs';

const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const fit={phase:'fit',fit_transition:null,remaining_seconds:.03,size:1,submitted:0};
const live={phase:'live',fit_transition:'fit_deadline',remaining_seconds:30,size:1,submitted:0};
const sealed={...live,fit_transition:'sealed',sealed:true};
const complete={...live,phase:'complete',submitted:1};
const dir=await mkdtemp(join(tmpdir(),'modeling-fit-steer-'));
try{
  // Long, real local child is stopped at the evaluator-confirmed phase
  // boundary. The existing work directory and completed artifact survive.
  await writeFile(join(dir,'existing-model'),'fitted state fixture');
  const phase=fitTransition({async status(){return live;}},fit);
  const started=performance.now();
  const stopped=JSON.parse(await shell('sleep 5; printf late > should-not-exist',{pi(){}},'fit-tool',phase.signal,dir));
  assert.equal(stopped.interrupted,'fit_deadline');
  const cancellationElapsed=performance.now()-started;
  console.log('fit shell cancellation wall_ms='+Math.round(cancellationElapsed));
  assert(cancellationElapsed<1500,'fit child was not promptly stopped');
  assert(!existsSync(join(dir,'should-not-exist')));
  assert.equal(await readFile(join(dir,'existing-model'),'utf8'),'fitted state fixture');
  assert.equal(phase.takeSteer(),true);assert.equal(phase.takeSteer(),false);
  assert.equal(phase.signal,undefined);
  // Live analysis is still available, simply under the existing live budget.
  const continued=JSON.parse(await shell('cat existing-model; printf improved > live-model',{pi(){}},'live-tool',phase.signal,dir));
  assert.equal(continued.exit_code,0);
  assert.equal(continued.stdout_preview,'fitted state fixture');
  assert.equal(await readFile(continued.stdout_path,'utf8'),'fitted state fixture');
  assert.equal(await readFile(join(dir,'live-model'),'utf8'),'improved');
  phase.close();

  // Explicit early seal cancels the fit timer, never aborts the live Agent.
  let unnecessary=0;
  const early=fitTransition({async status(){unnecessary++;return sealed;}},fit);
  early.observeTool('seal_fit',{structuredContent:{result:sealed}});
  await sleep(60);
  assert.equal(unnecessary,0);assert(!early.abortSignal.aborted);assert(!early.takeSteer());
  early.close();

  // Native Codex SDK meter uses the same Thread object across a deliberately
  // interrupted turn and its continuation. It must not fabricate a failure
  // or usage total for the aborted fit turn.
  const receiptPath=join(dir,'turns.jsonl'); let sameThreadCalls=0;
  const turnMonitor=fitTransition({async status(){return live;}},fit);
  const thread={async runStreamed(_text,{signal}={}){
    ++sameThreadCalls;
    return {events:(async function*(){
      if(signal){
        await new Promise((_,reject)=>signal.aborted?reject(new Error('native interrupted')):
          signal.addEventListener('abort',()=>reject(new Error('native interrupted')),{once:true}));
      }
      yield {type:'turn.completed',usage:{input_tokens:10,output_tokens:2,cached_input_tokens:4}};
    })()};
  }};
  const wrapped=nativeMeter(thread,{model:'gpt-6-luna',role:'modeling',path:receiptPath});
  let interrupted;
  try{for await(const _ of (await wrapped.runStreamed('fit',{signal:turnMonitor.signal})).events){}}
  catch(error){interrupted=error;}
  assert(interrupted);assert.equal(turnMonitor.abortSignal.reason,FIT_DEADLINE_REASON);assert(turnMonitor.takeSteer());
  for await(const _ of (await wrapped.runStreamed(FIT_STEER,{signal:turnMonitor.signal})).events){}
  const receipts=(await readFile(receiptPath,'utf8')).trim().split('\n').map(JSON.parse);
  assert.deepEqual(receipts.map(r=>r.event),['native.turn.requested','native.turn.interrupted','native.turn.requested','native.turn.completed']);
  assert.equal(receipts[1].reason,'fit_deadline');assert.equal(receipts[1].usage,undefined);
  assert.equal(sameThreadCalls,2);turnMonitor.close();

  // Actual pinned Responses SDK, synthetic auth, mocked HTTP. Complete one
  // fit turn, then interrupt a blocked generation and verify the next live
  // provider request contains unchanged canonical/fit context + new steer.
  process.env.MEMEBENCH_HARBOR='0';
  const authDir=join(dir,'auth');
  const {mkdir}=await import('node:fs/promises');await mkdir(authDir,{mode:0o700});
  process.env.PI_CODING_AGENT_DIR=authDir;
  const token='x.'+Buffer.from(JSON.stringify({'https://api.openai.com/auth':{chatgpt_account_id:'synthetic-account'}})).toString('base64url')+'.x';
  await writeFile(join(authDir,'auth.json'),JSON.stringify({'openai-codex':{type:'oauth',access:token,refresh:'synthetic',expires:Date.now()+3600000,accountId:'synthetic-account'}}),{mode:0o600});
  const task='Offline canonical Modeling instruction.';
  const bodyHash=createHash('sha256').update(task,'utf8').digest('hex');
  const requestBodies=[]; let generationAborted=false;
  const end={id:'resp_fixture',model:'gpt-6-luna',status:'completed',
    output:[{id:'msg_fit',type:'message',role:'assistant',status:'completed',content:[{type:'output_text',text:'Fitted fixture state.',annotations:[]}]}],
    usage:{input_tokens:100,output_tokens:8,input_tokens_details:{cached_tokens:50},total_tokens:108}};
  const deadline=performance.now()+1000;
  const client={tools:[],async status(){
    if(requestBodies.length>=3)return complete;
    const remaining=(deadline-performance.now())/1000;
    return remaining>0?{...fit,remaining_seconds:remaining}:live;
  }};
  globalThis.fetch=async(url,init)=>{
    assert.equal(String(url),'https://chatgpt.com/backend-api/codex/responses');
    const headers=new Headers(init.headers);
    const body=JSON.parse(headers.get('content-encoding')==='zstd'?zstdDecompressSync(init.body).toString():init.body);
    requestBodies.push(body);
    if(requestBodies.length===2){
      await new Promise((_,reject)=>{
        const abort=()=>{generationAborted=true;reject(new DOMException('Aborted','AbortError'));};
        if(init.signal.aborted)abort();else init.signal.addEventListener('abort',abort,{once:true});
      });
    }
    return new Response('data: '+JSON.stringify({type:'response.completed',response:end})+'\n\n',
      {headers:{'content-type':'text/event-stream'}});
  };
  const usage=meter();
  const logPath=join(dir,'simple-session.jsonl');await writeFile(logPath,'',{mode:0o600});
  const sessionLog=createSessionLog(logPath,dir);
  const job={harness:'simple-agent',model:'gpt-6-luna',effort:'medium',size:1,task_instruction_sha256:bodyHash};
  sessionLog.start(job,task);
  const result=await simpleRun(job,client,usage,task,{...fit,remaining_seconds:1},{sessionLog});
  assert(sessionLog.close('complete').complete);
  const session=(await readFile(logPath,'utf8')).trim().split('\n').map(JSON.parse);
  assert.equal(session.filter(e=>e.event==='task_instruction').length,1);
  assert.equal(session.filter(e=>e.event==='assistant_message').length,2);
  assert(session.some(e=>e.event==='assistant_message'&&e.content[0].text==='Fitted fixture state.'));
  assert(session.some(e=>e.event==='user_message'&&e.text===FIT_STEER));

  assert.equal(requestBodies.length,3);assert(generationAborted);
  assert.equal(result.submitted,1);assert.equal(result.fit_deadline_steered,true);
  assert.equal(result.task_instruction_sha256,bodyHash);
  assert(requestBodies[2].input.some(x=>x.id==='msg_fit'));
  assert(requestBodies[2].input.some(x=>x.content?.[0]?.text===FIT_STEER));
  assert.equal(requestBodies[2].input[0].content[0].text,task);
  assert(requestBodies[0].prompt_cache_key);
  assert(requestBodies.every(x=>x.prompt_cache_key===requestBodies[0].prompt_cache_key));
  assert.equal(usage.summary().requests,3);assert.equal(usage.summary().metered_requests,2);
  console.log('PASS accelerated live steering, real child cancellation, artifact retention/live optimization, early seal, distinct Codex interruption receipt, native SDK aborted generation and same-context continuation; actual model/network calls 0');
}finally{
  await rm(dir,{recursive:true,force:true});
}
