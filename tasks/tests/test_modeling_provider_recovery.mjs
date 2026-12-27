// Actual native SDK and Simple's persistent loop, synthetic HTTP only.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtemp,rm,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {registerHooks} from 'node:module';
import {zstdDecompressSync} from 'node:zlib';

const fallback=new URL('../../benchmarks/copy_trading_zeroshot/package.json',import.meta.url).href;
const hook=registerHooks({resolve(specifier,ctx,next){
  if(specifier.startsWith('@earendil-works/')){
    try{return next(specifier,ctx)}catch(error){if(error.code!=='ERR_MODULE_NOT_FOUND')throw error;
      return next(specifier,{...ctx,parentURL:fallback});}
  }
  return next(specifier,ctx);
}});
const scratch=await mkdtemp(join(tmpdir(),'modeling-provider-recovery-'));
const token='x.'+Buffer.from(JSON.stringify({'https://api.openai.com/auth':{chatgpt_account_id:'synthetic-account'}})).toString('base64url')+'.x';
const secret='SYNTHETIC_PRIVATE_ERROR_NOT_FOR_LOG';
const prompt='Synthetic continuous Modeling recovery test; no actual trades.';
process.env.PI_CODING_AGENT_DIR=scratch;
process.env.MEMEBENCH_HARBOR='0';
const originalFetch=globalThis.fetch;
try{
  await writeFile(join(scratch,'auth.json'),JSON.stringify({'openai-codex':{type:'oauth',access:token,refresh:secret,expires:Date.now()+3600000,accountId:'synthetic-account'}}),{mode:0o600});
  const {run}=await import('../../benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/agent.mjs');
  const {meter}=await import('../copy_trading_modeling/agent/common.mjs');
  const jobFor=size=>({model:'gpt-6.1-terra',effort:'medium',size,task_instruction_sha256:createHash('sha256').update(prompt).digest('hex')});
  const reply=(ordinal,input=1000,output=15)=>new Response('data: '+JSON.stringify({type:'response.completed',response:{status:'completed',model:'gpt-6.1-terra',output:[
      {id:'current'+ordinal,type:'function_call',call_id:'current'+ordinal,name:'current_signal',arguments:'{}',status:'completed'},
      {id:'submit'+ordinal,type:'function_call',call_id:'submit'+ordinal,name:'submit_follow',arguments:JSON.stringify({ordinal,follow:true}),status:'completed'}
    ],usage:{input_tokens:input,output_tokens:output,input_tokens_details:{cached_tokens:500},total_tokens:input+output}}})+'\n\n',{headers:{'content-type':'text/event-stream'}});
  const error=(status,code,headers={},extra={})=>new Response(JSON.stringify({error:{code,message:secret,...extra}}),{status,headers});
  const sse=(events,headers={})=>new Response(events.map(event=>'data: '+JSON.stringify(event)+'\n\n').join(''),{headers:{'content-type':'text/event-stream',...headers}});
  const unknown=(ordinal,headers={},detail={code:'unclassified_backend_fault',type:'unclassified_backend_type',message:secret})=>sse([
    {type:'response.output_item.added',output_index:0,item:{id:'partial'+ordinal,type:'function_call',call_id:'partial'+ordinal,name:'submit_follow',arguments:'',status:'in_progress'}},
    {type:'response.function_call_arguments.delta',output_index:0,delta:JSON.stringify({ordinal,follow:false})},
    {type:'error',error:detail}
  ],headers);
  const summary=()=>sse([{type:'response.completed',response:{status:'completed',model:'gpt-6.1-terra',
    output:[{type:'message',role:'assistant',id:'checkpoint',status:'completed',content:[{type:'output_text',text:'Prior completed decisions and fitted state preserved.'}]}],
    usage:{input_tokens:2000,output_tokens:12,input_tokens_details:{cached_tokens:500},total_tokens:2012}}}]);
  function fixture({size=1,remaining=20,plan,onHold}={}){
    let submitted=0,issued=null;const entries=[],calls=[],audit=[],context=[],usage=meter(),end=Date.now()+remaining*1000;
    const status=()=>({phase:submitted===size?'complete':Date.now()>=end?'timeout':'live',fit_transition:'sealed',size,submitted,remaining_seconds:Math.max(0,(end-Date.now())/1000)});
    const client={tools:[{name:'current_signal',description:'Synthetic',inputSchema:{type:'object',properties:{}}},
      {name:'submit_follow',description:'Synthetic',inputSchema:{type:'object',properties:{ordinal:{type:'integer'},follow:{type:'boolean'}}}}],
      async status(){return status();},
      async call(name,args){
        calls.push([name,args]);
        if(name==='current_signal'){assert.equal(issued,null);issued=submitted+1;return {structuredContent:{result:{ordinal:issued}}};}
        assert.equal(name,'submit_follow');assert.equal(issued,args.ordinal);assert.equal(args.ordinal,submitted+1);assert.equal(args.follow,true);
        submitted++;issued=null;return {structuredContent:{result:{accepted:true,submitted}}};
      }};
    const sessionLog={append(event,body){if(event==='provider_recovery'){
      audit.push(body);if(body.status==='paused')onHold?.(body);}},assistant(){},toolCall(){},toolResult(){},user(){}};
    globalThis.fetch=async(url,init)=>{
      assert.equal(String(url),'https://chatgpt.com/backend-api/codex/responses');
      const headers=new Headers(init.headers);assert.equal(headers.get('authorization'),'Bearer '+token);
      const payload=JSON.parse(headers.get('content-encoding')==='zstd'?zstdDecompressSync(init.body).toString():init.body);
      const entry={payload,session:headers.get('session-id'),at:Date.now()};entries.push(entry);
      assert.equal(payload.model,'gpt-6.1-terra');
      return plan(submitted+1,entry,entries.length);
    };
    const work=run(jobFor(size),client,usage,prompt,status(),{sessionLog,workDir:scratch,record:r=>context.push(r)});
    return {work,entries,calls,audit,context,usage,status};
  }

  if(process.argv.includes('--operator-lifecycle')){
    // Optional low-cost container fixture. Host drives real POSIX signals;
    // no internal signal, extra network access or provider credential.
    const h=fixture({remaining:45,plan:(_o,_entry,n)=>n<=4?error(429,'rate_limit_exceeded',{'retry-after-ms':'5'}):reply(1),
      onHold:row=>console.log('OPERATOR_PAUSED_RESUME pid='+row.pid)});
    assert.equal((await h.work).submitted,1);assert.equal(h.entries.length,5);assert.equal(h.calls.length,2);
    assert.equal(new Set(h.entries.map(x=>JSON.stringify(x.payload))).size,1);
    assert.ok(h.audit.some(row=>row.status==='pause_ended'&&row.action==='resume'));
    console.log('OPERATOR_RESUMED_AND_ACCEPTED');
    const a=fixture({remaining:45,plan:()=>error(429,'rate_limit_exceeded',{'retry-after-ms':'5'}),
      onHold:row=>console.log('OPERATOR_PAUSED_ABORT pid='+row.pid)});
    await assert.rejects(a.work,/provider_terminal_failure/);
    assert.equal(a.entries.length,4);assert.equal(a.calls.length,0);
    assert.ok(a.audit.some(row=>row.status==='pause_ended'&&row.action==='abort'));
    console.log('OPERATOR_ABORTED_NO_MORE_REQUESTS');
  }else{

  // 184 decisions actually pass through the production loop and synthetic
  // evaluator. Do not seed merely the counter or simulate a fresh context.
  let failures=0;
  const f=fixture({size:185,remaining:90,plan:ordinal=>{
    if(ordinal===185&&failures++===0)return error(429,'rate_limit_exceeded',{'retry-after-ms':'30'});
    return reply(ordinal);
  }});
  const final=await f.work;assert.equal(final.submitted,185);
  assert.equal(f.calls.length,370);assert.deepEqual(f.calls.filter(x=>x[0]==='submit_follow').map(x=>x[1].ordinal),Array.from({length:185},(_,i)=>i+1));
  assert.equal(f.entries.length,186);assert.deepEqual(f.entries[184].payload,f.entries[185].payload);
  assert.equal(new Set(f.entries.map(x=>x.session)).size,1);assert.ok(f.entries[184].session);
  assert.equal(f.entries[185].at>=f.entries[184].at+30,true);
  assert.equal(f.usage.summary().requests,186);assert.equal(f.usage.summary().metered_requests,185);
  assert.ok(f.audit.some(row=>row.status==='recovered'&&row.automatic_retries===1));
  assert.ok(!JSON.stringify(f.audit).includes(secret));
  console.log('PASS 184 accepted + 429 + same-context same-session retry + 185th accepted; no duplicate decisions');

  // Known fetch transport failure is retried at the same native turn.
  const network=fixture({plan:(_o,_entry,n)=>{
    if(n===1)throw new TypeError('fetch failed',{cause:new Error('ECONNRESET')});
    return reply(1);
  }});
  assert.equal((await network.work).submitted,1);assert.equal(network.entries.length,2);
  assert.deepEqual(network.entries[0].payload,network.entries[1].payload);
  assert.ok(network.audit.some(row=>row.reason==='transport_error'));
  console.log('PASS network transient retries the same native input without replaying tools');

  // An explicitly failed SSE Response with a transient provider code
  // has no accepted model/tool effect. The next request preserves input.
  const failed=fixture({plan:(_o,_entry,n)=>n===1?new Response('data: '+JSON.stringify({
    type:'response.failed',response:{status:'failed',model:'gpt-6.1-terra',output:[],error:{code:'server_error',message:secret}}
  })+'\n\n',{headers:{'content-type':'text/event-stream'}}):reply(1)});
  assert.equal((await failed.work).submitted,1);assert.equal(failed.entries.length,2);
  assert.deepEqual(failed.entries[0].payload,failed.entries[1].payload);
  assert.ok(failed.audit.some(row=>row.reason==='provider_stream_error'));
  console.log('PASS explicit transient failed native SSE Response retries without executing partial output');

  // Mirror the real Terra fault after 402 accepted decisions: HTTP200,
  // streamed partial tool arguments, error with unclassified code/type, no
  // response terminal or usage. Hold immediately, not a transient auto retry.
  let review;
  const u=fixture({size:403,remaining:120,plan:(ordinal,_entry,n)=>{
    if(ordinal===403&&n===403)return unknown(ordinal,{'retry-after-ms':'65'});
    return reply(ordinal,ordinal===402?393972:1000,ordinal===402?22:15);
  },onHold:row=>{review=row;setTimeout(()=>{
    assert.equal(u.entries.length,403);assert.equal(u.calls.length,804);
    assert.equal(u.status().submitted,402);
    process.kill(process.pid,'SIGCONT');
  },25);}});
  const uFinal=await u.work;assert.equal(uFinal.submitted,403);assert.equal(uFinal.context_compactions,0);
  assert.equal(review.submitted,402);assert.equal(review.reason,'provider_stream_unclassified');assert.equal(review.pid,process.pid);
  assert.equal(u.entries.length,404);assert.deepEqual(u.entries[402].payload,u.entries[403].payload);
  assert.equal(new Set(u.entries.map(x=>x.session)).size,1);assert.equal(u.calls.length,806);
  assert.deepEqual(u.calls.filter(x=>x[0]==='submit_follow').map(x=>x[1].ordinal),Array.from({length:403},(_,i)=>i+1));
  assert.ok(u.calls.every(x=>x[0]!=='submit_follow'||x[1].follow===true));
  assert.ok(u.entries[403].at>=u.entries[402].at+65);
  assert.equal(u.usage.summary().requests,404);assert.equal(u.usage.summary().metered_requests,403);
  assert.ok(u.audit.some(x=>x.status==='unclassified_failure'&&x.http_status===200&&x.provider_delay_ms===65));
  assert.ok(u.audit.some(x=>x.status==='recovered'&&x.automatic_retries===0&&x.manual_retries===1));
  assert.ok(!JSON.stringify(u.audit).includes(secret));assert.equal(u.context.length,0);
  console.log('PASS actual 402 accepted / HTTP200 unknown SSE + partial tool / manual hold / 403 once, byte-identical input and session, unknown meter and no below-threshold compaction');

  // Confirmed block after a real prior decision: persistent modeling cannot
  // continue this same transcript. No partial output is executed, no hold,
  // no retry, no missing follow fabricated, original clock/state unchanged.
  const blocked=fixture({size:2,plan:(ordinal)=>ordinal===1?reply(1):unknown(ordinal,{},
    {code:'invalid_request_error',type:'invalid_request_error',message:'Request blocked.'})});
  await assert.rejects(blocked.work,/provider_blocked/);
  assert.equal(blocked.status().submitted,1);assert.equal(blocked.entries.length,2);assert.equal(blocked.calls.length,2);
  assert.ok(blocked.audit.some(row=>row.status==='terminal_failure'&&row.reason==='provider_blocked'));
  assert.ok(!blocked.audit.some(row=>['paused','retrying'].includes(row.status)));
  console.log('PASS persistent exact block stops with prior one accepted, no second submit/retry or context reset');

  // One SIGCONT authorizes one unfinished attempt; another unknown stream
  // holds again, and SIGTERM stops without submitting a partial tool call.
  let holds=0;
  const twice=fixture({plan:()=>unknown(1),onHold:()=>setTimeout(()=>{
    holds++;process.kill(process.pid,holds===1?'SIGCONT':'SIGTERM');
  },20)});
  await assert.rejects(twice.work,/provider_terminal_failure/);
  assert.equal(holds,2);assert.equal(twice.entries.length,2);assert.equal(twice.calls.length,0);
  assert.equal(twice.usage.summary().metered_requests,0);
  assert.equal(twice.usage.summary().input_tokens,null);
  assert.ok(twice.audit.some(x=>x.status==='abandoned'&&x.automatic_retries===0&&x.manual_retries===1));
  console.log('PASS repeated unknown SSE requires another operator decision; abort no further model or tool calls');

  const expired=fixture({remaining:0.3,plan:()=>unknown(1)});
  await assert.rejects(expired.work,/provider_terminal_failure/);assert.equal(expired.entries.length,1);assert.equal(expired.calls.length,0);
  assert.ok(expired.audit.some(x=>x.status==='pause_ended'&&x.action==='elapsed'));
  const resetUnknown=fixture({remaining:0.35,plan:()=>unknown(1,{'retry-after-ms':'1'},{code:'unclassified_backend_fault',type:'unclassified_backend_type',resets_in_seconds:1,message:secret}),
    onHold:()=>setTimeout(()=>process.kill(process.pid,'SIGCONT'),10)});
  await assert.rejects(resetUnknown.work,/provider_terminal_failure/);assert.equal(resetUnknown.entries.length,1);
  assert.ok(resetUnknown.audit.some(x=>x.status==='unclassified_failure'&&x.provider_delay_ms>=1000));
  console.log('PASS operator hold expires at original evaluator deadline; early resume cannot bypass provider reset');

  for(const code of ['insufficient_quota','usage_limit_reached','permission_denied','content_policy_violation','context_length_exceeded','invalid_request_error']){
    const deny=fixture({plan:()=>unknown(1,{}, {code:'unclassified_backend_fault',type:code,message:secret})});
    await assert.rejects(deny.work,/provider_terminal_failure/);
    assert.equal(deny.entries.length,1);assert.equal(deny.calls.length,0);assert.ok(!deny.audit.some(x=>x.status==='paused'));
  }
  console.log('PASS explicit stream quota, permission, policy and request denials do not enter hold or retry');

  // The same unfinished-request rule also covers a genuine above-threshold
  // checkpoint. The original full input remains until the summary completes.
  const checkpoint=fixture({size:2,remaining:20,plan:(ordinal,entry,n)=>{
    if(entry.payload.tool_choice==='none')return n===2?unknown(ordinal):summary();
    return reply(ordinal,ordinal===1?484000:1000,15);
  },onHold:()=>setTimeout(()=>process.kill(process.pid,'SIGCONT'),20)});
  const cp=await checkpoint.work;assert.equal(cp.submitted,2);assert.equal(cp.context_compactions,1);
  assert.equal(checkpoint.entries.length,4);assert.deepEqual(checkpoint.entries[1].payload,checkpoint.entries[2].payload);
  assert.equal(new Set(checkpoint.entries.map(x=>x.session)).size,1);assert.equal(checkpoint.calls.length,4);
  assert.equal(checkpoint.entries[3].payload.input[0].content[0].text,prompt);
  assert.match(checkpoint.entries[3].payload.input[1].content,/Prior completed decisions/);
  assert.equal(checkpoint.usage.summary().requests,4);assert.equal(checkpoint.usage.summary().metered_requests,3);
  const cpEvents=checkpoint.context.filter(x=>x.event==='context.compaction');
  assert.equal(cpEvents.length,1);assert.equal(cpEvents[0].status,'completed');
  assert.equal(cpEvents[0].window_tokens,500000);assert.equal(cpEvents[0].reserve_tokens,16384);
  console.log('PASS failed above-threshold context checkpoint holds same native request; one completed checkpoint, no premature input truncation');

  // Refusals are not retried even if the server includes a wait header.
  for(const [status,code] of [[429,'insufficient_quota'],[429,'usage_not_included'],[403,'permission_denied']]){
    const g=fixture({plan:()=>error(status,code,{'retry-after-ms':'0'})});
    await assert.rejects(g.work,/provider_terminal_failure/);
    assert.equal(g.entries.length,1);assert.equal(g.calls.length,0);assert.ok(g.audit.some(row=>row.status==='terminal_failure'));
  }
  console.log('PASS quota and permission denials stop immediately (no fallback, no submissions)');

  const quota=fixture({plan:()=>error(429,'usage_limit_reached')});
  await assert.rejects(quota.work,/provider_terminal_failure/);assert.equal(quota.entries.length,1);
  const incomplete=fixture({plan:()=>new Response('data: '+JSON.stringify({type:'response.incomplete',
    response:{status:'incomplete',model:'gpt-6.1-terra',output:[],incomplete_details:{reason:'content_filter'}}})+'\n\n',
    {headers:{'content-type':'text/event-stream'}})});
  await assert.rejects(incomplete.work,/provider_blocked/);assert.equal(incomplete.entries.length,1);
  console.log('PASS unknown quota reset and incomplete content-filter result remain terminal');

  // Automatic retry exhaustion holds the original process; actual host-style
  // POSIX signal wakes that same Node process. The retry resumes the exact body.
  let held;
  const h=fixture({plan:(_o,_entry,n)=>n<=4?error(429,'rate_limit_exceeded',{'retry-after-ms':'5'}):reply(1),
    onHold:row=>{held=row;setTimeout(()=>process.kill(process.pid,'SIGCONT'),30);}});
  assert.equal((await h.work).submitted,1);
  assert.equal(h.entries.length,5);assert.equal(held.pid,process.pid);assert.equal(held.submitted,0);
  assert.ok(h.audit.some(row=>row.status==='pause_ended'&&row.action==='resume'&&row.paused_wall_ms>=20));
  assert.ok(h.audit.some(row=>row.status==='recovered'&&row.automatic_retries===3&&row.manual_retries===1));
  assert.equal(new Set(h.entries.map(x=>JSON.stringify(x.payload))).size,1);
  assert.equal(new Set(h.entries.map(x=>x.session)).size,1);assert.equal(h.calls.length,2);
  console.log('PASS automatic retries exhausted, same process holds, actual SIGCONT resumes one exact turn');

  const a=fixture({plan:()=>error(429,'rate_limit_exceeded',{'retry-after-ms':'5'}),
    onHold:()=>setTimeout(()=>process.kill(process.pid,'SIGTERM'),20)});
  await assert.rejects(a.work,/provider_terminal_failure/);
  assert.equal(a.entries.length,4);assert.equal(a.calls.length,0);
  assert.ok(a.audit.some(row=>row.status==='pause_ended'&&row.action==='abort'));
  assert.ok(a.audit.some(row=>row.status==='abandoned'));
  console.log('PASS actual SIGTERM during hold aborts without another provider request or submission');

  const b=fixture({remaining:0.25,plan:()=>error(429,'rate_limit_exceeded',{'retry-after':'10'})});
  await assert.rejects(b.work,/provider_terminal_failure/);
  assert.equal(b.entries.length,1);assert.equal(b.calls.length,0);assert.ok(b.audit.some(row=>row.status==='abandoned'));
  console.log('PASS provider wait beyond remaining task time cannot trigger another request');

  // Early operator resume doesn't violate a long server hold, even when
  // the original shared live budget is almost exhausted.
  const long=fixture({remaining:0.4,plan:()=>error(429,'rate_limit_exceeded',{'retry-after':'61'}),
    onHold:()=>setTimeout(()=>process.kill(process.pid,'SIGCONT'),20)});
  await assert.rejects(long.work,/provider_terminal_failure/);
  assert.equal(long.entries.length,1);assert.ok(long.audit.some(row=>row.status==='pause_ended'&&row.action==='resume'));
  console.log('PASS early operator resume cannot bypass a long provider wait or task deadline');

  // Known reset in response body takes precedence over a shorter header.
  let reset=Date.now()+70;
  const r=fixture({plan:(_o,_entry,n)=>n===1?error(429,'usage_limit_reached',{'retry-after-ms':'0'},{resets_at:reset/1000}):reply(1)});
  assert.equal((await r.work).submitted,1);assert.equal(r.entries.length,2);assert.ok(r.entries[1].at>=reset);
  console.log('PASS temporary usage-window reset is honored; real provider calls 0');
  }
}finally{globalThis.fetch=originalFetch;await rm(scratch,{recursive:true,force:true});hook.deregister();}
