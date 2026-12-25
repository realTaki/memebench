#!/usr/bin/env node
import {models} from '../../../../tasks/_harbor/native-profile.mjs';
import {step5Profile,readStep5Key} from '../../../../tasks/_harbor/step5-provider.mjs';
import {execFileSync} from 'node:child_process';
// MEMEBench's single-case integration; the Codex SDK itself is an upstream dependency.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {existsSync,mkdirSync,mkdtempSync,readFileSync,realpathSync,rmSync} from 'node:fs';
import {tmpdir,homedir} from 'node:os';
import {dirname,join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {randomBytes} from 'node:crypto';
import {createRequire} from 'node:module';
import {orchestrate,harborFaultReceipt} from './orchestrate.mjs';
import {makeLauncher} from './launcher.mjs';
import {selectAuth,publicAuth,safeError,assertSubscription} from './auth.mjs';
import {openLocalTrace} from './local-trace.mjs';
import {createSessionLog} from '../../../../tasks/_harbor/session-log.mjs';
import {createNativeLocalTrace,NATIVE_TRACE_PATH} from '../../../../tasks/copy_trading_zeroshot/agent/native-local-trace.mjs';

const here=dirname(fileURLToPath(import.meta.url)), repo=resolve(here,'../../../..');
function inventory(canonical,binding,signal) {
  return new Promise((ok,fail)=>{
    const p=spawn(canonical.python,['-B',join(here,'mcp_gate.py'),'inventory',canonical.rolesConfig,binding],{
      cwd:repo,env:{HOME:canonical.home,PATH:'/usr/bin:/bin',PYTHONPATH:canonical.pyPath,OPENBLAS_NUM_THREADS:'1',OMP_NUM_THREADS:'1'},
      signal,stdio:['ignore','pipe','inherit']});
    let data='';p.stdout.setEncoding('utf8');p.stdout.on('data',x=>{data+=x;if(data.length>1000000)p.kill();});
    p.on('error',fail);p.on('close',code=>{try{assert.equal(code,0,'MCP preflight failed');ok(JSON.parse(data));}catch(e){fail(e);}});
  });
}
// A metered SDK turn can include several provider requests; its input
// total is an upper bound on any one of those requests, not its actual size.
function summarizeTurns(entries) {
  const requested=entries.filter(x=>x.state==='turn_requested').length;
  const turns=entries.filter(x=>x.state==='turn_metered').map(x=>x.usage);
  const usage={requests:requested,metered_requests:turns.length};
  if(turns.length){
    const sum=k=>turns.reduce((n,t)=>n+t[k],0);
    for(const k of ['input_tokens','cached_input_tokens','output_tokens']) usage[k]=sum(k);
    usage.total_tokens=usage.input_tokens+usage.output_tokens;
    if(requested===turns.length){
      usage.max_input_tokens_per_metered_unit=Math.max(...turns.map(t=>t.input_tokens));
      if(turns.every(t=>Number.isSafeInteger(t.cache_write_input_tokens)&&t.cache_write_input_tokens>=0&&
                       t.cache_write_input_tokens<=t.input_tokens-t.cached_input_tokens))
        usage.cache_write_tokens=sum('cache_write_input_tokens');
      if(turns.every(t=>Number.isSafeInteger(t.reasoning_output_tokens)&&t.reasoning_output_tokens>=0&&
                       t.reasoning_output_tokens<=t.output_tokens))
        usage.reasoning_tokens=sum('reasoning_output_tokens');
    }
  }
  return {usage,timeout:entries.some(x=>x.state==='incomplete'&&x.reason==='case_deadline')};
}

async function main() {
  const job=JSON.parse(readFileSync(0,'utf8'));
  assert.equal(job.harness,'codex-sdk');assert.ok(Object.hasOwn(models,job.model));assert.equal(job.effort,'medium');
  const auth=selectAuth(job.model,process.env);
  assert.equal(auth.mode,job.model==='step-5'?'api-key':'oauth','Wrong native Codex authentication route');
  const authMetadata=publicAuth(auth);
  const rolesConfig=realpathSync(job.mcp_config);
  const specs=JSON.parse(readFileSync(rolesConfig,'utf8')).roles;
  assert.deepEqual(Object.keys(specs).sort(),['coin','timing','wallet']);
  assert.ok(typeof job.task_instruction==='string' && typeof job.task_instruction_sha256==='string',
    'Harbor task instruction and SHA-256 are required');
  const python="/usr/local/bin/python3";
  const binding=execFileSync(python,["-m","tasks._harbor.participant","binding",rolesConfig],{encoding:"utf8"}).trim();
  for(const [role,s] of Object.entries(specs)) {
    assert.equal(s.transport,"streamable-http");assert.equal(s.url,"http://mcp-server:8000/"+role+"/mcp");
  }
  const target = {arm64: 'aarch64', x64: 'x86_64'}[process.arch];
  if (process.platform !== 'linux' || !target)
    throw Error('This benchmark requires a supported native Linux Codex sandbox.');
  const nativePkg = () => createRequire(import.meta.url).resolve(
    '@openai/codex-linux-' + process.arch + '/package.json');
  const bin=realpathSync(process.env.MEMEBENCH_CODEX_BIN ||
    join(dirname(nativePkg()), 'vendor', target + '-unknown-linux-musl', 'bin', 'codex'));
  const {Codex}=await import('@openai/codex-sdk');
  const root=mkdtempSync(join(tmpdir(),'memebench-sdk-'));
  let localTrace,sessionLog,logStatus='failed';
  try{
    if(process.env.MEMEBENCH_HARBOR==='1'){sessionLog=createSessionLog();sessionLog.start(job,job.task_instruction);}
    localTrace=job.local_trace ? openLocalTrace(repo,job) : undefined;
    const work=join(root,'scratch'),home=join(root,'mcp-home');
    mkdirSync(work,{mode:0o700});mkdirSync(home,{mode:0o700});
    const env={PATH:'/usr/local/bin:/usr/bin:/bin',HOME:homedir(),CODEX_HOME:resolve(process.env.CODEX_HOME||join(homedir(),'.codex')),
      ...(process.env.XDG_RUNTIME_DIR?{XDG_RUNTIME_DIR:process.env.XDG_RUNTIME_DIR}:{}),BENCH_CODEX_BIN:bin};
    if(job.model==='step-5'){
      env.STEP5_API_KEY=readStep5Key(step5Profile('copy_trading_zeroshot','codex-sdk'));
    }else assertSubscription(env,root);
    localTrace?.write({event:'authentication',auth:authMetadata,auth_mode:authMetadata.mode});
    const canonical={python,pyPath:repo,rolesConfig,home};
    const journal=join(root,'meter.jsonl');
    const nativeEvents={command_execution:0,file_change:0};
    const budget=Number.isSafeInteger(job.case_timeout_seconds) && job.case_timeout_seconds>0 ? job.case_timeout_seconds : 300;
    const summarize=()=>{
      if(!existsSync(journal))return {usage:undefined,timeout:false};
      const entries=readFileSync(journal,'utf8').trim().split('\n').filter(Boolean).map(JSON.parse);
      return summarizeTurns(entries);
    };
    try{
    const p=await orchestrate({binding,work,taskInstruction:job.task_instruction,taskInstructionSha256:job.task_instruction_sha256,socket:join(root,'delegate.sock'),receiptJournal:journal,
      row:{sample_id:randomBytes(16).toString('hex')},treatment:{model:job.model,effort:job.effort},
      // Harbor enforces the whole-case timeout, including setup and cleanup.
      // Do not shorten the model's window to reserve time for writing usage.
      deadlineMs:budget*1000,
      preflight:signal=>inventory(canonical,binding,signal),canonical,trace:localTrace?.write,nativeTrace:createNativeLocalTrace(NATIVE_TRACE_PATH),sessionLog,caseTimeoutSeconds:budget,
      onNative:(_role,type)=>{if(Object.hasOwn(nativeEvents,type))nativeEvents[type]++;},
      launchRole:(role,spec,opts,signal)=>makeLauncher(Codex,{env})(role,spec,opts)});
    // The bound task's Boolean is sealed by the participant as a follow/skip decision.
    localTrace?.write({event:'decision',status:'answered',follow:p.prediction});
    logStatus='answered';
    process.stdout.write(JSON.stringify({follow:p.prediction,usage:summarize().usage,auth:authMetadata,auth_mode:authMetadata.mode,native_events:nativeEvents,...(p.task_instruction_sha256?{task_instruction_sha256:p.task_instruction_sha256}:{})})+'\n');
    }catch(e){
      const terminal=summarize();logStatus=terminal.timeout?'timeout':'failed';
      localTrace?.write({event:'decision',status:terminal.timeout?'timeout':'error',follow:terminal.timeout?false:null});
      if(!terminal.timeout){
        // Keep structural fault and usage from the actual native attempt.
        process.stdout.write(JSON.stringify(harborFaultReceipt(e,terminal.usage,authMetadata))+'\n');return;
      }
      process.stdout.write(JSON.stringify({status:'timeout',follow:false,usage:terminal.usage,auth:authMetadata,auth_mode:authMetadata.mode})+'\n');
    }
  }finally{sessionLog?.close(logStatus);localTrace?.close();rmSync(root,{recursive:true,force:true});}
}
main().catch(e=>{console.error('Codex SDK adapter stopped:',safeError(e,process.env));process.exitCode=1;});
