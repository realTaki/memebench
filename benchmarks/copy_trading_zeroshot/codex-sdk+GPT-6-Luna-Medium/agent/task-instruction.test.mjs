// Offline integration: actual installed Codex SDK launches a non-network fake
// CLI and the production coordinator delivers its first prompt verbatim.
import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {Codex} from '@openai/codex-sdk';
import {orchestrate,parentPrompt} from './orchestrate.mjs';
import {toolsByRole} from './adapter.mjs';
import {nativeThread} from './launcher.mjs';

const sha=text=>createHash('sha256').update(text,'utf8').digest('hex');
const source=readFileSync(new URL('../../../../tasks/copy_trading_zeroshot/harbor/instruction.md',import.meta.url),'utf8');
const observation='\nObservation: {"fixture":true}';
const inventory={binding:'fixture-binding',max_page_bytes:4096,parent_policy:'LEGACY POLICY MUST NOT APPEAR',
  parent_observation:observation,roles:Object.fromEntries(Object.entries(toolsByRole).map(([role,names])=>
    [role,{system:'fixture system',user:observation,tools:names.map(name=>({name}))}]))};

test('actual SDK receives exact canonical instruction and mutation on first turn',async ()=>{
  const root=mkdtempSync(join(tmpdir(),'codex-parent-prompt-'));
  try{
    const fake=join(root,'codex');
    writeFileSync(fake,String.raw`#!/usr/bin/python3
import json, os, sys
with open(os.environ["CAPTURE_PROMPT"],"wb") as f:
    f.write(sys.stdin.buffer.read())
print(json.dumps({"type":"thread.started","thread_id":"fixture-thread"}))
print(json.dumps({"type":"turn.started"}))
print(json.dumps({"type":"item.completed","item":{"id":"item_1","type":"agent_message","text":"{\"prediction\":true}"}}))
print(json.dumps({"type":"turn.completed","usage":{"input_tokens":8,"cached_input_tokens":0,"output_tokens":3,"reasoning_output_tokens":0}}))
`,{mode:0o700});
    for(const model of ['gpt-6-luna','step-5']){
    const actual=[];
    for(const [i,instruction] of [source,source+'\nHarmless fixture mutation.\n'].entries()){
      const work=join(root,model+'-work'+i);mkdirSync(work,{mode:0o700});
      const capture=join(root,model+'-capture'+i);
      const env={HOME:root,CODEX_HOME:root,PATH:'/usr/bin:/bin',CAPTURE_PROMPT:capture,BENCH_CODEX_BIN:fake,
        ...(model==='step-5'?{STEP5_API_KEY:'synthetic-fixture-not-an-account'}:{})};
      const result=await orchestrate({inventory,binding:inventory.binding,work,socket:join(root,model+'-mcp'+i+'.sock'),
        receiptJournal:join(root,model+'-receipt'+i+'.jsonl'),row:{sample_id:'0'.repeat(32)},
        treatment:{model,effort:'medium'},deadlineMs:10000,caseTimeoutSeconds:300,
        taskInstruction:instruction,taskInstructionSha256:sha(instruction),
        canonical:{python:'/usr/bin/python3',pyPath:root,home:root,rolesConfig:join(root,'roles.json')},
        launchRole(role,spec,opts){
          assert.equal(role,'parent');
          // Exercise actual production launcher config and real installed SDK;
          // bypass its independent telemetry writer for this prompt-only fixture.
          let thread;
          class CaptureSDK {constructor(config){this.sdk=new Codex(config);} startThread(options){return thread=this.sdk.startThread(options);}}
          nativeThread(CaptureSDK,{env,role,spec,opts});return thread;
        }});
      assert.equal(result.prediction,true);
      const prompt=readFileSync(capture,'utf8');
      assert.equal(prompt,instruction+observation);
      assert.equal(sha(prompt.slice(0,instruction.length)),sha(instruction));
      assert.ok(!prompt.includes(inventory.parent_policy));
      actual.push(prompt);
    }
    assert.notEqual(actual[0],actual[1]);
    }
  }finally{rmSync(root,{recursive:true,force:true});}
});

test('missing canonical task or mismatched hash fails before inference',()=>{
  assert.throws(()=>parentPrompt(inventory,undefined,undefined,300),/task_instruction_mismatch/);
  assert.throws(()=>parentPrompt(inventory,source+'mutation',sha(source),300),/task_instruction_mismatch/);
});
