// Prospective outcome policy; only direct native terminal evidence can qualify.
// Never classify free-form assistants, tool outputs, generic invalid requests,
// exceptions or substring matches. No provider text other than the fixed literal.
import {readFileSync} from 'node:fs';
export const BLOCK_POLICY='explicit-provider-block-v1';
export const BLOCK_MESSAGE='Request blocked.';
const block=(kind)=>({policy:BLOCK_POLICY,kind,...(kind==='exact_message'?{message:BLOCK_MESSAGE}:{})});
export function errorBlock(error){
  if(!error||typeof error!=='object'||Array.isArray(error))return null;
  const code=error.code??error.type;
  const confirmed=new Set(["content_policy_violation","content_filter","request_blocked"]);
  if(error.code!=null&&error.type!=null&&error.code!==error.type&&
      !([error.code,error.type].some(x=>confirmed.has(x))&&[error.code,error.type].every(x=>confirmed.has(x)||x==="invalid_request_error")))return null;
  // Do not convert an otherwise identifiable quota/auth/rate/transport error.
  if(error.message===BLOCK_MESSAGE&&(code==null||code==='invalid_request_error'||code==='request_blocked'))return block('exact_message');
  if(confirmed.has(code))return block(code);
  return null;
}
export function responseBlock(event){
  if(event?.type==='error')return errorBlock(event.error??event);
  if(event?.type==='response.failed'&&event.response?.status==='failed')return errorBlock(event.response.error);
  if(event?.type==='response.incomplete'&&event.response?.status==='incomplete'&&event.response.incomplete_details?.reason==='content_filter')return block('content_filter');
  return null;
}
export function sdkBlock(event){
  // The native SDK's failed-turn error is the only supported Codex boundary.
  // An ordinary error item's text or wrapper exception is not this evidence.
  return event?.type==='turn.failed'?errorBlock(event.error):null;
}
export function httpBlock(status,error){return [400,403].includes(status)?errorBlock(error):null;}

// Separate Simple subprocesses share only the disposable native meter. After a
// confirmed block, a newly scheduled role may not issue another request. Already
// in-flight work may terminate normally; the evaluator accounts it separately.
export function recordedBlock(path='/tmp/memebench-provider.jsonl'){
  try {return readFileSync(path,'utf8').split('\n').some(line=>{
    if(!line)return false;try{return JSON.parse(line).provider_block?.policy===BLOCK_POLICY;}catch{return false;}
  });}catch{return false;}
}
