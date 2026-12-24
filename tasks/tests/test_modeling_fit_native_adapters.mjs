// Exercise the actual Modeling Pi/Codex adapters with mocked native sessions.
// The mock methods are the supported SDK 1.8.0 / 0.174.0 APIs, not a model proxy.
import assert from 'node:assert/strict';
import {registerHooks} from 'node:module';
import {createHash} from 'node:crypto';
import {FIT_STEER,FIT_DEADLINE_REASON,meter} from '../copy_trading_modeling/agent/common.mjs';

const fixture=globalThis.__modelingNativeFitFixture={};
const asModule=source=>({url:'data:text/javascript,'+encodeURIComponent(source),shortCircuit:true});
const hook=registerHooks({resolve(spec,ctx,next){
  const parent=ctx.parentURL??'';
  if(parent.includes('/copy_trading_modeling/pi-agent-session+GPT-6-Luna-Medium/')&&spec==='@earendil-works/pi-coding-agent')
    return asModule(`
      const f=globalThis.__modelingNativeFitFixture;
      export const ModelRuntime={async create(){return f.runtime}};
      export const SettingsManager={inMemory(){return {}}};
      export const SessionManager={inMemory(){return {}}};
      export class DefaultResourceLoader{async reload(){}};
      export async function createAgentSession(opts){return {session:f.piSession(opts)}};
    `);
  if(parent.includes('/copy_trading_modeling/codex-sdk+GPT-6-Luna-Medium/')){
    if(spec==='@openai/codex-sdk')return asModule('export class Codex {}');
    if(spec.endsWith('/agent/launcher.mjs'))return asModule('export function nativeThread(){return globalThis.__modelingNativeFitFixture.codexThread()}');
    if(spec.endsWith('/agent/auth.mjs'))return asModule('export function assertSubscription(){};export function selectAuth(){return {mode:"oauth"}}');
  }
  return next(spec,ctx);
}});
globalThis.fetch=()=>{throw Error('Network forbidden in this test');};
process.env.MEMEBENCH_HARBOR='0';
const prompt='Offline canonical Modeling instruction.';
const job={model:'gpt-6-luna',effort:'medium',size:1,mcp_url:'http://mcp-server:8000/mcp',task_instruction_sha256:createHash('sha256').update(prompt).digest('hex')};
const initial={phase:'fit',fit_transition:null,remaining_seconds:.08,size:1,submitted:0};
const live={phase:'live',fit_transition:'fit_deadline',remaining_seconds:30,size:1,submitted:0};
const complete={...live,phase:'complete',submitted:1};
try{
  const {run:runPi}=await import('../../benchmarks/copy_trading_modeling/pi-agent-session+GPT-6-Luna-Medium/adapter.mjs');
  let piStarted=0,piAborted=0,piDone=false,resolveFit;const piPrompts=[];
  const model={id:job.model,thinkingLevelMap:{medium:'medium'}};
  fixture.runtime={async refresh(){},isUsingOAuth(){return true;},getModel(){return model;},streamSimple(){}};
  fixture.piSession=({modelRuntime})=>{
    ++piStarted;
    const session={
      messages:[],
      subscribe(){},
      dispose(){},
      prompt(text){
        piPrompts.push(text);
        if(piPrompts.length===1){
          session.messages.push({role:'user',content:text});
          modelRuntime.streamSimple(model,{messages:session.messages});
          return new Promise(resolve=>{resolveFit=resolve;});
        }
        assert.equal(text,FIT_STEER);
        assert.equal(session.messages[0].content,prompt);
        session.messages.push({role:'user',content:text});
        modelRuntime.streamSimple(model,{messages:session.messages});
        session.messages.push({role:'assistant',stopReason:'stop'});
        piDone=true;
        return Promise.resolve();
      },
      async abort(){++piAborted;session.messages.push({role:'assistant',stopReason:'aborted'});resolveFit?.();},
      async steer(){throw Error('Native Pi steer alone must not wait for a running tool');},
    };
    return session;
  };
  const pi=await runPi(job,{tools:[],async status(){return piDone?complete:live;}},meter(),prompt,initial);
  assert.equal(piStarted,1);assert.equal(piAborted,1);assert.deepEqual(piPrompts,[prompt,FIT_STEER]);
  assert.equal(pi.fit_deadline_steered,true);assert.equal(pi.task_instruction_sha256,job.task_instruction_sha256);

  const {run:runCodex}=await import('../../benchmarks/copy_trading_modeling/codex-sdk+GPT-6-Luna-Medium/adapter.mjs');
  process.env.MEMEBENCH_CODEX_BIN='/bin/true';
  let codexCreated=0,codexAborted=0,codexDone=false;const codexPrompts=[];
  fixture.codexThread=()=>{
    ++codexCreated;
    return {async runStreamed(text,{signal}){
      codexPrompts.push(text);
      if(codexPrompts.length===1)return {events:(async function*(){
        yield {type:'thread.started',thread_id:'synthetic-thread'};
        await new Promise((_,reject)=>{
          const abort=()=>{++codexAborted;assert.equal(signal.reason,FIT_DEADLINE_REASON);reject(new Error('aborted native turn'));};
          if(signal.aborted)abort();else signal.addEventListener('abort',abort,{once:true});
        });
      })()};
      assert.equal(text,FIT_STEER);assert.equal(signal,undefined);
      return {events:(async function*(){codexDone=true;yield {type:'turn.completed',usage:{input_tokens:20,output_tokens:4,cached_input_tokens:10}};})()};
    }};
  };
  const codex=await runCodex(job,{tools:[],async status(){return codexDone?complete:live;}},meter(),prompt,initial);
  assert.equal(codexCreated,1);assert.equal(codexAborted,1);assert.deepEqual(codexPrompts,[prompt,FIT_STEER]);
  assert.equal(codex.fit_deadline_steered,true);assert.equal(codex.task_instruction_sha256,job.task_instruction_sha256);
  console.log('PASS actual Pi adapter native abort/same AgentSession; actual Codex adapter AbortSignal/same Thread; actual model/network calls 0');
}finally{
  hook.deregister();
  delete globalThis.__modelingNativeFitFixture;
}
