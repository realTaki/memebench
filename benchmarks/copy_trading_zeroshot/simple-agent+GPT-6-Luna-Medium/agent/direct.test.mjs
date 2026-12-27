// Offline SDK test. All credentials and SSE data below are synthetic fixtures.
import assert from 'node:assert/strict';
import {mkdtemp,rm,writeFile,mkdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {zstdDecompressSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import {invoke,invokeSimpleTurn,resolveNativeOAuth,authMode,directReceipt} from './transport.mjs';
import {run as runModeling} from '../../../copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/agent.mjs';
import topics from '../../../../tasks/copy_trading_zeroshot/agent/topics.json' with {type:'json'};
process.env.MEMEBENCH_HARBOR='1';
globalThis.fetch=()=>{throw Error('Network forbidden in this test');};
const secret='SYNTHETIC_SECRET_MUST_NOT_BE_LOGGED';
const token='x.'+Buffer.from(JSON.stringify({'https://api.openai.com/auth':{chatgpt_account_id:'synthetic-account'}})).toString('base64url')+'.x';
const dir=await mkdtemp(join(tmpdir(),'simple-auth-test-'));
process.env.PI_CODING_AGENT_DIR=dir;
try {
  await writeFile(join(dir,'auth.json'),JSON.stringify({'openai-codex':{type:'oauth',access:token,refresh:secret,expires:Date.now()+3600000,accountId:'synthetic-account'}}),{mode:0o600});
  assert.equal(await resolveNativeOAuth(),token);
  assert.equal(authMode({OPENAI_API_KEY:'sk-synthetic'}),'oauth');
  assert.equal(authMode({MEMEBENCH_SIMPLE_AUTH:'api-key'}),'api-key');
  const fn=(name,props={})=>({name,type:'function',strict:true,parameters:{type:'object',properties:props,required:Object.keys(props),additionalProperties:false}});
  const body={model:'gpt-6-luna',reasoning:{effort:'medium'},instructions:'offline fixture',stream:true,store:false,include:['reasoning.encrypted_content'],tool_choice:'auto',input:[{role:'user',content:'fixture'}],tools:[{type:'namespace',name:'specialists',tools:['ask_coin','ask_wallet','ask_timing'].map(n=>fn(n,{prompt:{type:'string'}}))},{type:'namespace',name:'memebench',tools:[...Object.values(topics).flat(),'local_shell'].map(n=>fn(n))}]};
  const output=[{id:'msg_test',type:'message',role:'assistant',status:'completed',content:[{type:'output_text',text:'{"prediction":false}',annotations:[]}]}];
  const terminal={id:'resp_test',model:'gpt-6-luna',status:'completed',output,usage:{input_tokens:100,output_tokens:8,input_tokens_details:{cached_tokens:50},output_tokens_details:{reasoning_tokens:3},total_tokens:108}};
  const rows=[];let requests=0;
  const result=await invoke(body,'simple_agent','parent',token,async(url,init)=>{
    requests++;
    assert.equal(String(url),'https://chatgpt.com/backend-api/codex/responses');
    assert.equal(init.method,'POST');
    assert.equal(new Headers(init.headers).get('authorization'),'Bearer '+token);
    const payload=JSON.parse(new Headers(init.headers).get('content-encoding')==='zstd'?zstdDecompressSync(init.body).toString():init.body);
    assert.equal(payload.model,body.model);assert.equal(payload.reasoning.effort,'medium');
    assert.deepEqual(payload.input,body.input);assert.deepEqual(payload.tools,body.tools);
    return new Response('data: '+JSON.stringify({type:'response.completed',response:terminal})+'\n\n',{headers:{'content-type':'text/event-stream','x-codex-primary-used-percent':'17.5'}});
  },()=>{},5000,'oauth',r=>rows.push(r));
  assert.equal(requests,1);assert.equal(result.auth_mode,'subscription_oauth');assert.equal(result.usage.cached_input,50);
  assert.equal(rows.length,2);assert.equal(rows[0].event,'http');assert.equal(rows[0].quota['x-codex-primary-used-percent'],'17.5');
  assert.equal(rows[0].request,rows[1].request);assert.equal(rows[1].model,'gpt-6-luna');assert.deepEqual(rows[1].usage,{input_tokens:100,output_tokens:8,total_tokens:108,cached_input_tokens:50,reasoning_tokens:3});

  // Actual provider SDK constructs the exact requested model for all native
  // ZeroShot profiles. Synthetic transport only, including Astra descriptor.
  for(const model of ['gpt-6.1-terra','gpt-6.2-sol','gpt-6.3-astra']){
    const result=await invoke({...body,model},'simple_agent','parent',token,async(url,init)=>{
      assert.equal(String(url),'https://chatgpt.com/backend-api/codex/responses');
      const payload=JSON.parse(new Headers(init.headers).get('content-encoding')==='zstd'?zstdDecompressSync(init.body).toString():init.body);
      assert.equal(payload.model,model);assert.equal(payload.reasoning.effort,'medium');
      return new Response('data: '+JSON.stringify({type:'response.completed',response:{...terminal,model}})+'\n\n',{headers:{'content-type':'text/event-stream'}});
    },()=>{},5000,'oauth',()=>{});
    assert.equal(result.auth_mode,'subscription_oauth');
  }
  assert.ok(!JSON.stringify(rows).includes(token));assert.ok(!JSON.stringify(rows).includes(secret));
  assert.ok(!JSON.stringify(rows).includes('offline fixture'));
  // Incomplete terminal and provider failure remain actual diagnostic evidence.
  const rejected=[]; const r=directReceipt({record:x=>rejected.push(x),fetchOnce:async()=>new Response('error',{status:429})});
  await r.fetch('https://chatgpt.com/backend-api/codex/responses',{method:'POST'});
  r.event({type:'response.failed',response:{model:'gpt-6-luna',status:'failed',error:{code:'rate_limit_exceeded',message:secret}}});
  r.event({type:'response.failed',response:{model:'gpt-6-luna',status:'failed'}});
  assert.equal(rejected.length,2);assert.equal(rejected[0].status,429);assert.equal(rejected[1].error_code,'rate_limit_exceeded');assert.ok(!JSON.stringify(rejected).includes(secret));
  await assert.rejects(r.fetch('http://mcp-server:8000/backend-api/codex/responses',{method:'POST'}));
  const errorRows=[];let errorRequests=0;
  const errorBody=JSON.stringify({error:{code:'rate_limit_exceeded',type:'tokens',message:secret,
    resets_at:1798179000,resets_in_seconds:7,unrecognized:secret}});
  const errorResponse=new Response(errorBody,{status:429,headers:{'content-type':'application/json',
    'retry-after':'7','retry-after-ms':'7200','x-ratelimit-limit-requests':'60','x-ratelimit-remaining-tokens':'0',
    'x-ratelimit-reset-tokens':'7.2s','x-codex-primary-reset-after-seconds':'15','x-request-id':'req_0123456789abcdef0123456789abcdef',
    'authorization':secret,'set-cookie':secret,'x-ratelimit-remaining-requests':secret}});
  const typed=directReceipt({record:x=>errorRows.push(x),fetchOnce:async()=>{++errorRequests;return errorResponse;}});
  const original=await typed.fetch('https://chatgpt.com/backend-api/codex/responses',{method:'POST',headers:{authorization:token}});
  assert.equal(original,errorResponse);assert.equal(await original.text(),errorBody);assert.equal(errorRequests,1);
  assert.equal(errorRows.length,1);const er=errorRows[0];assert.equal(er.status,429);assert.equal(er.usage,null);
  assert.equal(er.error_code,'rate_limit_exceeded');assert.equal(er.error_type,'tokens');
  assert.deepEqual(er.error_reset,{resets_at:1798179000,resets_in_seconds:7});
  assert.equal(er.provider_request_id,'req_0123456789abcdef0123456789abcdef');
  assert.deepEqual(er.retry_after,{'retry-after-ms':'7200','retry-after':'7'});
  assert.deepEqual(er.rate_headers,{'x-ratelimit-limit-requests':'60','x-ratelimit-remaining-tokens':'0',
    'x-codex-primary-reset-after-seconds':'15','x-ratelimit-reset-tokens':'7.2s'});
  assert.ok(Date.parse(er.started_at)<=Date.parse(er.observed_at));assert.ok(er.observed_monotonic_ms>=er.started_monotonic_ms);
  assert.equal(er.elapsed_ms,er.observed_monotonic_ms-er.started_monotonic_ms);
  assert.ok(!JSON.stringify(errorRows).includes(secret));assert.ok(!JSON.stringify(errorRows).includes(token));
  const unknown=[];const unknownBody=JSON.stringify({error:{code:secret,type:secret,message:secret}});
  const unrecognized=directReceipt({record:x=>unknown.push(x),fetchOnce:async()=>new Response(unknownBody,{status:429,
    headers:{'content-type':'application/json','retry-after':'Fri, 25 Dec 2026 06:00:00 GMT','retry-after-ms':secret,'x-request-id':secret,
      'x-ratelimit-reset-requests':secret}})});
  const remainder=await unrecognized.fetch('https://chatgpt.com/backend-api/codex/responses',{method:'POST'});
  assert.equal(await remainder.text(),unknownBody);assert.equal(unknown[0].error_code,'other');assert.equal(unknown[0].error_type,'other');
  assert.equal(unknown[0].provider_request_id,null);assert.deepEqual(unknown[0].retry_after,{'retry-after':'2026-12-25T06:00:00.000Z'});
  assert.deepEqual(unknown[0].rate_headers,{});assert.ok(!JSON.stringify(unknown).includes(secret));
  assert.deepEqual(rejected[1].usage,{});assert.equal(rejected[1].usage_reported,null);
  assert.equal(rows[0].started_at,rows[1].started_at);assert.ok(rows[1].observed_monotonic_ms>=rows[0].observed_monotonic_ms);
  assert.equal(rows[1].usage.input_tokens,100);assert.equal(rows[1].usage.cached_input_tokens,50);
  console.log('PASS typed 429 HTTP diagnostics, same unconsumed response, rate/reset/request-ID allowlist, UTC+monotonic timing, no secrets/failed token estimate');

  // Reproduce the actual HTTP200 + invalid_request_error + no terminal
  // sequence with the native SDK. No raw provider string or request data is
  // retained, no accepted tool/final output, no additional attempt.
  const rejectedInput=[...body.input,
    {type:'reasoning',id:'rs_synthetic',encrypted_content:secret,summary:[]},
    {type:'function_call',id:'fc_synthetic',call_id:'call_synthetic',namespace:'memebench',name:'token_metadata',arguments:'{}',status:'completed'},
    {type:'function_call_output',call_id:'call_synthetic',output:[{type:'input_text',text:secret}]}];
  const invalidRequestBody={...body,input:rejectedInput};
  const examples=[
    {message:'Item '+secret+" of type 'reasoning' was provided without its required following item.",param:'input[1]',category:'reasoning_missing_following_item',item:'reasoning'},
    {message:'The encrypted content '+secret+' could not be verified.',param:'input[1].encrypted_content',category:'encrypted_reasoning_invalid',item:'reasoning'},
    {message:'No tool output found for function call '+secret+'.',param:'input[2].call_id',category:'tool_output_missing',item:'function_call'},
    {message:"Invalid value at input[3].output: "+secret,param:secret,category:'invalid_type_or_value',item:'function_call_output',safeParam:'input[3].output'},
    {message:secret,param:secret,category:'other',item:null,safeParam:null}
  ];
  for(const example of examples){
    const evidence=[];let requests=0,actualPayload;
    const requestId='req_0123456789abcdef0123456789abcdef';
    await assert.rejects(invokeSimpleTurn(invalidRequestBody,null,'simple_agent','parent',token,async(url,init)=>{
      requests++;
      assert.equal(String(url),'https://chatgpt.com/backend-api/codex/responses');
      actualPayload=JSON.parse(new Headers(init.headers).get('content-encoding')==='zstd'?zstdDecompressSync(init.body).toString():init.body);
      assert.deepEqual(actualPayload.input,rejectedInput);
      return new Response('data: '+JSON.stringify({type:'error',error:{type:'invalid_request_error',code:'invalid_request_error',
        message:example.message,param:example.param,request_id:requestId}})+'\n\n',{headers:{'content-type':'text/event-stream'}});
    },()=>{},5000,'oauth',r=>evidence.push(r)),/Incomplete provider Response/);
    assert.equal(requests,1);assert.deepEqual(evidence.map(r=>r.event),['http','provider_error']);
    const row=evidence[1];
    assert.equal(row.error_code,'invalid_request_error');assert.equal(row.error_type,'invalid_request_error');
    assert.equal(row.usage,null);assert.equal(row.provider_request_id,requestId);
    assert.equal(row.error_message_kind,example.category);
    assert.equal(row.error_param,Object.hasOwn(example,'safeParam')?example.safeParam:example.param);
    assert.equal(row.error_message_sha256,createHash('sha256').update(example.message).digest('hex'));
    assert.equal(row.rejected_input.error_input_type,example.item);
    assert.equal(row.rejected_input.payload_sha256,createHash('sha256').update(JSON.stringify(actualPayload)).digest('hex'));
    assert.deepEqual(row.rejected_input.input_types,{message:1,reasoning:1,function_call:1,function_call_output:1});
    for(const k of ['duplicate_item_ids','duplicate_call_ids','duplicate_outputs','orphan_outputs','pending_calls','reasoning_without_encrypted_content'])
      assert.equal(row.rejected_input[k],0);
    assert.ok(!JSON.stringify(evidence).includes(secret));assert.ok(!JSON.stringify(evidence).includes(token));
    assert.ok(!JSON.stringify(evidence).includes('call_synthetic'));assert.ok(!JSON.stringify(evidence).includes('offline fixture'));
  }
  const invalidShape={...invalidRequestBody,input:[...rejectedInput,
    {type:'reasoning',id:'rs_synthetic',summary:[]},
    {type:'function_call',id:'fc_synthetic',call_id:'call_synthetic',namespace:'memebench',name:'token_metadata',arguments:'{}'},
    {type:'function_call_output',call_id:'call_synthetic',output:secret},
    {type:'function_call_output',call_id:'orphan_private_fixture',output:secret},
    {type:'function_call',call_id:'unmatched_private_fixture'}]};
  const shapeRows=[];
  await assert.rejects(invokeSimpleTurn(invalidShape,null,'simple_agent','parent',token,async()=>new Response(
    'data: '+JSON.stringify({type:'error',code:'invalid_request_error',message:'Duplicate input item '+secret,param:'input[4].id'})+'\n\n',
    {headers:{'content-type':'text/event-stream'}}),()=>{},5000,'oauth',r=>shapeRows.push(r)),/Incomplete provider Response/);
  const shape=shapeRows[1].rejected_input;
  assert.equal(shapeRows[1].error_message_kind,'duplicate_item_or_call');
  assert.equal(shape.error_input_type,'reasoning');
  assert.equal(shape.duplicate_item_ids,2);assert.equal(shape.duplicate_call_ids,1);
  assert.equal(shape.duplicate_outputs,1);assert.equal(shape.orphan_outputs,1);assert.equal(shape.pending_calls,1);
  assert.equal(shape.reasoning_without_encrypted_content,1);
  assert.ok(!JSON.stringify(shapeRows).includes(secret));
  assert.ok(!JSON.stringify(shapeRows).includes('orphan_private_fixture'));
    console.log('PASS native HTTP200 invalid_request_error: typed redacted message, safe field and exact request shape, no unmetered usage or retry');

  // Explicit block is an exact terminal, never retry it or reinterpret a
  // generic invalid request. This test uses the actual pinned SDK, fake SSE only.
  for(const [status,providerMessage,code,blocked] of [[200,'Request blocked.','invalid_request_error',true],
    [403,'Request blocked.','invalid_request_error',true],[200,'Request blocked. extra','invalid_request_error',false],
    [200,'Invalid request','invalid_request_error',false],[429,'Request blocked.','invalid_request_error',false],[429,'invalid input','invalid_request_error',false]]){
    let attempts=0;const evidence=[];
    await assert.rejects(invokeSimpleTurn(body,null,'simple_agent','parent',token,async()=>{
      attempts++;const e={code,type:code,message:providerMessage};
      return status===200?new Response('data: '+JSON.stringify({type:'error',error:e})+'\n\n',{headers:{'content-type':'text/event-stream'}}):
        new Response(JSON.stringify({error:e}),{status,headers:{'content-type':'application/json','retry-after-ms':'1'}});
    },()=>{},5000,'oauth',r=>evidence.push(r)),/Incomplete provider Response/);
    assert.equal(attempts,1);const proof=evidence.find(r=>r.provider_block);
    assert.equal(!!proof,blocked);
    if(blocked){assert.equal(proof.provider_block.message,'Request blocked.');assert.equal(proof.requested_model,body.model);assert.equal(proof.role,'parent');assert.equal(proof.usage,null);}
  }
  console.log('PASS exact provider block terminal/no resend, ordinary invalid/contradictory 429 not classified');

  // ZeroShot uses precisely the same bounded HTTP429 classifier as Modeling;
  // the native SDK sees each actual attempt and the original 300s clock is not restarted.
  const rateBody={error:{code:'rate_limit_exceeded',type:'requests',message:'temporary rate limit'}};
  const rateReply=(delay='15',error=rateBody,status=429)=>new Response(JSON.stringify(error),{status,
    headers:{'content-type':'application/json','retry-after-ms':delay}});
  const sdkPayload=init=>JSON.parse(new Headers(init.headers).get('content-encoding')==='zstd'?zstdDecompressSync(init.body).toString():init.body);
  const sdkTerminal=()=>new Response('data: '+JSON.stringify({type:'response.completed',response:terminal})+'\n\n',{headers:{'content-type':'text/event-stream'}});
  const priorSession=process.env.MEMEBENCH_SESSION_ID;process.env.MEMEBENCH_SESSION_ID='same-session-fixture';
  try{
    const attempts=[],meterRows=[];
    const answer=await invokeSimpleTurn(body,null,'simple_agent','parent',token,async(url,init)=>{
      assert.equal(String(url),'https://chatgpt.com/backend-api/codex/responses');
      assert.equal(new Headers(init.headers).get('authorization'),'Bearer '+token);
      attempts.push({at:performance.now(),body:sdkPayload(init)});return attempts.length===1?rateReply():sdkTerminal();
    },()=>{},5000,'oauth',r=>meterRows.push(r));
    assert.equal(attempts.length,2);assert.deepEqual(attempts[0].body,attempts[1].body);
    assert.equal(attempts[0].body.prompt_cache_key,'same-session-fixture');assert.ok(attempts[1].at-attempts[0].at>=15);
    assert.equal(answer.provider_attempts,2);assert.equal(answer.output.length,1);assert.deepEqual(answer.output,output);
    assert.deepEqual(meterRows.map(r=>r.event),['http','http','response.completed']);
    assert.deepEqual(meterRows.filter(r=>r.event==='http').map(r=>r.status),[429,200]);
    assert.equal(meterRows[0].usage,null);assert.equal(meterRows[2].usage.input_tokens,100);
    assert.ok(!JSON.stringify(meterRows).includes(token));
    let count=0;await assert.rejects(invokeSimpleTurn(body,null,'simple_agent','parent',token,async()=>{count++;return rateReply('1');},()=>{},5000,'oauth',()=>{}),/Incomplete provider Response/);
    assert.equal(count,4,'one initial attempt + three bounded recoveries');
    for(const [code,status] of [['insufficient_quota',429],['permission_denied',429],['authentication_error',401],['permission_denied',403],['usage_not_included',429],['GoUsageLimitError',429],['FreeUsageLimitError',429],['organization_quota_exceeded',429]]){
      count=0;await assert.rejects(invokeSimpleTurn(body,null,'simple_agent','parent',token,async()=>{count++;return rateReply('1',{error:{code,message:secret}},status);},()=>{},5000,'oauth',()=>{}),/Incomplete provider Response/);
      assert.equal(count,1,'terminal auth/quota is not retried');
    }
    count=0;await assert.rejects(invokeSimpleTurn(body,null,'simple_agent','parent',token,async()=>{count++;return rateReply('10000');},()=>{},300,'oauth',()=>{}),/Incomplete provider Response/);
    assert.equal(count,1,'Retry-After cannot extend the case clock');
    console.log('PASS ZeroShot 429→one answer, identical native payload/cache key, exact provider wait, three-retry cap, permanent denial and deadline stop; no extra tool submission');
  }finally{if(priorSession===undefined)delete process.env.MEMEBENCH_SESSION_ID;else process.env.MEMEBENCH_SESSION_ID=priorSession;}
  // Explicit API mode is also still native, with no automatic OAuth/key fallback.
  const api=directReceipt({mode:'api-key',record:()=>{},fetchOnce:async(url)=>{assert.equal(url,'https://api.openai.com/v1/responses');return new Response('ok');}});
  await api.fetch('https://api.openai.com/v1/responses',{method:'POST'});
  // The relocated Modeling entry runs the same two-turn context directly,
  // without using the task MCP service as a provider or resetting the session.
  process.env.MEMEBENCH_HARBOR='0'; // do not touch the real runtime meter path
  let modelRequests=0;let observed=0;let statuses=0;
  globalThis.fetch=async(url,init)=>{
    assert.equal(String(url),'https://chatgpt.com/backend-api/codex/responses');
    assert.equal(new Headers(init.headers).get('authorization'),'Bearer '+token);
    const payload=JSON.parse(new Headers(init.headers).get('content-encoding')==='zstd'?zstdDecompressSync(init.body).toString():init.body);
    assert.equal(payload.model,'gpt-6-luna');
    modelRequests++;
    if(modelRequests===1)assert.equal(payload.input.length,1);
    else {
      assert.equal(payload.input.length,3);
      assert.equal(payload.input[1].id,'msg_test');
      assert.match(payload.input[2].content[0].text,/Continue this same persistent session/);
    }
    return new Response('data: '+JSON.stringify({type:'response.completed',response:terminal})+'\n\n',{headers:{'content-type':'text/event-stream'}});
  };
  const final=await runModeling({model:'gpt-6-luna',effort:'medium',size:2,task_instruction_sha256:createHash('sha256').update('offline modeling fixture').digest('hex')},{tools:[],async status(){++statuses;return {phase:'live',size:2,submitted:statuses};}},
    {request(){},observe(){++observed;}},'offline modeling fixture',{phase:'live',fit_transition:'sealed',size:2,submitted:0});
  assert.equal(final.submitted,2);assert.equal(modelRequests,2);assert.equal(observed,2);
  // Actual standard Responses SDK, synthetic endpoint callback only. Verify
  // the sponsor gateway wire format in both current native Simple modes.
  const stepKey='SYNTHETIC_STEP5_TEST_KEY';
  const endpoint='https://co.air-outer.com/v1/responses';
  const stepRows=[];let stepRequests=0;
  const stepBody={...body,model:'step-5'};
  const stepAnswer=await invokeSimpleTurn(stepBody,null,'simple_agent','parent',stepKey,async(url,init)=>{
    stepRequests++;assert.equal(String(url),endpoint);
    assert.equal(new Headers(init.headers).get('authorization'),'Bearer '+stepKey);
    const payload=JSON.parse(init.body);
    assert.equal(payload.model,'step-5');assert.equal(payload.reasoning.effort,'medium');
    assert.ok(payload.tools.every(t=>t.type==='function'));
    assert.equal(payload.tools.length,stepBody.tools.flatMap(t=>t.tools).length);
    assert.deepEqual(payload.input,stepBody.input);assert.equal(payload.instructions,stepBody.instructions);
    const terminalOutput=[{type:'function_call',name:'ask_coin',call_id:'call_fixture',arguments:'{"prompt":"check"}',id:'fc_fixture',status:'completed'}];
    return new Response('data: '+JSON.stringify({type:'response.completed',response:{...terminal,model:'step-5',output:terminalOutput}})+'\n\n',{headers:{'content-type':'text/event-stream'}});
  },()=>{},5000,'api-key',r=>stepRows.push(r));
  assert.equal(stepRequests,1);assert.equal(stepAnswer.auth_mode,'api_key');
  assert.equal(stepAnswer.output[0].namespace,'specialists');assert.equal(stepRows[1].model,'step-5');
  assert(!JSON.stringify(stepRows).includes(stepKey));
  const home=join(dir,'synthetic-home');await mkdir(join(home,'.config','memebench'),{recursive:true,mode:0o700});
  await writeFile(join(home,'.config','memebench','step5.json'),JSON.stringify({api_key:stepKey}),{mode:0o600});
  const oldHome=process.env.HOME;process.env.HOME=home;
  try{
    let requests=0,statuses=0,observed=0;
    globalThis.fetch=async(url,init)=>{
      assert.equal(String(url),endpoint);assert.equal(new Headers(init.headers).get('authorization'),'Bearer '+stepKey);
      const payload=JSON.parse(init.body);assert.equal(payload.model,'step-5');assert.equal(payload.reasoning.effort,'medium');
      requests++;assert.equal(payload.input.length,requests===1?1:3);
      if(requests===1)assert.equal(payload.input[0].content[0].text,'offline modeling fixture');
      return new Response('data: '+JSON.stringify({type:'response.completed',response:{...terminal,model:'step-5'}})+'\n\n',{headers:{'content-type':'text/event-stream'}});
    };
    const final=await runModeling({model:'step-5',effort:'medium',size:2,task_instruction_sha256:createHash('sha256').update('offline modeling fixture').digest('hex')},{tools:[],async status(){++statuses;return {phase:'live',size:2,submitted:statuses};}},
      {request(){},observe(){++observed;}},'offline modeling fixture',{phase:'live',fit_transition:'sealed',size:2,submitted:0});
    assert.equal(final.submitted,2);assert.equal(requests,2);assert.equal(observed,2);
  }finally{process.env.HOME=oldHome;}
  console.log('Step-5 Simple actual SDK fake transport: ZeroShot flat function + restored namespace, Modeling same two-turn context, exact API-key route and model, no network.');
  console.log('PASS synthetic native OAuth resolution, exact direct SDK request, actual meter, provider rejection, no relay route, explicit API mode, Modeling persisted two-turn context; live network calls 0');
} finally {await rm(dir,{recursive:true,force:true});}
