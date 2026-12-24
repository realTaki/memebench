import assert from 'node:assert/strict';
import {test} from 'node:test';
import {mkdtempSync,readFileSync,rmSync,writeFileSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {makeLauncher,nativeThread} from './launcher.mjs';
import {Codex} from '@openai/codex-sdk';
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
  }finally{rmSync(root,{recursive:true,force:true});}
});

test('pinned real SDK forwards native auth/MCP to codex exec and resumes the same modeling thread',async ()=>{
  const root=mkdtempSync(join(tmpdir(),'codex-native-argv-'));
  try {
    const capture=join(root,'argv.jsonl'), fake=join(root,'codex');
    const home=join(root,'home'), cwd=join(root,'work'), codexHome=join(home,'.codex');
    mkdirSync(codexHome,{recursive:true,mode:0o700});mkdirSync(cwd,{mode:0o700});
    // This executable has no network code, credentials, or real model CLI.
    // It captures what the actual installed SDK passes to codex exec.
    writeFileSync(fake,String.raw`#!/usr/bin/python3
import json, os, sys
sys.stdin.read()
with open(os.environ["ARGV_CAPTURE"], "a") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "codex_home": os.environ.get("CODEX_HOME"),
                        "has_key": "CODEX_API_KEY" in os.environ}) + "\n")
if "resume" not in sys.argv:
    print(json.dumps({"type":"thread.started","thread_id":"fixture-thread"}))
print(json.dumps({"type":"turn.started"}))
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
    nativeThread(CaptureActualSDK,{env,role:'modeling',
      spec:{url:'http://mcp-server:8000/mcp'},
      opts:{workingDirectory:cwd,model:'gpt-6-luna',modelReasoningEffort:'medium',skipGitRepoCheck:true}});
    for(let i=0;i<2;i++){
      let completed=false;
      for await(const e of (await realThread.runStreamed('offline fixture')).events)
        if(e.type==='turn.completed')completed=true;
      assert.ok(completed);
    }
    const rows=readFileSync(capture,'utf8').trim().split('\n').map(JSON.parse);
    assert.equal(rows.length,2);
    for(const row of rows){
      const {argv}=row;
      assert.equal(argv[0],'exec');
      const configs=argv.flatMap((v,i)=>v==='--config'?[argv[i+1]]:[]);
      assert.ok(configs.includes('cli_auth_credentials_store="file"'));
      assert.ok(configs.includes('mcp_servers={modeling={url="http://mcp-server:8000/mcp"}}'));
      assert.ok(configs.includes('model_reasoning_effort="medium"'));
      assert.equal(argv[argv.indexOf('--model')+1],'gpt-6-luna');
      assert.equal(row.codex_home,codexHome);
      assert.equal(row.has_key,false);
      assert.ok(!configs.some(c=>/model_provider|openai_base_url|responses_websockets/.test(c)));
    }
    assert.equal(rows[0].argv.includes('resume'),false);
    assert.equal(rows[1].argv[rows[1].argv.indexOf('resume')+1],'fixture-thread');
  }finally{rmSync(root,{recursive:true,force:true});}
});
