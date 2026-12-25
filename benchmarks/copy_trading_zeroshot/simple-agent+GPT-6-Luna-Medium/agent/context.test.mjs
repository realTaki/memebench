// Offline: actual pinned Responses SDK, synthetic OAuth/HTTP events only.
import assert from 'node:assert/strict';
import {mkdtemp,rm,readFile,writeFile,mkdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {zstdDecompressSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import {invokeSimpleTurn} from './transport.mjs';
import {compactContext,contextConfig,estimateContext} from './context.mjs';
import {run as modeling,shell} from '../../../copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/agent.mjs';
import topics from '../../../../tasks/copy_trading_zeroshot/agent/topics.json' with {type:'json'};
const tmp=await mkdtemp(join(tmpdir(),'meme-simple-context-'));
const token='x.'+Buffer.from(JSON.stringify({'https://api.openai.com/auth':{chatgpt_account_id:'synthetic-account'}})).toString('base64url')+'.x';
const threshold=272000-16384;
const user=text=>({role:'user',content:text});
const message=(id,text)=>({id,type:'message',role:'assistant',status:'completed',content:[{type:'output_text',text,annotations:[]}]});
const tool=(id)=>({type:'function_call',namespace:'memebench',name:'token_metadata',call_id:id,arguments:'{}',status:'completed'});
const toolResult=id=>({type:'function_call_output',call_id:id,output:'{"path":"/query/synthetic.jsonl"}'});
const fn=(name,props={})=>({name,type:'function',strict:true,parameters:{type:'object',properties:props,required:Object.keys(props),additionalProperties:false}});
const response=(id,text,input=120,output=8)=>new Response('data: '+JSON.stringify({type:'response.completed',response:{id:'resp_'+id,model:'gpt-6-luna',status:'completed',output:[message('msg_'+id,text)],usage:{input_tokens:input,output_tokens:output,input_tokens_details:{cached_tokens:20},output_tokens_details:{reasoning_tokens:0},total_tokens:input+output}}})+'\n\n',{headers:{'content-type':'text/event-stream'}});
const decode=init=>JSON.parse(new Headers(init.headers).get('content-encoding')==='zstd'?zstdDecompressSync(init.body).toString():init.body);
const checkEndpoint=(url,init)=>{assert.equal(String(url),'https://chatgpt.com/backend-api/codex/responses');assert.equal(new Headers(init.headers).get('authorization'),'Bearer '+token);};
try{
  process.env.MEMEBENCH_HARBOR='1';process.env.MEMEBENCH_SESSION_ID='synthetic-simple-session-1';
  globalThis.fetch=()=>{throw Error('Actual network forbidden');};
  const instruction='Canonical fixture: maximize P&L. Optional reference retained verbatim.';
  const initial=user('Bound synthetic case observation');
  const body={model:'gpt-6-luna',reasoning:{effort:'medium'},instructions:instruction,stream:true,store:false,include:['reasoning.encrypted_content'],tool_choice:'auto',input:[initial,tool('one'),toolResult('one'),tool('two'),toolResult('two')],text:{format:{type:'json_schema',name:'decision',strict:true,schema:{type:'object',properties:{prediction:{type:'boolean'}},required:['prediction'],additionalProperties:false}}},tools:[{type:'namespace',name:'specialists',tools:['ask_coin','ask_wallet','ask_timing'].map(n=>fn(n,{prompt:{type:'string'}}))},{type:'namespace',name:'memebench',tools:[...Object.values(topics).flat(),'local_shell'].map(n=>fn(n))}]};
  const bodies=[],wire=[],events=[];
  const mock=async(url,init)=>{checkEndpoint(url,init);const p=decode(init);bodies.push(p);
    assert.equal(p.prompt_cache_key,process.env.MEMEBENCH_SESSION_ID);
    assert.equal(new Headers(init.headers).get('session-id'),process.env.MEMEBENCH_SESSION_ID);
    if(p.tool_choice==='none'){assert.equal(p.max_output_tokens,16384);assert.notEqual(p.instructions,instruction);return response('summary','Prior quote found; /query/synthetic.jsonl still available.',20000,20);}
    assert.equal(p.instructions,instruction);return response('decision','{"prediction":true}');};
  // No compaction at threshold−1, even with provider-metered high context.
  const below={tokens:threshold-1,input_tokens:250000,through:body.input.length,input_items:body.input.length};
  const config=contextConfig({model:'gpt-6-luna',harness:'simple-agent',context_window_tokens:272000,context_reserve_tokens:16384},{id:'gpt-6-luna',contextWindow:272000});
  assert.equal(estimateContext(body,below),threshold-1);
  const ordinary=await invokeSimpleTurn(body,below,'simple_agent','parent',token,mock,()=>{},10000,'oauth',r=>wire.push(r),{workDir:tmp,record:r=>events.push(r)});
  assert.equal(bodies.length,1);assert.deepEqual(bodies[0].input,body.input);assert(!ordinary.compacted_input);assert.equal(events.length,0);
  // At threshold exactly, one summary call and one unchanged decision call.
  const high={...below,tokens:threshold};
  const compacted=await invokeSimpleTurn(body,high,'simple_agent','parent',token,mock,()=>{},10000,'oauth',r=>wire.push(r),{workDir:tmp,record:r=>events.push(r)});
  assert.equal(bodies.length,3);assert.equal(bodies[1].tool_choice,'none');assert.equal(bodies[2].tool_choice,'auto');
  assert.deepEqual(bodies[2].input[0],initial);assert.deepEqual(bodies[2].input.slice(-2),body.input.slice(-2));
  assert.match(bodies[2].input[1].content,/Prior quote found/);assert.deepEqual(compacted.compacted_input,bodies[2].input);
  assert.equal(compacted.summary_usage.input,20000);assert.equal(compacted.summary_usage.output,20);
  assert.equal(events.length,2);assert.equal(events[0].event,'context.compaction');assert.equal(events[0].before_estimated_tokens,threshold);
  assert.ok(events[0].after_estimated_tokens<threshold);assert.equal(events[1].input_tokens,120);
  assert.deepEqual(JSON.parse(await readFile(events[0].archive_path,'utf8')),body.input.slice(1,3));
  assert.equal(wire.filter(r=>r.purpose==='context_compaction'&&r.event==='response.completed').length,1);
  assert.equal(wire.filter(r=>r.event==='response.completed').length,3);
  // An unpaired call is never dropped or summarized.
  await assert.rejects(compactContext({...body,input:[initial,tool('orphan')]},{tokens:threshold,input_tokens:250000,through:2,input_items:1},config,()=>{throw Error('Never call provider');},{workDir:tmp,record:()=>{}}),/unresolved_tools/);
  console.log('PASS ZeroShot threshold boundary, exact same cache key and instruction, complete tool pairs, actual SDK synthetic metering and recoverable older transcript');

  // Actual Modeling loop triggers a summary after metered high context and
  // continues the same session, preserving its original hashed task message.
  process.env.MEMEBENCH_HARBOR='0';delete process.env.MEMEBENCH_SESSION_ID;
  const auth=join(tmp,'auth');await mkdir(auth,{mode:0o700});process.env.PI_CODING_AGENT_DIR=auth;
  await writeFile(join(auth,'auth.json'),JSON.stringify({'openai-codex':{type:'oauth',access:token,refresh:'synthetic',expires:Date.now()+3600000,accountId:'synthetic-account'}}),{mode:0o600});
  const modelBodies=[],modelEvents=[];let mainCalls=0,statuses=0,meterRequests=0,meters=0;
  globalThis.fetch=async(url,init)=>{checkEndpoint(url,init);const p=decode(init);modelBodies.push(p);
    if(p.tool_choice==='none'){assert.equal(p.max_output_tokens,16384);return response('m_summary','Fitted state retained in /work/model.json.',16000,12);}
    ++mainCalls;
    return response('m'+mainCalls,`Completed native turn ${mainCalls}.`,mainCalls===2?250000:120,mainCalls===2?5616:8);
  };
  const prompt='Synthetic Modeling canonical instruction.';
  const final=await modeling({model:'gpt-6-luna',effort:'medium',size:3,task_instruction_sha256:createHash('sha256').update(prompt).digest('hex')},
    {tools:[],async status(){return {phase:'live',size:3,submitted:++statuses};}},
    {request(){meterRequests++;},observe(){meters++;}},prompt,{phase:'live',fit_transition:'sealed',size:3,submitted:0},
    {workDir:tmp,record:r=>modelEvents.push(r)});
  assert.equal(final.submitted,3);assert.equal(final.context_compactions,1);assert.equal(meterRequests,4);assert.equal(meters,4);
  assert.equal(modelBodies.length,4);assert.equal(new Set(modelBodies.map(p=>p.prompt_cache_key)).size,1);
  assert.ok(modelBodies[0].prompt_cache_key);assert.equal(modelBodies[3].input[0].content[0].text,prompt);
  assert.match(modelBodies[3].input[1].content,/Fitted state retained/);assert.equal(modelEvents[0].summary_usage.input,16000);
  const local=JSON.parse(await shell("python3 -c 'print(\"a\"*20000)'",{pi(){}},'large-shell',undefined,tmp));
  assert.equal(local.exit_code,0);assert.equal(local.stdout_bytes,20001);assert.equal(local.stdout_preview.length,8192);
  assert.equal((await readFile(local.stdout_path)).length,20001);assert(!Object.hasOwn(local,'stdout'));
  console.log('PASS Modeling actual native loop compaction and metering, stable key and canonical prompt, full shell bytes on disk with 8KiB preview. Actual model/network calls 0.');
}finally{await rm(tmp,{recursive:true,force:true});}
