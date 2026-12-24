// One native Pi coding Agent session; use its normal compaction, retry and tools.
import {mkdtemp,rm} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createAgentSession, DefaultResourceLoader, ModelRuntime, SessionManager, SettingsManager} from '@earendil-works/pi-coding-agent';
import {complete,continuePrompt,cwd,toolContent} from '../../../tasks/copy_trading_modeling/agent/common.mjs';
import {observePiProvider} from '../../copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/provider-observation.mjs';
import {createNativeLocalTrace,NATIVE_TRACE_PATH} from '../../../tasks/copy_trading_zeroshot/agent/native-local-trace.mjs';

export async function run(job,client,meter,prompt){
  const agentDir=await mkdtemp(join(tmpdir(),'memebench-modeling-pi-'));
  let session;
  try {
    // The native SDK loads the runtime-only Pi OAuth credential store.
    const runtime=await ModelRuntime.create({modelsPath:null,modelsStorePath:join(agentDir,'catalog'),
      refreshOnCreate:false,allowModelNetwork:false});
    await runtime.refresh({allowNetwork:false,providers:['openai-codex']});
    if(!runtime.isUsingOAuth('openai-codex'))throw Error('native_pi_oauth_missing');
    const model=runtime.getModel('openai-codex',job.model);
    if(!model||model.id!==job.model||model.thinkingLevelMap?.medium!=='medium')throw Error('provider_catalog_missing');
    const actual=runtime.streamSimple.bind(runtime);
    let consumedHash;
    runtime.streamSimple=(m,ctx,opts={})=>{
      if(!consumedHash){
        const first=ctx.messages.find(m=>m.role==='user');
        const text=typeof first?.content==='string'?first.content:first?.content?.map(v=>v.type==='text'?v.text:'').join('');
        consumedHash=createHash('sha256').update(text??'','utf8').digest('hex');
        if(consumedHash!==job.task_instruction_sha256)throw Error('invalid_task_instruction');
      }
      meter.request();let metered=false;
      const observation=observePiProvider();
      return actual(m,ctx,{...opts,
        onResponse:async(resp,...rest)=>{observation.response(resp);await opts.onResponse?.(resp,...rest);},
        onProviderStreamEvent:async(e,...rest)=>{
          observation.event(e);await opts.onProviderStreamEvent?.(e,...rest);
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
      if(complete(job,status))return {...status,task_instruction_sha256:consumedHash};
      // Preserve the native provider failure; do not silently launch a new Agent.
      const last=session.messages?.at?.(-1);
      if(last?.role==='assistant'&&['error','aborted'].includes(last.stopReason))throw Error('pi_turn_failed');
      next=continuePrompt(status);
    }
  } finally {
    session?.dispose();
    await rm(agentDir,{recursive:true,force:true});
  }
}
