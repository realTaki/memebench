#!/usr/bin/env node
import {readFileSync,openSync,closeSync,constants} from 'node:fs';
import {NATIVE_TRACE_PATH} from '../../copy_trading_zeroshot/agent/native-local-trace.mjs';
import {verifyJob,bridge,meter,complete,prompt} from './common.mjs';
import {createSessionLog} from '../../_harbor/session-log.mjs';

const job=verifyJob(JSON.parse(readFileSync(0,'utf8')));
const authMode=job.model==='step-5'?'api_key':'subscription_oauth';
const usage=meter();
let client,sessionLog,logReceipt;
try {
  // Best-effort trace is redacted, observation-only, collected before Harbor teardown.
  try {closeSync(openSync(NATIVE_TRACE_PATH,constants.O_WRONLY|constants.O_CREAT|constants.O_EXCL|constants.O_NOFOLLOW,0o600));}
  catch {}
  const taskBlock=prompt(job);
  sessionLog=createSessionLog();
  sessionLog.start(job,taskBlock);
  client=await bridge();
  const status=client.status.bind(client);
  client.status=async()=>{const observed=await status();sessionLog.phase(observed);return observed;};
  // Start evaluator clock inside the native timed Agent phase, before inference.
  const initial=await client.status();
  if(initial.seed!==job.seed||initial.size!==job.size||initial.fit_seconds!==job.fit_seconds||
     initial.shared_live_seconds!==job.shared_live_seconds||initial.phase!=='fit'||initial.submitted!==0)
    throw Error('invalid_evaluator_status');
  const modules={'simple-agent':'../../../benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/agent.mjs','pi-agent-session':'../../../benchmarks/copy_trading_modeling/pi-agent-session+GPT-6-Luna-Medium/adapter.mjs','codex-sdk':'../../../benchmarks/copy_trading_modeling/codex-sdk+GPT-6-Luna-Medium/adapter.mjs'};
  const {run}=await import(modules[job.harness]);
  const final=await run(job,client,usage,taskBlock,initial,{sessionLog});
  if(!complete(job,final))throw Error('evaluator_incomplete');
  if(final.task_instruction_sha256!==job.task_instruction_sha256)throw Error('invalid_task_instruction');
  logReceipt=sessionLog.close('complete');
  process.stdout.write(JSON.stringify({harness:job.harness,status:'complete',submitted:final.submitted,session_log:logReceipt,
    auth_mode:authMode,usage:usage.summary(),task_instruction_version:job.task_instruction_version,
    task_instruction_sha256:final.task_instruction_sha256,fit_transition:final.fit_transition,
    fit_deadline_steered:final.fit_deadline_steered===true,
    ...(Number.isSafeInteger(final.context_compactions)?{context_compactions:final.context_compactions}:{})})+'\n');
} catch(error) {
  // The native adapter and evaluator supply actual evidence; do not print raw exceptions or prompts.
  const allowed=['mcp_transport_closed','mcp_transport_error','evaluator_status_error','invalid_evaluator_status',
    'invalid_task_instruction','invalid_modeling_inventory','evaluator_size_mismatch','evaluator_incomplete','provider_terminal_failure',
    'provider_catalog_missing','native_pi_oauth_missing','sdk_turn_failed','pi_turn_failed','unexpected_provider_endpoint'];
  const reason=allowed.includes(error?.message)?error.message:'native_harness_error';
  process.stderr.write(JSON.stringify({event:'modeling_native_error',harness:job.harness,reason})+'\n');
  logReceipt=sessionLog?.close('failed');
  process.stdout.write(JSON.stringify({harness:job.harness,status:'failed',reason,session_log:logReceipt??null,
    auth_mode:authMode,usage:usage.summary()})+'\n');
  process.exitCode=1;
} finally {
  if(client)await client.close();
  if(!logReceipt)sessionLog?.close('incomplete');
}
