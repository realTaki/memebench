// Reference Responses loop: one full run, no per-signal context reset.
import {spawn} from 'node:child_process';
import {createHash} from 'node:crypto';
import {createModels} from '@earendil-works/pi-ai/models';
import {openaiCodexProvider} from '@earendil-works/pi-ai/providers/openai-codex';
import {stream as codexStream} from '@earendil-works/pi-ai/api/openai-codex-responses';
import {cleanEnv,complete,continuePrompt,cwd,newSessionId,toolText} from '../../../tasks/copy_trading_modeling/agent/common.mjs';
import {createNativeLocalTrace,NATIVE_TRACE_PATH} from '../../../tasks/copy_trading_zeroshot/agent/native-local-trace.mjs';
import {resolveNativeOAuth,directReceipt} from '../../copy_trading_zeroshot/simple-agent+GPT-6-Luna-Medium/agent/transport.mjs';

const localTool={type:'function',name:'local_shell',description:'Execute a shell command in the persistent local analysis workspace /work. Python, local files, and shell tools are available.',parameters:{type:'object',properties:{command:{type:'string'}},required:['command'],additionalProperties:false},strict:true};

async function shell(command,trace,id){
  if(typeof command!=='string')return JSON.stringify({error:'command must be a string'});
  trace.pi('modeling',{type:'tool_execution_start',toolName:'bash',toolCallId:id,args:{command}},cwd);
  const started=performance.now();
  return new Promise(resolve=>{
    const p=spawn('bash',['-lc',command],{cwd,env:cleanEnv(),stdio:['ignore','pipe','pipe']});
    let stdout='',stderr='';
    p.stdout.setEncoding('utf8');p.stderr.setEncoding('utf8');
    p.stdout.on('data',s=>{stdout+=s;});p.stderr.on('data',s=>{stderr+=s;});
    p.on('error',()=>{resolve(JSON.stringify({error:'local_shell_start_failed'}));});
    p.on('close',(code,signal)=>{
      const output=JSON.stringify({exit_code:code,signal,stdout,stderr});
      trace.pi('modeling',{type:'tool_execution_end',toolName:'bash',toolCallId:id,isError:code!==0,
        durationMs:performance.now()-started,result:{structuredContent:{exit_code:code,output}}},cwd);
      resolve(output);
    });
  });
}

export async function run(job,client,meter,prompt){
  const catalog=createModels({authContext:{env:async()=>undefined,fileExists:async()=>false}});
  catalog.setProvider(openaiCodexProvider());
  const model=catalog.getModel('openai-codex',job.model);
  if(!model||model.id!==job.model||model.thinkingLevelMap?.medium!=='medium')throw Error('provider_catalog_missing');
  const tools=[...client.tools.map(t=>({type:'function',name:t.name,description:t.description,parameters:t.inputSchema,strict:false})),localTool];
  const input=[{role:'user',content:[{type:'input_text',text:prompt}]}];
  const sessionId=newSessionId(),trace=createNativeLocalTrace(NATIVE_TRACE_PATH);
  let consumedHash;
  while(true){
    meter.request();
    let terminal;
    const body={model:job.model,reasoning:{effort:job.effort},instructions:'Carry out the ongoing Modeling task using all available tools.',stream:true,store:false,include:['reasoning.encrypted_content'],tools,tool_choice:'auto',input};
    const receipt=directReceipt();
    const token=await resolveNativeOAuth();
    const answer=await codexStream(model,{messages:[]},{
      apiKey:token,reasoningEffort:job.effort,transport:'sse',sessionId,
      onPayload:p=>{
        const payload={...p,...body};
        if(!consumedHash){consumedHash=createHash('sha256').update(payload.input[0].content[0].text,'utf8').digest('hex');
          if(consumedHash!==job.task_instruction_sha256)throw Error('invalid_task_instruction');}
        return payload;
      },fetch:receipt.fetch,
      onProviderStreamEvent:e=>{receipt.event(e);if(['response.completed','response.done'].includes(e?.type))terminal=e.response;}
    }).result();
    if(answer.stopReason==='error'||answer.stopReason==='aborted'||terminal?.status!=='completed'||!Array.isArray(terminal.output))throw Error('provider_terminal_failure');
    meter.observe(terminal.usage);
    // Retain actual messages, reasoning/encrypted content and tool outputs throughout the run.
    input.push(...terminal.output);
    for(const call of terminal.output.filter(o=>o.type==='function_call')){
      let output;
      let args;
      try {args=JSON.parse(call.arguments);} catch {output=JSON.stringify({error:'Invalid JSON arguments.'});}
      if(output===undefined){
        if(call.name==='local_shell')output=await shell(args.command,trace,call.call_id);
        else if(client.tools.some(t=>t.name===call.name))output=toolText(await client.call(call.name,args));
        else output=JSON.stringify({error:'Unknown Modeling tool.'});
      }
      input.push({type:'function_call_output',call_id:call.call_id,output});
    }
    const status=await client.status();
    if(complete(job,status))return {...status,task_instruction_sha256:consumedHash};
    // Only continue the same session when the model actually stops before the evaluator's completion.
    if(!terminal.output.some(o=>o.type==='function_call'))
      input.push({role:'user',content:[{type:'input_text',text:continuePrompt(status)}]});
  }
}
