import {sdkBlock} from '../../../../tasks/_harbor/provider-block.mjs';
import {commandAudit} from './local-trace.mjs';
import {PARENT_OUTPUT_SCHEMA, parseParentDecision} from '../../../../tasks/copy_trading_zeroshot/runtime/decision.mjs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createServer} from 'node:net';
import {mkdir, mkdtemp, chmod} from 'node:fs/promises';
import {openSync,closeSync,writeSync,fsyncSync} from 'node:fs';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {threadOptions,toolsByRole,validateInventory,meter} from './adapter.mjs';

const roles=Object.keys(toolsByRole),serverName='specialists', delegates=['delegate_specialists'], parentTools=[...delegates,...toolsByRole.coin];
class Fault extends Error {constructor(code){super(code);this.code=code;}}
const check=(ok,code)=>{if(!ok)throw new Fault(code);};
const codeOf=(e,fallback)=>e instanceof Fault?e.code:fallback;
// Only internal structural fault enums and already-metered totals leave the
// disposable adapter; no exception messages, model text or hidden reasoning.
const harborFaults=new Set(['missing_final_frame','invalid_final_output','missing_specialist_analysis',
  'forbidden_web_search','unexpected_parent_route','cross_role_tool','sdk_turn_init_failed','sdk_turn_failed',
  'provider_blocked','sdk_event_stream_failed','missing_turn_completion','missing_turn_meter','specialist_launch_failed',
  'specialist_turn_invalid','specialist_unavailable','canonical_mcp_preflight_failed','parent_launch_failed',
  'incomplete_parent_dependencies','orchestrator_validation_failed','case_deadline','task_instruction_mismatch']);
export function harborFaultReceipt(error,usage,auth){
  return {status:'error',follow:null,reason:harborFaults.has(error?.code)?error.code:'codex_unclassified_fault',
    usage,auth,auth_mode:auth.mode,...(error?.code==='provider_blocked'&&/^[a-f0-9]{64}$/.test(error.task_instruction_sha256??'')?{task_instruction_sha256:error.task_instruction_sha256}:{})};
}

const gateScript=fileURLToPath(new URL('./mcp_gate.py',import.meta.url));
function specialistPrompt(h,prompt){
  // The coordinator authors the subagent prompt (including any time budget).
  return [h.system, prompt.trim()+h.user].join('\n\n');
}
// The CLI reports its own empty MCP discovery responses as tool calls on
// server "codex". They contain no task observations or evidence. Fail closed
// on nonempty results, reads, foreign targets, errors and unknown shapes.
export function emptyNativeDiscovery(item) {
  if(item?.type!=='mcp_tool_call'||item.server!=='codex'||item.status!=='completed'||item.error!=null)return false;
  const key=item.tool==='list_mcp_resources'?'resources':
    item.tool==='list_mcp_resource_templates'?'resourceTemplates':null;
  if(!key||!item.arguments||typeof item.arguments!=='object'||Array.isArray(item.arguments)||Object.keys(item.arguments).length)return false;
  const r=item.result;
  if(!r||r.structured_content!==null||Object.keys(r).length!==2||!Array.isArray(r.content)||r.content.length!==1)return false;
  const block=r.content[0];
  return block?.type==='text'&&Object.keys(block).length===2&&block.text===JSON.stringify({[key]:[]});
}
async function turn(thread,prompt,role,caseSignal,record,onNative,trace,checkDeadline=()=>{},onCompleted=()=>{},outputSchema=undefined,nativeTrace=undefined,cwd=undefined,sessionLog=undefined,onBlocked=()=>{}){
  // SDK iteration may close its child before the case-level cleanup runs.
  // Detach a finished turn so a later case abort cannot reach that stale child
  // after the SDK has removed its error listeners. Active turns still receive
  // the identical deadline/cancellation reason, with no retries or extra time.
  const turnAbort=new AbortController(), signal=turnAbort.signal;
  const abort=()=>turnAbort.abort(caseSignal.reason);
  if(caseSignal.aborted)abort();
  else caseSignal.addEventListener('abort',abort,{once:true});
  try {
  let usage,text,completed=false,terminalResult;
  trace?.({event:"question",role,text:prompt});
  const sessionAgent=role+':'+(cwd?.split('/').at(-1)??role);sessionLog?.user(prompt,sessionAgent);
  const turnOpts=outputSchema?{signal,outputSchema}:{signal};
  let events;try{({events}=await thread.runStreamed(prompt,turnOpts));}catch{throw new Fault('sdk_turn_init_failed');}
  const finalize=()=>{
    check(typeof text==='string','missing_final_frame');
    check(text.trim(), role==='parent'?'invalid_final_output':'missing_specialist_analysis');
    // Analyst replies are model text, never evidence certified by the host.
    if(role!=='parent')return {role,analysis:text};
    try {return parseParentDecision(text);}
    catch {throw new Fault('invalid_final_output');}
  };
  record({role,state:'turn_requested'});
  try{for await(const e of events){
    nativeTrace?.sdk(role,e,cwd);sessionLog?.sdk(e,sessionAgent);
    if(e.type==='turn.failed'){if(sdkBlock(e)){onBlocked();throw new Fault('provider_blocked');}throw new Fault('sdk_turn_failed');}
    if(e.type==='error'){record({role,state:'sdk_diagnostic',reason:'sdk_error_event'});continue;}
    if(e.type==='item.completed'&&e.item.type==='error'){record({role,state:'sdk_diagnostic',reason:'sdk_error_item'});continue;}
    if(e.type==='turn.completed'){
      // A completed turn is authoritative; waiting for CLI stdout/exit is cleanup,
      // not additional model decision time. Explicitly reject completion at/after cutoff.
      const completedNs=checkDeadline();assert.equal(usage,undefined);usage=meter(e.usage);
      record({role,state:'turn_metered',usage});
      terminalResult=finalize();
      onCompleted(terminalResult,completedNs);
      completed=true;record({role,state:'turn_completion_observed'});
      break;
    }
    if(e.type!=='item.completed')continue;
    const item=e.item;
    if(item.type==='agent_message'){
      text=item.text;trace?.({event:'answer',role,text});
    }
    // Progress preceding a tool is not a terminal analyst response.
    if(['mcp_tool_call','command_execution','file_change'].includes(item.type))text=undefined;
    if(item.type==='command_execution'&&trace)trace({...commandAudit(item),role});
    if(item.type==='command_execution'||item.type==='file_change')onNative(role,item.type);
    check(item.type!=='web_search','forbidden_web_search');
    if(item.type!=='mcp_tool_call')continue;
    if(emptyNativeDiscovery(item))continue;
    if(role==='parent' && delegates.includes(item.tool)){
      check(item.server===serverName,'unexpected_parent_route');
      const success=item.status==='completed'&&!item.error;
      const reason=success?undefined:(typeof item.error?.message==='string'&&item.error.message.includes('requires approval')?'mcp_approval_denied':'mcp_tool_failed');
      record({role,state:'parent_mcp_result',tool:item.tool,success,reason});
      continue;
    }
    check(role==='parent' ? item.server===serverName && toolsByRole.coin.includes(item.tool)
                          : item.server===role && toolsByRole[role].includes(item.tool),'cross_role_tool');
    if(item.status!=='completed'||item.error){
      const reason=typeof item.error?.message==='string'&&item.error.message.includes('requires approval')?'mcp_approval_denied':'mcp_tool_failed';
      record({role,state:role==='parent'?'parent_data_failure':'specialist_mcp_failure',tool:item.tool,reason});
      trace?.({event:'tool',role,tool:item.tool,reason});continue;
    }
    trace?.({event:'tool',role,tool:item.tool});
  }}catch(e){
    if(!completed)throw new Fault(codeOf(e,'sdk_event_stream_failed'));
    // The SDK closes/kills its child in iterator.return(); post-terminal cleanup
    // failure is recorded separately and does not invent or change model content.
    record({role,state:'sdk_cleanup_fault',reason:'post_completion_stream_cleanup_failed'});
  }
  if(!completed)signal.throwIfAborted();
  check(completed,'missing_turn_completion');check(usage,'missing_turn_meter');
  record({role,state:'turn_transport_closed',exit_status:'not_observed_after_completion'});
  return terminalResult;
  } finally {caseSignal.removeEventListener('abort',abort);}
}
export function mcpSpec({role,python,pyPath,socket,rolesConfig,binding,home,deadlineMs,caseDeadlineNs,pageBytes}){
  return {command:python,args:['-B',gateScript,role,rolesConfig,binding,...(role==='parent'?[socket]:[])],
    env:{PATH:'/usr/bin:/bin',HOME:home,PYTHONPATH:pyPath,OPENBLAS_NUM_THREADS:'1',OMP_NUM_THREADS:'1',...(caseDeadlineNs?{MEMEBENCH_CASE_DEADLINE_NS:caseDeadlineNs}:{})},
    required:true, startup_timeout_sec:Math.max(1,Math.ceil(deadlineMs/1000)),tool_timeout_sec:Math.max(1,Math.ceil(deadlineMs/1000)),
    enabled_tools:role==='parent'?parentTools:toolsByRole[role],
    tools:Object.fromEntries((role==='parent'?parentTools:toolsByRole[role]).map(name=>[name,{approval_mode:'approve'}]))};
}
export function parentPrompt(inventory,taskInstruction,taskInstructionSha256,caseTimeoutSeconds){
  check(typeof taskInstruction==='string' && taskInstruction.length>0 &&
    createHash('sha256').update(taskInstruction,'utf8').digest('hex')===taskInstructionSha256 &&
    typeof inventory.parent_observation==='string' && inventory.parent_observation.length>0,'task_instruction_mismatch');
  return taskInstruction+inventory.parent_observation;
}

// Launcher consumes an owner's already-reserved case and an isolated launcher factory.
// Its own journal is exclusive and append-only; the outer scheduler owns recovery.
export async function orchestrate({inventory,binding,work,socket,receiptJournal,row,treatment,deadlineMs,caseTimeoutSeconds=300,taskInstruction,taskInstructionSha256,launchRole,preflight,canonical,onNative=()=>{},trace,nativeTrace,sessionLog,caseDeadlineNs,onParentCompleted=()=>{},nowNs=()=>process.hrtime.bigint()}){
  assert.ok(Number.isSafeInteger(deadlineMs)&&deadlineMs>0);assert.match(row.sample_id,/^[a-f0-9]{32}$/);
  const started=performance.now(),deadlineAt=caseDeadlineNs?BigInt(caseDeadlineNs):nowNs()+BigInt(deadlineMs)*1000000n;
  const ac=new AbortController();const alarm=setTimeout(()=>ac.abort(Error('case deadline')),Math.max(0,Number(deadlineAt-nowNs())/1e6));
  const checkDeadline=()=>{const observed=nowNs();if(observed>=deadlineAt&&!ac.signal.aborted)ac.abort(Error('case deadline'));ac.signal.throwIfAborted();return observed;};
  const fd=openSync(receiptJournal,'ax',0o600);
  const record=x=>{writeSync(fd,JSON.stringify({...row,...x})+'\n');fsyncSync(fd);};
  let requested=0,metered=0,done=false,failure,brokerFailure,parentCompletedNs,parentReady=false,providerBlocked=false,consumedHash;
  const markBlocked=()=>{providerBlocked=true;};
  const batches=new Set(), reports=[];
  const tally=(x)=>{requested+=Number(x.state==='turn_requested');metered+=Number(x.state==='turn_metered');record(x);};
  const clients=new Set();
  const server=createServer(sock=>{
    clients.add(sock);
    sock.on('close',()=>clients.delete(sock));sock.on('error',()=>{});
    let input='';sock.setEncoding('utf8');
    sock.on('data',async chunk=>{
      input+=chunk;if(!input.includes('\n'))return;
      sock.removeAllListeners('data');
      let selected;
      try{selected=JSON.parse(input);}catch{}
      const validTasks=Array.isArray(selected)&&selected.length&&selected.every(
        t=>t&&typeof t==='object'&&!Array.isArray(t)&&roles.includes(t.role)&&typeof t.prompt==='string'&&t.prompt.trim().length>0
      );
      if(!validTasks||providerBlocked||ac.signal.aborted||parentCompletedNs!==undefined){
        record({state:'parent_broker_reject',reason:'invalid_delegate'});sock.end();return;
      }
      record({state:'parent_broker_dispatch'});
      const batch=Promise.allSettled(selected.map(async task=>{
          const specialist=task.role;
          const h=inventory.roles[specialist], spec=mcpSpec({...canonical,role:specialist,socket,binding,deadlineMs,pageBytes:inventory.max_page_bytes});
          record({role:specialist,state:'specialist_launch'});
          let thread,roleCwd;
          try{roleCwd=await mkdtemp(join(work,specialist+'-'));thread=await launchRole(specialist,spec,threadOptions(treatment,roleCwd),ac.signal);}
          catch{record({role:specialist,state:'specialist_fault',reason:'specialist_launch_failed'});throw new Fault('specialist_launch_failed');}
          try{check(!providerBlocked,'provider_blocked');return await turn(thread,specialistPrompt(h,task.prompt),specialist,ac.signal,tally,onNative,trace,checkDeadline,undefined,undefined,nativeTrace,roleCwd,sessionLog,markBlocked);}
          catch(e){record({role:specialist,state:'specialist_fault',reason:codeOf(e,'specialist_turn_invalid')});throw e;}
        }));
      batches.add(batch);
      try {
        const statuses=await batch;
        if(ac.signal.aborted)throw new Fault('case_deadline');
        const replies=[];
        for(const [idx,outcome] of statuses.entries()){
          const specialist=selected[idx].role;
          if(outcome.status==='fulfilled'){
            reports.push(outcome.value);
            replies.push(outcome.value);
            continue;
          }
          const reason=codeOf(outcome.reason,'specialist_unavailable');
          trace?.({event:'specialist_fault',role:specialist,reason});
          // Recoverable subagent outcomes (no unmetered turn leaked) return to
          // the coordinator as error entries rather than aborting the whole case.
          if(['missing_specialist_analysis','specialist_launch_failed'].includes(reason)){
            replies.push({role:specialist,status:'error',error:reason});
            continue;
          }
          throw new Fault(reason);
        }
        trace?.({event:'reports',role:'parent',analysts:replies.map(r=>r.role)});
        sock.end(JSON.stringify(replies)+'\n');
      }catch(e){
        // Closing the socket also fails the parent's delegation. Preserve the
        // underlying cause rather than blaming the parent for not delegating.
        brokerFailure=codeOf(e,'specialist_unavailable');
        record({state:'parent_broker_fault',reason:brokerFailure});sock.end();
      }finally{batches.delete(batch);}
    });
  });
  try {
    checkDeadline();
    if(preflight){try{inventory=await preflight(ac.signal);}catch{throw new Fault('canonical_mcp_preflight_failed');}}
    validateInventory(inventory,binding);
    const prompt=parentPrompt(inventory,taskInstruction,taskInstructionSha256,caseTimeoutSeconds);
    consumedHash=taskInstruction===undefined?undefined:createHash('sha256').update(prompt.slice(0,taskInstruction.length),'utf8').digest('hex');
    await mkdir(join(work,'parent'),{mode:0o700});
    ac.signal.throwIfAborted();
    await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(socket,resolve);});
    await chmod(socket,0o600);
    const spec=mcpSpec({...canonical,role:'parent',socket,binding,deadlineMs,pageBytes:inventory.max_page_bytes});
    record({role:'parent',state:'parent_launch'});
    let parent;try{parent=await launchRole('parent',spec,threadOptions(treatment,join(work,'parent')),ac.signal);}
    catch{throw new Fault('parent_launch_failed');}
    const parentSchema=treatment.model==='step-5'?undefined:PARENT_OUTPUT_SCHEMA;
    const result=await turn(parent,prompt,'parent',ac.signal,tally,onNative,trace,checkDeadline,(result,completedNs)=>{
      // A parent can complete while an asynchronously delegated specialist is
      // still running. Preserve that completed Boolean and its timestamp; do
      // not cancel the already-launched child or dispatch new work after it.
      parentCompletedNs=completedNs;
      if(batches.size===0){
        check(!brokerFailure && requested>=1 && metered===requested,'incomplete_parent_dependencies');
        onParentCompleted(result,completedNs);
        parentReady=true;
      }else{
        record({state:'parent_dependencies_draining',pending_batches:batches.size});
      }
    },parentSchema,nativeTrace,join(work,'parent'),sessionLog,markBlocked);
    if(!parentReady){
      // The original case alarm remains in force during the drain. The
      // broker's own completion handler records faults and removes batches.
      while(batches.size)await Promise.allSettled([...batches]);
      checkDeadline();
      check(!brokerFailure && requested>=1 && metered===requested,'incomplete_parent_dependencies');
      onParentCompleted(result,parentCompletedNs);
    }
    done=true;
    record({state:'answered',prediction:result.prediction,roles:reports.map(({role})=>role),wall_ms:Math.round(performance.now()-started)});
    return {...result,model_calls:requested,meter_complete:true,...(consumedHash?{task_instruction_sha256:consumedHash}:{})};
  }catch(e){failure=brokerFailure??(providerBlocked?'provider_blocked':codeOf(e,'orchestrator_validation_failed'));
    const fault=new Fault(failure);if(failure==='provider_blocked'&&consumedHash)fault.task_instruction_sha256=consumedHash;throw fault;}
  finally{
    const deadline=ac.signal.aborted;ac.abort();clearTimeout(alarm);
    for(const sock of clients)sock.destroy();
    if(server.listening)await new Promise(resolve=>server.close(resolve));
    await Promise.allSettled(batches);
    if(!done)record({state:'incomplete',reason:deadline?'case_deadline':failure,deadline,requested,metered,wall_ms:Math.round(performance.now()-started)});
    closeSync(fd);
  }
}
