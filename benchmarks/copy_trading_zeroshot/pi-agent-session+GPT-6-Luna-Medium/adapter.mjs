#!/usr/bin/env node
import {PARENT_OUTPUT_SCHEMA, parseParentDecision} from '../../../tasks/copy_trading_zeroshot/runtime/decision.mjs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createLocalTrace} from './local-trace.mjs';
import {observePiProvider} from './provider-observation.mjs';
import {createNativeLocalTrace,NATIVE_TRACE_PATH} from '../../../tasks/copy_trading_zeroshot/agent/native-local-trace.mjs';
import {emitScratchDiagnostic, scratchHint, toolHint, providerHint, createProviderDiagnostic, failureLayer} from './diagnostics.mjs';
import {spawn} from 'node:child_process';
import {mkdtemp, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {step5Base} from '../_shared/step5/provider.mjs';
import {createInterface} from 'node:readline';
import {fileURLToPath} from 'node:url';
import {createAgentSession, createReadToolDefinition, createWriteToolDefinition, createEditToolDefinition, DefaultResourceLoader, ModelRuntime, SessionManager, SettingsManager} from '@earendil-works/pi-coding-agent';
import {InMemoryCredentialStore, createAssistantMessageEventStream} from '@earendil-works/pi-ai';

const roles = ['coin','wallet','timing'];
const ASTRA_63='gpt-6.3-astra';
const TERRA_61='gpt-6.1-terra';
const arm = {model:'gpt-6-luna',effort:'medium',harness:'pi-agent-session'};
const here = path.dirname(fileURLToPath(import.meta.url));
const instructionTest=process.argv.length===3 && process.argv[2]==='--self-test-instruction';
const test = instructionTest || ([3,4].includes(process.argv.length) && process.argv[2] === '--self-test');
assert.ok(test || process.argv.length === 2);
if(test && process.argv.length === 4) {
  assert.ok(['gpt-6-luna','gpt-6.2-sol',ASTRA_63,TERRA_61].includes(process.argv[3]),'unsupported self-test model');
  arm.model=process.argv[3];
}
const delegation = {
  type:'object',
  properties:{
    tasks:{
      type:'array',
      minItems:1,
      items:{
        type:'object',
        properties:{
          role:{type:'string',enum:roles},
          prompt:{type:'string',minLength:1,description:'The exact task prompt and instructions for this subagent.'},
        },
        required:['role','prompt'],
        additionalProperties:false,
      },
    },
  },
  required:['tasks'],
  additionalProperties:false,
};
// Pi's native text tools, backed by a per-session Map. No shell, host mounts, symlinks or network.
function scratchTools(root,observe=()=>{}) {
  const files=new Map();
  const key=p=>{const k=path.relative(root,p);assert.ok(k && !k.startsWith('..') && !path.isAbsolute(k));return k;};
  const ops={
    readFile:async p=>{const data=files.get(key(p));if(data===undefined)throw Error('No such scratch file');return Buffer.from(data);},
    access:async p=>{if(!files.has(key(p)))throw Error('No such scratch file');},
    detectImageMimeType:async()=>null,
    mkdir:async p=>{if(p!==root)key(p);},
    writeFile:async(p,txt)=>{assert.equal(typeof txt,'string');files.set(key(p),txt);}
  };
  return [createReadToolDefinition,createWriteToolDefinition,createEditToolDefinition].map(make=>{
    const tool=make(root,{operations:ops});
    const pathParameter={...tool.parameters.properties.path,description:'Relative scratch name, e.g. notes/summary.txt. Private text only, no host paths.'};
    return {...tool,parameters:{...tool.parameters,properties:{...tool.parameters.properties,path:pathParameter}},
      description:tool.description+' Use relative names inside your private, text-only memory scratch.',
      execute:async(id,args,signal,update,context)=>{
        try {
          // Check before native path expansion can consult the host filesystem.
          assert.ok(typeof args?.path==='string' && args.path.length>0 &&
            args.path.split('/').every(x=>x==='.'||/^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$/.test(x)),
            'Expected a relative scratch file name');
          const result=await tool.execute(id,args,signal,update,{...context,cwd:root});
          observe({id,tool:tool.name,ok:true});return result;
        } catch(error) {
          emitScratchDiagnostic(path.basename(root),tool.name,error);
          observe({id,tool:tool.name,ok:false,kind:scratchHint(error)});
          throw error;
        }
      }};
  });
}

async function checkScratch(root) {
  const a=Object.fromEntries(scratchTools(root).map(t=>[t.name,t.execute]));
  await a.write('1',{path:'note.txt',content:'buy 2'});
  await a.edit('2',{path:'note.txt',edits:[{oldText:'buy 2',newText:'buy 3'}]});
  const res=await a.read('3',{path:'note.txt'});assert.ok(res.content.some(x=>x.text==='buy 3'));
  const b=scratchTools(root).find(t=>t.name==='read');await assert.rejects(()=>b.execute('4',{path:'note.txt'}));
  for(const name of ['/etc/passwd','../../escape','~/.config','https://example.com/x','a/../b'])
    await assert.rejects(()=>a.read('5',{path:name}));
}

function mock(model,role,turn) {
  const names = {main:'delegate_specialists',coin:'token_comment_bot',wallet:'wallet_rolling_returns',timing:'timing_amount_quantity'};
  const content = turn === 0 ? [{type:'toolCall',id:'mock_'+role,name:names[role],arguments:role==='main'?{tasks:roles.map(r=>({role:r,prompt:'Assess '+r}))}:{}}] :
    [{type:'text',text:role==='main'?'{"prediction":false}':'Assessment from '+role}];
  const msg = {role:'assistant',api:model.api,provider:model.provider,model:model.id,content,
    stopReason:turn === 0 ? 'toolUse':'stop', timestamp:Date.now(),
    usage:{input:0,output:0,cacheRead:0,cacheWrite:0,totalTokens:0,cost:{input:0,output:0,cacheRead:0,cacheWrite:0,total:0}}};
  const stream = createAssistantMessageEventStream();
  stream.push({type:'start',partial:msg}); stream.push({type:'done',reason:msg.stopReason,message:msg}); stream.end(msg); return stream;
}

async function main() {
  const caseStarted=performance.now();
  let job;
  if (test && !instructionTest) job = {...arm};
  else {
    let input = ''; for await (const chunk of process.stdin) {input += chunk; assert.ok(input.length <= 32768);}
    job=JSON.parse(input);
    if (instructionTest) job={...job,...arm};
    if (['step-5','gpt-6.2-sol',ASTRA_63,TERRA_61].includes(job.model)) arm.model=job.model;
    for (const [k,v] of Object.entries(arm)) assert.equal(job[k],v,'unexpected arm '+k);
    if(!test)assert.ok(typeof job.mcp_config==='string' && path.isAbsolute(job.mcp_config));
  }
  const taskInstruction=job.task_instruction;
  const hasInstruction=Object.hasOwn(job,'task_instruction')||Object.hasOwn(job,'task_instruction_sha256');
  const sha256=text=>createHash('sha256').update(text,'utf8').digest('hex');
  if(hasInstruction){
    assert.ok(typeof taskInstruction==='string'&&taskInstruction.trim().length>0,'Missing task instruction');
    assert.equal(sha256(taskInstruction),job.task_instruction_sha256,'Task instruction hash mismatch');
  }
  if(instructionTest)assert.ok(hasInstruction,'Instruction self-test requires task input');
  if(process.env.MEMEBENCH_HARBOR==='1'&&!test)assert.ok(hasInstruction,'Harbor task instruction and SHA-256 are required');
  let instructionHandoff;
  const caseSeconds=job.case_timeout_seconds??300;
  assert.ok(Number.isSafeInteger(caseSeconds) && caseSeconds>0 && caseSeconds*1000<=2147483647,'Invalid case deadline');
  const trace=createLocalTrace(job.local_trace);
  const step5=arm.model==='step-5';
  const relayMode=process.env.MEMEBENCH_PI_MCP_RELAY??'parallel';
  assert.ok(['serial','parallel'].includes(relayMode),'MEMEBENCH_PI_MCP_RELAY must be serial or parallel');
  const parallelRelay=relayMode==='parallel';
  if(!test)console.error('Pi MCP relay: '+relayMode+'-v1');
  // An installed API key alone never changes a subscription run into a paid API run.
  const authChoice=step5?'api-key':(process.env.MEMEBENCH_PI_AUTH_MODE??'oauth');
  assert.ok(['oauth','api-key'].includes(authChoice),'MEMEBENCH_PI_AUTH_MODE must be oauth or api-key');
  if([ASTRA_63,TERRA_61].includes(arm.model))assert.equal(authChoice,'oauth','This model requires Pi Codex OAuth');
  const openaiKey=!step5 && authChoice==='api-key';
  const authMode=authChoice==='api-key'?'api_key':'subscription_oauth';
  const provider=step5?'memebench-step5':openaiKey?'openai':'openai-codex';
  const apiKey=openaiKey?process.env.OPENAI_API_KEY:undefined;
  if(openaiKey)assert.ok(typeof apiKey==='string' && apiKey.trim().length>0 && !/[\r\n]/.test(apiKey),'Set OPENAI_API_KEY for explicit api-key mode');
  // Retain the key only in the trusted provider closure, not subprocess environments.
  delete process.env.OPENAI_API_KEY;
  if(openaiKey) {
    const apiRuntime=await ModelRuntime.create({modelsPath:null,credentials:new InMemoryCredentialStore(),
      refreshOnCreate:false,allowModelNetwork:false});
    const exact=apiRuntime.getModel('openai',arm.model);
    assert.ok(exact && exact.id===arm.model && exact.provider==='openai' && exact.type==='chat' &&
      exact.api==='openai-responses' && exact.baseUrl==='https://api.openai.com/v1',
      'Exact requested OpenAI Responses model is absent from the pinned Pi catalog');
    assert.ok(exact.reasoning && (!exact.thinkingLevelMap || exact.thinkingLevelMap[arm.effort]===arm.effort),
      'Exact requested effort is absent from the pinned Pi catalog');
  }
  const harbor=process.env.MEMEBENCH_HARBOR==="1" && !test && !step5 && !openaiKey;
  const nativeTrace=createNativeLocalTrace(harbor?NATIVE_TRACE_PATH:null);
  // Native Pi owns OAuth inside the runtime Agent. Harbor supplies the existing
  // login only at container runtime, never in the image. No dummy credentials,
  // proxy endpoint, custom API service, or paid API-key fallback.
  const credentials=test||step5||openaiKey?new InMemoryCredentialStore():undefined;
  const base=step5?step5Base():undefined;
  const scratch = await mkdtemp(path.join(tmpdir(),'memebench-pi-'));
  const sessions=[], turns=new Map(), reports=new Map();
  const nativeEvents={read:0,bash:0,write:0,edit:0,compaction_start:0,compaction_completed:0};
  // Python sees the owner config; the model receives no command lines, paths, environment or labels.
  const childEnv={...process.env};
  for(const name of Object.keys(childEnv))
    if(/(?:API_KEY|ACCESS_TOKEN|AUTH_TOKEN|SECRET|PASSWORD)$/i.test(name))delete childEnv[name];
  const child=spawn(process.env.PYTHON || 'python3',[path.join(here,'relay.py'),...(parallelRelay?['--parallel']:[]),test?'--self-test':job.mcp_config],
    {cwd:path.resolve(here,'../../..'),env:childEnv,stdio:['pipe','pipe','inherit']});
  const completion = new Promise(resolve=>{child.on('error',()=>resolve(-1));child.on('close',resolve);});
  child.stdin.on('error',()=>{});
  const lines=createInterface({input:child.stdout})[Symbol.asyncIterator]();
  async function receive(){const v=await lines.next(); if(v.done) throw Error('role MCP relay stopped');return JSON.parse(v.value);}
  // Only launched MCP/transport failures are terminal. Pi handles unregistered
  // names and local schema errors itself, before a tool can be dispatched.
  let relayFailure=null, relayClosed=false, closing=false, relaySequence=0;
  const roleChains=new Map(),pendingRelay=new Map(),failedTools=new Map();
  async function readReplies(){
    try {
      while(true){
        const reply=await receive(), waiter=pendingRelay.get(reply?.id);
        if(!waiter || waiter.role!==reply.role)throw Error('Invalid MCP response binding');
        pendingRelay.delete(reply.id);
        if(reply.relay_error)waiter.reject(failRelay(reply.role,waiter.name,reply.relay_error,waiter.start));
        else waiter.resolve(reply);
      }
    } catch {
      relayClosed=true;
      if(!closing && !timedOut && !relayFailure){
        const inflight=pendingRelay.values().next().value;
        failRelay(inflight?.role??'main',inflight?.name??'unknown','transport_closed',inflight?.start??caseStarted);
      }
      for(const waiter of pendingRelay.values())waiter.reject(Error('Role MCP relay stopped'));
      pendingRelay.clear();
    }
  }
  // Scalar-only diagnostics. Keep the first cause before Pi wraps it as a tool error.
  // Repeated consultations of the same role can overlap. Attribute their
  // provider receipts and failures to the session, not the shared role name.
  const roleStages=new Map(), specialistFailures=[], toolFailureKinds=[];
  const parentState={role:'main'};
  function failureInfo({role,stage='unknown',stats={},provider},error) {
    return {role,stage,stats,layer:failureLayer(stage,stats),
      provider:provider?.snapshot()??null,
      kind:['AssertionError','SyntaxError','TypeError','Error'].includes(error?.name)?error.name:'OtherError',
      code:error?.code==='ERR_ASSERTION'?'ERR_ASSERTION':null};
  }
  function failRelay(role,tool,kind,toolStarted) {
    if(!relayFailure) {
      relayFailure={role,tool,kind,tool_elapsed_ms:Math.round(performance.now()-toolStarted),case_elapsed_ms:Math.round(performance.now()-caseStarted)};
      console.error('Pi relay failure: '+JSON.stringify(relayFailure));
      // The shared relay is terminal. Stop the case, rather than spend model turns on cascaded errors.
      child.stdin.end();for(const s of sessions)void s.abort().catch(()=>{});
    }
    return Error('Role MCP relay terminal failure');
  }
  function call(role,name,args) {
    trace.relay(role,name,'queued');
    const queue=parallelRelay?role:'shared';
    const result=(roleChains.get(queue)??Promise.resolve()).then(async()=>{
      if(relayClosed || relayFailure)throw Error('Role MCP relay stopped');
      const id=++relaySequence;
      trace.relay(role,name,'dispatched');
      return new Promise((resolve,reject)=>{
        pendingRelay.set(id,{role,name,resolve,reject,start:performance.now()});
        child.stdin.write(JSON.stringify({id,role,name,args})+'\n',error=>{
          if(error){pendingRelay.delete(id);reject(error);}
        });
      });
    });
    roleChains.set(queue,result);
    return result;
  }
  let httpStatus, providerFault, phase="inventory";
  let timedOut=false, started=0, metered=0, input=0, cached=0, output=0;
  // Keep optional totals only if every metered request reported that counter.
  const details={};
  function recordDetails(u,c) {
    const valid=v=>Number.isSafeInteger(v)&&v>=0;
    const add=(key,value,ok)=>{
      if(ok&&(metered===1||Object.hasOwn(details,key))) details[key]=(details[key]??0)+value;
      else delete details[key];
    };
    const d=u.input_tokens_details, w=d.cache_write_tokens, ttl=d.cache_write_tokens_details;
    const a=ttl?.ttl_30m_tokens, b=ttl?.ttl_12h_tokens;
    const known=valid(w)&&w<=u.input_tokens-c;
    const split=known&&valid(a)&&valid(b)&&a+b===w;
    add('cache_write_tokens',w,known);
    add('cache_write_30m_tokens',a,split);
    add('cache_write_12h_tokens',b,split);
    const r=u.output_tokens_details?.reasoning_tokens;
    add('reasoning_tokens',r,valid(r)&&r<=u.output_tokens);
    details.max_input_tokens_per_metered_unit=Math.max(details.max_input_tokens_per_metered_unit??0,u.input_tokens);
  }
  const usage=()=>({requests:started,metered_requests:metered,input_tokens:metered?input:null,
    ...(started===metered?details:{}),
    cached_input_tokens:metered?cached:null,output_tokens:metered?output:null,total_tokens:metered?input+output:null});
  const timer=setTimeout(()=>{
    timedOut=true;child.kill();for(const s of sessions)void s.abort().catch(()=>{});
  },Math.max(0,caseSeconds*1000-(performance.now()-caseStarted)));
  try {
    const inventory=await receive();
    const parentPrompt=hasInstruction
      ? taskInstruction+inventory.parent_observation
      : inventory.parent+`\nYou have up to ${caseSeconds} seconds total for this case, including any subagent work. Manage that time yourself and return your decision before the deadline.`;
    if(hasInstruction)assert.ok(typeof inventory.parent_observation==='string'&&inventory.parent_observation.startsWith('\nObservation: '),'Missing bound case observation');
    void readReplies();
    if(test) await checkScratch(scratch);
    async function session(state,tools) {
      const {role}=state;
      // Consultations can overlap, including repeated requests to one role.
      // Case totals cannot distinguish their in-flight calls from missing usage.
      state.unmetered=0;
      const modelRuntime=await ModelRuntime.create({modelsPath:null,modelsStorePath:path.join(scratch,'catalog'),
        refreshOnCreate:!test&&!step5&&!openaiKey&&!harbor,allowModelNetwork:false,...(credentials?{credentials}:{})});
      if(harbor)await modelRuntime.refresh({allowNetwork:false,providers:['openai-codex']});
      if(openaiKey)await modelRuntime.setRuntimeApiKey('openai',apiKey);
      // Pi otherwise maps the catalog token count to an API output ceiling.
      if(step5)modelRuntime.registerProvider(provider,{baseUrl:base,api:'openai-responses',apiKey:'STEP5_API_KEY',models:[{id:arm.model,name:'Step 5',reasoning:true,input:['text','image'],contextWindow:256000,compat:{supportsMaxOutputTokens:false},cost:{input:0,output:0,cacheRead:0,cacheWrite:0}}]});
      let model=modelRuntime.getModel(provider,arm.model);
      if([ASTRA_63,TERRA_61].includes(arm.model)) {
        // The pinned Pi catalog predates 6.3. Inherit transport metadata only, never the old model ID.
        if(!model) {
          const descriptor=modelRuntime.getModel(provider,arm.model===ASTRA_63?'gpt-6.2-astra':'gpt-6.2-sol');
          assert.ok(descriptor,'Pi lacks the Astra transport descriptor');
          model={...descriptor,id:arm.model,name:arm.model};
        }
        assert.ok(model.id===arm.model && model.provider==='openai-codex' && model.api==='openai-codex-responses' &&
          model.baseUrl==='https://chatgpt.com/backend-api' && model.reasoning && model.thinkingLevelMap?.medium==='medium',
          'Expected the exact Codex Medium transport');
        if(!test)assert.ok(modelRuntime.isUsingOAuth(provider),'Pi requires an openai-codex OAuth login');
      }
      assert.ok(model,'Pi catalog lacks '+provider+'/'+arm.model+'; use an entitled catalog/account');
      if(harbor)assert.ok(modelRuntime.isUsingOAuth('openai-codex'),'Pi requires the runtime native OAuth login');
      if(test) modelRuntime.hasConfiguredAuth=()=>true;
      let compacting=false;
      const actual=modelRuntime.streamSimple.bind(modelRuntime);
      modelRuntime.streamSimple=(m,ctx,opts={})=>{
        if(relayFailure || specialistFailures.length)throw Error('Case transport or specialist failure');
        const t=turns.get(role)??0; turns.set(role,t+1);
        assert.equal(m.id,arm.model); assert.equal(m.provider,provider);
        if(timedOut)throw Error('Case deadline reached');
        if(hasInstruction&&role==='main'&&t===0){
          // Verify the actual native Pi user message at its model boundary.
          const firstUser=ctx.messages.find(message=>message.role==='user');
          const actualPrompt=typeof firstUser?.content==='string'?firstUser.content:
            firstUser?.content?.map(part=>part.type==='text'?part.text:'').join('');
          assert.equal(actualPrompt,parentPrompt,'Native Pi task handoff differs');
          assert.equal(actualPrompt.slice(0,taskInstruction.length),taskInstruction);
          instructionHandoff={task_instruction_sha256:sha256(actualPrompt.slice(0,taskInstruction.length)),
            first_user_message_sha256:sha256(actualPrompt)};
        }
        if(test) return mock(m,role,t);
        ++started;++state.unmetered;let counted=false;
        const providerDiagnostic=createProviderDiagnostic(t+1,opts.signal);
        const observation=observePiProvider({enabled:harbor});
        state.provider=providerDiagnostic;
        // Preserve the native Harbor system context exactly. The historical
        // non-Harbor text-only scratch harness keeps its former cwd alias.
        const first=ctx.messages[0];
        const wireCtx=!harbor && first?.role==='system' && first.sections?.cwd
          ? {...ctx,messages:[{...first,sections:{...first.sections,cwd:'<cwd>\n.\n</cwd>'}},...ctx.messages.slice(1)]}
          : ctx;
        return actual(m,wireCtx,{...opts,...(harbor?{}:{transport:'sse',maxRetries:0}),
          ...(step5?{apiKey:process.env.STEP5_API_KEY,fetch:async (...args)=>{phase='wire'; const reply=await fetch(args[0],{...args[1],redirect:'error'});httpStatus=reply.status;return reply;}}:{}),
          ...(openaiKey?{apiKey,fetch:async(url,options)=>{
            assert.equal(String(url),'https://api.openai.com/v1/responses','Unexpected OpenAI request destination');
            return fetch(url,{...options,redirect:'error'});
          }}:{}),
          onResponse:async(resp,...rest)=>{
            observation.response(resp);providerDiagnostic.response(resp);trace.provider(role,providerDiagnostic.snapshot());
            if(step5)httpStatus=resp?.status;
            await opts.onResponse?.(resp,...rest);
          },
          onProviderStreamEvent:async(event,...rest)=>{
            observation.event(event);if(providerDiagnostic.event(event))trace.provider(role,providerDiagnostic.snapshot());
            await opts.onProviderStreamEvent?.(event,...rest);
            if(counted||!['response.completed','response.done','response.incomplete'].includes(event?.type))return;
            const u=event.response?.usage; const c=u?.input_tokens_details?.cached_tokens;
            if(![u?.input_tokens,u?.output_tokens,c].every(v=>Number.isSafeInteger(v)&&v>=0))return;
            if(c>u.input_tokens)return;
            counted=true;--state.unmetered;++metered;input+=u.input_tokens;cached+=c;output+=u.output_tokens;recordDetails(u,c);trace.usage(role,usage());},

          onPayload:async(p,model)=>{phase='payload';const body=await opts.onPayload?.(p,model)??p;
            assert.equal(body.model,arm.model);assert.equal(body.reasoning?.effort,arm.effort);
            assert.equal(body.store,false);
            if(step5)assert.ok(!Object.hasOwn(body,'max_output_tokens'),'Step-5 output cap in Pi request');
            if(role==='main' && !step5 && !compacting){
              body.text={...(body.text&&typeof body.text==='object'?body.text:{}),
                format:{type:'json_schema',name:'memebench_decision',strict:true,schema:PARENT_OUTPUT_SCHEMA}};
            }
            phase='payload-validated';return body;}});
      };
      const settingsManager=SettingsManager.inMemory();
      if(!harbor){settingsManager.setCompactionEnabled(false);settingsManager.setRetryEnabled(false);settingsManager.setCacheWarmingMode('off');}
      // The formal disposable Harbor environment uses Pi's own defaults for
      // compaction, recovery, cache warming and native local tools.
      const cwd=harbor?'/work':scratch;
      const loader=new DefaultResourceLoader({cwd,agentDir:scratch,settingsManager,...(harbor?{}:{noExtensions:true,
        noSkills:true,noPromptTemplates:true,noThemes:true,noContextFiles:true})});
      await loader.reload();
      const native=harbor?[]:scratchTools(path.join(scratch,role),event=>trace.scratch(role,event));
      tools=[...native,...tools];
      const names=[...(harbor?['read','bash','edit','write']:[]),...tools.map(t=>t.name)];
      const {session:s}=await createAgentSession({cwd,agentDir:scratch,modelRuntime,model,thinkingLevel:arm.effort,
        settingsManager,resourceLoader:loader,sessionManager:SessionManager.inMemory(),customTools:tools,tools:names});
      sessions.push(s);
      if(harbor){for(const name of names)assert.ok(s.getCallableToolNames().includes(name),"Missing configured tool: "+name);}
      else {assert.deepEqual(s.getActiveToolNames().sort(),[...names].sort());
        assert.deepEqual(s.getCallableToolNames().sort(),[...names].sort());}
      for(const t of native)assert.equal(s.getToolDefinition(t.name).execute,t.execute);
      // Rejected model inputs and missing private notes go back to the
      // session. They are diagnostics, not a permanent veto on its decision.
      s.subscribe(e=>{nativeTrace.pi(role,e,cwd);if(e.type==='compaction_start'){compacting=true;nativeEvents.compaction_start++;}
        if(e.type==='compaction_end'){compacting=false;if(e.result&&!e.aborted)nativeEvents.compaction_completed++;}
        if(e.type==='tool_execution_end'&&['read','bash','write','edit'].includes(e.toolName))nativeEvents[e.toolName]++;
        trace.event(role,e,names);if(e.type==='tool_execution_end'&&e.isError){
        failedTools.set(role,(failedTools.get(role)??0)+1);
        if(toolFailureKinds.length<32) toolFailureKinds.push({role,
          tool:names.includes(e.toolName)?e.toolName:'unknown',hint:toolHint(e.result)});
      }});
      return s;
    }
    async function answer(state,s,prompt) {
      const {role}=state;
      const stage=value=>{state.stage=value;roleStages.set(role,value);};
      stage('prompt');phase='prompt';await s.prompt(prompt,{expandPromptTemplates:false});
      stage('assistant-role');phase='completed-prompt';
      const m=s.messages.at(-1);trace.assistant(role,m);
      if(state.provider)trace.provider(role,state.provider.snapshot());
      state.stats={stop_reason:['stop','length','toolUse','error','aborted'].includes(m?.stopReason)?m.stopReason:'other',...(m?.stopReason==='error'?{provider_hint:providerHint(m?.errorMessage)}:{})};
      if(step5&&m?.role!=='assistant') providerFault='missing-assistant-'+(m?.role??'none');
      assert.equal(m?.role,'assistant');stage('stop-reason');assert.equal(m.stopReason,'stop','Pi returned no completed decision');
      // Only this session has finished. Its own receipts must be complete
      // before handing analysis (or an empty-analysis error) to the parent.
      stage('metering');if(!harbor)assert.equal(state.unmetered,0,'Incomplete Pi usage');
      const text=m.content.filter(x=>x.type==='text').map(x=>x.text).join('');
      state.stats.text_chars=text.length;
      if(role!=='main'){
        stage('analysis');
        assert.ok(text.trim(),'Missing specialist analysis');
        return text;
      }
      return parseParentDecision(text, stage);
    }
    function dataTools(role,obs) {
      return obs.tools.map(spec=>({name:spec.name,label:spec.name,description:spec.description,
        parameters:spec.input_schema,async execute(_id,args){
          const start=performance.now();
          try {
            const reply=await call(role,spec.name,args);
            trace.relay(role,spec.name,'received');
            const rejected=reply.argument_rejected===true;
            assert.ok(Array.isArray(reply.parts) && reply.parts.length);
            if(rejected)assert.ok(reply.parts.length===1 && reply.parts[0].type==='input_text');
            const content=reply.parts.map(p=>{
              if(p.type==='input_text'){assert.equal(typeof p.text,'string');return {type:'text',text:p.text};}
              assert.equal(p.type,'input_image');assert.ok(p.image_url.startsWith('data:image/png;base64,'));
              return {type:'image',mimeType:'image/png',data:p.image_url.split(',')[1]};
            });
            return {content,details:{argument_rejected:rejected},isError:rejected};
          } catch {
            trace.relay(role,spec.name,'error');
            throw failRelay(role,spec.name,'transport_closed',start);
          }
        }}));
    }
    async function consult(task){
      const {role,prompt:taskPrompt}=task;
      const state={role};
      try {
        const obs=inventory.roles[role];
        const s=await session(state,dataTools(role,obs));
        // The coordinator authors the subagent prompt (including any time budget).
        const prompt=obs.system+'\n\n'+taskPrompt.trim()+obs.user;
        const analysis=await answer(state,s,prompt);
        const report={role,analysis};
        trace.report(role,report);reports.set(role,report);roleStages.set(role,'report-ready');
        return report;
      } catch(error) {
        const info=failureInfo(state,error);
        if(!timedOut && !relayFailure && info.stage==='analysis'){
          return {role,status:'error',error:'missing_specialist_analysis'};
        }
        specialistFailures.push(info);
        throw Error('Specialist session did not complete');
      }
    }
    const parent=await session(parentState,[{name:'delegate_specialists',label:'Consult subagents',
      description:'Consult one or more subagents in parallel on this case. Write the exact prompt for each subagent.',parameters:delegation,
      async execute(_id,{tasks:selected}){
        if(!Array.isArray(selected) || !selected.length || !selected.every(t=>t && roles.includes(t.role) && typeof t.prompt==='string' && t.prompt.trim().length>0)){
          return {content:[{type:'text',text:JSON.stringify({error:{code:'invalid_delegation_args',hint:'Supply tasks as a non-empty list of {role, prompt} objects.'}})}],details:{},isError:true};
        }
        const all=await Promise.allSettled(selected.map(consult));
        for (const x of all) if(x.status==='rejected')throw x.reason;
        const replies=all.map(x=>x.value);
        return {content:[{type:'text',text:JSON.stringify(replies)}],details:{}};
      }}, ...dataTools('main',inventory.roles.coin)]);
    const out=await answer(parentState,parent,parentPrompt);
    trace.parent(out);
    if(timedOut)throw Error('Case deadline reached');
    if(relayFailure || specialistFailures.length)throw Error('Case transport or specialist failure');
    if(hasInstruction)assert.ok(instructionHandoff,'Missing native Pi instruction handoff');
    if(test){
      assert.deepEqual(Object.fromEntries(turns),{main:2,coin:2,wallet:2,timing:2});
      for(const r of roles)assert.equal(reports.get(r).analysis,'Assessment from '+r);
    }
    trace.finish('decided',out.prediction,usage());
    console.log(JSON.stringify(test?{follow:out.prediction,auth_mode:authMode,sessions:sessions.length,consulted_specialists:reports.size,scratch_tools:3,model_requests:0,...(instructionTest?instructionHandoff:{})}:{status:'decided',auth_mode:authMode,follow:out.prediction,usage:usage(),native_events:nativeEvents,...(hasInstruction?instructionHandoff:{})}));
  } catch(error) {
    trace.finish(timedOut?'timeout':'error',timedOut?false:null,usage());
    if(!timedOut && relayFailure) {
      console.log(JSON.stringify({status:'error',auth_mode:authMode,follow:null,
        reason:relayFailure.kind,elapsed_ms:relayFailure.case_elapsed_ms,usage:usage()}));return;
    }
    if(!timedOut){
      // Pi wraps specialist rejection as a delegation error. Keep the first
      // typed cause primary; the coordinator's later failure is a consequence.
      const parentFailure=failureInfo(parentState,error);
      const specialistFailure=specialistFailures[0];
      console.error('Pi diagnostic: '+JSON.stringify({failure:specialistFailure??parentFailure,
        ...(specialistFailure?{parent_failure:parentFailure}:{}),
        specialist_failures:specialistFailures,
        role_stages:Object.fromEntries(roleStages),
        tool_failures:toolFailureKinds}));
      const causes=specialistFailures.length?specialistFailures:[parentFailure];
      // Keep model-output failures distinct from service and infrastructure faults.
      // If concurrent consultations fail differently, never mask the operational fault.
      const reason=causes.every(c=>c.stage==='analysis')?'missing_specialist_analysis':
        !specialistFailures.length && ['json-parse','output-keys','prediction-type'].includes(parentFailure.stage)?'invalid_final_output':
        causes.some(c=>c.layer==='provider_completion')?'provider_error':
        causes.some(c=>c.stage==='metering')?'incomplete_metering':
        phase==='inventory'?'transport_closed':'participant_error';
      const modelOutput=['invalid_final_output','missing_specialist_analysis'].includes(reason);
      if(!step5 && !(modelOutput && started===metered && metered>0))process.exitCode=1;
      if(step5)console.error('Pi Step 5 case failed: '+error.name+', provider='+(providerFault??'none')+', HTTP='+(Number.isInteger(httpStatus)?httpStatus:'none')+', phase='+phase+', reports='+reports.size+', tool_errors='+JSON.stringify(Object.fromEntries(failedTools))+', line='+(error.stack?.match(/adapter\.mjs:(\d+)/)?.[1]??'unknown'));
      console.log(JSON.stringify({status:'error',auth_mode:authMode,follow:null,reason,usage:usage()}));return;
    }
    console.log(JSON.stringify({status:'timeout',auth_mode:authMode,follow:false,usage:usage()}));
  } finally {
    trace.close();
    closing=true;clearTimeout(timer);child.stdin.end();await completion;
    for(const s of sessions)s.dispose();
    await rm(scratch,{recursive:true,force:true});
  }
}
main().catch(()=>{console.error('Pi adapter failed before a complete result');process.exitCode=1;});
