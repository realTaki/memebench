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

// No-model regression for parent terminal racing an existing native delegation.
import {connect} from 'node:net';
import {nativeMeter} from '../../benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/native-meter.mjs';
async function dependencyDrainFixture(mode){
  const root=mkdtempSync(join(tmpdir(),'codex-dependency-'));
  const socket=join(root,'broker.sock'),work=join(root,'work'),meterPath=join(root,'provider.jsonl'),journal=join(root,'journal.jsonl');
  const inventory={binding:'fixture-binding',max_page_bytes:4096,parent_observation:'\nFixture observation',
    roles:Object.fromEntries(Object.entries(toolsByRole).map(([role,names])=>[role,{system:'fixture',user:'fixture',tools:names.map(name=>({name}))}]))};
  const instruction='Fixture task',taskInstructionSha256=createHash('sha256').update(instruction).digest('hex');
  let startedWallet,releaseWallet;const walletStarted=new Promise(r=>startedWallet=r),walletRelease=new Promise(r=>releaseWallet=r);
  let earlyReady,earlyCount=0;const otherChildrenReady=new Promise(r=>earlyReady=r);
  const launches=[],accepted=[];let walletDone=false,walletAborted=false,lateRejected=false;
  // The terminal timestamps remain independent of how long the synthetic
  // streams take to resolve. The real case alarm also remains installed.
  let clock=1000000000n;const parentNs=1100000000n;
  const deadlineNs=mode==='deadline'?1500000000n:3000000000n;
  mkdirSync(work);
  function delegate(roles){
    return new Promise((resolve,reject)=>{
      const c=connect(socket);let data='';c.setEncoding('utf8');c.on('error',reject);
      c.on('connect',()=>c.write(JSON.stringify(roles.map(role=>({role,prompt:'fixture'})))+'\n'));
      c.on('data',chunk=>data+=chunk);c.on('end',()=>resolve(data));
    });
  }
  function launchRole(role){
    launches.push(role);
    return nativeMeter({async runStreamed(_prompt,{signal}){
      return {events:(async function*(){
        if(role==='parent'){
          const reply=delegate(['coin','wallet','timing']);
          await walletStarted;await otherChildrenReady;
          if(mode==='complete'){
            releaseWallet();
            const reports=JSON.parse(await reply);assert.equal(reports.length,3);
          }else{
            // Do not make a synthetic parent consume the pending delegate's
            // output: this is exactly the real fault's observed chronology.
            reply.catch(()=>{});
          }
          clock=parentNs;
          yield {type:'item.completed',item:{type:'agent_message',text:mode==='malformed'?'not a Boolean frame':'{"prediction":true}'}};
        }else{
          if(role==='wallet'){
            startedWallet();
            const aborted=new Promise((_,reject)=>{
              if(signal.aborted)reject(signal.reason);
              else signal.addEventListener('abort',()=>reject(signal.reason),{once:true});
            });
            try{await Promise.race([walletRelease,aborted]);}catch(error){walletAborted=true;throw error;}
            if(mode==='failed'){
              yield {type:'turn.failed',error:{message:'synthetic genuine child failure'}};
              return;
            }
            if(mode==='deadline')clock=deadlineNs+1n;
            walletDone=true;
          }else if(++earlyCount===2){earlyReady();}
          yield {type:'item.completed',item:{type:'agent_message',text:role+' fixture analysis'}};
        }
        yield {type:'turn.completed',usage:{input_tokens:10,cached_input_tokens:5,output_tokens:2}};
      })()};
    }},{model:'gpt-6-luna',role,path:meterPath});
  }
  try{
    let answer,error;
    try{
      answer=await orchestrate({inventory,binding:inventory.binding,work,socket,receiptJournal:journal,
        row:{sample_id:'1'.repeat(32)},treatment:{model:'gpt-6-luna',effort:'medium'},deadlineMs:300000,
        caseTimeoutSeconds:300,caseDeadlineNs:String(deadlineNs),nowNs:()=>clock,taskInstruction:instruction,taskInstructionSha256,
        canonical:{python:'/usr/bin/python3',pyPath:root,rolesConfig:root,home:root},launchRole,
        nativeTrace:{sdk(role,event){
          if(role==='parent'&&event.type==='turn.completed'&&mode!=='complete'){
            // Run after the real terminal callback sets the final marker.
            setImmediate(async()=>{
              if(mode==='late'){
                // A further broker request after the final is rejected,
                // without launching another native model/turn.
                try{lateRejected=(await delegate(['coin']))==='';}finally{releaseWallet();}
              }else if(mode==='deadline'){
                // Trigger the original alarm via an actual child terminal
                // after the fixed cutoff, not an extended case timer.
                releaseWallet();
              }else if(mode==='abort'){
                // Leave the child awaiting its own case signal; the original
                // case alarm aborts it and no Boolean is accepted.
              }else releaseWallet();
            });
          }
        }},
        onParentCompleted(result,ns){accepted.push({prediction:result.prediction,ns,walletDone});}});
    }catch(e){error=e.code;}
    const native=readFileSync(meterPath,'utf8').trim().split('\n').map(JSON.parse);
    const entries=readFileSync(journal,'utf8').trim().split('\n').map(JSON.parse);
    return {answer,error,launches,accepted,walletDone,walletAborted,lateRejected,native,entries,parentNs};
  }finally{rmSync(root,{recursive:true,force:true});}
}
for(const mode of ['complete','delayed','late']){
  test('valid parent '+mode+' specialist batch retains one Boolean and all native meters',async()=>{
    const r=await dependencyDrainFixture(mode);
    assert.equal(r.error,undefined);assert.equal(r.answer.prediction,true);assert.equal(r.answer.model_calls,4);assert.equal(r.answer.meter_complete,true);
    assert.deepEqual(r.accepted,[{prediction:true,ns:r.parentNs,walletDone:true}]);
    assert.deepEqual(r.launches,['parent','coin','wallet','timing']);assert.equal(r.walletAborted,false);
    assert.equal(r.native.filter(x=>x.event==='native.turn.requested').length,4);
    assert.equal(r.native.filter(x=>x.event==='native.turn.completed').length,4);
    assert.equal(r.native.filter(x=>x.event==='native.turn.failed').length,0);
    assert.equal(r.entries.filter(x=>x.state==='answered').length,1);
    assert.equal(r.entries.some(x=>x.state==='parent_dependencies_draining'),mode!=='complete');
    if(mode==='late')assert.equal(r.lateRejected,true);
  });
}
test('genuine child failure during drain remains an unaccepted fault',async()=>{
  const r=await dependencyDrainFixture('failed');assert.equal(r.error,'sdk_turn_failed');assert.equal(r.answer,undefined);assert.deepEqual(r.accepted,[]);
  assert.equal(r.native.filter(x=>x.event==='native.turn.completed').length,3);
  assert.deepEqual(r.native.filter(x=>x.event==='native.turn.failed').map(x=>x.role),['wallet']);
  assert.equal(r.entries.at(-1).state,'incomplete');assert.equal(r.entries.at(-1).deadline,false);
  assert.equal(r.launches.length,4);
});
test('child completion outside original deadline is not a timely accepted case',async()=>{
  const r=await dependencyDrainFixture('deadline');assert.equal(r.answer,undefined);assert.deepEqual(r.accepted,[]);
  assert.equal(r.entries.at(-1).state,'incomplete');assert.equal(r.entries.at(-1).reason,'case_deadline');assert.equal(r.entries.at(-1).deadline,true);
  assert.equal(r.launches.length,4);
});
test('original case alarm aborts hung child; no extra inference or accepted decision',async()=>{
  const r=await dependencyDrainFixture('abort');assert.equal(r.answer,undefined);assert.deepEqual(r.accepted,[]);
  assert.equal(r.walletAborted,true);assert.equal(r.entries.at(-1).reason,'case_deadline');assert.equal(r.entries.at(-1).deadline,true);
  assert.equal(r.native.filter(x=>x.event==='native.turn.completed').length,3);assert.equal(r.launches.length,4);
});

test('malformed parent terminal still fails without accepting or re-prompting',async()=>{
  const r=await dependencyDrainFixture('malformed');assert.equal(r.error,'invalid_final_output');assert.equal(r.answer,undefined);assert.deepEqual(r.accepted,[]);
  assert.equal(r.entries.at(-1).state,'incomplete');assert.equal(r.launches.length,4);
});
