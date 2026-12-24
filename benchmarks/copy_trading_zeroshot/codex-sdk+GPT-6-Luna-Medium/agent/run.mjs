#!/usr/bin/env node
import {execFileSync} from 'node:child_process';
// MEMEBench's single-case integration; the Codex SDK itself is an upstream dependency.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {existsSync,mkdirSync,mkdtempSync,readFileSync,realpathSync,rmSync,writeFileSync} from 'node:fs';
import {tmpdir,homedir} from 'node:os';
import {dirname,isAbsolute,join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {randomBytes} from 'node:crypto';
import {createRequire} from 'node:module';
import {orchestrate,harborFaultReceipt} from './orchestrate.mjs';
import {completionContext,sealCompletion} from './completion-receipt.mjs';
import {makeLauncher} from './launcher.mjs';
import {selectAuth,applyApiAuth,publicAuth,safeError,assertSubscription} from './auth.mjs';
import {step5Base} from '../../../../tasks/copy_trading_zeroshot/providers/step5/provider.mjs';
import {openLocalTrace} from './local-trace.mjs';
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
  assert.equal(job.harness,'codex-sdk');assert.ok(['gpt-6-luna','gpt-6.1-terra','gpt-6.2-sol','gpt-6.3-astra','step-5'].includes(job.model));assert.equal(job.effort,'medium');
  const auth=selectAuth(job.model,process.env);
  if(job.model==='gpt-6.1-terra')assert.equal(auth.mode,'oauth','Terra requires Codex OAuth');
  const authMetadata=publicAuth(auth);
  const rolesConfig=realpathSync(job.mcp_config);
  const specs=JSON.parse(readFileSync(rolesConfig,'utf8')).roles;
  assert.deepEqual(Object.keys(specs).sort(),['coin','timing','wallet']);
  const flag=(args,name)=>{const i=args.indexOf(name);assert.ok(i>=0&&args[i+1]);return args[i+1];};
  const optionalDataset=(args)=>{
    const i=args.indexOf('--task-dataset');
    if(i<0)return null;
    return realpathSync(flag(args,'--task-dataset'));
  };
  const harbor=process.env.MEMEBENCH_HARBOR==="1";
  const python=harbor?"/usr/local/bin/python3":specs.coin.command;
  const binding=harbor?execFileSync(python,["-m","tasks._harbor.participant","binding",rolesConfig],{encoding:"utf8"}).trim():flag(specs.coin.args,'--run-binding');
  const dataset=harbor?"/input/shared":realpathSync(flag(specs.coin.args,'--dataset'));assert.ok(isAbsolute(python));
  const taskDataset=harbor?null:optionalDataset(specs.coin.args);
  for(const [role,s] of Object.entries(specs)) {
    if(harbor){assert.equal(s.transport,"streamable-http");assert.equal(s.url,"http://mcp-server:8000/"+role+"/mcp");continue}
    assert.equal(s.transport,'stdio');assert.equal(s.command,python);
    assert.equal(flag(s.args,'--role'),role);assert.equal(flag(s.args,'--run-binding'),binding);
    assert.equal(realpathSync(flag(s.args,'--dataset')),dataset);
    assert.equal(optionalDataset(s.args),taskDataset);
  }
  const target = {arm64: 'aarch64', x64: 'x86_64'}[process.arch];
  if (process.platform !== 'linux' || !target)
    throw Error('This benchmark requires a supported native Linux Codex sandbox.');
  const nativePkg = () => createRequire(import.meta.url).resolve(
    '@openai/codex-linux-' + process.arch + '/package.json');
  const bin=job.model==='gpt-6.3-astra'
    ? (await import('../../codex-sdk+GPT-6.3-Astra-Medium/cli.mjs')).astraCli()
    : realpathSync(process.env.MEMEBENCH_CODEX_BIN ||
    join(dirname(nativePkg()), 'vendor', target + '-unknown-linux-musl', 'bin', 'codex'));
  const {Codex}=await import('@openai/codex-sdk');
  const completion=completionContext(job,tmpdir());
  const root=mkdtempSync(join(tmpdir(),'memebench-sdk-'));
  let localTrace;
  try{
    localTrace=job.local_trace ? openLocalTrace(repo,job) : undefined;
    const work=join(root,'scratch'),home=join(root,'mcp-home');
    mkdirSync(work,{mode:0o700});mkdirSync(home,{mode:0o700});
    const env={PATH:'/usr/bin:/bin',HOME:homedir(),...(harbor?{MEMEBENCH_HARBOR:'1'}:{}),CODEX_HOME:resolve(process.env.CODEX_HOME||join(homedir(),'.codex')),
      ...(process.env.XDG_RUNTIME_DIR?{XDG_RUNTIME_DIR:process.env.XDG_RUNTIME_DIR}:{}),BENCH_CODEX_BIN:bin};
    const step5=job.model==='step-5';
    const provider=step5?{base_url:step5Base(),name:'MEMEBench Step 5',env_key:'STEP5_API_KEY',wire_api:'responses',request_max_retries:0,stream_max_retries:0}
      :harbor?{base_url:'http://mcp-server:8000/backend-api/codex',name:'MEMEBench subscription transport',env_key:'MEMEBENCH_LOCAL_RELAY',wire_api:'responses'}:null;
    if(harbor && auth.mode==='oauth'){
      env.CODEX_HOME=join(root,'outer-codex-home');
      mkdirSync(env.CODEX_HOME,{mode:0o700});
      env.MEMEBENCH_LOCAL_RELAY='memebench-container-relay';
    }
    if(step5){ env.CODEX_HOME=join(root,'codex-home');mkdirSync(env.CODEX_HOME,{mode:0o700});env.STEP5_API_KEY=process.env.STEP5_API_KEY; }
    applyApiAuth(auth,env,root,process.env);
    if(auth.mode==='oauth' && !harbor)assertSubscription(env,root);
    localTrace?.write({event:'authentication',auth:authMetadata,auth_mode:authMetadata.mode});
    const canonical={python,pyPath:repo,rolesConfig,home,...(completion?{caseDeadlineNs:completion.deadline_ns}:{})};
    const nestedDataset=join(dataset,'datasets');
    const dataRoot=existsSync(nestedDataset)?realpathSync(nestedDataset):dataset;
    // Mounting the npm binary can make ancestor directory entries visible.
    // Probe the actual task, data, and credential paths, not those ancestors.
    const privateProbe=join(root,'private-probe');
    writeFileSync(privateProbe,'evaluator-only', {mode: 0o600, flag: 'wx'});
    const hidden=[join(repo,'README.md'),join(repo,'tasks'),dataRoot,...(taskDataset?[taskDataset]:[]),rolesConfig,privateProbe,
      join(env.CODEX_HOME,'auth.json'),join(env.CODEX_HOME,'config.toml'),join(env.HOME,'.ssh'),
      ...(step5?[join(repo,'.env.step5'),join(dataset,'.env.step5')]:[])];
    if(localTrace)hidden.push(localTrace.path);
    if(completion)hidden.push(completion.path);
    const journal=join(root,'meter.jsonl');
    const nativeEvents={command_execution:0,file_change:0};
    const budget=Number.isSafeInteger(job.case_timeout_seconds) && job.case_timeout_seconds>0 ? job.case_timeout_seconds : 300;
    const summarize=()=>{
      if(!existsSync(journal))return {usage:undefined,timeout:false};
      const entries=readFileSync(journal,'utf8').trim().split('\n').filter(Boolean).map(JSON.parse);
      return summarizeTurns(entries);
    };
    try{
    const p=await orchestrate({binding,work,socket:join(root,'delegate.sock'),receiptJournal:journal,
      row:{sample_id:randomBytes(16).toString('hex')},treatment:{model:job.model,effort:job.effort},
      // launch.py enforces the whole-case timeout, including setup and cleanup.
      // Do not shorten the model's window to reserve time for writing usage.
      deadlineMs:budget*1000,caseDeadlineNs:completion?.deadline_ns,
      onParentCompleted:(result,completedNs)=>sealCompletion(completion,completedNs,{follow:result.prediction,usage:summarize().usage,auth:authMetadata,auth_mode:authMetadata.mode}),
      preflight:signal=>inventory(canonical,binding,signal),canonical,trace:localTrace?.write,nativeTrace:createNativeLocalTrace(harbor?NATIVE_TRACE_PATH:null),caseTimeoutSeconds:budget,
      onNative:(_role,type)=>{if(Object.hasOwn(nativeEvents,type))nativeEvents[type]++;},
      launchRole:(role,spec,opts,signal)=>makeLauncher(Codex,{env,hidden,signal,root,provider,authMode:auth.mode})(role,spec,opts)});
    // Legacy binary comparator: predict positive source cash flow => paper follow.
    localTrace?.write({event:'decision',status:'answered',follow:p.prediction});
    process.stdout.write(JSON.stringify({follow:p.prediction,usage:summarize().usage,auth:authMetadata,auth_mode:authMetadata.mode,native_events:nativeEvents})+'\n');
    }catch(e){
      const terminal=summarize();
      localTrace?.write({event:'decision',status:terminal.timeout?'timeout':'error',follow:terminal.timeout?false:null});
      if(!terminal.timeout){
        if(harbor){
          // Preserve exact structural fault and metered usage even when the SDK
          // did not return a decision. The native attempt is not rerun here.
          process.stdout.write(JSON.stringify(harborFaultReceipt(e,terminal.usage,authMetadata))+'\n');return;
        }
        if(['invalid_final_output','missing_specialist_analysis'].includes(e.code)){
          process.stdout.write(JSON.stringify({status:'error',follow:null,reason:e.code,
            usage:terminal.usage,auth:authMetadata,auth_mode:authMetadata.mode})+'\n');return;
        }
        if(!step5)throw e;
        console.error('Codex SDK Step 5 case stopped: '+e.message);
        process.stdout.write(JSON.stringify({status:'error',follow:null,usage:terminal.usage,auth:authMetadata,auth_mode:authMetadata.mode})+'\n');return;
      }
      process.stdout.write(JSON.stringify({status:'timeout',follow:false,usage:terminal.usage,auth:authMetadata,auth_mode:authMetadata.mode})+'\n');
    }
  }finally{localTrace?.close();rmSync(root,{recursive:true,force:true});}
}
main().catch(e=>{console.error('Codex SDK adapter stopped:',safeError(e,process.env));process.exitCode=1;});
