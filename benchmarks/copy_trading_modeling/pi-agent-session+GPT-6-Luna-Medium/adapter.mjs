// One native Pi coding Agent session; use its normal compaction, retry and tools.
import {mkdtemp,rm} from 'node:fs/promises';
import {codexModel} from '../../../tasks/_harbor/native-profile.mjs';
import {step5Profile,readStep5Key,registerStep5} from '../../../tasks/_harbor/step5-provider.mjs';
import {createHash} from 'node:crypto';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createAgentSession, DefaultResourceLoader, ModelRuntime, SessionManager, SettingsManager} from '@earendil-works/pi-coding-agent';
import {InMemoryCredentialStore} from '@earendil-works/pi-ai';
import {complete,continuePrompt,cwd,toolContent,fitTransition,FIT_STEER} from '../../../tasks/copy_trading_modeling/agent/common.mjs';
import {observePiProvider} from '../../copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/provider-observation.mjs';
import {createNativeLocalTrace,NATIVE_TRACE_PATH} from '../../../tasks/copy_trading_zeroshot/agent/native-local-trace.mjs';

export async function run(job,client,meter,prompt,initial,{sessionLog}={}){
  const phase=fitTransition(client,initial??await client.status());
  const agentDir=await mkdtemp(join(tmpdir(),'memebench-modeling-pi-'));
  let session,aborting,abortFailure,providerBlocked=false;
  const interrupt=()=>{
    // Native steer() queues after current tool work. Native abort() interrupts
    // the active turn, then the same AgentSession receives the live steer.
    if(session)aborting=session.abort().catch(error=>{abortFailure=error;});
  };
  phase.abortSignal.addEventListener('abort',interrupt,{once:true});
  try {
    // Keep Step-5's explicitly selected runtime key in the native SDK;
    // the ordinary GPT profile still uses native Pi OAuth and its defaults.
    const step5=job.model==='step-5';
    const runtime=await ModelRuntime.create({modelsPath:null,modelsStorePath:join(agentDir,'catalog'),
      refreshOnCreate:false,allowModelNetwork:false,...(step5?{credentials:new InMemoryCredentialStore()}:{})});
    let model;
    if(step5){
      const profile=step5Profile('copy_trading_modeling','pi-agent-session');
      model=await registerStep5(runtime,profile,readStep5Key(profile));
    }else{
      await runtime.refresh({allowNetwork:false,providers:['openai-codex']});
      if(!runtime.isUsingOAuth('openai-codex'))throw Error('native_pi_oauth_missing');
      model=codexModel(runtime,job.model);
    }
    const actual=runtime.streamSimple.bind(runtime);
    let consumedHash;
    runtime.streamSimple=(m,ctx,opts={})=>{
      if(providerBlocked)throw Error("provider_blocked");
      if(!consumedHash){
        const first=ctx.messages.find(m=>m.role==='user');
        const text=typeof first?.content==='string'?first.content:first?.content?.map(v=>v.type==='text'?v.text:'').join('');
        consumedHash=createHash('sha256').update(text??'','utf8').digest('hex');
        if(consumedHash!==job.task_instruction_sha256)throw Error('invalid_task_instruction');
      }
      meter.request();let metered=false;
      const observation=observePiProvider({requestedModel:job.model,role:"modeling"});
      return actual(m,ctx,{...opts,
        onResponse:async(resp,...rest)=>{observation.response(resp);await opts.onResponse?.(resp,...rest);},
        onProviderStreamEvent:async(e,...rest)=>{
          observation.event(e);if(observation.blocked)providerBlocked=true;await opts.onProviderStreamEvent?.(e,...rest);
          if(!metered&&['response.completed','response.done','response.incomplete'].includes(e?.type))
            metered=meter.observe(e.response?.usage);
        },
        onPayload:async(p,m)=>{
          const body=await opts.onPayload?.(p,m)??p;
          if(body.model!==job.model||body.reasoning?.effort!==job.effort||
             (step5&&Object.hasOwn(body,'max_output_tokens')))throw Error('invalid_job');
          return body;
        }});
    };
    const settingsManager=SettingsManager.inMemory();
    const loader=new DefaultResourceLoader({cwd,agentDir,settingsManager});
    await loader.reload();
    const tools=client.tools.map(spec=>({name:spec.name,label:spec.name,description:spec.description,
      parameters:spec.inputSchema,async execute(_id,args){
        if(phase.pending)return {content:[{type:'text',text:'Fit deadline reached.'}],details:{},isError:true};
        const result=await client.call(spec.name,args);
        phase.observeTool(spec.name,result);
        return {content:toolContent(result),details:{},isError:result.isError===true};
      }}));
    ({session}=await createAgentSession({cwd,agentDir,modelRuntime:runtime,model,thinkingLevel:job.effort,
      settingsManager,resourceLoader:loader,sessionManager:SessionManager.inMemory(),
      customTools:tools,tools:['read','bash','write','edit',...tools.map(t=>t.name)]}));
    const trace=createNativeLocalTrace(NATIVE_TRACE_PATH);
    session.subscribe(e=>{trace.pi('modeling',e,cwd);sessionLog?.pi(e);});
    let next=prompt;
    while(true){
      let turnError;
      try{
        const turn=session.prompt(next,{expandPromptTemplates:false});
        // If setup itself reached the deadline before the first provider
        // message, keep the canonical first user message and queue native
        // steering as a separate message on this same session.
        if(phase.pending&&!consumedHash){
          await session.steer(FIT_STEER);
          phase.takeSteer();
        }
        await turn;
      }catch(error){if(error?.message==="invalid_task_instruction")throw error;turnError=error;}
      if(providerBlocked)throw Error("provider_blocked");
      if(aborting)await aborting;
      if(abortFailure)throw abortFailure;
      const status=await client.status();phase.observe(status);
      if(aborting)await aborting;
      if(abortFailure)throw abortFailure;
      if(complete(job,status))return {...status,task_instruction_sha256:consumedHash,fit_deadline_steered:phase.steered};
      if(phase.takeSteer()){next=FIT_STEER;continue;}
      // An expected fit-deadline interrupt is consumed above. Any other
      // native provider failure still fails the run; do not retry or reset.
      const last=session.messages?.at?.(-1);
      if(turnError||(last?.role==='assistant'&&['error','aborted'].includes(last.stopReason)))throw Error('pi_turn_failed');
      next=continuePrompt(status);
    }
  } finally {
    phase.close();
    phase.abortSignal.removeEventListener('abort',interrupt);
    if(aborting)await aborting;
    session?.dispose();
    await rm(agentDir,{recursive:true,force:true});
  }
}
