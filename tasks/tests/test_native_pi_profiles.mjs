// Actual pinned Pi SDK session, synthetic stream only; never reads a login.
import assert from 'node:assert/strict';
import {mkdtemp,rm,readFile,mkdir,writeFile} from 'node:fs/promises';
import {registerHooks} from 'node:module';
import {createHash} from 'node:crypto';
import {dirname} from 'node:path';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createAgentSession,DefaultResourceLoader,ModelRuntime,SessionManager,SettingsManager} from '@earendil-works/pi-coding-agent';
import {InMemoryCredentialStore,createAssistantMessageEventStream} from '@earendil-works/pi-ai';
import {models,codexModel,nativeProfile} from '../_harbor/native-profile.mjs';
import {STEP5_PROVIDER,step5Profile,registerStep5} from '../_harbor/step5-provider.mjs';
import {observePiProvider} from '../../benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/provider-observation.mjs';

globalThis.fetch=()=>{throw Error('Provider network prohibited in this fixture')};
const prompt='Synthetic native matrix fixture';
for(const id of Object.keys(models).filter(id=>id!=='step-5')){
  const scratch=await mkdtemp(join(tmpdir(),'memebench-pi-native-profile-'));
  let session;
  try{
    const runtime=await ModelRuntime.create({modelsPath:null,modelsStorePath:join(scratch,'catalog'),
      refreshOnCreate:false,allowModelNetwork:false,credentials:new InMemoryCredentialStore()});
    runtime.hasConfiguredAuth=()=>true;
    const model=codexModel(runtime,id);
    let calls=0;
    runtime.streamSimple=(m,ctx)=>{
      calls++;
      assert.equal(m.id,id);
      assert.equal(m.contextWindow,models[id].context_window_tokens);
      assert.equal(ctx.messages.find(x=>x.role==='user').content.map(x=>x.text).join(''),prompt);
      const msg={role:'assistant',api:m.api,provider:m.provider,model:m.id,content:[{type:'text',text:'ok'}],stopReason:'stop',
        timestamp:Date.now(),usage:{input:0,output:0,cacheRead:0,cacheWrite:0,totalTokens:0,cost:{input:0,output:0,cacheRead:0,cacheWrite:0,total:0}}};
      const stream=createAssistantMessageEventStream();
      stream.push({type:'start',partial:msg});stream.push({type:'done',reason:'stop',message:msg});stream.end(msg);
      return stream;
    };
    const settingsManager=SettingsManager.inMemory();
    const resourceLoader=new DefaultResourceLoader({cwd:scratch,agentDir:scratch,settingsManager});
    await resourceLoader.reload();
    ({session}=await createAgentSession({cwd:scratch,agentDir:scratch,modelRuntime:runtime,model,
      thinkingLevel:'medium',settingsManager,resourceLoader,sessionManager:SessionManager.inMemory(),tools:['read','bash','edit','write']}));
    await session.prompt(prompt,{expandPromptTemplates:false});
    assert.equal(calls,1);
    assert.equal(session.messages.at(-1).content[0].text,'ok');
    for(const task of ['copy_trading_zeroshot','copy_trading_modeling'])
      assert.equal(nativeProfile(task,'pi-agent-session',id).model,id);
    console.log('Native Pi session:',id,'medium',model.contextWindow,'one synthetic turn');
  }finally{
    session?.dispose();
    await rm(scratch,{force:true,recursive:true});
  }
}

// Step-5 registers the actual native Responses provider with an invented key.
// Use the real SDK transport and parser, replacing fetch only in this test.
// No real credential is read; the global network fail-closed guard stays on.
const syntheticKey='fixture-step5-not-a-real-key';
for(const task of ['copy_trading_zeroshot','copy_trading_modeling']){
  const scratch=await mkdtemp(join(tmpdir(),'memebench-step5-pi-fixture-'));
  let session,requests=0,toolCalls=0;
  try{
    const profile=step5Profile(task,'pi-agent-session');
    const runtime=await ModelRuntime.create({modelsPath:null,modelsStorePath:join(scratch,'catalog'),
      refreshOnCreate:false,allowModelNetwork:false,credentials:new InMemoryCredentialStore()});
    const model=await registerStep5(runtime,profile,syntheticKey);
    assert.equal(model.provider,STEP5_PROVIDER);assert.equal(model.id,'step-5');
    assert.equal(model.api,'openai-responses');assert.equal(model.baseUrl,'https://co.air-outer.com/v1');
    assert.equal(model.contextWindow,256000);assert.equal(model.thinkingLevelMap.medium,'medium');
    const meterPath=join(scratch,'provider.jsonl');
    const wirePayloads=[];
    function streamResponse(items,ev,id){
      const response={id,model:'step-5',status:'completed',output:items,
        usage:{input_tokens:24,input_tokens_details:{cached_tokens:8},output_tokens:6,total_tokens:30}};
      return new Response([
        {type:'response.created',response:{...response,status:'in_progress',output:[]}},
        ...ev,{type:'response.completed',response}
      ].map(e=>'data: '+JSON.stringify(e)+'\n\n').join('')+'data: [DONE]\n\n',
        {status:200,headers:{'Content-Type':'text/event-stream'}});
    }
    const mockFetch=async(input,init)=>{
      const req=new Request(input,init);requests++;
      assert.equal(req.url,'https://co.air-outer.com/v1/responses');
      // Verify the synthetic bearer without retaining or printing it.
      assert.equal(req.headers.get('authorization'),'Bearer '+syntheticKey);
      const body=await req.json();wirePayloads.push(body);
      assert.equal(body.model,'step-5');assert.equal(body.reasoning.effort,'medium');
      assert.equal(body.store,false);assert.equal(Object.hasOwn(body,'max_output_tokens'),false);
      if(requests===1){
        assert.ok(body.tools.some(t=>t.name==='fixture_echo'));
        const call={type:'function_call',id:'fc_fixture',call_id:'call_fixture',name:'fixture_echo',
          arguments:'{"value":"hello"}',status:'completed'};
        return streamResponse([call],[
          {type:'response.output_item.added',output_index:0,item:{...call,arguments:'',status:'in_progress'}},
          {type:'response.function_call_arguments.delta',output_index:0,item_id:call.id,delta:call.arguments},
          {type:'response.function_call_arguments.done',output_index:0,item_id:call.id,arguments:call.arguments},
          {type:'response.output_item.done',output_index:0,item:call}
        ],'fixture_response_1');
      }
      assert.equal(requests,2);
      assert.ok(body.input.some(x=>x.type==='function_call_output'&&JSON.stringify(x).includes('fixture result')));
      const message={type:'message',id:'msg_fixture',role:'assistant',content:[{type:'output_text',text:'ok',annotations:[]}],status:'completed'};
      return streamResponse([message],[
        {type:'response.output_item.added',output_index:0,item:{...message,content:[],status:'in_progress'}},
        {type:'response.output_text.delta',output_index:0,item_id:message.id,content_index:0,delta:'ok'},
        {type:'response.output_item.done',output_index:0,item:message}
      ],'fixture_response_2');
    };
    const actual=runtime.streamSimple.bind(runtime);
    runtime.streamSimple=(m,ctx,opts={})=>{
      assert.equal(m.id,'step-5');assert.equal(m.provider,STEP5_PROVIDER);
      const obs=observePiProvider({path:meterPath,enabled:true});
      return actual(m,ctx,{...opts,fetch:mockFetch,
        onResponse:async(r,...rest)=>{obs.response(r);await opts.onResponse?.(r,...rest);},
        onProviderStreamEvent:async(e,...rest)=>{obs.event(e);await opts.onProviderStreamEvent?.(e,...rest);}});
    };
    const settingsManager=SettingsManager.inMemory();
    const resourceLoader=new DefaultResourceLoader({cwd:scratch,agentDir:scratch,settingsManager});
    await resourceLoader.reload();
    const custom={name:'fixture_echo',label:'fixture echo',description:'Invented local MCP-style tool',
      parameters:{type:'object',properties:{value:{type:'string'}},required:['value'],additionalProperties:false},
      async execute(_id,args){toolCalls++;assert.equal(args.value,'hello');return {content:[{type:'text',text:'fixture result'}],details:{}};}};
    ({session}=await createAgentSession({cwd:scratch,agentDir:scratch,modelRuntime:runtime,model,
      thinkingLevel:'medium',settingsManager,resourceLoader,sessionManager:SessionManager.inMemory(),
      customTools:[custom],tools:['read','bash','edit','write','fixture_echo']}));
    await session.prompt(prompt,{expandPromptTemplates:false});
    assert.equal(requests,2);assert.equal(toolCalls,1);assert.equal(session.messages.at(-1).content[0].text,'ok');
    const raw=await readFile(meterPath,'utf8');assert.ok(!raw.includes(syntheticKey));
    const events=raw.trim().split('\n').map(JSON.parse);
    assert.equal(events.filter(e=>e.event==='http'&&e.status===200).length,2);
    const terminal=events.filter(e=>e.event==='response.completed');
    assert.equal(terminal.length,2);assert.ok(terminal.every(e=>e.model==='step-5'&&e.usage.input_tokens===24&&e.usage.cached_input_tokens===8));
    console.log('Native Pi Step-5',task,': exact Responses destination, 2 synthetic streaming turns/1 tool, terminal metering PASS');
  }finally{
    session?.dispose();
    await rm(scratch,{force:true,recursive:true});
  }
}

// Exercise actual Step-5 Modeling adapter's fit→live control with a fake
// native session and a synthetic, isolated runtime key file. The real
// registration helper is used; no existing credential path is opened.
const stepFixture=globalThis.__step5PiAdapterFixture={};
const hook=registerHooks({resolve(spec,ctx,next){
  if((ctx.parentURL??'').includes('/copy_trading_modeling/pi-agent-session+GPT-6-Luna-Medium/')&&spec==='@earendil-works/pi-coding-agent'){
    const source=`const f=globalThis.__step5PiAdapterFixture; export const ModelRuntime={async create(){return f.runtime}};
      export const SettingsManager={inMemory(){return {}}}; export const SessionManager={inMemory(){return {}}};
      export class DefaultResourceLoader{async reload(){}}; export async function createAgentSession(o){return {session:f.session(o)}};`;
    return {url:'data:text/javascript,'+encodeURIComponent(source),shortCircuit:true};
  }
  return next(spec,ctx);
}});
const work=await mkdtemp(join(tmpdir(),'memebench-step5-modeling-adapter-'));
const prevHome=process.env.HOME;
try{
  const profile=step5Profile('copy_trading_modeling','pi-agent-session');
  process.env.HOME=work;
  const keyFile=join(work,profile.runtime_auth_file);
  await mkdir(dirname(keyFile),{recursive:true});await writeFile(keyFile,JSON.stringify({api_key:syntheticKey}),{mode:0o600});
  const {run}=await import('../../benchmarks/copy_trading_modeling/pi-agent-session+GPT-6-Luna-Medium/adapter.mjs');
  const {meter}=await import('../copy_trading_modeling/agent/common.mjs');
  let registered,keySet=0,sessionCreated=0,dummyTurns=0;
  let status={phase:'fit',fit_transition:null,remaining_seconds:5,size:1,submitted:0};
  stepFixture.runtime={
    registerProvider(provider,config){assert.equal(provider,STEP5_PROVIDER);assert.equal(config.baseUrl,'https://co.air-outer.com/v1');registered=config;},
    async setRuntimeApiKey(provider,key){assert.equal(provider,STEP5_PROVIDER);assert.equal(key,syntheticKey);keySet++;},
    getModel(provider,id){assert.equal(provider,STEP5_PROVIDER);assert.equal(id,'step-5');return {...registered.models[0],provider,baseUrl:registered.baseUrl,api:registered.api};},
    async refresh(){throw Error('Step-5 must not refresh the GPT OAuth provider');},
    isUsingOAuth(){throw Error('Step-5 must not use GPT OAuth');},
    async streamSimple(model,ctx,opts){
      assert.equal(model.id,'step-5');assert.equal(model.provider,STEP5_PROVIDER);dummyTurns++;
      const payload={model:'step-5',reasoning:{effort:'medium'},store:false};
      assert.deepEqual(await opts.onPayload(payload,model),payload);
      await opts.onResponse({status:200,headers:{}},model);
      await opts.onProviderStreamEvent({type:'response.completed',response:{model:'step-5',status:'completed',usage:{input_tokens:24,output_tokens:6,input_tokens_details:{cached_tokens:8}}}},model);
    }
  };
  const job={model:'step-5',effort:'medium',size:1,task_instruction_sha256:createHash('sha256').update(prompt).digest('hex')};
  const tools=['seal_fit','submit_follow'].map(name=>({name,description:name,inputSchema:{type:'object',properties:{}}}));
  const client={tools,async status(){return status;},async call(name){
    if(name==='seal_fit')status={...status,phase:'live',fit_transition:'sealed',remaining_seconds:30,sealed:true};
    else if(name==='submit_follow')status={...status,phase:'complete',submitted:1};
    return {structuredContent:{result:status}};
  }};
  stepFixture.session=({model,modelRuntime,customTools,tools:toolNames})=>{
    sessionCreated++;assert.equal(model.id,'step-5');assert.equal(model.provider,STEP5_PROVIDER);
    assert.ok(toolNames.includes('bash')&&toolNames.includes('seal_fit')&&toolNames.includes('submit_follow'));
    const messages=[];
    return {messages,subscribe(){},dispose(){},async prompt(text){
      messages.push({role:'user',content:text});
      await modelRuntime.streamSimple(model,{messages});
      const name=status.phase==='fit'?'seal_fit':'submit_follow';
      await customTools.find(t=>t.name===name).execute('fixture-tool',{});
      messages.push({role:'assistant',stopReason:'stop'});
    }};
  };
  const usage=meter();const final=await run(job,client,usage,prompt,status);
  assert.equal(final.submitted,1);assert.equal(final.task_instruction_sha256,job.task_instruction_sha256);
  assert.equal(sessionCreated,1);assert.equal(keySet,1);assert.equal(dummyTurns,2);
  assert.deepEqual(usage.summary(),{requests:2,metered_requests:2,input_tokens:48,output_tokens:12,cached_input_tokens:16});
  console.log('Actual Modeling Step-5 adapter: isolated synthetic key, same native session fit→live, 2 metered fixture turns PASS');
}finally{
  if(prevHome===undefined)delete process.env.HOME;else process.env.HOME=prevHome;
  hook.deregister();delete globalThis.__step5PiAdapterFixture;
  await rm(work,{force:true,recursive:true});
}
