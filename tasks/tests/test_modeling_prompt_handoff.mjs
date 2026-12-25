// No-model integration fixture: production Modeling adapters, fake native SDK
// boundaries only. No credential read, socket, model request or telemetry write.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {registerHooks} from 'node:module';
import {test} from 'node:test';
import {verifyJob,prompt,meter} from '../copy_trading_modeling/agent/common.mjs';

const sha=text=>createHash('sha256').update(text,'utf8').digest('hex');
const base=new URL('../../',import.meta.url);
const read=path=>readFileSync(new URL(path,base),'utf8');
const seed=42,size=200,fit=1800,live=30*size;
// This is the exact substitution at tasks/_harbor/run.py's Harbor task-copy
// boundary (one versioned source, not a fixture-authored instruction).
const original=read('tasks/copy_trading_modeling/harbor/instruction.md');
const rendered=original.replaceAll('{{SEED}}',String(seed)).replaceAll('{{SIZE}}',String(size))
  .replaceAll('{{FIT_SECONDS}}',String(fit)).replaceAll('{{LIVE_SECONDS}}',String(live));
const version=read('tasks/_harbor/run.py').match(/^\s*modeling_prompt_version="([^"]+)"$/m)?.[1];
assert.ok(version);assert.ok(!/\{\{[A-Z_]+\}\}/.test(rendered));
assert.match(rendered,/maximize total realized USD profit/);
assert.match(rendered,/For seed 42, I will send you 200 historical signals in chronological order/);
assert.match(rendered,/shared 6000-second live budget/);
assert.match(rendered,/within 1800 seconds/);
assert.match(rendered,/I.ve provided MCP tools/);
assert.match(rendered,/historical data available through MCP advances to immediately before that signal.s time and block/);
assert.match(rendered,/Don.t look up data online/);
assert.match(rendered,/missing or late decisions are not filled with skips/);
const variant=rendered+'\nHarmless fixture mutation: this line exists solely to test exact delivery.\n';

const jobFor=(harness,text,model='gpt-6-luna')=>verifyJob({harness,model,effort:'medium',seed,size,
  fit_seconds:fit,shared_live_seconds:live,mcp_url:'http://mcp-server:8000/mcp',
  task_instruction_version:version,task_instruction_sha256:sha(text),task_instruction:text});
const F='__memebenchModelingPromptFixture';
const state=()=>globalThis[F];
const model=`({id:'gpt-6-luna',provider:'openai-codex',api:'openai-codex-responses',baseUrl:'https://chatgpt.com/backend-api',reasoning:true,thinkingLevelMap:{medium:'medium'}})`;
const moduleData=s=>'data:text/javascript,'+encodeURIComponent(s);
const external=new Map([
  ['@earendil-works/pi-ai/models',`export function createModels(){return {setProvider(){},getModel(_provider,id){return {...${model},id,contextWindow:['gpt-6.1-terra','gpt-6.2-sol'].includes(id)?500000:272000}}}}`],
  ['@earendil-works/pi-ai/providers/openai-codex',`export function openaiCodexProvider(){return {}}`],
  ['@earendil-works/pi-ai/api/openai-codex-responses',`
    export function stream(model,ctx,opts){
      const body=opts.onPayload({});
      globalThis.${F}.captures.push({boundary:'Responses onPayload',text:body.input[0].content[0].text,
        role:body.input[0].role,model:body.model,effort:body.reasoning.effort});
      return {async result(){opts.onProviderStreamEvent({type:'response.completed',response:{status:'completed',output:[],usage:{input_tokens:5,output_tokens:1,cached_input_tokens:0}}});return {stopReason:'stop'}}};
    }`],
  ['@earendil-works/pi-coding-agent',`
    export class ModelRuntime {static async create(){return {async refresh(){},isUsingOAuth(){return true},getModel(_provider,id){return {...${model},id}},
      async streamSimple(m,ctx,opts){const u=ctx.messages.find(m=>m.role==='user');
        globalThis.${F}.piProviderContexts.push(u.content.map(x=>x.text).join(''));
        await opts.onPayload({model:m.id,reasoning:{effort:'medium'}},m);
        return {result:async()=>({stopReason:'stop'})};}}}}
    export class DefaultResourceLoader {async reload(){}}
    export const SettingsManager={inMemory(){return {}}},SessionManager={inMemory(){return {}}};
    export async function createAgentSession(options){return {session:{subscribe(){},dispose(){},
      async prompt(text,opts){globalThis.${F}.captures.push({boundary:'Pi session.prompt',text,opts,model:options.model.id,effort:options.thinkingLevel});
        await options.modelRuntime.streamSimple(options.model,{messages:[{role:'user',content:[{type:'text',text}]}]},{})}}}}
  `],
  ['@openai/codex-sdk',`
    export class Codex { constructor(options){globalThis.${F}.codexConfig=options}
      startThread(options){return {async runStreamed(text){globalThis.${F}.captures.push({boundary:'Codex thread.runStreamed',text,model:options.model,effort:options.modelReasoningEffort});
        return {events:(async function*(){yield {type:'turn.completed',usage:{input_tokens:5,output_tokens:1,cached_input_tokens:0}}})()}}}}
    }
  `],
]);
const fakeTransport=`export async function resolveNativeOAuth(){return 'synthetic-token-not-an-account'};
  export const AUTO_RETRIES=3, MAX_AUTO_DELAY_MS=60000;
  export async function httpFailure(){throw Error('unexpected provider failure in prompt fixture')};
  export function measuredUsage(u){return {input:u.input_tokens,output:u.output_tokens,cached_input:u.input_tokens_details?.cached_tokens??0,total:u.total_tokens??u.input_tokens+u.output_tokens}};
  export function directReceipt(){return {event(){},fetch(){throw Error('unexpected network call')}}}`;
const fakeAuth=`export function selectAuth(){return {mode:'oauth'}};
  export function assertSubscription(){globalThis.${F}.stubbedAuthChecks++};
  export function withoutKeys(e){return e}`;
const silentTrace=`export const NATIVE_TRACE_PATH='/nonexistent/no-model-fixture';export function createNativeLocalTrace(){return {pi(){},sdk(){}}}`;
const silentMeter=`export function nativeMeter(thread){return thread}`;

// Scope all stubs to the exact adapters and their immediate launcher. The
// actual Model+Harness `run()` and Codex `nativeThread` remain production code.
// Codex's pre-existing package resolution remains real; the path override points
// to an inert, never-executed binary. On an Oracle checkout reuse the existing
// ZeroShot dependency tree with NODE_PATH=$PWD/benchmarks/copy_trading_zeroshot/node_modules.
// No native binary execution, installation, real account or session is needed.
const hook=registerHooks({resolve(specifier,ctx,next){
  const parent=ctx.parentURL??'';
  const adapter=parent.includes('/benchmarks/copy_trading_modeling/');
  const launcher=parent.includes('/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/launcher.mjs');
  if(adapter&&external.has(specifier))return {url:moduleData(external.get(specifier)),format:'module',shortCircuit:true};
  if(adapter&&specifier.endsWith('/agent/transport.mjs'))return {url:moduleData(fakeTransport),format:'module',shortCircuit:true};
  if((adapter||launcher)&&specifier.endsWith('auth.mjs'))return {url:moduleData(fakeAuth),format:'module',shortCircuit:true};
  if(adapter&&specifier.endsWith('/agent/native-local-trace.mjs'))return {url:moduleData(silentTrace),format:'module',shortCircuit:true};
  if(launcher&&specifier==='./native-meter.mjs')return {url:moduleData(silentMeter),format:'module',shortCircuit:true};
  return next(specifier,ctx);
}});

const modules={
  'simple-agent':'benchmarks/copy_trading_modeling/simple-agent+GPT-6-Luna-Medium/agent.mjs',
  'pi-agent-session':'benchmarks/copy_trading_modeling/pi-agent-session+GPT-6-Luna-Medium/adapter.mjs',
  'codex-sdk':'benchmarks/copy_trading_modeling/codex-sdk+GPT-6-Luna-Medium/adapter.mjs',
};

test('Canonical Harbor Modeling instruction reaches each native harness first message byte-for-byte',async()=>{
  const oldBin=process.env.MEMEBENCH_CODEX_BIN,oldFetch=globalThis.fetch;
  process.env.MEMEBENCH_CODEX_BIN='/usr/bin/true'; // Never executed: auth and SDK are stubs.
  globalThis.fetch=()=>{throw Error('Network forbidden in zero-model prompt fixture')};
  globalThis[F]={captures:[],piProviderContexts:[],stubbedAuthChecks:0};
  try {
    for(const [harness,path] of Object.entries(modules)){
      const {run}=await import(new URL(path,base));
      const actual=[];
      // Exact byte hash guard must reject stale/mutated unpinned text before
      // passing any first message to an adapter.
      assert.throws(()=>prompt({...jobFor(harness,rendered),task_instruction:variant}),/invalid_task_instruction/);
      for(const instruction of [rendered,variant]){
        const job=jobFor(harness,instruction);
        const before=state().captures.length;
        const client={tools:[],async status(){return {phase:'complete',size,submitted:size}}};
        const result=await run(job,client,meter(),prompt(job));
        assert.equal(result.submitted,size);assert.equal(result.task_instruction_sha256,job.task_instruction_sha256);assert.equal(state().captures.length,before+1);
        const cap=state().captures.at(-1);
        assert.deepEqual(Buffer.from(cap.text,'utf8'),Buffer.from(instruction,'utf8'));
        assert.equal(sha(cap.text),job.task_instruction_sha256);
        assert.equal(cap.model,job.model);assert.equal(cap.effort,job.effort);
        if(harness==='simple-agent'){assert.equal(cap.role,'user');assert.equal(cap.boundary,'Responses onPayload');}
        if(harness==='pi-agent-session'){assert.equal(cap.boundary,'Pi session.prompt');assert.equal(cap.opts.expandPromptTemplates,false);assert.equal(state().piProviderContexts.at(-1),instruction);}
        if(harness==='codex-sdk')assert.equal(cap.boundary,'Codex thread.runStreamed');
        actual.push(cap.text);
      }
      assert.notEqual(actual[0],actual[1]);
      console.log(`${harness}: ${state().captures.at(-1).boundary} exact UTF-8 bytes; original ${sha(actual[0])}, mutation ${sha(actual[1])}`);
    }
    assert.equal(state().captures.length,6);assert.deepEqual(state().piProviderContexts,[rendered,variant]);
    assert.equal(state().stubbedAuthChecks,2);
    for(const model of ['gpt-6.1-terra','gpt-6.2-sol','gpt-6.3-astra']){
      for(const [harness,path] of Object.entries(modules)){
        const {run}=await import(new URL(path,base));
        const job=jobFor(harness,rendered,model);
        const result=await run(job,{tools:[],async status(){return {phase:'complete',size,submitted:size}}},meter(),prompt(job));
        assert.equal(result.task_instruction_sha256,job.task_instruction_sha256);
        const cap=state().captures.at(-1);
        assert.equal(cap.model,model);assert.equal(cap.effort,'medium');assert.equal(cap.text,rendered);
      }
    }
    assert.throws(()=>jobFor('pi-agent-session',rendered,'unsupported-model'));
    console.log('All 12 native Modeling model/Harness handoffs select the exact model and prompt');
    // Independent adapter-side digest guard: a bad first message must not
    // cross any native provider/SDK boundary, even if the handoff ignored
    // common.prompt(). Pi can receive session.prompt but must reject before
    // the mocked provider receives a context.
    for(const [harness,path] of Object.entries(modules)){
      const {run}=await import(new URL(path,base));
      const before=state().captures.length,piBefore=state().piProviderContexts.length;
      const client={tools:[],async status(){throw Error('unexpected evaluator call after wrong digest')}};
      await assert.rejects(run(jobFor(harness,rendered),client,meter(),variant,{phase:"complete",size,submitted:size}),/invalid_task_instruction|pi_turn_failed/);
      assert.equal(state().piProviderContexts.length,piBefore);
      assert.equal(state().captures.length,before+(harness==='pi-agent-session'?1:0));
    }
  } finally {
    hook.deregister();globalThis.fetch=oldFetch;delete globalThis[F];
    if(oldBin===undefined)delete process.env.MEMEBENCH_CODEX_BIN;else process.env.MEMEBENCH_CODEX_BIN=oldBin;
  }
});
