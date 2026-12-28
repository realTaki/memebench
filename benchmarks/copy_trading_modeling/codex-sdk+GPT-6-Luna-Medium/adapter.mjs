// One native Codex SDK thread, normal tools/compaction inside Harbor's outer Docker boundary.
import {sdkBlock} from '../../../tasks/_harbor/provider-block.mjs';
import {realpathSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {homedir} from 'node:os';
import {dirname,join} from 'node:path';
import {createRequire} from 'node:module';
import {Codex} from '@openai/codex-sdk';
import {step5Profile,readStep5Key} from '../../../tasks/_harbor/step5-provider.mjs';
import {nativeThread} from '../../copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/launcher.mjs';
import {assertSubscription,selectAuth} from '../../copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/auth.mjs';
import {complete,continuePrompt,cwd,fitTransition,FIT_STEER} from '../../../tasks/copy_trading_modeling/agent/common.mjs';
import {createNativeLocalTrace,NATIVE_TRACE_PATH} from '../../../tasks/copy_trading_zeroshot/agent/native-local-trace.mjs';

export async function run(job,client,meter,prompt,initial,{sessionLog}={}){
  const phase=fitTransition(client,initial??await client.status());
  try {
  const target={arm64:'aarch64',x64:'x86_64'}[process.arch];
  if(!target||process.platform!=='linux')throw Error('unsupported_codex_platform');
  const pkg=createRequire(import.meta.url).resolve('@openai/codex-linux-'+process.arch+'/package.json');
  const bin=realpathSync(process.env.MEMEBENCH_CODEX_BIN||join(dirname(pkg),'vendor',target+'-unknown-linux-musl','bin','codex'));
  // Runtime-only native Codex auth mapping is writable in the disposable
  // Agent home; host credential source is never modified or sent to MCP.
  const auth=selectAuth(job.model,process.env);
  if(auth.mode!==(job.model==='step-5'?'api-key':'oauth'))throw Error('Wrong native Codex authentication route');
  const env={PATH:'/usr/local/bin:/usr/bin:/bin',HOME:homedir(),
    CODEX_HOME:process.env.CODEX_HOME||join(homedir(),'.codex'),BENCH_CODEX_BIN:bin,MEMEBENCH_HARBOR:'1',
    ...(process.env.XDG_RUNTIME_DIR?{XDG_RUNTIME_DIR:process.env.XDG_RUNTIME_DIR}:{})};
  if(job.model==='step-5'){
    env.STEP5_API_KEY=readStep5Key(step5Profile('copy_trading_modeling','codex-sdk'));
  }else assertSubscription(env,cwd);
  const trace=createNativeLocalTrace(NATIVE_TRACE_PATH);
  // One persistent SDK thread; the normal CLI owns authentication, model
  // requests, context compaction, and native tools across fit and live turns.
  const thread=nativeThread(Codex,{env,role:'modeling',spec:{url:job.mcp_url},
    opts:{workingDirectory:cwd,skipGitRepoCheck:true,model:job.model,modelReasoningEffort:job.effort}});
  let next=prompt,consumedHash;
  while(true){
    meter.request();
    if(!consumedHash){consumedHash=createHash('sha256').update(next,'utf8').digest('hex');
      if(consumedHash!==job.task_instruction_sha256)throw Error('invalid_task_instruction');}
    // Native SDK cancellation also terminates its CLI turn. Reusing the
    // existing Thread preserves its native thread id, completed history and /work.
    // If setup itself finished after the fit clock, keep the canonical task
    // block and append the runtime phase notice to that first input.
    if(phase.takeSteer())next=next===prompt?prompt+'\n\n'+FIT_STEER:FIT_STEER;
    let terminal=false,turnError;
    try{
      sessionLog?.user(next);
      const {events}=await thread.runStreamed(next,{signal:phase.signal});
      for await(const event of events){
        trace.sdk('modeling',event,cwd);sessionLog?.sdk(event);
        if(event.type==='item.completed'&&event.item?.type==='mcp_tool_call'&&
           event.item.status==='completed'&&!event.item.error)
          phase.observeTool(event.item.tool,event.item.result);
        if(event.type==='turn.failed')throw Error(sdkBlock(event)?'provider_blocked':'sdk_turn_failed');
        if(event.type==='turn.completed'){
          terminal=true;meter.observe(event.usage);break;
        }
      }
    }catch(error){turnError=error;}
    if(turnError?.message==='provider_blocked')throw turnError;
    if(phase.takeSteer()){next=FIT_STEER;continue;}
    if(turnError||!terminal)throw Error('sdk_turn_failed');
    const status=await client.status();phase.observe(status);
    if(complete(job,status))return {...status,task_instruction_sha256:consumedHash,fit_deadline_steered:phase.steered};
    next=phase.takeSteer()?FIT_STEER:continuePrompt(status);
  }
  } finally {phase.close();}
}
