import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {readFileSync} from 'node:fs';
import {dirname,join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {randomUUID} from 'node:crypto';

export const here=dirname(fileURLToPath(import.meta.url));
export const cwd='/work';
export const relayURL='http://mcp-server:8000/backend-api/codex/responses';
export const marker='eyJhbGciOiJub25lIn0.'+Buffer.from(JSON.stringify({'https://api.openai.com/auth':{chatgpt_account_id:'memebench-relay'}})).toString('base64')+'.memebench';
export const harnesses=['simple-agent','pi-agent-session','codex-sdk'];

export function verifyJob(job) {
  if (!harnesses.includes(job.harness) || job.model!=='gpt-6-luna' || job.effort!=='medium' ||
      !Number.isSafeInteger(job.seed) || !Number.isSafeInteger(job.size) || job.size<=0 ||
      job.fit_seconds!==1800 || job.shared_live_seconds!==30*job.size ||
      job.mcp_url!=='http://mcp-server:8000/mcp') throw Error('invalid_job');
  return job;
}

export function prompt(job){
  return readFileSync(join(here,'prompt.txt'),'utf8')+
    `\nThis run: seed=${job.seed}, ${job.size} chronological questions, fit ${job.fit_seconds}s, shared live ${job.shared_live_seconds}s.\n`;
}
export function continuePrompt(s){
  return `The evaluator reports phase=${s.phase}, submitted=${s.submitted}/${s.size}. Continue this same persistent session from its current state until all required decisions are accepted. Use session_status and current_signal as appropriate. Do not start over.`;
}
export function cleanEnv() {
  return Object.fromEntries(Object.entries(process.env).filter(([k])=>!/(?:API_KEY|ACCESS_TOKEN|AUTH_TOKEN|SECRET|PASSWORD)$/i.test(k)));
}
export async function relayFetch(url,options){
  if(String(url)!=='https://chatgpt.com/backend-api/codex/responses') throw Error('unexpected_provider_endpoint');
  const headers=new Headers(options.headers);
  headers.set('authorization','Bearer memebench-container-relay');
  return fetch(relayURL,{...options,headers,redirect:'error'});
}

export async function bridge(){
  const p=spawn(process.env.PYTHON||'python3',[join(here,'bridge.py')],{cwd,env:cleanEnv(),stdio:['pipe','pipe','inherit']});
  p.stdin.on('error',()=>{});
  const closed=new Promise(resolve=>{p.on('error',()=>resolve(-1));p.on('close',resolve);});
  const reader=createInterface({input:p.stdout});
  const iter=reader[Symbol.asyncIterator]();
  async function receive(){
    const v=await iter.next();
    if(v.done)throw Error('mcp_transport_closed');
    return JSON.parse(v.value);
  }
  const inv=await receive();
  if(!Array.isArray(inv.tools)||!inv.tools.some(t=>t.name==='session_status'))throw Error('invalid_modeling_inventory');
  let serial=Promise.resolve(),next=0;
  function call(name,args={}){
    const operation=serial.then(async()=>{
      const id=++next;
      p.stdin.write(JSON.stringify({id,name,arguments:args})+'\n');
      const response=await receive();
      if(response.id!==id||response.transport_error)throw Error('mcp_transport_error');
      return response.result;
    });
    serial=operation.catch(()=>{});
    return operation;
  }
  async function status(){
    const res=await call('session_status',{});
    if(res.isError)throw Error('evaluator_status_error');
    const value=res.structuredContent?.result??res.structuredContent??JSON.parse(res.content[0].text);
    if(!value||typeof value.phase!=='string'||!Number.isSafeInteger(value.submitted)||!Number.isSafeInteger(value.size))throw Error('invalid_evaluator_status');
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
