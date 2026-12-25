// Reference Responses loop: one full run, no per-signal context reset.
import {spawn} from 'node:child_process';
import {createHash,randomUUID} from 'node:crypto';
import {openSync,closeSync,readSync,readFileSync,statSync} from 'node:fs';
import {join} from 'node:path';
import {createModels} from '@earendil-works/pi-ai/models';
import {openaiCodexProvider} from '@earendil-works/pi-ai/providers/openai-codex';
import {stream as codexStream} from '@earendil-works/pi-ai/api/openai-codex-responses';
import {cleanEnv,complete,continuePrompt,cwd,newSessionId,toolText,fitTransition,FIT_STEER,FIT_DEADLINE_REASON} from '../../../tasks/copy_trading_modeling/agent/common.mjs';
import {createNativeLocalTrace,NATIVE_TRACE_PATH} from '../../../tasks/copy_trading_zeroshot/agent/native-local-trace.mjs';
import {resolveNativeOAuth,directReceipt,measuredUsage} from '../../copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/transport.mjs';
import {compactContext,contextConfig,contextBudget,contextEvent} from '../../copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/context.mjs';

const localTool={type:'function',name:'local_shell',description:'Execute a shell command in the persistent local analysis workspace /work. Python, local files, and shell tools are available. Returns output paths and a short preview; inspect files locally as needed.',parameters:{type:'object',properties:{command:{type:'string'}},required:['command'],additionalProperties:false},strict:true};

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
  try {
  const catalog=createModels({authContext:{env:async()=>undefined,fileExists:async()=>false}});
  catalog.setProvider(openaiCodexProvider());
  const model=catalog.getModel('openai-codex',job.model);
  if(!model||model.id!==job.model||model.thinkingLevelMap?.medium!=='medium')throw Error('provider_catalog_missing');
  const configPath=job.model==='gpt-6.1-terra'?'../simple-agent+GPT-6.1-Terra-Medium/config.json':'./config.json';
  const profile=JSON.parse(readFileSync(new URL(configPath,import.meta.url),'utf8'));
  const config=contextConfig(profile,model);
  const tools=[...client.tools.map(t=>({type:'function',name:t.name,description:t.description,parameters:t.inputSchema,strict:false})),localTool];
  const input=[{role:'user',content:[{type:'input_text',text:prompt}]}];
  const sessionId=newSessionId(),trace=createNativeLocalTrace(NATIVE_TRACE_PATH);
  let consumedHash,budget=null,compactions=0;
  const steer=()=>{log?.user(FIT_STEER);input.push({role:'user',content:[{type:'input_text',text:FIT_STEER}]});};
  const event=contextOptions.record??contextEvent;
  async function request(body,maxTokens){
    const token=await resolveNativeOAuth();
    if(phase.pending)throw Error(FIT_DEADLINE_REASON);
    meter.request();
    let terminal;
    const receipt=directReceipt(maxTokens?{record:row=>contextEvent({...row,purpose:'context_compaction'})}:{});
    const answer=await codexStream(model,{messages:[]},{
      apiKey:token,reasoningEffort:job.effort,transport:'sse',sessionId,signal:phase.signal,
      ...(maxTokens?{maxTokens}:{}),
      onPayload:p=>{
        const payload={...p,...body};
        if(!maxTokens&&!consumedHash){consumedHash=createHash('sha256').update(payload.input[0].content[0].text,'utf8').digest('hex');
          if(consumedHash!==job.task_instruction_sha256)throw Error('invalid_task_instruction');}
        return payload;
      },fetch:receipt.fetch,
      onProviderStreamEvent:e=>{receipt.event(e);if(['response.completed','response.done'].includes(e?.type))terminal=e.response;}
    }).result();
    if(answer.stopReason==='error'||answer.stopReason==='aborted'||terminal?.status!=='completed'||!Array.isArray(terminal.output))
      throw Error('provider_terminal_failure');
    meter.observe(terminal.usage);
    return {output:terminal.output,usage:measuredUsage(terminal.usage)};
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
} finally {phase.close();}
}
