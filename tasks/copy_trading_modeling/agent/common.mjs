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
    'invalid_task_instruction','invalid_modeling_inventory','evaluator_size_mismatch','evaluator_incomplete','provider_terminal_failure','provider_blocked',
    'mcp_recovery_state_mismatch','provider_catalog_missing','native_pi_oauth_missing','sdk_turn_failed','pi_turn_failed','unexpected_provider_endpoint'];
  const reason=allowed.includes(error?.message)?error.message:'native_harness_error';
  return {event:'modeling_native_error',harness,reason,exception_kind:jsKind(error),
    ...(error instanceof McpBridgeError?{fault:error.fault}:{})};
}

// A dropped participant-to-MCP transport must not discard a persistent
// model's hundreds of already accepted decisions. The evaluator, not the
// bridge process, owns the run and deadline. Only current_signal is retried:
// it returns the existing pending signal if the first response was lost.
const CONNECTION_KINDS=new Set(['ReadError','WriteError','ConnectError','CloseError','RemoteProtocolError',
  'ReadTimeout','WriteTimeout','ConnectTimeout','EndOfStream','BrokenResourceError','ClosedResourceError',
  'BrokenPipeError','ConnectionResetError','ConnectionError']);
const DISCONNECT_CODES=new Set(['EPIPE','ECONNRESET','ERR_STREAM_DESTROYED','ERR_STREAM_PREMATURE_CLOSE']);
function disconnected(error){
  if(!(error instanceof McpBridgeError))return false;
  const f=error.fault;
  return f?.tool==='current_signal'&&(
    (error.message==='mcp_transport_closed'&&f.stage==='read_response')||
    (['write_request','read_response'].includes(f.stage)&&DISCONNECT_CODES.has(f.pipe_error))||
    (f.stage==='bridge_reported_error'&&f.bridge_stage==='call_tool'&&f.exception_kinds?.length>0&&
     f.exception_kinds.every(k=>CONNECTION_KINDS.has(k))));
}
function sameLiveEvaluator(before,after){
  const stable=['seed','size','paper_sample','cutoff','fit_seconds','shared_live_seconds','fit_transition','submitted'];
  const oldTime=Date.parse(before.history_cutoff),newTime=Date.parse(after.history_cutoff);
  return before.phase==='live'&&after.phase==='live'&&stable.every(k=>before[k]!==undefined&&before[k]===after[k])&&
    Number.isSafeInteger(after.submitted)&&after.submitted<after.size&&
    Number.isFinite(oldTime)&&Number.isFinite(newTime)&&newTime>=oldTime&&
    (newTime>oldTime||after.history_before_block>=before.history_before_block)&&
    Number.isFinite(before.remaining_seconds)&&Number.isFinite(after.remaining_seconds)&&
    after.remaining_seconds>0&&after.remaining_seconds<=before.remaining_seconds;
}
function toolValue(res){
  return res?.structuredContent?.result??res?.structuredContent??JSON.parse(res?.content?.[0]?.text??'null');
}
export async function reconnectingBridge(open,onRecovery=()=>{}){
  let active=await open(),known=null,serial=Promise.resolve();
  const tools=active.tools,inventory=JSON.stringify(tools);
  function queue(fn){
    const operation=serial.then(fn);serial=operation.catch(()=>{});return operation;
  }
  function mismatch(){
    return new McpBridgeError('mcp_recovery_state_mismatch',{stage:'recovery_status',tool:'current_signal'});
  }
  function status(){return queue(async()=>{known=await active.status();return known;});}
  function call(name,args={}){return queue(async()=>{
    // Do not replay a mutating operation. Until another evaluator status has
    // confirmed it, an attempted submit/fit transition invalidates our checkpoint.
    if(['submit_follow','seal_fit'].includes(name))known=null;
    const before=known;
    try{return await active.call(name,args);}
    catch(error){
      if(name!=='current_signal'||!args||Array.isArray(args)||typeof args!=='object'||Object.keys(args).length!==0||
         before?.phase!=='live'||!disconnected(error))throw error;
      onRecovery({status:'reconnecting',tool:name,submitted:before.submitted,fault:error.fault});
      try{
        const retired=active;active=null;
        await retired.close();
        active=await open();
        if(JSON.stringify(active.tools)!==inventory)throw mismatch();
        const after=await active.status();
        if(!sameLiveEvaluator(before,after))throw mismatch();
        known=after;
        // The same evaluator serializes dispatch. A lost response after
        // issuance has the same pending ordinal; there is no submit replay.
        const result=await active.call(name,args);
        if(!result.isError&&toolValue(result)?.signal?.ordinal!==after.submitted+1)throw mismatch();
        onRecovery({status:result.isError?'tool_error':'recovered',tool:name,submitted:after.submitted});
        return result;
      }catch(recoveryError){
        onRecovery({status:'failed',tool:name,submitted:before.submitted,
          ...(recoveryError instanceof McpBridgeError?{fault:recoveryError.fault}:{})});
        throw recoveryError;
      }
    }
  });}
  return {tools,call,status,close:()=>queue(async()=>{if(active)await active.close();})};
}
export async function bridge(onRecovery){
  return reconnectingBridge(()=>{
    const p=spawn(process.env.PYTHON||'python3',[join(here,'bridge.py')],{cwd,env:cleanEnv(),stdio:['pipe','pipe','inherit']});
    return bridgeClient(p);
  },onRecovery);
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
