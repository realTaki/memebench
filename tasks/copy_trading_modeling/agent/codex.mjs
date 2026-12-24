// One native Codex SDK thread, normal tools/compaction inside Harbor's outer Docker boundary.
import {mkdtempSync,mkdirSync,realpathSync,rmSync,writeFileSync} from 'node:fs';
import {tmpdir,homedir} from 'node:os';
import {dirname,join} from 'node:path';
import {createRequire} from 'node:module';
import {Codex} from '@openai/codex-sdk';
import {mcpOverride} from '../../../benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/launcher.mjs';
import {complete,continuePrompt,cwd} from './common.mjs';
import {createNativeLocalTrace,NATIVE_TRACE_PATH} from '../../copy_trading_zeroshot/agent/native-local-trace.mjs';

export async function run(job,client,meter,prompt){
  const root=mkdtempSync(join(tmpdir(),'memebench-modeling-codex-'));
  try {
    const target={arm64:'aarch64',x64:'x86_64'}[process.arch];
    if(!target||process.platform!=='linux')throw Error('unsupported_codex_platform');
    const pkg=createRequire(import.meta.url).resolve('@openai/codex-linux-'+process.arch+'/package.json');
    const bin=realpathSync(process.env.MEMEBENCH_CODEX_BIN||join(dirname(pkg),'vendor',target+'-unknown-linux-musl','bin','codex'));
    const home=join(root,'codex-home');
    mkdirSync(home,{mode:0o700});
    const env={PATH:'/usr/local/bin:/usr/bin:/bin',HOME:homedir(),CODEX_HOME:home,BENCH_CODEX_BIN:bin,
      MEMEBENCH_HARBOR:'1',MEMEBENCH_LOCAL_RELAY:'memebench-container-relay'};
    const trace=createNativeLocalTrace(NATIVE_TRACE_PATH);
    // Same fixed relay and outer-container sandbox as ZeroShot. Unlike a
    // one-question ephemeral thread, keep Codex's native thread state in the
    // disposable container so another turn resumes the SAME fitted session.
    const settings=['sandbox_mode="danger-full-access"','approval_policy="never"','web_search="disabled"',
      'projects={'+JSON.stringify(cwd)+'={trust_level="trusted"}}',
      'cli_auth_credentials_store="file"','features.responses_websockets=false',
      'model_provider="memebench_subscription"',
      'model_providers.memebench_subscription={base_url="http://mcp-server:8000/backend-api/codex",name="MEMEBench subscription transport",env_key="MEMEBENCH_LOCAL_RELAY",wire_api="responses"}',
      mcpOverride('modeling',{url:job.mcp_url})];
    const quote=v=>"'" + v.split("'").join("'"+String.fromCharCode(34)+"'"+String.fromCharCode(34)+"'") + "'";
    const shim=join(root,'codex-modeling');
    const flags=[...settings.flatMap(x=>['-c',x]),'--ignore-user-config','--ignore-rules'];
    writeFileSync(shim,'#!/bin/sh\nset -eu\n[ "$1" = exec ] || exit 64\nexec '+quote(bin)+' "$@" '+flags.map(quote).join(' ')+'\n',{mode:0o700,flag:'wx'});
    const thread=new Codex({codexPathOverride:shim,env}).startThread({workingDirectory:cwd,skipGitRepoCheck:true,
      model:job.model,modelReasoningEffort:job.effort,sandboxMode:'danger-full-access',approvalPolicy:'never'});
    let next=prompt;
    while(true){
      meter.request();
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
      if(complete(job,status))return status;
      next=continuePrompt(status);
    }
  } finally {rmSync(root,{recursive:true,force:true});}
}
