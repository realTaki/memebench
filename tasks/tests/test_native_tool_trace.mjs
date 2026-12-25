import {createHash} from 'node:crypto';
const taskInstruction='Assess the case.';
const taskInstructionSha256=createHash('sha256').update(taskInstruction).digest('hex');
import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,readFileSync,mkdirSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {createNativeLocalTrace} from '../copy_trading_zeroshot/agent/native-local-trace.mjs';
import {orchestrate,harborFaultReceipt} from '../../benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/orchestrate.mjs';
import {toolsByRole} from '../../benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/adapter.mjs';

const commands=["python3 -c \"print('rows 3'); print('sk-fixture-secret-1234567890')\"",
                "python3 -c \"import sys; print('ModuleNotFoundError fixture',file=sys.stderr); sys.exit(7)\""];
function realResults(){
  return commands.map(command=>{const p=spawnSync('/bin/sh',['-c',command],{encoding:'utf8'});return {status:p.status,text:p.stdout+p.stderr};});
}
function readTrace(path){return readFileSync(path,'utf8').trim().split('\n').map(JSON.parse);}

test('Pi observer preserves actual command event objects and records failure and success',()=>{
  const root=mkdtempSync(join(tmpdir(),'native-trace-pi-'));
  try{
    const path=join(root,'native.jsonl');writeFileSync(path,'',{mode:0o600});
    const trace=createNativeLocalTrace(path);
    const events=realResults().flatMap((r,i)=>[
      {type:'tool_execution_start',toolName:'bash',toolCallId:String(i),args:{command:commands[i]}},
      {type:'tool_execution_end',toolName:'bash',toolCallId:String(i),durationMs:7,
        isError:r.status!==0,result:{content:[{type:'text',text:r.text}],structuredContent:{exit_code:r.status,output:r.text,truncated:false,wall_time_seconds:0.007}}}]);
    const original=structuredClone(events);
    events.forEach(e=>trace.pi('main',e,'/work'));
    assert.deepEqual(events,original);
    const rows=readTrace(path);assert.equal(rows.length,4);
    assert.equal(rows[1].exit_code,0);assert.equal(rows[3].exit_code,7);
    assert.equal(rows[1].is_error,false);assert.equal(rows[3].is_error,true);
    assert.deepEqual(rows[1].combined_text.aggregates,[{name:'rows',value:'3'}]);
    assert.ok(rows[3].combined_text.errors.includes('ModuleNotFoundError'));
    assert.ok(!readFileSync(path,'utf8').includes('sk-fixture-secret'));
  }finally{rmSync(root,{recursive:true,force:true});}
});

test('Codex native orchestration gives equivalent prompts and decisions with local tool trace',async()=>{
  async function fixture(withTrace){
    const root=mkdtempSync(join(tmpdir(),'native-trace-sdk-'));
    try{
      const path=join(root,'native.jsonl');writeFileSync(path,'',{mode:0o600});
      const socket=join(root,'broker'),work=join(root,'work'),binding='fixture-binding-012345';
      mkdirSync(work);
      const roles=Object.fromEntries(Object.entries(toolsByRole).map(([r,names])=>[r,{system:'fixture',user:'observation',tools:names.map(name=>({name}))}]));
      const inventory={binding,parent_observation:'\nObservation: fixture',roles,max_page_bytes:8192};
      const events=realResults().flatMap((r,i)=>[
        {type:'item.started',item:{type:'command_execution',id:'id'+i,status:'in_progress',command:commands[i]}},
        {type:'item.completed',item:{type:'command_execution',id:'id'+i,status:r.status?'failed':'completed',command:commands[i],exit_code:r.status,aggregated_output:r.text}}]);
      events.push({type:'item.completed',item:{type:'agent_message',text:'{"prediction":true}'}},{type:'turn.completed',usage:{input_tokens:21,cached_input_tokens:10,output_tokens:3}});
      const original=structuredClone(events),prompts=[],native=[];
      const launchRole=async()=>({async runStreamed(prompt,options){prompts.push({prompt,outputSchema:options.outputSchema});return {events:(async function*(){yield* events;})()};}});
      const out=await orchestrate({inventory,binding,work,taskInstruction,taskInstructionSha256,socket,receiptJournal:join(root,'meter.jsonl'),row:{sample_id:'1'.repeat(32)},
        treatment:{model:'gpt-6-luna',effort:'medium'},deadlineMs:10000,launchRole,canonical:{python:'/usr/bin/python3',pyPath:root,rolesConfig:root,home:root},
        onNative:(role,type)=>native.push({role,type}),nativeTrace:withTrace?createNativeLocalTrace(path):undefined});
      assert.deepEqual(events,original);
      const rows=withTrace?readTrace(path):[];
      if(withTrace){assert.equal(rows.length,4);assert.equal(rows[1].exit_code,0);assert.equal(rows[3].exit_code,7);assert.equal(rows[3].is_error,true);assert.ok(!readFileSync(path,'utf8').includes('sk-fixture-secret'));}
      return {out,prompts,native};
    }finally{rmSync(root,{recursive:true,force:true});}
  }
  assert.deepEqual(await fixture(false),await fixture(true));
});

test('pinned Pi Bash real success/failure result is observed without mutation',
    {skip:process.env.MEMEBENCH_TEST_PI_SDK!=='1'},async()=>{
  const root=mkdtempSync(join(tmpdir(),'native-trace-pi-sdk-'));
  try{
    const path=join(root,'native.jsonl');writeFileSync(path,'',{mode:0o600});
    const trace=createNativeLocalTrace(path);
    const pkgDir=join(process.cwd(),'node_modules','@earendil-works','pi-coding-agent');
    const pkg=JSON.parse(readFileSync(join(pkgDir,'package.json'),'utf8'));
    const esm=x=>typeof x==='string'?x:esm(x.import??x.default);
    const sdk=await import(pathToFileURL(join(pkgDir,esm(pkg.exports['.']??pkg.exports))).href);
    const tool=sdk.createBashToolDefinition(root);
    for(const [i,command] of commands.entries()){
      trace.pi('main',{type:'tool_execution_start',toolName:'bash',toolCallId:String(i),args:{command}},root);
      const result=await tool.execute(String(i),{command},undefined,undefined);
      const clone=structuredClone(result);
      trace.pi('main',{type:'tool_execution_end',toolName:'bash',toolCallId:String(i),result,
                      isError:result.isError===true},root);
      assert.deepEqual(result,clone);
      assert.equal(result.structuredContent.exit_code,i?7:0);
    }
    const rows=readTrace(path);
    assert.equal(rows.length,4);assert.equal(rows[1].exit_code,0);assert.equal(rows[3].exit_code,7);
    assert.equal(rows[3].is_error,true);assert.equal(rows[1].tool_truncated,false);
    assert.ok(!readFileSync(path,'utf8').includes('sk-fixture-secret'));
  }finally{rmSync(root,{recursive:true,force:true});}
});


test('Codex missing final frame retains exact structural fault and meter in Harbor',async()=>{
  const root=mkdtempSync(join(tmpdir(),'native-codex-fault-'));
  try{
    const work=join(root,'work');mkdirSync(work);
    const binding='fixture-binding-012345';
    const roles=Object.fromEntries(Object.entries(toolsByRole).map(([r,names])=>[r,{system:'fixture',user:'observation',tools:names.map(name=>({name}))}]));
    const inventory={binding,parent_observation:'\nObservation: fixture',roles,max_page_bytes:8192};
    const launchRole=async()=>({async runStreamed(){return {events:(async function*(){
      yield {type:'turn.completed',usage:{input_tokens:21,cached_input_tokens:10,output_tokens:3}};
    })()};}});
    const usage={requests:1,metered_requests:1,input_tokens:21,output_tokens:3};
    await assert.rejects(orchestrate({inventory,binding,work,taskInstruction,taskInstructionSha256,socket:join(root,'broker'),
      receiptJournal:join(root,'meter.jsonl'),row:{sample_id:'1'.repeat(32)},
      treatment:{model:'gpt-6-luna',effort:'medium'},deadlineMs:10000,launchRole,
      canonical:{python:'/usr/bin/python3',pyPath:root,rolesConfig:root,home:root},onNative:()=>{}}),
      error=>{
        assert.equal(error.code,'missing_final_frame');
        const receipt=harborFaultReceipt(error,usage,{mode:'subscription_oauth'});
        assert.equal(receipt.reason,'missing_final_frame');assert.deepEqual(receipt.usage,usage);
        assert.equal(receipt.follow,null);assert.equal(receipt.auth_mode,'subscription_oauth');
        return true;
      });
    assert.equal(harborFaultReceipt({code:'sdk_turn_failed'},usage,{mode:'subscription_oauth'}).reason,'sdk_turn_failed');
    assert.equal(harborFaultReceipt({code:'fake-secret-string'},usage,{mode:'subscription_oauth'}).reason,'codex_unclassified_fault');
  }finally{rmSync(root,{recursive:true,force:true});}
});
