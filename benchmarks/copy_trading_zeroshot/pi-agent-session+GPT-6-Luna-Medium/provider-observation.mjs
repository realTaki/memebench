// Native SDK callbacks only; never change the request destination, authentication,
// response body, retry policy, or transport. This receipt contains no provider
// payload, prompt, headers, URL, token or account identifier.
import {responseBlock} from '../../../tasks/_harbor/provider-block.mjs';
import {appendFileSync} from 'node:fs';
import {randomUUID} from 'node:crypto';

const terminals=new Set(['response.completed','response.done','response.incomplete','response.failed']);
const statuses=new Set(['completed','incomplete','failed','cancelled','queued','in_progress']);
const errors=new Set(['server_error','internal_server_error','rate_limit_exceeded','insufficient_quota',
  'invalid_api_key','authentication_error','permission_denied','context_length_exceeded',
  'invalid_request_error','model_not_found','service_unavailable','overloaded','content_policy_violation','content_filter','request_blocked',
  'subscription_sharing_usage_limit_exceeded','subscription_sharing_workplace_individual_usage_limit_exceeded']);
const integer=x=>Number.isSafeInteger(x)&&x>=0;
const quotaKeys=['x-codex-primary-used-percent','x-codex-secondary-used-percent'];
const quotaNumbers=headers=>Object.fromEntries(quotaKeys.flatMap(k=>{
  // Pi's native ProviderResponse exposes a plain lowercase header record.
  const v=headers?.[k];
  return typeof v==='string'&&/^\d+(?:\.\d+)?$/.test(v)&&Number(v)>=0&&Number(v)<=100?[[k,v]]:[];
}));
const enumValue=(v,allowed)=>v==null?null:allowed.has(v)?v:'other';
const errorCode=e=>enumValue(e?.response?.error?.code??e?.error?.code??e?.code,errors);

export function observePiProvider({path=process.env.MEMEBENCH_PROVIDER_METER??'/tmp/memebench-provider.jsonl',enabled=process.env.MEMEBENCH_HARBOR==='1',requestedModel,role}={}){
  let request=null,terminal=false,httpStatus=null,blocked=false;
  const write=row=>{if(enabled)appendFileSync(path,JSON.stringify(row)+'\n',{encoding:'utf8',mode:0o600});};
  const getRequest=()=>request??=randomUUID();
  return {
    get blocked(){return blocked;},
    // onResponse is the native HTTP callback, if the SDK uses HTTP.
    response(resp){
      const status=resp?.status;
      if(!Number.isInteger(status)||status<100||status>599)return;
      request=randomUUID();terminal=false;httpStatus=status;
      write({event:'http',request,status,quota:quotaNumbers(resp.headers)});
    },
    event(e){
      const block=httpStatus===200?responseBlock(e):null;
      if(block)blocked=true;
      const binding=block?{provider_block:block,requested_model:requestedModel,role}:{};
      if(e?.type==='error'){
        write({event:'provider_error',request:getRequest(),error_code:errorCode(e),...binding});
        return;
      }
      if(!terminals.has(e?.type)||terminal)return;
      terminal=true;
      const r=e.response??{},u=r.usage??{},usage={};
      for(const k of ['input_tokens','output_tokens','total_tokens'])if(integer(u[k]))usage[k]=u[k];
      if(integer(u.input_tokens_details?.cached_tokens))usage.cached_input_tokens=u.input_tokens_details.cached_tokens;
      write({event:e.type,request:getRequest(),
        model:typeof r.model==='string'&&/^[a-z0-9_.-]{1,100}$/i.test(r.model)?r.model:null,
        status:enumValue(r.status,statuses),
        incomplete_reason:['max_output_tokens','content_filter'].includes(r.incomplete_details?.reason)?r.incomplete_details.reason:null,
        ...(e.type==='response.failed'?{error_code:errorCode(e)}:{}),usage,...binding});
    }
  };
}
