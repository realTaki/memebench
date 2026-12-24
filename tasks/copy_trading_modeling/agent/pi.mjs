// One native Pi coding Agent session; use its normal compaction, retry and tools.
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createAgentSession, DefaultResourceLoader, ModelRuntime, SessionManager, SettingsManager} from '@earendil-works/pi-coding-agent';
import {InMemoryCredentialStore} from '@earendil-works/pi-ai';
import {complete,continuePrompt,cwd,marker,relayFetch,toolContent} from './common.mjs';
import {createNativeLocalTrace,NATIVE_TRACE_PATH} from '../../copy_trading_zeroshot/agent/native-local-trace.mjs';

export async function run(job,client,meter,prompt){
  const agentDir=await mkdtemp(join(tmpdir(),'memebench-modeling-pi-'));
  let session;
  try {
    const credentials=new InMemoryCredentialStore();
    await credentials.modify('openai-codex',async()=>({type:'oauth',access:marker,refresh:'unused-local-marker',expires:Date.now()+24*3600000}));
    const runtime=await ModelRuntime.create({modelsPath:null,modelsStorePath:join(agentDir,'catalog'),
      refreshOnCreate:false,allowModelNetwork:false,credentials});
    const model=runtime.getModel('openai-codex',job.model);
    if(!model||model.id!==job.model||model.thinkingLevelMap?.medium!=='medium')throw Error('provider_catalog_missing');
    const actual=runtime.streamSimple.bind(runtime);
    runtime.streamSimple=(m,ctx,opts={})=>{
      meter.request();let metered=false;
      return actual(m,ctx,{...opts,transport:'sse',fetch:relayFetch,
        onProviderStreamEvent:async(e,...rest)=>{
          await opts.onProviderStreamEvent?.(e,...rest);
          if(!metered&&['response.completed','response.done','response.incomplete'].includes(e?.type))
            metered=meter.observe(e.response?.usage);
        },
        onPayload:async(p,m)=>{
          const body=await opts.onPayload?.(p,m)??p;
          if(body.model!==job.model||body.reasoning?.effort!==job.effort)throw Error('invalid_job');
          return body;
        }});
    };
    const settingsManager=SettingsManager.inMemory();
    const loader=new DefaultResourceLoader({cwd,agentDir,settingsManager});
    await loader.reload();
    const tools=client.tools.map(spec=>({name:spec.name,label:spec.name,description:spec.description,
      parameters:spec.inputSchema,async execute(_id,args){
        const result=await client.call(spec.name,args);
        return {content:toolContent(result),details:{},isError:result.isError===true};
      }}));
    ({session}=await createAgentSession({cwd,agentDir,modelRuntime:runtime,model,thinkingLevel:job.effort,
      settingsManager,resourceLoader:loader,sessionManager:SessionManager.inMemory(),
      customTools:tools,tools:['read','bash','write','edit',...tools.map(t=>t.name)]}));
    const trace=createNativeLocalTrace(NATIVE_TRACE_PATH);
    session.subscribe(e=>trace.pi('modeling',e,cwd));
    let next=prompt;
    while(true){
      try{await session.prompt(next,{expandPromptTemplates:false});}catch{throw Error('pi_turn_failed');}
      const status=await client.status();
      if(complete(job,status))return status;
      // A provider-side failure is recorded by the evaluator-owned relay. Do not silently launch a new Agent.
      const last=session.messages?.at?.(-1);
      if(last?.role==='assistant'&&['error','aborted'].includes(last.stopReason))throw Error('pi_turn_failed');
      next=continuePrompt(status);
    }
  } finally {
    session?.dispose();
    await rm(agentDir,{recursive:true,force:true});
  }
}
