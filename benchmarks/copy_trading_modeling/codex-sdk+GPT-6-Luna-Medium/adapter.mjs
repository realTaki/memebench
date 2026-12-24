// One native Codex SDK thread, normal tools/compaction inside Harbor's outer Docker boundary.
import {realpathSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {homedir} from 'node:os';
import {dirname,join} from 'node:path';
import {createRequire} from 'node:module';
import {Codex} from '@openai/codex-sdk';
import {nativeThread} from '../../copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/launcher.mjs';
import {assertSubscription,selectAuth} from '../../copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/auth.mjs';
import {complete,continuePrompt,cwd} from '../../../tasks/copy_trading_modeling/agent/common.mjs';
import {createNativeLocalTrace,NATIVE_TRACE_PATH} from '../../../tasks/copy_trading_zeroshot/agent/native-local-trace.mjs';

export async function run(job,client,meter,prompt){
  const target={arm64:'aarch64',x64:'x86_64'}[process.arch];
  if(!target||process.platform!=='linux')throw Error('unsupported_codex_platform');
  const pkg=createRequire(import.meta.url).resolve('@openai/codex-linux-'+process.arch+'/package.json');
  const bin=realpathSync(process.env.MEMEBENCH_CODEX_BIN||join(dirname(pkg),'vendor',target+'-unknown-linux-musl','bin','codex'));
  // Runtime-only native Codex auth mapping is writable in the disposable
  // Agent home; host credential source is never modified or sent to MCP.
  const auth=selectAuth(job.model,process.env);
  if(auth.mode!=='oauth')throw Error('Expected subscription OAuth');
  const env={PATH:'/usr/local/bin:/usr/bin:/bin',HOME:homedir(),
    CODEX_HOME:process.env.CODEX_HOME||join(homedir(),'.codex'),BENCH_CODEX_BIN:bin,MEMEBENCH_HARBOR:'1',
    ...(process.env.XDG_RUNTIME_DIR?{XDG_RUNTIME_DIR:process.env.XDG_RUNTIME_DIR}:{})};
  assertSubscription(env,cwd);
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
    const {events}=await thread.runStreamed(next);
    let terminal=false;
    for await(const event of events){
      trace.sdk('modeling',event,cwd);
      if(event.type==='turn.failed')throw Error('sdk_turn_failed');
      if(event.type==='turn.completed'){
        terminal=true;meter.observe(event.usage);break;
      }
    }
    if(!terminal)throw Error('sdk_turn_failed');
    const status=await client.status();
    if(complete(job,status))return {...status,task_instruction_sha256:consumedHash};
    next=continuePrompt(status);
  }
}
