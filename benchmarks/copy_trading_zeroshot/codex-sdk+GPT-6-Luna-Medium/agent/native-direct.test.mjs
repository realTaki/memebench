import assert from 'node:assert/strict';
import {test} from 'node:test';
import {mkdtempSync,readFileSync,rmSync,writeFileSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {makeLauncher,nativeThread} from './launcher.mjs';
import {selectAuth,publicAuth} from './auth.mjs';
import {createHash} from 'node:crypto';
import {registerHooks} from 'node:module';
import {Codex} from '@openai/codex-sdk';
import {createSessionLog} from '../../../../tasks/_harbor/session-log.mjs';
import {nativeMeter} from './native-meter.mjs';

test('Harbor initializes native SDK with native auth and only the benchmark MCP binding',async ()=>{
  let options,threadOptions;
  const native={runStreamed(){throw Error('network not called by this test');}};
  class SDK {
    constructor(o){options=o;}
    startThread(o){threadOptions=o;return native;}
  }
  const env={HOME:'/home/agent',CODEX_HOME:'/home/agent/.codex',PATH:'/usr/local/bin:/usr/bin:/bin',
    BENCH_CODEX_BIN:'/opt/codex/bin/codex',MEMEBENCH_HARBOR:'1'};
  const launch=makeLauncher(SDK,{env,hidden:[],root:'/work'});
  const spec={url:'http://mcp-server:8000/coin/mcp'};
  const opts={workingDirectory:'/work/case',model:'gpt-6-luna',modelReasoningEffort:'medium',skipGitRepoCheck:true};
  const thread=await launch('coin',spec,opts);
  assert.equal(typeof thread.runStreamed,'function');
  assert.equal(options.codexPathOverride,env.BENCH_CODEX_BIN);
  assert.equal(options.env.CODEX_HOME,'/home/agent/.codex');
  assert.equal(options.apiKey,undefined);
  assert.equal(options.baseUrl,undefined);
  const serialized=JSON.stringify(options);
  assert.ok(serialized.includes('cli_auth_credentials_store'));
  assert.ok(serialized.includes(spec.url));
  assert.ok(!/MEMEBENCH_LOCAL_RELAY|model_provider|backend-api|disable_compaction|responses_websockets/.test(serialized));
  assert.equal(threadOptions.model,'gpt-6-luna');
  assert.equal(threadOptions.modelReasoningEffort,'medium');
  assert.equal(threadOptions.webSearchMode,'disabled');
});

test('SDK turn accounting retains aggregate usage without inventing HTTP or returned model',async ()=>{
  const root=mkdtempSync(join(tmpdir(),'codex-native-meter-'));
  const path=join(root,'meter.jsonl');
  try{
    let attempt=0;
    const thread=nativeMeter({async runStreamed(){
      const n=attempt++;
      return {events:(async function*(){
        if(n===0)yield {type:'turn.completed',usage:{input_tokens:17,cached_input_tokens:9,
          cache_write_input_tokens:4,output_tokens:3,reasoning_output_tokens:1}};
        if(n===1)yield {type:'turn.failed',error:{message:'private error body'}};
      })()};
    }},{model:'gpt-6-luna',role:'modeling',path});
    for(let i=0;i<3;i++)for await(const e of (await thread.runStreamed('offline fixture')).events){}
    const rows=readFileSync(path,'utf8').split('\n').filter(Boolean).map(JSON.parse);
    assert.deepEqual(rows.map(r=>r.event),['native.turn.requested','native.turn.completed',
      'native.turn.requested','native.turn.failed','native.turn.requested']);
    assert.ok(rows.every(r=>r.source==='codex-sdk-turn'&&r.requested_model==='gpt-6-luna'&&!('model' in r)&&!('status' in r)));
    assert.equal(rows[0].request,rows[1].request);
    assert.equal(rows[2].request,rows[3].request);
    assert.equal(new Set(rows.map(x=>x.request)).size,3);
    assert.deepEqual(rows[1].usage,{input_tokens:17,cached_input_tokens:9,output_tokens:3,
      cache_write_input_tokens:4,reasoning_output_tokens:1});
    assert.ok(!readFileSync(path,'utf8').includes('private error body'));
    assert.equal(rows[1].web_search_observed,false);
    assert.equal(rows[3].web_search_observed,null);
  }finally{rmSync(root,{recursive:true,force:true});}
});

test('native web search event observation logs only the item type, no query/result',async ()=>{
  const root=mkdtempSync(join(tmpdir(),'codex-web-search-meter-'));
  const path=join(root,'meter.jsonl');
  try{
    const thread=nativeMeter({async runStreamed(){return {events:(async function*(){
      const item={type:'web_search',id:'fixture',query:'PRIVATE_TEST_SEARCH_QUERY',result:'PRIVATE_TEST_SEARCH_RESULT'};
      yield {type:'item.started',item};yield {type:'item.updated',item};yield {type:'item.completed',item};
      yield {type:'turn.completed',usage:{input_tokens:10,cached_input_tokens:3,output_tokens:2}};
    })()};}},{model:'gpt-6-luna',role:'modeling',webSearchMode:'disabled',path});
    for await(const _ of (await thread.runStreamed('offline fixture')).events){}
    const raw=readFileSync(path,'utf8'),rows=raw.trim().split('\n').map(JSON.parse);
    assert.deepEqual(rows.map(r=>r.event),['native.turn.requested','native.web_search.observed','native.turn.completed']);
    assert.ok(rows.every(r=>r.web_search_mode==='disabled'));
    assert.equal(rows[1].item_event,'item.started');assert.equal(rows[1].web_search_observed,true);
    assert.equal(rows[2].web_search_observed,true);assert.ok(!raw.includes('PRIVATE_TEST_SEARCH_QUERY')&&!raw.includes('PRIVATE_TEST_SEARCH_RESULT'));
  }finally{rmSync(root,{recursive:true,force:true});}
});

test('pinned real SDK forwards native auth/MCP/web-search disable for both task variants to codex exec and resumes the same modeling thread',async ()=>{
  const root=mkdtempSync(join(tmpdir(),'codex-native-argv-'));
  try {
    const capture=join(root,'argv.jsonl'), fake=join(root,'codex');
    const home=join(root,'home'), cwd=join(root,'work'), codexHome=join(home,'.codex');
    mkdirSync(codexHome,{recursive:true,mode:0o700});mkdirSync(cwd,{mode:0o700});
    // This executable has no network code, credentials, or real model CLI.
    // It captures what the actual installed SDK passes to codex exec.
    writeFileSync(fake,String.raw`#!/usr/bin/python3
import json, os, sys
prompt=sys.stdin.read()
with open(os.environ["ARGV_CAPTURE"], "a") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "codex_home": os.environ.get("CODEX_HOME"),
                        "has_key": "CODEX_API_KEY" in os.environ,
                        "has_step5_key": os.environ.get("STEP5_API_KEY") == "synthetic-fixture-not-an-account",
                        "prompt": prompt}) + "\n")
if "resume" not in sys.argv:
    print(json.dumps({"type":"thread.started","thread_id":"fixture-thread"}))
print(json.dumps({"type":"turn.started"}))
print(json.dumps({"type":"item.completed","item":{"id":"r","type":"reasoning","text":"PRIVATE_REASONING_FIXTURE"}}))
print(json.dumps({"type":"item.completed","item":{"id":"m","type":"agent_message","text":"Visible actual CLI fixture"}}))
print(json.dumps({"type":"item.started","item":{"id":"cmd","type":"command_execution","command":"printf hello","aggregated_output":"","status":"in_progress"}}))
print(json.dumps({"type":"item.completed","item":{"id":"cmd","type":"command_execution","command":"printf hello","aggregated_output":"hello","exit_code":0,"status":"completed"}}))
print(json.dumps({"type":"turn.completed","usage":{"input_tokens":2,"cached_input_tokens":0,
                   "output_tokens":1,"reasoning_output_tokens":0}}))
`,{mode:0o700});
    let realThread;
    // Observe the very same nativeThread constructor and startThread arguments.
    // Exercise the returned SDK thread directly, avoiding the production meter
    // path; the nativeMeter wrapper is independently covered above.
    class CaptureActualSDK {
      constructor(options){this.sdk=new Codex(options);}
      startThread(options){realThread=this.sdk.startThread(options);return realThread;}
    }
    const env={HOME:home,CODEX_HOME:codexHome,PATH:'/usr/bin:/bin',BENCH_CODEX_BIN:fake,
      ARGV_CAPTURE:capture,MEMEBENCH_HARBOR:'1'};
    const sessionPath=join(root,'session.jsonl');writeFileSync(sessionPath,'',{mode:0o600});
    const sessionLog=createSessionLog(sessionPath,root);sessionLog.start({harness:'codex-sdk',model:'gpt-6-luna',effort:'medium'},'offline fixture');
    for(const role of ['parent','coin','modeling']){
      nativeThread(CaptureActualSDK,{env,role,
        spec:{url:'http://mcp-server:8000/'+(role==='modeling'?'mcp':role+'/mcp')},
        opts:{workingDirectory:cwd,model:'gpt-6-luna',modelReasoningEffort:'medium',skipGitRepoCheck:true}});
      for(let i=0;i<(role==='modeling'?2:1);i++){
        let completed=false;
        for await(const e of (await realThread.runStreamed('offline fixture')).events){
          sessionLog.sdk(e,role);if(e.type==='turn.completed')completed=true;
        }
        assert.ok(completed);
      }
    }
    assert(sessionLog.close('complete').complete);
    const sessionRaw=readFileSync(sessionPath,'utf8'),seen=sessionRaw.trim().split('\n').map(JSON.parse);
    assert(!sessionRaw.includes('PRIVATE_REASONING_FIXTURE'));
    assert.equal(seen.filter(e=>e.event==='assistant_message'&&e.content[0].text==='Visible actual CLI fixture').length,4);
    assert.equal(seen.filter(e=>e.event==='tool_result'&&e.result.text==='hello').length,4);
    assert(seen.every((e,i)=>e.seq===i+1));
    const rows=readFileSync(capture,'utf8').trim().split('\n').map(JSON.parse);
    assert.equal(rows.length,4);
    const expectedMcp=['mcp_servers={specialists={url="http://mcp-server:8000/parent/mcp"}}',
      'mcp_servers={coin={url="http://mcp-server:8000/coin/mcp"}}',
      'mcp_servers={modeling={url="http://mcp-server:8000/mcp"}}',
      'mcp_servers={modeling={url="http://mcp-server:8000/mcp"}}'];
    for(const [i,row] of rows.entries()){
      const {argv}=row;
      assert.equal(argv[0],'exec');
      const configs=argv.flatMap((v,i)=>v==='--config'?[argv[i+1]]:[]);
      assert.ok(configs.includes('cli_auth_credentials_store="file"'));
      assert.ok(configs.includes(expectedMcp[i]));
      assert.deepEqual(configs.filter(c=>c.startsWith('web_search=')),['web_search="disabled"']);
      assert.ok(configs.includes('model_reasoning_effort="medium"'));
      assert.equal(argv[argv.indexOf('--model')+1],'gpt-6-luna');
      assert.equal(row.codex_home,codexHome);
      assert.equal(row.has_key,false);
      assert.ok(!configs.some(c=>/model_provider|openai_base_url|responses_websockets/.test(c)));
    }
    assert.ok(rows.slice(0,3).every(row=>!row.argv.includes('resume')));
    assert.equal(rows[3].argv[rows[3].argv.indexOf('resume')+1],'fixture-thread');
    for(const model of ['gpt-6.1-terra','gpt-6.2-sol','gpt-6.3-astra']){
      for(const role of ['parent','modeling']){
        nativeThread(CaptureActualSDK,{env,role,
          spec:{url:'http://mcp-server:8000/'+(role==='modeling'?'mcp':'parent/mcp')},
          opts:{workingDirectory:cwd,model,modelReasoningEffort:'medium',skipGitRepoCheck:true}});
        for await(const _ of (await realThread.runStreamed('offline fixture')).events){}
        const argv=JSON.parse(readFileSync(capture,'utf8').trim().split('\n').at(-1)).argv;
        assert.equal(argv[argv.indexOf('--model')+1],model);
        const configs=argv.flatMap((v,i)=>v==='--config'?[argv[i+1]]:[]);
        assert.ok(configs.includes('model_reasoning_effort="medium"'));
        assert.deepEqual(configs.filter(c=>c.startsWith('web_search=')),['web_search="disabled"']);
        assert.ok(!configs.some(c=>/model_provider|openai_base_url|responses_websockets/.test(c)));
      }
    }
    // The Step-5 route uses the same actual SDK and native CLI config API,
    // neither OpenAI's SDK apiKey/baseURL fallback nor a local relay.
    // The fake process has no network and receives only a synthetic key.
    const stepEnv={...env,STEP5_API_KEY:'synthetic-fixture-not-an-account'};
    assert.deepEqual(publicAuth(selectAuth('step-5',{MEMEBENCH_CODEX_AUTH:'oauth'})),
      {mode:'api_key',provider:'stepfun:external-responses'});
    for(const role of ['parent','coin','modeling']){
      const task=role==='modeling'?'copy_trading_modeling':'copy_trading_zeroshot';
      const instruction=readFileSync(new URL('../../../../tasks/'+task+'/harbor/instruction.md',import.meta.url),'utf8')
        .replaceAll('{{SEED}}','42').replaceAll('{{SIZE}}','200')
        .replaceAll('{{FIT_SECONDS}}','1800').replaceAll('{{LIVE_SECONDS}}','6000');
      const opts={workingDirectory:cwd,model:'step-5',modelReasoningEffort:'medium',skipGitRepoCheck:true};
      const spec={url:'http://mcp-server:8000/'+(role==='modeling'?'mcp':role+'/mcp')};
      assert.throws(()=>nativeThread(CaptureActualSDK,{env,role,spec,opts}),/step5_runtime_key_missing/);
      nativeThread(CaptureActualSDK,{env:stepEnv,role,spec,opts});
      const prompts=role==='modeling'?[instruction,'Fixture live turn']: [instruction];
      for(const [i,prompt] of prompts.entries()){
        for await(const _ of (await realThread.runStreamed(prompt)).events){}
        const row=JSON.parse(readFileSync(capture,'utf8').trim().split('\n').at(-1));
        const {argv}=row;
        const configs=argv.flatMap((v,j)=>v==='--config'?[argv[j+1]]:[]);
        assert.equal(argv[argv.indexOf('--model')+1],'step-5');
        assert.ok(configs.includes('model_provider="memebench_step5"'));
        assert.ok(configs.includes('model_providers.memebench_step5={name="MEMEBench Step 5",base_url="https://co.air-outer.com/v1",env_key="STEP5_API_KEY",wire_api="responses"}'));
        assert.ok(configs.includes('model_context_window=256000'));
        assert.ok(configs.includes('shell_environment_policy.exclude=["STEP5_API_KEY"]'));
        assert.ok(configs.includes('model_reasoning_effort="medium"'));
        assert.deepEqual(configs.filter(c=>c.startsWith('web_search=')),['web_search="disabled"']);
        assert.equal(row.has_key,false);assert.equal(row.has_step5_key,true);
        assert.ok(!JSON.stringify(argv).includes(stepEnv.STEP5_API_KEY));
        assert.equal(createHash('sha256').update(row.prompt).digest('hex'),createHash('sha256').update(prompt).digest('hex'));
        assert.equal(argv.includes('resume'),i>0);
        if(i>0)assert.equal(argv[argv.indexOf('resume')+1],'fixture-thread');
      }
    }
  }finally{rmSync(root,{recursive:true,force:true});}
});

test('Step-5 native SDK meter records configured route without inventing provider-returned model',async ()=>{
  const root=mkdtempSync(join(tmpdir(),'codex-step5-meter-'));
  try {
    const path=join(root,'meter.jsonl');
    const thread=nativeMeter({async runStreamed(){return {events:(async function*(){
      yield {type:'turn.completed',usage:{input_tokens:4,cached_input_tokens:1,output_tokens:2}};
    })()};}},{model:'step-5',role:'modeling',configuredProvider:'stepfun:external-responses',path});
    for await(const _ of (await thread.runStreamed('offline fixture')).events){}
    const rows=readFileSync(path,'utf8').trim().split('\n').map(JSON.parse);
    assert.deepEqual(rows.map(r=>r.event),['native.turn.requested','native.turn.completed']);
    assert.ok(rows.every(r=>r.requested_model==='step-5'&&r.configured_provider==='stepfun:external-responses'&&!('model' in r)&&!('returned_model' in r)));
  } finally {rmSync(root,{recursive:true,force:true});}
});


test('actual Modeling adapter loads only its synthetic runtime file and hands the exact prompt into one native Step-5 session',async ()=>{
  const root=mkdtempSync(join(tmpdir(),'codex-modeling-step5-'));
  const home=join(root,'home'),capture=join(root,'capture.jsonl'),fake=join(root,'codex');
  const saved=Object.fromEntries(['HOME','CODEX_HOME','MEMEBENCH_CODEX_BIN','STEP5_API_KEY'].map(k=>[k,process.env[k]]));
  const authFile=join(home,'.config/memebench/step5.json');
  const key='synthetic-fixture-not-an-account';
  // Do not consult any actual account home. Test runtime is a disposable
  // fixture directory and the CLI can only emit its synthetic protocol.
  mkdirSync(join(home,'.config/memebench'),{recursive:true,mode:0o700});
  mkdirSync(join(home,'.codex'),{mode:0o700});
  writeFileSync(authFile,JSON.stringify({api_key:key}),{mode:0o600});
  writeFileSync(fake,String.raw`#!/usr/bin/python3
import json, os, sys
with open(${JSON.stringify(capture)}, "a") as f:
    f.write(json.dumps({"prompt":sys.stdin.read(),"argv":sys.argv[1:],
      "key_matched":os.environ.get("STEP5_API_KEY")=="synthetic-fixture-not-an-account"})+"\n")
if "resume" not in sys.argv:
    print(json.dumps({"type":"thread.started","thread_id":"native-modeling-fixture"}))
print(json.dumps({"type":"turn.started"}))
print(json.dumps({"type":"turn.completed","usage":{"input_tokens":3,"cached_input_tokens":1,"output_tokens":2}}))
`,{mode:0o700});
  const receiptPath=join(root,'meter.jsonl');
  const bridge='__codexStep5ModelingFixture';
  globalThis[bridge]={Codex,launch(config,opts){
    const actual=new Codex(config).startThread(opts);
    return nativeMeter(actual,{model:opts.model,role:'modeling',configuredProvider:'stepfun:external-responses',path:receiptPath});
  }};
  const data=s=>({url:'data:text/javascript,'+encodeURIComponent(s),shortCircuit:true});
  // Adapter itself, auth selection and runtime key read use real source.
  // Route its SDK dependency to the same actual pinned package already
  // installed in this test's ZeroShot directory. Redirect meter output to
  // fixture storage; no production session/log or local provider is touched.
  const hook=registerHooks({resolve(spec,ctx,next){
    if(ctx.parentURL?.includes('/copy_trading_modeling/codex-sdk+GPT-6-Luna-Medium/adapter.mjs')){
      if(spec==='@openai/codex-sdk')return data(`export const Codex=globalThis.${bridge}.Codex`);
      if(spec.endsWith('/agent/launcher.mjs'))return data(`export function nativeThread(Codex,{env,role,spec,opts}){
        if(role!=='modeling'||spec.url!=='http://mcp-server:8000/mcp')throw Error('invalid fixture MCP');
        return globalThis.${bridge}.launch({codexPathOverride:env.BENCH_CODEX_BIN,env},opts)
      }`);
    }
    return next(spec,ctx);
  }});
  try{
    Object.assign(process.env,{HOME:home,CODEX_HOME:join(home,'.codex'),MEMEBENCH_CODEX_BIN:fake,STEP5_API_KEY:'wrong-ambient-fixture'});
    const {run}=await import('../../../copy_trading_modeling/codex-sdk+GPT-6-Luna-Medium/adapter.mjs');
    const {meter}=await import('../../../../tasks/copy_trading_modeling/agent/common.mjs');
    const prompt=readFileSync(new URL('../../../../tasks/copy_trading_modeling/harbor/instruction.md',import.meta.url),'utf8')
      .replaceAll('{{SEED}}','42').replaceAll('{{SIZE}}','200')
      .replaceAll('{{FIT_SECONDS}}','1800').replaceAll('{{LIVE_SECONDS}}','6000');
    const hash=createHash('sha256').update(prompt).digest('hex');
    const job={model:'step-5',effort:'medium',size:200,task_instruction_sha256:hash,mcp_url:'http://mcp-server:8000/mcp'};
    let calls=0;
    const client={async status(){return ++calls===1?{phase:'live',size:200,submitted:1}:{phase:'complete',size:200,submitted:200}}};
    const result=await run(job,client,meter(),prompt,{phase:'live',size:200,submitted:0});
    assert.equal(result.task_instruction_sha256,hash);
    assert.equal(result.submitted,200);
    const rows=readFileSync(capture,'utf8').trim().split('\n').map(JSON.parse);
    assert.equal(rows.length,2);
    assert.equal(rows[0].prompt,prompt);
    assert.ok(rows[1].prompt.includes('submitted=1/200'));
    assert.ok(rows.every(row=>row.key_matched&&row.argv[row.argv.indexOf('--model')+1]==='step-5'));
    assert.equal(rows[1].argv[rows[1].argv.indexOf('resume')+1],'native-modeling-fixture');
    assert.ok(!readFileSync(receiptPath,'utf8').includes(key));
  }finally{
    hook.deregister();delete globalThis[bridge];
    for(const [k,v] of Object.entries(saved)){if(v===undefined)delete process.env[k];else process.env[k]=v;}
    rmSync(root,{recursive:true,force:true});
  }
});
