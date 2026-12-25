// Incremental *visible* native session evidence, separate from scoring.
// This is an observer, never a transport, conversation store, or tool policy.
import {openSync,closeSync,writeSync,fsyncSync,writeFileSync,constants} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';

export const SESSION_PATH='/tmp/memebench-session.jsonl';
export const SESSION_FILES='/tmp/memebench-session-files';
const INLINE_BYTES=64*1024;
const pathProtected=args=>{try{return credentialPath.test(JSON.stringify(args??null));}catch{return true;}};
const omitted='[omitted: sensitive field]';
const sensitiveKey=/^(?:authorization|auth|access[_-]?token|refresh[_-]?token|id[_-]?token|api[_-]?key|client[_-]?secret|password|secret|credentials?|cookie|encrypted[_-]?content|reasoning(?:_content)?|thinking(?:_content)?)$/i;
const credentialPath=/(?:\/run\/memebench\/native-auth\.json|(?:\.codex|\.pi\/agent)\/auth\.json|context-checkpoint-[a-f0-9-]+\.json|(?:^|[\s/'"])\.env(?:[\s'"]|$))/i;
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
function safeText(value){
  return value
    .replace(/\bBearer\s+[A-Za-z0-9._~+\/=-]+/gi,'Bearer [redacted]')
    .replace(/\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+/g,'[redacted JWT]')
    .replace(/\b(?:sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{15,}|github_pat_[A-Za-z0-9_]{15,})/g,'[redacted key]')
    .replace(/((?:"|')?(?:access[_-]?token|refresh[_-]?token|id[_-]?token|api[_-]?key|client[_-]?secret|password|authorization|cookie|encrypted[_-]?content|thinking[_-]?signature)(?:"|')?\s*[:=]\s*)(?:"[^"\n]*"|'[^'\n]*'|[^\s,;}]+)/gi,'$1[redacted]');
}
function safe(value){
  if(typeof value==='string')return safeText(value);
  if(Array.isArray(value))return value.map(safe);
  if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).map(([key,item])=>[safeText(key),sensitiveKey.test(key)?omitted:safe(item)]));
  return value;
}
function content(value){
  if(typeof value==='string')return [{type:'text',text:value}];
  if(!Array.isArray(value))return [];
  return value.flatMap(part=>{
    if(!part||typeof part!=='object')return [];
    if(['text','input_text','output_text'].includes(part.type)&&typeof part.text==='string')
      return [{type:'text',text:part.text}];
    if(part.type==='refusal'&&typeof part.refusal==='string')return [{type:'refusal',text:part.refusal}];
    if(part.type==='image'&&typeof part.data==='string')return [{type:'image',mime_type:part.mimeType,data:part.data}];
    // Never serialize provider reasoning/thinking blocks or unknown SDK internals.
    return [];
  });
}
function resultContent(result){
  if(typeof result==='string')return {text:result};
  if(!result||typeof result!=='object')return {value:result??null};
  return {content:content(result.content),...(result.structuredContent!==undefined||result.structured_content!==undefined?
    {structured:result.structuredContent??result.structured_content}:{}),
    ...(typeof result.isError==='boolean'?{is_error:result.isError}:{})};
}
function phaseValue(value){
  if(typeof value==='string')try{return phaseValue(JSON.parse(value));}catch{return null;}
  if(!value||typeof value!=='object')return null;
  if(typeof value.phase==='string')return value;
  return phaseValue(value.result??value.structuredContent??value.structured_content??value.content?.[0]?.text);
}

// Null log is useful for existing offline fixtures. Real Modeling runs open
// the host-mounted private file before their first native inference.
export function createSessionLog(path=SESSION_PATH,files=SESSION_FILES){
  const fd=openSync(path,constants.O_WRONLY|constants.O_APPEND|constants.O_NOFOLLOW,0o600);
  const calls=new Map(),blobs=new Set(),turns=new Map();
  let seq=0,failed=false,closed=false,lastPhase,canonical,taskRef;
  function append(event,body={}){
    if(closed||failed)return;
    try{
      let payload=safe(body),encoded=Buffer.from(JSON.stringify(payload),'utf8');
      if(encoded.length>INLINE_BYTES){
        // Keep call IDs and event roles inline; de-duplicate identical large
        // visible outputs independently of the tool invocation ID.
        const key=['result','content','text','visible_checkpoint','summary','args'].find(k=>Object.hasOwn(payload,k));
        if(key)encoded=Buffer.from(JSON.stringify(payload[key]),'utf8');
        const sha=digest(encoded),name=sha+'.json';
        if(!blobs.has(sha)){
          writeFileSync(join(files,name),encoded,{mode:0o600,flag:'wx'});
          blobs.add(sha);
        }
        const ref={file_ref:'session-files/'+name,sha256:sha,bytes:encoded.length,format:'json'};
        if(key)payload[key]=ref;else payload=ref;
      }
      const raw=JSON.stringify({seq:seq+1,at:new Date().toISOString(),event,...payload})+'\n';
      if(writeSync(fd,raw)!==Buffer.byteLength(raw))throw Error('short_session_write');
      ++seq;
    }catch{failed=true;}
  }
  function phase(status){
    const s=phaseValue(status);
    if(!s||!['fit','live','complete','expired'].includes(s.phase)||lastPhase===s.phase)return;
    lastPhase=s.phase;
    append('phase',{phase:s.phase,fit_transition:s.fit_transition??null,submitted:s.submitted??null,remaining_seconds:s.remaining_seconds??null});
  }
  function user(text,agent='modeling'){
    if(typeof text!=='string')return;
    if(text===canonical)append('user_message',{agent,task_instruction_ref:taskRef});
    else append('user_message',{agent,text});
  }
  function assistant(blocks,id,agent='modeling'){
    const visible=content(blocks);
    if(visible.length)append('assistant_message',{agent,id,content:visible});
  }
  function toolCall(id,name,args,system='mcp',agent='modeling'){
    const protectedOutput=pathProtected(args);
    calls.set(agent+':'+id,{name,system,protectedOutput});
    append('tool_call',{agent,id,name,system,args});
  }
  function toolResult(id,name,result,extra={},agent='modeling'){
    const key=agent+':'+id,call=calls.get(key);calls.delete(key);
    const protectedOutput=call?.protectedOutput??pathProtected(extra.args);
    append('tool_result',{agent,id,name,system:call?.system??extra.system??'mcp',...extra,
      result:protectedOutput?{omitted:'sensitive file output'}:resultContent(result)});
    if(!protectedOutput&&['seal_fit','session_status','current_signal','submit_follow'].includes(name))phase(result);
  }
  function pi(e,agent='modeling'){
    if(e?.type==='message_end'){
      const m=e.message;
      if(m?.role==='user'){
        const parts=content(m.content);
        if(parts.every(p=>p.type==='text'))user(parts.map(p=>p.text).join(''),agent);
        else append('user_message',{agent,content:parts});
      } else if(m?.role==='assistant')assistant(m.content,undefined,agent);
    }else if(e?.type==='tool_execution_start'){
      toolCall(e.toolCallId,e.toolName,e.args,['read','bash','write','edit'].includes(e.toolName)?'local':'mcp',agent);
    }else if(e?.type==='tool_execution_end'){
      const r=e.result,exit=r?.structuredContent?.exit_code??r?.details?.exitCode??r?.details?.exit_code;
      toolResult(e.toolCallId,e.toolName,r,{is_error:e.isError===true,exit_code:Number.isSafeInteger(exit)?exit:null},agent);
    }else if(e?.type==='compaction_start'){
      append('context_compaction',{agent,status:'started',reason:e.reason});
    }else if(e?.type==='compaction_end'){
      append('context_compaction',{agent,status:e.aborted?'aborted':e.result?'completed':'failed',reason:e.reason,
        ...(typeof e.result?.summary==='string'?{summary:e.result.summary}:{})});
    }
  }
  function sdk(e,agent='modeling'){
    let turn=turns.get(agent)??0;
    if(e?.type==='thread.started'){append('native_thread',{agent,thread_id:e.thread_id});return;}
    if(e?.type==='turn.started'){++turn;turns.set(agent,turn);append('turn',{agent,number:turn,status:'started'});return;}
    if(['turn.completed','turn.failed'].includes(e?.type)){
      append('turn',{agent,number:turn,status:e.type==='turn.completed'?'completed':'failed'});return;
    }
    const i=e?.item;
    if(!i||!['item.started','item.completed'].includes(e.type))return;
    const id=turn+':'+i.id;
    const args=i.type==='command_execution'?{command:i.command}:i.type==='mcp_tool_call'?i.arguments:
      i.type==='file_change'?{changes:i.changes?.map(c=>({path:c.path,kind:c.kind}))}:undefined;
    const tool=i.type==='mcp_tool_call'?i.tool:i.type;
    const system=i.type==='mcp_tool_call'?'mcp':'local';
    if(['command_execution','file_change','mcp_tool_call'].includes(i.type)){
      if(e.type==='item.started')toolCall(id,tool,args,system,agent);
      else{
        const raw=i.type==='command_execution'?i.aggregated_output:
          i.type==='mcp_tool_call'?i.result??{content:i.error?.message?[{type:'text',text:i.error.message}]:[]}:null;
        // Some native items appear only on completion. Preserve their arguments
        // at that observed event, rather than fabricating an earlier start.
        toolResult(id,tool,raw,{system,status:i.status,...(!calls.has(agent+':'+id)?{start_missing:true,args}:{}),
          ...(Number.isSafeInteger(i.exit_code)?{exit_code:i.exit_code}:{})},agent);
      }
    }else if(e.type==='item.completed'&&i.type==='agent_message')assistant(i.text,id,agent);
    else if(e.type==='item.completed'&&i.type==='web_search')append('web_search_observed',{agent,id});
  }
  return {
    start(job,text){canonical=text;taskRef=seq+1;append('task_instruction',{harness:job.harness,model:job.model,effort:job.effort,version:job.task_instruction_version,
      sha256:job.task_instruction_sha256,text,query_retention:job.fit_seconds?'persisted Modeling query files':'temporary ZeroShot query files; path and audit hash retained, file may be cleaned'});},
    user,assistant,toolCall,toolResult,phase,pi,sdk,append,
    close(status){
      if(closed)return {events:seq,complete:!failed};
      append('harness_end',{status});closed=true;
      try{fsyncSync(fd);}catch{failed=true;}
      try{closeSync(fd);}catch{failed=true;}return {events:seq,complete:!failed};
    },
  };
}
