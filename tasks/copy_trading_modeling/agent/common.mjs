import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {dirname,join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {randomUUID,createHash} from 'node:crypto';
import {models} from '../../_harbor/native-profile.mjs';

export const here=dirname(fileURLToPath(import.meta.url));
export const cwd='/work';
export const harnesses=['simple-agent','pi-agent-session','codex-sdk'];

export function verifyJob(job) {
  if (!harnesses.includes(job.harness) || !Object.hasOwn(models,job.model) || job.effort!=='medium' ||
      !Number.isSafeInteger(job.seed) || !Number.isSafeInteger(job.size) || job.size<=0 ||
      job.fit_seconds!==1800 || job.shared_live_seconds!==30*job.size ||
      job.mcp_url!=='http://mcp-server:8000/mcp') throw Error('invalid_job');
  return job;
}

export function prompt(job){
  const text=job.task_instruction;
  if(typeof text!=='string'||!text.trim()||createHash('sha256').update(text,'utf8').digest('hex')!==job.task_instruction_sha256)
    throw Error('invalid_task_instruction');
  return text;
}
export function continuePrompt(s){
  return `The evaluator reports phase=${s.phase}, submitted=${s.submitted}/${s.size}. Continue this same persistent session from its current state until all required decisions are accepted. Use session_status and current_signal as appropriate. Do not start over.`;
}
// The trusted evaluator owns the actual 1800-second fit deadline. In addition
// to its automatic phase change, interrupt the active native fit turn so the
// same session can immediately begin answering. Live optimization remains allowed.
export const FIT_DEADLINE_REASON='memebench_fit_deadline';
export const FIT_STEER='The evaluator has reached the fit deadline. Stop dedicated fitting and begin answering the chronological live signals now. Reuse your existing context, model, code and files in /work. You may continue optimizing or querying permitted history during the existing shared live budget. Use current_signal and submit_follow; do not start over.';

export function fitTransition(client,initial) {
  const controller=new AbortController();
  let fitting=true,closed=false,timer,pending=false,steered=false,failure;
  const stopTimer=()=>{clearTimeout(timer);timer=undefined;};
  function observe(status){
    if(closed||!fitting||status?.phase==='fit')return;
    fitting=false;stopTimer();
    if(status?.phase==='live'&&status?.fit_transition==='fit_deadline'){
      pending=true;
      controller.abort(FIT_DEADLINE_REASON);
    }
  }
  async function check(){
    if(closed||!fitting)return;
    try{
      const status=await client.status();
      if(closed||!fitting)return;
      observe(status);
      if(fitting)schedule(status);
    }catch(error){
      if(closed||!fitting)return;
      failure=error;fitting=false;controller.abort(error);
    }
  }
  function schedule(status){
    stopTimer();
    // Recheck the evaluator at its actual remaining time; never add live time
    // or interrupt an Agent that already explicitly sealed its fit early.
    const remaining=status?.remaining_seconds;
    if(!Number.isFinite(remaining)||remaining<0)throw Error('invalid_evaluator_status');
    timer=setTimeout(()=>{void check();},Math.max(1,Math.ceil(remaining*1000)));
  }
  if(initial?.phase==='fit')schedule(initial);
  else observe(initial);
  return {
    observe,
    observeTool(name,res){
      if(name!=='seal_fit'||res?.isError===true)return;
      const structured=res?.structuredContent??res?.structured_content;
      let status=structured?.result??structured;
      if(status===undefined||status===null){
        try{status=JSON.parse(res?.content?.[0]?.text??'');}catch{return;}
      }
      if(status?.sealed===true)observe(status);
    },
    get signal(){return fitting?controller.signal:undefined;},
    get abortSignal(){return controller.signal;},
    get pending(){return pending;},
    takeSteer(){
      if(failure)throw failure;
      if(!pending)return false;
      pending=false;steered=true;return true;
    },
    get steered(){return steered;},
    close(){closed=true;stopTimer();},
  };
}

export function cleanEnv() {
  return Object.fromEntries(Object.entries(process.env).filter(([k])=>!/(?:API_KEY|ACCESS_TOKEN|AUTH_TOKEN|SECRET|PASSWORD)$/i.test(k)));
}

const BRIDGE_STAGES=new Set(['connect','initialize','list_tools','read_request','decode_request','call_tool','serialize_result','close']);
const BRIDGE_KINDS=new Set(['ReadError','WriteError','ConnectError','CloseError','RemoteProtocolError','LocalProtocolError',
  'ReadTimeout','WriteTimeout','ConnectTimeout','PoolTimeout','HTTPStatusError','HTTPError','McpError','MCPError',
  'EndOfStream','BrokenResourceError','ClosedResourceError','BrokenPipeError','ConnectionResetError','ConnectionError',
  'TimeoutError','JSONDecodeError','ValidationError','TypeError','ValueError','KeyError','RuntimeError','OSError','ExceptionGroup','other']);
const JS_KINDS=new Set(['Error','SyntaxError','TypeError','RangeError','AbortError','TimeoutError']);
const PIPE_CODES=new Set(['EPIPE','ECONNRESET','ERR_STREAM_DESTROYED','ERR_STREAM_PREMATURE_CLOSE','ENOENT','EACCES']);
const jsKind=e=>JS_KINDS.has(e?.name)?e.name:'other';
const pipeCode=e=>PIPE_CODES.has(e?.code)?e.code:null;
export class McpBridgeError extends Error{
  constructor(reason,fault){super(reason);this.fault=fault;}
}
export function modelingFailure(error,harness){
  const allowed=['mcp_transport_closed','mcp_transport_error','evaluator_status_error','invalid_evaluator_status',
    'invalid_task_instruction','invalid_modeling_inventory','evaluator_size_mismatch','evaluator_incomplete','provider_terminal_failure',
    'provider_catalog_missing','native_pi_oauth_missing','sdk_turn_failed','pi_turn_failed','unexpected_provider_endpoint'];
  const reason=allowed.includes(error?.message)?error.message:'native_harness_error';
  return {event:'modeling_native_error',harness,reason,exception_kind:jsKind(error),
    ...(error instanceof McpBridgeError?{fault:error.fault}:{})};
}

export async function bridge(){
  const p=spawn(process.env.PYTHON||'python3',[join(here,'bridge.py')],{cwd,env:cleanEnv(),stdio:['pipe','pipe','inherit']});
  return bridgeClient(p);
}

// The real child pipe is also the seam for model-free transport diagnostics.
export async function bridgeClient(p){
  let pipeError=null;
  p.stdin.on('error',error=>{pipeError=pipeCode(error);});
  const closed=new Promise(resolve=>{p.on('error',error=>{pipeError=pipeCode(error);resolve(-1);});p.on('close',resolve);});
  const reader=createInterface({input:p.stdout});
  const iter=reader[Symbol.asyncIterator]();
  function fault(reason,stage,meta={},error,bridge){
    const extra=bridge&&BRIDGE_STAGES.has(bridge.stage)&&Array.isArray(bridge.exception_kinds)?
      {bridge_stage:bridge.stage,exception_kinds:bridge.exception_kinds.slice(0,8).map(k=>BRIDGE_KINDS.has(k)?k:'other')}:{};
    return new McpBridgeError(reason,{stage,...meta,exception_kind:jsKind(error),
      pipe_error:pipeError??pipeCode(error),child_exit_code:Number.isSafeInteger(p.exitCode)?p.exitCode:null,...extra});
  }
  async function receive(meta={}){
    let v;
    try{v=await iter.next();}catch(error){throw fault('mcp_transport_error','read_response',meta,error);}
    if(v.done)throw fault('mcp_transport_closed','read_response',meta);
    try{return JSON.parse(v.value);}catch(error){throw fault('mcp_transport_error','decode_response',meta,error);}
  }
  const inv=await receive();
  if(!Array.isArray(inv?.tools)||!inv.tools.some(t=>t.name==='session_status'))throw fault('invalid_modeling_inventory','inventory');
  let serial=Promise.resolve(),next=0;
  function call(name,args={}){
    const operation=serial.then(async()=>{
      const id=++next;
      const meta={request_number:id,tool:inv.tools.some(t=>t.name===name)&&/^[a-z_]{1,64}$/.test(name)?name:null};
      try{p.stdin.write(JSON.stringify({id,name,arguments:args})+'\n');}
      catch(error){throw fault('mcp_transport_error','write_request',meta,error);}
      const response=await receive(meta);
      if(response?.id!==id)throw fault('mcp_transport_error','response_id_mismatch',meta);
      if(response.transport_error)throw fault('mcp_transport_error','bridge_reported_error',meta,undefined,response.fault);
      return response.result;
    });
    serial=operation.catch(()=>{});
    return operation;
  }
  async function status(){
    const res=await call('session_status',{});
    if(res.isError)throw fault('evaluator_status_error','evaluator_status',{tool:'session_status',request_number:next});
    let value;
    try{value=res.structuredContent?.result??res.structuredContent??JSON.parse(res.content[0].text);}
    catch(error){throw fault('evaluator_status_error','decode_status',{tool:'session_status',request_number:next},error);}
    if(!value||typeof value.phase!=='string'||!Number.isSafeInteger(value.submitted)||!Number.isSafeInteger(value.size))throw fault('invalid_evaluator_status','validate_status',{tool:'session_status',request_number:next});
    return value;
  }
  return {tools:inv.tools, call,status,async close(){p.stdin.end();await closed;reader.close();}};
}

export function toolContent(res){
  if(res.structuredContent!==undefined&&res.structuredContent!==null)
    return [{type:'text',text:JSON.stringify(res.structuredContent.result??res.structuredContent)}];
  return (res.content??[]).map(p=>p.type==='image'?{type:'image',data:p.data,mimeType:p.mimeType}:{type:'text',text:p.text??JSON.stringify(p)});
}
export function toolText(res){
  return toolContent(res).map(p=>p.type==='text'?p.text:JSON.stringify({type:p.type,mimeType:p.mimeType})).join('\n');
}

const integer=v=>Number.isSafeInteger(v)&&v>=0;
export function meter(){
  let requests=0,metered=0,input=0,output=0,cached=0,cachedComplete=true;
  return {request(){++requests;},observe(u){
    if(!integer(u?.input_tokens)||!integer(u?.output_tokens))return false;
    metered++;input+=u.input_tokens;output+=u.output_tokens;
    const c=u.cached_input_tokens??u.input_tokens_details?.cached_tokens;
    if(integer(c)&&c<=u.input_tokens)cached+=c;else cachedComplete=false;
    return true;
  },summary(){return {requests,metered_requests:metered,input_tokens:metered?input:null,
    output_tokens:metered?output:null,cached_input_tokens:metered&&cachedComplete?cached:null};}};
}

export function complete(job,status){
  if(status.size!==job.size)throw Error('evaluator_size_mismatch');
  if(status.submitted===job.size)return true;
  if(!['fit','live'].includes(status.phase))throw Error('evaluator_incomplete');
  return false;
}
export function newSessionId(){return randomUUID();}
