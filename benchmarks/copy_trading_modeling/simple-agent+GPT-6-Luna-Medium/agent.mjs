// Reference Responses loop: one full run, no per-signal context reset.
import {spawn} from 'node:child_process';
import {createHash,randomUUID} from 'node:crypto';
import {openSync,closeSync,readSync,statSync} from 'node:fs';
import {step5Profile,step5Model,readStep5Key,step5Wire} from '../../../tasks/_harbor/step5-provider.mjs';
import {stream as apiStream} from '@earendil-works/pi-ai/api/openai-responses';
import {nativeProfile,codexModel} from '../../../tasks/_harbor/native-profile.mjs';
import {join} from 'node:path';
import {createModels} from '@earendil-works/pi-ai/models';
import {openaiCodexProvider} from '@earendil-works/pi-ai/providers/openai-codex';
import {stream as codexStream} from '@earendil-works/pi-ai/api/openai-codex-responses';
import {cleanEnv,complete,continuePrompt,cwd,newSessionId,toolText,fitTransition,FIT_STEER,FIT_DEADLINE_REASON} from '../../../tasks/copy_trading_modeling/agent/common.mjs';
import {createNativeLocalTrace,NATIVE_TRACE_PATH} from '../../../tasks/copy_trading_zeroshot/agent/native-local-trace.mjs';
import {resolveNativeOAuth,directReceipt,measuredUsage,httpFailure,AUTO_RETRIES,MAX_AUTO_DELAY_MS} from '../../copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/transport.mjs';
import {compactContext,contextConfig,contextBudget,contextEvent} from '../../copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/context.mjs';

const localTool={type:'function',name:'local_shell',description:'Execute a shell command in the persistent local analysis workspace /work. Python, local files, and shell tools are available. Returns output paths and a short preview; inspect files locally as needed.',parameters:{type:'object',properties:{command:{type:'string'}},required:['command'],additionalProperties:false},strict:true};

// The pinned Codex Responses SDK has zero HTTP retries by default. Its
// generic retry catch can also retry rejected HTTP requests; keep exactly one
// retry owner here, at the unfinished provider turn (never at MCP submission).
const NETWORK_FAILURE=/fetch failed|network error|ECONNRESET|ECONNABORTED|ECONNREFUSED|ETIMEDOUT|EAI_AGAIN|socket hang up|connection (?:closed|reset|lost)|other side closed|stream ended without a terminal|stream was interrupted/i;
const TRANSIENT_STREAM_CODES=new Set(['server_error','internal_server_error','service_unavailable','overloaded','rate_limit_exceeded']);
// An unknown HTTP-200 SSE error is not evidence of a transient provider
// fault. Explicit account, permission, policy and invalid-request failures
// cannot be resumed via the operator hold. Inspect only in memory.
const STREAM_DENIAL=/GoUsageLimitError|FreeUsageLimitError|insufficient_quota|usage_limit_(?:reached|exceeded)|usage_not_included|subscription_sharing_.*usage_limit_exceeded|monthly usage limit|available balance|out of budget|quota[ _]exceeded|billing|permission_denied|invalid_api_key|authentication_error|account_deactivated|unauthori[sz]ed|forbidden|content_filter|content_policy|safety_violation|context_length_exceeded|invalid_request|model_not_found|max_output_tokens/i;
function streamRetryDelay(headers,error){
  const now=Date.now(),delays=[];
  const add=(value,scale)=>{if(value!==null&&value!==undefined&&value!==''&&Number.isFinite(Number(value)))delays.push(Math.max(0,Number(value)*scale));};
  add(headers?.get('retry-after-ms'),1);
  const after=headers?.get('retry-after');
  if(after!==null&&after!==undefined&&after!==''){
    if(Number.isFinite(Number(after)))add(after,1000);
    else if(Number.isFinite(Date.parse(after)))delays.push(Math.max(0,Date.parse(after)-now));
  }
  if(Number.isFinite(Number(error?.resets_at))&&Number(error.resets_at)>0)delays.push(Math.max(0,Number(error.resets_at)*1000-now));
  add(error?.resets_in_seconds,1000);
  return delays.length?Math.max(...delays):null;
}

// No additional service or model-visible tool. A host operator resumes with
// SIGCONT or aborts with SIGTERM only while this same Node process is waiting.
function recoveryWait(ms,signal,operator=false,ready=()=>{}){
  return new Promise(resolve=>{
    let timer,done=false;
    function finish(action){
      if(done)return;done=true;clearTimeout(timer);
      signal?.removeEventListener('abort',phaseEnded);
      if(operator)process.off('SIGCONT',resume);
      process.off('SIGTERM',abort);
      resolve(action);
    }
    const phaseEnded=()=>finish('phase');
    const resume=()=>finish('resume'),abort=()=>finish('abort');
    if(signal?.aborted){finish('phase');return;}
    signal?.addEventListener('abort',phaseEnded,{once:true});
    if(operator)process.on('SIGCONT',resume);
    process.on('SIGTERM',abort);
    timer=setTimeout(()=>finish('elapsed'),Math.max(1,Math.ceil(ms)));
    ready();
  });
}

export async function shell(command,trace,id,signal,workDir=cwd){
  if(typeof command!=='string')return JSON.stringify({error:'command must be a string'});
  if(signal?.aborted)return JSON.stringify({interrupted:signal.reason===FIT_DEADLINE_REASON?'fit_deadline':'phase_status_error'});
  trace.pi('modeling',{type:'tool_execution_start',toolName:'bash',toolCallId:id,args:{command}},workDir);
  const started=performance.now();
  return new Promise(resolve=>{
    // The Simple reference Agent owns this local subprocess. Its fit-only
    // abort signal stops the process group, including long-running children.
    const stamp=randomUUID(),stdout=join(workDir,stamp+'.stdout'),stderr=join(workDir,stamp+'.stderr');
    const out=openSync(stdout,'wx',0o600),err=openSync(stderr,'wx',0o600);
    let p;
    try{p=spawn('bash',['-lc',command],{cwd:workDir,env:cleanEnv(),stdio:['ignore',out,err],detached:!!signal});}
    finally{closeSync(out);closeSync(err);}
    const preview=path=>{const fd=openSync(path,'r');try{const buffer=Buffer.alloc(8192),n=readSync(fd,buffer,0,buffer.length,0);return buffer.subarray(0,n).toString('utf8');}finally{closeSync(fd);}};
    const interrupt=()=>{if(p.pid)try{process.kill(-p.pid,'SIGKILL');}catch(error){if(error.code!=='ESRCH')p.kill('SIGKILL');}};
    const cleanup=()=>signal?.removeEventListener('abort',interrupt);
    signal?.addEventListener('abort',interrupt,{once:true});
    if(signal?.aborted)interrupt();
    p.on('error',()=>{cleanup();resolve(JSON.stringify({error:'local_shell_start_failed'}));});
    p.on('close',(code,termination)=>{
      cleanup();
      const output=JSON.stringify({exit_code:code,signal:termination,stdout_path:stdout,stderr_path:stderr,
        stdout_bytes:statSync(stdout).size,stderr_bytes:statSync(stderr).size,stdout_preview:preview(stdout),stderr_preview:preview(stderr),...
        (signal?.aborted?{interrupted:signal.reason===FIT_DEADLINE_REASON?'fit_deadline':'phase_status_error'}:{})});
      trace.pi('modeling',{type:'tool_execution_end',toolName:'bash',toolCallId:id,isError:code!==0,
        durationMs:performance.now()-started,result:{structuredContent:{exit_code:code,output}}},workDir);
      resolve(output);
    });
  });
}

export async function run(job,client,meter,prompt,initial,contextOptions={}){
  const phase=fitTransition(client,initial??await client.status());
  const log=contextOptions.sessionLog;
  let outage=null;
  try {
  const catalog=createModels({authContext:{env:async()=>undefined,fileExists:async()=>false}});
  catalog.setProvider(openaiCodexProvider());
  const step5=job.model==='step-5'?step5Profile('copy_trading_modeling','simple-agent'):null;
  const model=step5?step5Model(step5):codexModel(catalog,job.model);
  const profile=step5??nativeProfile('copy_trading_modeling','simple-agent',job.model);
  const config=contextConfig(profile,model);
  const tools=[...client.tools.map(t=>({type:'function',name:t.name,description:t.description,parameters:t.inputSchema,strict:false})),localTool];
  const input=[{role:'user',content:[{type:'input_text',text:prompt}]}];
  const sessionId=newSessionId(),trace=createNativeLocalTrace(NATIVE_TRACE_PATH);
  let consumedHash,budget=null,compactions=0;
  const steer=()=>{log?.user(FIT_STEER);input.push({role:'user',content:[{type:'input_text',text:FIT_STEER}]});};
  const event=contextOptions.record??contextEvent;
  const recoveryLog=body=>log?.append('provider_recovery',body);
  const finishOutage=(status)=>{
    if(!outage)return;
    recoveryLog({status,outage_wall_ms:Math.round(performance.now()-outage.started),automatic_retries:outage.automatic,manual_retries:outage.manual});
    outage=null;
  };
  async function recoveryStatus(){
    const status=await client.status();phase.observe(status);
    if(phase.pending)throw Error(FIT_DEADLINE_REASON);
    if(!['fit','live'].includes(status.phase)||!Number.isFinite(status.remaining_seconds)||status.remaining_seconds<=0)
      throw Error('provider_terminal_failure');
    return status;
  }
  async function awaitRetry(){
    let status=await recoveryStatus();
    const waitMs=()=>Math.max(0,outage.readyAt-Date.now());
    // A long server reset is not silently shortened. The SDK's normal 60s
    // automatic wait cap becomes an operator decision within the existing task.
    const operator=outage.operatorRequired||outage.automatic>=AUTO_RETRIES||waitMs()>MAX_AUTO_DELAY_MS;
    if(operator){
      const started=performance.now();
      const action=await recoveryWait(status.remaining_seconds*1000,phase.signal,true,()=>recoveryLog({
        status:'paused',pid:process.pid,phase:status.phase,submitted:status.submitted,remaining_seconds:status.remaining_seconds,
        retry_not_before:new Date(outage.readyAt).toISOString(),reason:outage.kind}));
      recoveryLog({status:'pause_ended',action,paused_wall_ms:Math.round(performance.now()-started)});
      if(action==='abort')throw Error('provider_terminal_failure');
      if(action!=='resume'){await recoveryStatus();throw Error('provider_terminal_failure');}
      status=await recoveryStatus();
    }
    // Recheck both clocks: a timer waking early or a fit transition must
    // not shorten a provider wait. Each sleep is bounded by evaluator time.
    while(waitMs()>0){
      const wait=waitMs();
      recoveryLog({status:'waiting',operator,wait_ms:wait,phase:status.phase,submitted:status.submitted});
      const action=await recoveryWait(Math.min(wait,status.remaining_seconds*1000),phase.signal);
      if(action==='abort'){recoveryLog({status:'wait_aborted'});throw Error('provider_terminal_failure');}
      status=await recoveryStatus();
    }
    status=await recoveryStatus();
    if(operator)outage.manual++;else outage.automatic++;
    recoveryLog({status:'retrying',operator,phase:status.phase,submitted:status.submitted,
      automatic_retries:outage.automatic,manual_retries:outage.manual});
  }
  async function request(body,maxTokens){
    while(true){
      if(outage)await awaitRetry();
      const token=step5?readStep5Key(step5):await resolveNativeOAuth();
      if(outage)await recoveryStatus();
      if(phase.pending)throw Error(FIT_DEADLINE_REASON);
      meter.request();
      let terminal,failure,httpStatus,responseHeaders,unclassifiedStreamError;
      const receipt=directReceipt({requestedModel:job.model,role:"modeling",...(step5?{mode:'api-key',step5}:{}),...(maxTokens?{record:row=>contextEvent({...row,purpose:'context_compaction'})}:{})});
      let answer;
      try{answer=await (step5?apiStream:codexStream)(model,{messages:[]},{
        apiKey:token,reasoningEffort:job.effort,transport:'sse',sessionId,signal:phase.signal,maxRetries:0,
        ...(maxTokens?{maxTokens}:{}),
        onPayload:p=>{
          const payload={...p,...body};
          if(!maxTokens&&!consumedHash){consumedHash=createHash('sha256').update(payload.input[0].content[0].text,'utf8').digest('hex');
            if(consumedHash!==job.task_instruction_sha256)throw Error('invalid_task_instruction');}
          return step5?step5Wire(payload):payload;
        },fetch:async(url,init)=>{
          try{
            const response=await receipt.fetch(url,init);
            httpStatus=response.status;responseHeaders=response.headers;
            if(!response.ok)failure=await httpFailure(response);
            return response;
          }catch(error){
            if(error?.name!=='AbortError'&&NETWORK_FAILURE.test([error?.message,error?.cause?.code].join(' ')))
              failure={status:null,kind:'transport_error',retryable:true,delay:null};
            throw error;
          }
        },
        onProviderStreamEvent:e=>{
          receipt.event(e);
          if(['response.completed','response.done','response.failed','response.incomplete'].includes(e?.type))terminal=e.response;
          if(['error','response.failed'].includes(e?.type)){
            const error=e.response?.error??e.error??e;
            const code=error?.code??e.code;
            if(STREAM_DENIAL.test([code,error?.type,error?.message,e.message].join(' ')))
              failure={status:200,kind:'provider_stream_denied',retryable:false};
            else if(TRANSIENT_STREAM_CODES.has(code))
              failure={status:200,kind:'provider_stream_error',retryable:true,delay:null};
            else if(e.type==='error'&&httpStatus===200)
              unclassifiedStreamError={status:200,kind:'provider_stream_unclassified',retryable:true,operatorOnly:true,delay:streamRetryDelay(responseHeaders,error)};
          }
        }
      }).result();}catch(error){if(receipt.blocked)throw Error("provider_blocked");throw error;}
      if(receipt.blocked){recoveryLog({status:"terminal_failure",reason:"provider_blocked",http_status:httpStatus});throw Error("provider_blocked");}
      if(terminal?.usage)meter.observe(terminal.usage);
      if(answer.stopReason!=='error'&&answer.stopReason!=='aborted'&&terminal?.status==='completed'&&Array.isArray(terminal.output)){
        finishOutage('recovered');
        return {output:terminal.output,usage:measuredUsage(terminal.usage)};
      }
      if(phase.pending)throw Error(FIT_DEADLINE_REASON);
      // Partial streamed model output has not been appended to input or used to
      // execute tools. An explicit unknown SSE error without a terminal
      // holds this exact request for operator review, never an automatic retry.
      // A known denial or incomplete terminal still stops the run.
      if(!failure&&!terminal&&answer.stopReason==='error'&&unclassifiedStreamError)
        failure=unclassifiedStreamError;
      if(!failure&&!terminal&&answer.stopReason==='error'&&NETWORK_FAILURE.test(answer.errorMessage??''))
        failure={status:null,kind:'transport_error',retryable:true,delay:null};
      // A completed/incomplete response is not a transient transport failure.
      // Known failed-stream codes are distinct from token-limit or policy
      // incompletes; never use partial output to issue a tool.
      if(terminal?.status==='incomplete'||terminal?.status==='completed')failure=undefined;
      if(!failure?.retryable){
        recoveryLog({status:'terminal_failure',http_status:failure?.status??null,reason:failure?.kind??'non_completed_response'});
        throw Error('provider_terminal_failure');
      }
      if(!outage)outage={started:performance.now(),automatic:0,manual:0};
      outage.kind=failure.kind;
      // Once an unknown stream has required operator review, each further
      // unsuccessful attempt in this outage requires a new decision.
      outage.operatorRequired=outage.operatorRequired||!!failure.operatorOnly;
      const delay=failure.delay??(failure.operatorOnly?0:Math.min(MAX_AUTO_DELAY_MS,2000*2**Math.min(outage.automatic,3)));
      outage.readyAt=Date.now()+delay;
      recoveryLog({status:failure.operatorOnly?'unclassified_failure':'transient_failure',http_status:failure.status,reason:failure.kind,
        retry_not_before:new Date(outage.readyAt).toISOString(),provider_delay_ms:failure.delay});
    }
  }
  while(true){
    if(phase.takeSteer())steer();
    const body={model:job.model,reasoning:{effort:job.effort},instructions:'Carry out the ongoing Modeling task using all available tools.',stream:true,store:false,include:['reasoning.encrypted_content'],tools,tool_choice:'auto',input};
    let turn;
    try{
      const checkpoint=await compactContext(body,budget,config,request,contextOptions);
      if(checkpoint.compacted){
        log?.append('context_compaction',{status:'completed',visible_checkpoint:checkpoint.body.input[1]?.content});
        input.splice(0,input.length,...checkpoint.body.input);
        budget=null;compactions++;
      }
      if(phase.takeSteer()){steer();continue;}
      turn=await request({...body,input});
      if(checkpoint.compacted)event({event:'context.resumed',input_tokens:turn.usage.input});
    }catch(error){
      if(error?.message==="provider_blocked")throw error;
      if(phase.takeSteer()){steer();continue;}
      throw error;
    }
    // Retain actual messages, opaque reasoning and tool outputs; only a
    // metered context checkpoint can replace older completed turns.
    budget=contextBudget(turn.usage,input.length+turn.output.length,input.length);
    for(const item of turn.output)if(item.type==='message'&&item.role==='assistant')log?.assistant(item.content,item.id);
    input.push(...turn.output);
    for(const call of turn.output.filter(o=>o.type==='function_call')){
      let output;
      let args;
      try {args=JSON.parse(call.arguments);} catch {output=JSON.stringify({error:'Invalid JSON arguments.'});}
      log?.toolCall(call.call_id,call.name,args??{invalid_json:call.arguments},call.name==='local_shell'?'local':'mcp');
      if(output===undefined){
        if(phase.pending)output=JSON.stringify({interrupted:'fit_deadline'});
        else if(call.name==='local_shell')output=await shell(args.command,trace,call.call_id,phase.signal);
        else if(client.tools.some(t=>t.name===call.name)){
          const res=await client.call(call.name,args);phase.observeTool(call.name,res);output=toolText(res);
        }
        else output=JSON.stringify({error:'Unknown Modeling tool.'});
      }
      log?.toolResult(call.call_id,call.name,output);
      input.push({type:'function_call_output',call_id:call.call_id,output});
    }
    const status=await client.status();phase.observe(status);
    if(complete(job,status))return {...status,task_instruction_sha256:consumedHash,fit_deadline_steered:phase.steered,context_compactions:compactions};
    if(phase.takeSteer()){steer();continue;}
    if(!turn.output.some(o=>o.type==='function_call')){const next=continuePrompt(status);log?.user(next);
      input.push({role:'user',content:[{type:'input_text',text:next}]});}
  }
} finally {
  if(outage)log?.append('provider_recovery',{status:'abandoned',outage_wall_ms:Math.round(performance.now()-outage.started),
    automatic_retries:outage.automatic,manual_retries:outage.manual});
  phase.close();
}
}
