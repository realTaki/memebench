import {responseBlock,httpBlock,errorBlock,recordedBlock} from '../../../../tasks/_harbor/provider-block.mjs';
import {nativeProfile} from '../../../../tasks/_harbor/native-profile.mjs';
import {step5Profile,step5Model,readStep5Key,step5Wire,step5RestoreOutput,STEP5_PROVIDER} from '../../../../tasks/_harbor/step5-provider.mjs';
import { mkdtemp, rm } from "node:fs/promises";
import { appendFileSync,readFileSync } from "node:fs";
import { createHash, randomUUID } from "node:crypto";
import { ModelRuntime, readStoredCredential } from "@earendil-works/pi-coding-agent";
import { tmpdir } from "node:os";
import { pathToFileURL } from "node:url";
import { join } from "node:path";
import { createModels } from "@earendil-works/pi-ai/models";
import { openaiCodexProvider } from "@earendil-works/pi-ai/providers/openai-codex";
import { stream as codexStream } from "@earendil-works/pi-ai/api/openai-codex-responses";
import { openaiProvider } from "@earendil-works/pi-ai/providers/openai";
import { stream as apiStream } from "@earendil-works/pi-ai/api/openai-responses";
import {compactContext,contextConfig,contextBudget,contextEvent} from "./context.mjs";

export function authMode(env=process.env) {
  const mode=env.MEMEBENCH_SIMPLE_AUTH ?? "oauth";
  if (!["oauth","api-key"].includes(mode)) throw Error("Unknown Simple auth mode");
  return mode;
}

export function apiKey(env=process.env) {
  const key=env.OPENAI_API_KEY;
  if (typeof key!=="string" || !/^sk-[^\s]+$/.test(key)) throw Error("OPENAI_API_KEY is required in API-key mode");
  return key;
}

const ASTRA_63 = "gpt-6.3-astra";
const TERRA_61 = "gpt-6.1-terra";
const SIMPLE_MODELS = ["gpt-6-luna",TERRA_61,"gpt-6.2-sol","gpt-6.2-astra",ASTRA_63,"step-5"];

import topics from "../../../../tasks/copy_trading_zeroshot/agent/topics.json" with {type:"json"};
const tools=Object.freeze(Object.values(topics).flat());
const menus = {parent:["ask_coin","ask_wallet","ask_timing"],coin:tools,wallet:tools,timing:tools};
export function validateBody(body, variant, role, mode="oauth") {
  if (!["oauth","api-key"].includes(mode)) throw Error("Unknown Simple auth mode");
  if (variant!=="simple_agent" || typeof role!=="string" || !Object.hasOwn(menus,role)) throw Error("Role not authorized");
  const keys = ["model","reasoning","instructions","stream","store","include","text","tool_choice","tools","input"];
  if (!body || typeof body!=="object" || Object.keys(body).some(k=>!keys.includes(k)) ||
    !SIMPLE_MODELS.includes(body.model) || (body.model==="step-5"&&mode!=="api-key") || ([ASTRA_63,TERRA_61].includes(body.model) && mode!=="oauth") || body.reasoning?.effort!=="medium" || Object.keys(body.reasoning).length!==1 ||
    body.store!==false || body.stream!==true || typeof body.instructions!=="string" ||
    !Array.isArray(body.input) || body.input.length<1 ||
    !Array.isArray(body.include) || body.include.length!==1 || body.include[0]!=="reasoning.encrypted_content" ||
    !["required","auto","none"].includes(body.tool_choice)) throw Error("Invalid Simple OAuth request");
  if (body.text !== undefined) {
    const fmt = body.text?.format;
    if (role !== "parent" || typeof body.text !== "object" || Object.keys(body.text).length !== 1 ||
        fmt?.type !== "json_schema" || fmt?.strict !== true || typeof fmt?.name !== "string" ||
        fmt?.schema?.type !== "object" || fmt?.schema?.additionalProperties !== false)
      throw Error("Invalid Simple structured output schema");
  }
  const available=[...tools,"local_shell"];
  const groups=role==="parent"?[["specialists",menus.parent],["memebench",available]]:[["memebench",available]];
  if(!Array.isArray(body.tools) || body.tools.length!==groups.length) throw Error("Unexpected tool set");
  for(const [index,[name,allowed]] of groups.entries()){
    const ns=body.tools[index];
    if(ns?.type!=="namespace" || ns.name!==name || !Array.isArray(ns.tools) ||
       ns.tools.length!==allowed.length) throw Error("Unknown or incomplete namespace");
    const seen=new Set();
    for(const t of ns.tools) {
      if(t?.type!=="function" || !allowed.includes(t.name) || seen.has(t.name) ||
         t.parameters?.type!=="object" || t.parameters.additionalProperties!==false) throw Error("Invalid tool schema");
      if(name==="specialists") {
        const props = t.parameters.properties ?? {};
        const req = t.parameters.required ?? [];
        if (t.strict!==true || Object.keys(props).length!==1 || props.prompt?.type!=="string" ||
            !Array.isArray(req) || req.length!==1 || req[0]!=="prompt")
          throw Error("Invalid delegation schema");
      }
      seen.add(t.name);
    }
  }
}

export function measuredUsage(usage) {
  const n = v => Number.isSafeInteger(v) && v>=0 ? v : null;
  const details = usage?.input_tokens_details;
  const ttl = details?.cache_write_tokens_details;
  return {input:n(usage?.input_tokens),output:n(usage?.output_tokens),
          cache_write_tokens:n(details?.cache_write_tokens),
          cache_write_30m_tokens:n(ttl?.ttl_30m_tokens),
          cache_write_12h_tokens:n(ttl?.ttl_12h_tokens),
          cached_input:n(usage?.input_tokens_details?.cached_tokens),
          reasoning:n(usage?.output_tokens_details?.reasoning_tokens),
          total:n(usage?.total_tokens)};
}

async function readInput() {
  const chunks = [];
  for await (const chunk of process.stdin) {
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks));
}

// Native app credential ownership: no duplicate grant, no environment/API-key fallback.
export async function resolveNativeOAuth() {
  const credential=readStoredCredential("openai-codex");
  if (credential?.type!=="oauth") throw Error("Pi openai-codex OAuth is required");
  const dir=await mkdtemp(join(tmpdir(),"meme-simple-oauth-catalog-"));
  let runtime;
  try {
    runtime=await ModelRuntime.create({modelsPath:null,modelsStorePath:join(dir,"catalog"),
      allowModelNetwork:false,refreshOnCreate:false});
    // The native store serializes any normal token refresh; the adapter never copies auth files.
    const resolved=await runtime.getAuth("openai-codex",{env:{}});
    if (!resolved?.auth?.apiKey || resolved.source!=="OAuth") throw Error("OAuth resolution required");
    return resolved.auth.apiKey;
  } finally {
    if (runtime) await runtime.settleCredentialWrites();
    await rm(dir,{recursive:true,force:true});
  }
}

// Diagnostic state is host enums only. Never retain provider messages, arguments,
// error text, response IDs, headers, or payloads in errors or stderr.
const PROVIDER_EVENTS = new Set(["response.completed", "response.done", "response.incomplete", "response.failed", "error"]);
const PROVIDER_STATUSES = new Set(["completed", "incomplete", "failed", "cancelled", "queued", "in_progress"]);
const STOP_REASONS = new Set(["stop", "length", "toolUse", "error", "aborted"]);
const INCOMPLETE_REASONS = new Set(["max_output_tokens", "content_filter"]);
const ERROR_NAMES = new Set(["AbortError", "TimeoutError", "TypeError", "SyntaxError"]);
const enumValue = (value, allowed) => value === undefined || value === null ? "absent" : allowed.has(value) ? value : "other";

// Observe the provider SDK's actual request/terminal events in the Agent container.
// The evaluator no longer authenticates, forwards, or parses model requests.
export const PROVIDER_METER_PATH = "/tmp/memebench-provider.jsonl";
const ERROR_CODES = new Set(["server_error","internal_server_error","rate_limit_exceeded","insufficient_quota",
  "invalid_api_key","authentication_error","permission_denied","context_length_exceeded","invalid_request_error",
  "model_not_found","service_unavailable","overloaded","content_policy_violation","content_filter","request_blocked","subscription_sharing_usage_limit_exceeded",
  "subscription_sharing_workplace_individual_usage_limit_exceeded"]);
const TERMINAL_EVENTS = new Set(["response.completed","response.done","response.incomplete","response.failed"]);
const recordError = e => enumValue(e?.response?.error?.code ?? e?.error?.code ?? e?.code,ERROR_CODES);

// Selected provider diagnostics only. Never record request/auth headers, raw
// error bodies/messages, or request payloads. Missing usage stays unknown.
const HTTP_ERROR_CODES=new Set([...ERROR_CODES,"usage_limit_reached","usage_limit_exceeded","usage_not_included",
  "rate_limit_error","billing_hard_limit_reached","organization_quota_exceeded","account_deactivated"]);
const ERROR_TYPES=new Set([...HTTP_ERROR_CODES,"requests","tokens","request_rate_limit","token_rate_limit"]);
const errorType=e=>enumValue(e?.response?.error?.type??e?.error?.type,ERROR_TYPES);
const numericHeader=v=>typeof v==="string"&&/^\d{1,16}(?:\.\d{1,6})?$/.test(v)?v:null;
// Provider errors can echo user data, paths, or credentials. Never persist a
// free-form string. Keep a message fingerprint, recognizable error category,
// and only fixed Responses field names / numeric indexes for parameter paths.
const ERROR_MESSAGE_KINDS=[
  ["reasoning_missing_following_item",/reasoning.*required following item|reasoning.*missing.*following item/i],
  ["encrypted_reasoning_invalid",/encrypted[_ ]content.*(?:invalid|verif|decrypt|missing|not found)|(?:invalid|verif|decrypt).*encrypted[_ ]content/i],
  ["tool_output_missing",/no tool output|missing (?:function|tool)[_ ](?:call[_ ])?output|tool output.*(?:missing|not found)/i],
  ["tool_output_orphan",/(?:no|missing|unknown) (?:function|tool)[_ ]call|(?:function|tool)[_ ]call.*(?:not found|does not exist)/i],
  ["duplicate_item_or_call",/duplicate|already (?:exists|present)|repeated (?:item|call)/i],
  ["input_item_not_found",/item.*(?:not found|does not exist)|(?:unknown|missing) item/i],
  ["context_length",/context (?:length|window)|maximum context|too many tokens/i],
  ["unsupported_or_invalid_schema",/invalid schema|unsupported schema|invalid (?:tool|function) definition|invalid.*json schema/i],
  ["invalid_type_or_value",/invalid (?:type|value)|expected.*(?:type|string|object|array|integer|boolean)|unsupported (?:type|value)/i],
  ["missing_required_field",/missing required|required (?:parameter|field)|must (?:provide|include)/i]
];
const ERROR_PARAM=/^(?:input|tools|text|reasoning|instructions|store|include|model|tool_choice|max_output_tokens|previous_response_id|prompt_cache_key)(?:\[\d{1,6}\]|\.(?:\d{1,6}|type|id|role|status|content|output|arguments|call_id|namespace|name|encrypted_content|summary|text|input_text|image_url|schema|format|strict|properties|required|additionalProperties))*$/;
const safeParam=v=>typeof v==="string"&&v.length<=160&&ERROR_PARAM.test(v)?v:null;
const safeRequestId=id=>typeof id==="string"&&/^(?:req_[a-f0-9]{16,64}|[a-f0-9]{16,64}|[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12})$/i.test(id)?id:null;
const fingerprint=text=>createHash("sha256").update(text,"utf8").digest("hex");
const INPUT_TYPES=new Set(["message","reasoning","function_call","function_call_output","item_reference"]);
function itemType(item){return item?.type===undefined&&typeof item?.role==="string"?"message":enumValue(item?.type,INPUT_TYPES);}
function rejectedInputShape(payload,param){
  if(!payload||!Array.isArray(payload.input))return null;
  const items=payload.input,types={},ids=new Set(),pending=new Set(),calls=new Set(),outputs=new Set();
  let duplicate_item_ids=0,duplicate_call_ids=0,duplicate_outputs=0,orphan_outputs=0,reasoning_without_encrypted_content=0;
  for(const item of items){
    const type=itemType(item);types[type]=(types[type]??0)+1;
    if(typeof item?.id==="string"){if(ids.has(item.id))duplicate_item_ids++;ids.add(item.id);}
    if(type==="reasoning"&&!(typeof item.encrypted_content==="string"&&item.encrypted_content.length))reasoning_without_encrypted_content++;
    if(type==="function_call"&&typeof item.call_id==="string"){
      if(calls.has(item.call_id))duplicate_call_ids++;
      calls.add(item.call_id);pending.add(item.call_id);
    }
    if(type==="function_call_output"&&typeof item.call_id==="string"){
      if(outputs.has(item.call_id))duplicate_outputs++;
      if(!pending.delete(item.call_id))orphan_outputs++;
      outputs.add(item.call_id);
    }
  }
  const idx=/^input(?:\[(\d+)\]|\.(\d+))/.exec(param??"");
  const item=idx?items[Number(idx[1]??idx[2])]:null;
  const wire=JSON.stringify(payload);
  return {payload_sha256:fingerprint(wire),payload_bytes:Buffer.byteLength(wire),input_items:items.length,input_types:types,
    duplicate_item_ids,duplicate_call_ids,duplicate_outputs,orphan_outputs,pending_calls:pending.size,reasoning_without_encrypted_content,
    error_input_type:item?itemType(item):null,tail_input_types:items.slice(-8).map(itemType)};
}
function errorDetails(error,outer={},payload){
  const message=typeof error?.message==="string"?error.message:typeof outer?.message==="string"?outer.message:null;
  const diagnosticText=message?.slice(0,8192);
  const explicit=safeParam(error?.param??outer?.param);
  const fromMessage=diagnosticText?.match(/\b(?:input|tools)(?:\[\d{1,6}\]|\.\d{1,6})(?:[.\[\]a-zA-Z0-9_]*)/g)?.map(safeParam).find(Boolean);
  const param=explicit??fromMessage??null;
  return {error_param:param,error_message_kind:message===null?"absent":ERROR_MESSAGE_KINDS.find(([,pattern])=>pattern.test(diagnosticText))?.[0]??"other",
    error_message_sha256:message===null?null:fingerprint(message),error_message_bytes:message===null?null:Buffer.byteLength(message),
    ...(payload?{rejected_input:rejectedInputShape(payload,param)}:{})};
}

function observedHeaders(headers){
  const rates={};
  for(const k of ["x-ratelimit-limit-requests","x-ratelimit-limit-tokens","x-ratelimit-remaining-requests",
    "x-ratelimit-remaining-tokens","x-codex-primary-reset-after-seconds","x-codex-secondary-reset-after-seconds",
    "x-codex-primary-window-minutes","x-codex-secondary-window-minutes","x-codex-primary-reset-at","x-codex-secondary-reset-at"]){
    const v=numericHeader(headers.get(k));if(v!==null)rates[k]=v;
  }
  for(const k of ["x-ratelimit-reset-requests","x-ratelimit-reset-tokens"]){
    const v=headers.get(k);
    if(numericHeader(v)!==null||(typeof v==="string"&&v.length<=48&&/^(?:\d+(?:\.\d+)?(?:ms|s|m|h|d))+$/.test(v)))rates[k]=v;
  }
  const retryAfter={};
  const ms=numericHeader(headers.get("retry-after-ms"));if(ms!==null)retryAfter["retry-after-ms"]=ms;
  const after=headers.get("retry-after"),seconds=numericHeader(after);
  if(seconds!==null)retryAfter["retry-after"]=seconds;
  else if(typeof after==="string"&&/^[A-Z][a-z]{2}, \d{2} [A-Z][a-z]{2} \d{4} \d{2}:\d{2}:\d{2} GMT$/.test(after)&&Number.isFinite(Date.parse(after)))
    retryAfter["retry-after"]=new Date(Date.parse(after)).toISOString();
  const id=headers.get("x-request-id");
  return {rate_headers:rates,retry_after:retryAfter,
    provider_request_id:safeRequestId(id)};
}
async function observedHttpError(response,payload){
  // The provider SDK still receives the original response, unconsumed. Only
  // inspect the small JSON error envelope; never persist its contents.
  let error=null,reader;
  try{
    if(/\bjson\b/i.test(response.headers.get("content-type")??"")){
      reader=response.clone().body?.getReader();
      if(reader){const chunks=[];let size=0;
        while(true){const {done,value}=await reader.read();if(done){error=JSON.parse(Buffer.concat(chunks)).error??null;break;}
          size+=value.byteLength;if(size>16384)break;chunks.push(value);}
      }
    }
  }catch{}finally{if(reader)void reader.cancel().catch(()=>{});}
  const resets={};
  for(const k of ["resets_at","resets_in_seconds"]){const v=error?.[k];if(typeof v==="number"&&Number.isFinite(v)&&v>=0)resets[k]=v;}
  const block=httpBlock(response.status,error);
  return {...(block?{provider_block:block}:{}),error_code:enumValue(error?.code,HTTP_ERROR_CODES),error_type:enumValue(error?.type,ERROR_TYPES),error_reset:resets,usage:null,...errorDetails(error,{},payload)};
}

export function directReceipt({mode="oauth",step5,requestedModel,role,fetchOnce=globalThis.fetch,record=process.env.MEMEBENCH_HARBOR==="1"
  ? row=>appendFileSync(PROVIDER_METER_PATH,JSON.stringify(row)+"\n",{mode:0o600}) : ()=>{}}={}) {
  const endpoint=step5?step5.provider_base_url+"/responses":mode==="oauth"?"https://chatgpt.com/backend-api/codex/responses":"https://api.openai.com/v1/responses";
  let request=null, terminalRecorded=false, startedAt=null, startedMono=null, payload=null,httpStatus=null,blocked=false;
  const blockBinding={requested_model:requestedModel,role};
  const timing=()=>{const observedMono=performance.now();return {started_at:startedAt,started_monotonic_ms:startedMono,
    observed_at:new Date().toISOString(),observed_monotonic_ms:observedMono,
    elapsed_ms:Math.max(0,observedMono-startedMono)};};
  return {
    get blocked(){return blocked;},
    payload:value=>{payload=value;}, // SDK callback value; only structural diagnostics on failure
    fetch:async(url,init)=>{
      if(blocked||(role!=="modeling"&&role&&process.env.MEMEBENCH_HARBOR==="1"&&recordedBlock()))throw Error("provider_blocked");
      if(String(url)!==endpoint||init.method!=="POST")throw Error("Unexpected provider endpoint");
      request=randomUUID(); terminalRecorded=false;startedAt=new Date().toISOString();startedMono=performance.now();
      let response;
      try {response=await fetchOnce(url,init);}
      catch(e){record({event:"transport_error",request,...timing(),exception_kind:enumValue(e?.name,ERROR_NAMES),usage:null});throw e;}
      const observed=timing();httpStatus=response.status;
      const details=!response.ok?await observedHttpError(response,payload):{};
      if(details.provider_block)blocked=true;
      record({event:"http",request,status:response.status,...observed,...observedHeaders(response.headers),
        quota:Object.fromEntries(["x-codex-primary-used-percent","x-codex-secondary-used-percent"].flatMap(k=>{
          const v=response.headers.get(k);return v!==null&&/^\d+(?:\.\d+)?$/.test(v)?[[k,v]]:[];
        })),...details,...(details.provider_block?blockBinding:{})});
      return response;
    },
    event:e=>{
      if(!request)return;
      const block=httpStatus===200?responseBlock(e):null;
      if(block)blocked=true;
      const bind=block?{provider_block:block,...blockBinding}:{};
      if(e?.type==="error")record({event:"provider_error",request,...timing(),error_code:recordError(e),error_type:errorType(e),usage:null,
        provider_request_id:safeRequestId(e.request_id??e.error?.request_id),...errorDetails(e.error??e,e,payload),...bind});
      if(terminalRecorded||!TERMINAL_EVENTS.has(e?.type))return;
      terminalRecorded=true;
      const r=e.response??{},u=measuredUsage(r.usage);
      record({event:e.type,request,...timing(),
        model:typeof r.model==="string"&&/^(gpt-[a-z0-9.-]+|step-5(?:-20[a-z0-9.-]+)?)$/.test(r.model)?r.model:null,
        status:enumValue(r.status,PROVIDER_STATUSES),incomplete_reason:enumValue(r.incomplete_details?.reason,INCOMPLETE_REASONS),
        ...(e.type==="response.failed"?{error_code:recordError(e),error_type:errorType(e),
          provider_request_id:safeRequestId(e.request_id??r.error?.request_id),...errorDetails(r.error??e,e,payload)}:{}),
        usage:Object.fromEntries([["input_tokens",u.input],["output_tokens",u.output],["total_tokens",u.total],
          ["cached_input_tokens",u.cached_input],["reasoning_tokens",u.reasoning]].filter(([,v])=>v!==null)),
        usage_reported:r.usage==null?null:true,...bind});
    },
  };
}

// The same bounded native retry policy used by continuous Modeling.
export const AUTO_RETRIES=3, MAX_AUTO_DELAY_MS=60000;
const PERMANENT_LIMIT=/GoUsageLimitError|FreeUsageLimitError|insufficient_quota|usage_not_included|subscription_sharing_.*usage_limit_exceeded|monthly usage limit|available balance|out of budget|quota[ _]exceeded|billing|permission_denied|invalid_api_key|authentication_error|account_deactivated/i;
function delayFromResponse(headers,error,now){
  const delays=[];
  const add=(value,scale)=>{if(value!==null&&value!==undefined&&value!==''&&Number.isFinite(Number(value)))delays.push(Math.max(0,Number(value)*scale));};
  add(headers.get('retry-after-ms'),1);
  const after=headers.get('retry-after');
  if(after!==null&&after!==''){
    if(Number.isFinite(Number(after)))add(after,1000);
    else if(Number.isFinite(Date.parse(after)))delays.push(Math.max(0,Date.parse(after)-now));
  }
  // The native Codex backend reports its reset as epoch seconds.
  if(Number.isFinite(Number(error?.resets_at))&&Number(error.resets_at)>0)delays.push(Math.max(0,Number(error.resets_at)*1000-now));
  add(error?.resets_in_seconds,1000);
  return delays.length?Math.max(...delays):null;
}
export async function httpFailure(response){
  let raw='',error={};
  try{raw=await response.clone().text();error=JSON.parse(raw)?.error??{};}catch{}
  const now=Date.now(),delay=delayFromResponse(response.headers,error,now);
  const status=response.status,description=[error?.code,error?.type,error?.message,raw].join(' ');
  if(status===429&&(errorBlock(error)||["invalid_request_error","context_length_exceeded","model_not_found","content_policy_violation","content_filter","request_blocked"].includes(error?.code??error?.type)))
    return {status,kind:"provider_rejected",retryable:false};
  if(status===429&&(PERMANENT_LIMIT.test(description)||(/usage_limit_reached/i.test(description)&&delay===null)))
    return {status,kind:'quota_denied',retryable:false};
  if([408,429,500,502,503,504].includes(status))
    return {status,kind:status===429?'rate_limited':'provider_unavailable',retryable:true,delay};
  return {status,kind:'provider_rejected',retryable:false};
}

export class ProviderResponseError extends Error {
  constructor(diagnostic, recovery=null) {
    super("Incomplete provider Response");
    this.name = "ProviderResponseError";
    this.diagnostic = Object.freeze(diagnostic);
    this.recovery = recovery;
  }
}

export async function invoke(body,variant,role,token,fetchOnce=globalThis.fetch,noteStatus=()=>{}, deadlineMs=300000, mode="oauth", record, maxTokens) {
  if(!Number.isSafeInteger(deadlineMs)||deadlineMs<1||deadlineMs>2147483647)throw Error("case deadline missing");
  validateBody(body,variant,role,mode);
  const step5=body.model==="step-5"?step5Profile("copy_trading_zeroshot","simple-agent"):null;
  if(mode==="api-key"&&!step5)apiKey({OPENAI_API_KEY:token});
  const provider=step5?STEP5_PROVIDER:mode==="oauth"?"openai-codex":"openai";
  const started=performance.now();
  const models = createModels({authContext:{env:async()=>undefined,fileExists:async()=>false}});
  models.setProvider(mode==="oauth"?openaiCodexProvider():openaiProvider());
  let model=step5?step5Model(step5):models.getModel(provider,body.model);
  if (!model && mode==="oauth" && body.model===ASTRA_63) {
    // pi-ai 1.8.0 predates this catalog entry. Reuse the Codex Responses
    // transport descriptor only; the request goes out as the exact 6.3 slug.
    const descriptor = models.getModel(provider,"gpt-6.2-astra");
    if (descriptor?.api==="openai-codex-responses") {
      model = {...descriptor,id:ASTRA_63,name:"GPT-6.3 Astra"};
    }
  }
  if (!model || model.id!==body.model || model.provider!==provider || model.thinkingLevelMap?.medium!=="medium" ||
      (mode==="api-key" && (model.api!=="openai-responses" || model.baseUrl!==(step5?step5.provider_base_url:"https://api.openai.com/v1")))) throw Error("Exact model/medium unavailable in local provider catalog");

  let terminal, attempts=0, recovery=null;
  let httpStatus=null, eventType="absent", responseStatus="absent", incompleteReason="absent", stopReason="absent";
  const diagnostic = (failure, errorName="absent") => ({
    event:"simple_provider_diagnostic",failure,http_status:httpStatus,
    provider_event:eventType,response_status:responseStatus,
    incomplete_reason:incompleteReason,stop_reason:stopReason,
    exception_kind:errorName,attempt_count:Math.min(attempts,2),
    terminal_output_array:Array.isArray(terminal?.output),
  });
  const selectedStream=mode==="oauth"?codexStream:apiStream;
  const receipt=directReceipt({mode,step5,fetchOnce,record,requestedModel:body.model,role});
  try {
    const answer = await selectedStream(model,{messages:[]},{
      apiKey:token,reasoningEffort:"medium",transport:"sse",maxRetries:0,
      timeoutMs:deadlineMs,signal:AbortSignal.timeout(deadlineMs),
      ...(maxTokens?{maxTokens}:{}),
      ...(process.env.MEMEBENCH_SESSION_ID?{sessionId:process.env.MEMEBENCH_SESSION_ID}:{}),
      onPayload:p=>{
        const payload=step5?step5Wire({...p,...body}):({...p,...body});
        receipt.payload(payload);return payload;
      },
      onProviderStreamEvent:(e)=>{
        receipt.event(e);
        if (PROVIDER_EVENTS.has(e?.type)) {
          eventType=e.type;
          responseStatus=enumValue(e.response?.status,PROVIDER_STATUSES);
          incompleteReason=enumValue(e.response?.incomplete_details?.reason,INCOMPLETE_REASONS);
        }
        // Acceptance is unchanged: failed/incomplete events are diagnostic only.
        if(e.type==="response.completed" || e.type==="response.done") terminal=e.response;
      },
      fetch:async (url,init)=>{
        ++attempts;
        const response = await receipt.fetch(url,init);
        httpStatus=Number.isInteger(response.status) && response.status>=100 && response.status<=599 ? response.status : null;
        noteStatus(response.status);
        if(httpStatus===429)recovery=await httpFailure(response);
        return response;
      },
    }).result();
    stopReason=enumValue(answer.stopReason,STOP_REASONS);
    if(receipt.blocked)throw new ProviderResponseError(diagnostic("provider_blocked"));
    if (!attempts || answer.stopReason==="error" || answer.stopReason==="aborted" ||
        terminal?.status!=="completed" || !Array.isArray(terminal.output)) throw new ProviderResponseError(diagnostic("incomplete_response"),!terminal&&eventType==="absent"?recovery:null);
    // The SDK initializes some counters to 0 when usage is absent. Preserve
    // missing vs zero from the provider's terminal event instead of guessing.
    return {output:step5?step5RestoreOutput(body,terminal.output):terminal.output,usage:measuredUsage(terminal.usage),wall_ms:Math.round(performance.now()-started),auth_mode:mode==="oauth"?"subscription_oauth":"api_key"};
  } catch (error) {
    if (error instanceof ProviderResponseError) throw error;
    // Deliberately omit cause: dependency exceptions may contain sensitive text.
    throw new ProviderResponseError(diagnostic(receipt.blocked?"provider_blocked":"stream_exception",enumValue(error?.name,ERROR_NAMES)),!terminal&&eventType==="absent"?recovery:null);
  }
}

// The one native model transport handles normal and checkpoint requests, under
// the same Agent deadline and stable native session ID/cache key.
export async function invokeSimpleTurn(body,budget,variant,role,token,fetchOnce=globalThis.fetch,noteStatus=()=>{},deadlineMs=300000,mode="oauth",record,options={}) {
  validateBody(body,variant,role,mode);
  const profile=nativeProfile('copy_trading_zeroshot','simple-agent',body.model);
  const catalog=createModels({authContext:{env:async()=>undefined,fileExists:async()=>false}});
  catalog.setProvider(mode==='oauth'?openaiCodexProvider():openaiProvider());
  const model=body.model==='step-5'?step5Model(step5Profile('copy_trading_zeroshot','simple-agent')):catalog.getModel(mode==='oauth'?'openai-codex':'openai',body.model);
  // Astra 6.3 has no exact pinned SDK catalog entry; its native verified
  // provider window lives in its own profile, not the transport fallback.
  if(!model&&body.model!==ASTRA_63)throw Error("simple_context_model_missing");
  const config=contextConfig(profile,model??{id:body.model});
  const start=performance.now();
  const emit=record??(row=>appendFileSync(PROVIDER_METER_PATH,JSON.stringify(row)+"\n",{mode:0o600}));
  let providerAttempts=0;
  const countedFetch=(url,init)=>{providerAttempts++;return fetchOnce(url,init);};
  const remaining=()=>Math.floor(deadlineMs-(performance.now()-start));
  async function request(payload,maxTokens){
    const receipt=maxTokens?row=>emit({...row,purpose:'context_compaction'}):emit;
    for(let retry=0;;retry++){
      if(remaining()<1)throw Error('simple_context_case_deadline');
      try{return await invoke(payload,variant,role,token,countedFetch,noteStatus,remaining(),mode,receipt,maxTokens);}
      catch(error){
        // Only the unsealed rejected HTTP429 may retry. The complete payload,
        // cache/session identity and local tool state remain exactly the same.
        const failure=error instanceof ProviderResponseError&&error.recovery;
        if(failure?.status!==429||!failure.retryable||retry>=AUTO_RETRIES)throw error;
        const delay=failure.delay??Math.min(MAX_AUTO_DELAY_MS,2000*2**retry);
        if(delay>MAX_AUTO_DELAY_MS||delay>=remaining())throw error;
        const readyAt=performance.now()+delay;
        while(performance.now()<readyAt){
          const wait=Math.ceil(readyAt-performance.now());
          if(wait>=remaining())throw error;
          await new Promise(resolve=>setTimeout(resolve,wait));
        }
        if(remaining()<1)throw error;
      }
    }
  }
  const compacted=await compactContext(body,budget,config,request,options);
  const turn=await request(compacted.body);
  if(compacted.compacted)(options.record??contextEvent)({event:"context.resumed",input_tokens:turn.usage.input});
  return {...turn,provider_attempts:providerAttempts,context_budget:contextBudget(turn.usage,compacted.body.input.length+turn.output.length,compacted.body.input.length),
    ...(compacted.compacted?{compacted_input:compacted.body.input,summary_usage:compacted.summary_usage}:{})};
}

if (import.meta.url===pathToFileURL(process.argv[1]??"").href) {
  let status;
  try {
    if (process.argv.length!==4) throw Error("Explicit task mode and role required");
    const [, , variant, role] = process.argv;
    const incoming=await readInput();
    const body=incoming.body;
    const mode=authMode();
    validateBody(body,variant,role,mode); // reject invalid body before touching credentials
    const token=body.model==="step-5"?readStep5Key(step5Profile("copy_trading_zeroshot","simple-agent")):mode==="oauth"?await resolveNativeOAuth():apiKey();
    const request=invokeSimpleTurn.bind(null,body,incoming.budget);
    const result=await request(variant,role,token,globalThis.fetch,(s)=>{status=s;}, Number(process.env.MEMEBENCH_CASE_REMAINING_MS),mode);
    const encoded=JSON.stringify(result);
    process.stdout.write(encoded);
  } catch (error) {
    if (error instanceof ProviderResponseError) process.stderr.write(JSON.stringify(error.diagnostic)+"\n");
    process.stderr.write("Simple provider request did not complete"+(Number.isInteger(status)?` (HTTP ${status})`:" before any accepted HTTP response")+".\n");
    process.exitCode=1;
  }
}
