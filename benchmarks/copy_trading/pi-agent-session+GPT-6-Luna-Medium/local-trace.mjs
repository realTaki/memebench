const usageFields=['requests','metered_requests','input_tokens','cached_input_tokens','output_tokens','total_tokens',
  'reasoning_tokens','cache_write_tokens','cache_write_30m_tokens','cache_write_12h_tokens','max_input_tokens_per_metered_unit'];
// Opt-in, local-only scalar trace. Never serializes model text, tool output or auth.
import fs from 'node:fs';
import path from 'node:path';
import {createHash, createHmac, randomBytes} from 'node:crypto';
import {toolHint, providerHint, providerFacts} from './diagnostics.mjs';
const ROLES=['main','coin','wallet','timing'];
const KEYS=new Set(['path','offset','limit','content','edits','oldText','newText','start','end','start_time','end_time','start_timestamp','end_timestamp','window','window_days','days','interval','timeframe','token','token_address','wallet','wallet_address','address','coin','amount','quantity','count','top_k','period','format']);
const NUMBER_KEYS=new Set(['offset','limit','window','window_days','days','count','top_k','period','start_time','end_time','start_timestamp','end_timestamp','amount','quantity']);
const KINDS=['scratch_missing','scratch_path_rejected','scratch_offset_out_of_range','hint_schema_validation','hint_arguments_decode','unclassified'];
const NONE={event(){},scratch(){},assistant(){},provider(){},report(){},parent(){},relay(){},usage(){},finish(){},close(){}};
function safe(fn,fallback){try{return fn();}catch{return fallback;}}
export function createLocalTrace(spec) {
  if(!spec)return NONE;
  let fd,sequence=0,bytes=0,records=0,closed=false,truncated=false;
  const key=randomBytes(32),pending=new Map(),writes=new Map(),lastSuccess=new Map(),errors=[];
  const hash=s=>createHmac('sha256',key).update(s).digest('hex').slice(0,24);
  const roleOf=r=>ROLES.includes(r)?r:'unknown';
  function value(v,k,depth=0) {
    if(v===null)return {type:'null'};
    if(typeof v==='boolean')return {type:'boolean',value:v};
    if(typeof v==='number')return {type:'number',...(NUMBER_KEYS.has(k)&&Number.isFinite(v)&&Math.abs(v)<=1e15?{value:v}:{finite:Number.isFinite(v)})};
    if(typeof v==='string')return {type:'string',length:v.length,hash:hash(v.slice(0,131072)),...(k==='content'?{line_count:v.split('\n').length}:{}),...(k==='path'?{class:path.isAbsolute(v)?'absolute':v.split('/').includes('..')?'traversal':/^[a-zA-Z0-9_./-]+$/.test(v)?'relative':'other'}:{})};
    if(Array.isArray(v))return {type:'array',length:v.length,...(depth<2?{items:v.slice(0,4).map(x=>value(x,k,depth+1))}:{})};
    if(typeof v==='object')return {type:'object',...(depth<2?{fields:argumentsOf(v,depth+1)}:{})};
    return {type:typeof v==='undefined'?'undefined':'other'};
  }
  function argumentsOf(args,depth=0) {
    if(!args||typeof args!=='object'||Array.isArray(args))return {shape:typeof args};
    const out={};let omitted=0;
    for(const k of Object.keys(args).slice(0,32)) {
      if(KEYS.has(k))out[k]=value(args[k],k,depth);else ++omitted;
    }
    if(omitted)out.omitted_keys=omitted;
    return out;
  }
  function emit(event,data={},terminal=false) {
    if(closed)return;
    if(!terminal&&(records>=2048||bytes>=1024*1024)){truncated=true;return;}
    const line=JSON.stringify({version:1,seq:++sequence,event,...data})+'\n';
    fs.writeSync(fd,line);bytes+=Buffer.byteLength(line);++records;
  }
  try {
    if(typeof spec.path!=='string'||!path.isAbsolute(spec.path)||!spec.path.endsWith('.jsonl'))throw Error();
    // Refuse symlink ancestry and shared existing leaf directories.
    const dir=path.dirname(spec.path);
    let current=path.parse(dir).root;
    for(const part of dir.slice(current.length).split(path.sep).filter(Boolean)) {
      current=path.join(current,part);
      try {const st=fs.lstatSync(current);if(st.isSymbolicLink()||!st.isDirectory())throw Error();}
      catch(e){if(e.code!=='ENOENT')throw e;fs.mkdirSync(current,{mode:0o700});}
    }
    const st=fs.lstatSync(dir);
    if(st.uid!==process.getuid?.())throw Error();
    if((st.mode&0o777)!==0o700)throw Error();
    fd=fs.openSync(spec.path,fs.constants.O_WRONLY|fs.constants.O_CREAT|fs.constants.O_EXCL|fs.constants.O_NOFOLLOW,0o600);
    emit('begin',{protocol:'pi-local-trace-v1',item:Number.isSafeInteger(spec.item)?spec.item:null,
      sample_id:typeof spec.sample_id==='string'||Number.isSafeInteger(spec.sample_id)?{sha256:createHash('sha256').update(String(spec.sample_id)).digest('hex'),length:String(spec.sample_id).length}:null});
  }catch {if(fd!==undefined)safe(()=>fs.closeSync(fd));console.error('Pi local trace unavailable');return NONE;}
  function guarded(fn){return (...args)=>safe(()=>fn(...args));}
  return {
    event:guarded((role,event,allowedNames)=>{
      role=roleOf(role);
      if(!event||!['tool_execution_start','tool_execution_end'].includes(event.type))return;
      const tool=allowedNames.includes(event.toolName)&&/^[a-z_][a-z0-9_]{0,63}$/.test(event.toolName)?event.toolName:'unknown';
      const id=typeof event.toolCallId==='string'?hash(role+'\0'+event.toolCallId):'unknown';
      if(event.type==='tool_execution_start') {
        const args=argumentsOf(event.args),p=typeof event.args?.path==='string'?hash(event.args.path):null;
        if(pending.size<256)pending.set(id,{role,tool,p,args,start_seq:sequence+1});else truncated=true;
        emit('tool_start',{role,tool,call:id,args,prior_same_role_write_seq:p?writes.get(role+'\0'+p)??null:null,
          previous_success_seq:lastSuccess.get(role)??null});
      }else {
        const p=pending.get(id),ok=event.isError!==true;
        const kind=ok?null:p?.scratchKind??toolHint(event.result);
        const endSeq=sequence+1;
        emit('tool_end',{role,tool,call:id,ok,kind,start_seq:p?.start_seq??null,
          elapsed_ms:Number.isFinite(event.durationMs)?Math.max(0,Math.round(event.durationMs)):null});
        if(ok) {
          lastSuccess.set(role,endSeq);
          if(tool==='write'&&p?.p)writes.set(role+'\0'+p.p,endSeq);
          for(const err of errors)if(err.role===role&&err.next_success_seq===null)err.next_success_seq=endSeq;
        }else if(errors.length<64)errors.push({role,tool,kind,error_seq:endSeq,previous_success_seq:lastSuccess.get(role)??null,next_success_seq:null});
        pending.delete(id);
      }
    }),
    scratch:guarded((role,event)=>{
      const id=typeof event?.id==='string'?hash(roleOf(role)+'\0'+event.id):'unknown';
      const p=pending.get(id);if(p&&!event.ok)p.scratchKind=KINDS.includes(event.kind)?event.kind:'unclassified';
    }),
    relay:guarded((role,tool,stage)=>emit('relay',{role:roleOf(role),tool:typeof tool==='string'&&/^[a-z_][a-z0-9_]{0,63}$/.test(tool)?tool:'unknown',stage:['queued','dispatched','received','error'].includes(stage)?stage:'error'})),
    parent:guarded(out=>emit('parent_decision',{prediction:typeof out?.prediction==='boolean'?out.prediction:null})),
    assistant:guarded((role,m)=>emit('assistant_end',{role:roleOf(role),stop_reason:['stop','length','toolUse','error','aborted'].includes(m?.stopReason)?m.stopReason:'other',provider_hint:m?.stopReason==='error'?providerHint(m?.errorMessage):null,
      text_chars:Array.isArray(m?.content)?m.content.filter(x=>x?.type==='text'&&typeof x.text==='string').reduce((n,x)=>n+x.text.length,0):null})),
    provider:guarded((role,facts)=>emit('provider_status',{role:roleOf(role),...providerFacts(facts)})),
    report:guarded((role,out)=>emit('validated_report',{role:roleOf(role),result:typeof out?.result==='boolean'?out.result:null,evidence_count:Array.isArray(out?.evidence)?out.evidence.length:null,citation_status:['partial','unverified'].includes(out?.citation_status)?out.citation_status:'verified'})),
    usage:guarded((role,usage)=>{const u={};for(const k of usageFields)u[k]=Number.isSafeInteger(usage?.[k])&&usage[k]>=0?usage[k]:null;emit('usage',{role:roleOf(role),usage:u});}),
    finish:guarded((state,follow,usage,recovery)=>{
      const u={};for(const k of usageFields)u[k]=Number.isSafeInteger(usage?.[k])&&usage[k]>=0?usage[k]:null;
      emit('finish',{state:['decided','error','timeout'].includes(state)?state:'error',follow:typeof follow==='boolean'?follow:null,usage:u,first_tool_error:errors[0]??null,tool_errors:errors,
        recovery:recovery?{role:roleOf(recovery.role),kind:KINDS.includes(recovery.kind)?recovery.kind:'unclassified',recovered:recovery.recovered===true}:null,truncated},true);
    }),
    close:guarded(()=>{if(!closed){fs.closeSync(fd);closed=true;}}),
  };
}
