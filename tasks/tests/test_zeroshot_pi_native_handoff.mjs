// Execute the production ZeroShot Pi CLI, with only its native stream and MCP
// transport boundaries mocked. The first payload, later turns, delegation,
// request diagnostics and final receipt all remain production code.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {registerHooks} from 'node:module';
import {EventEmitter} from 'node:events';
import {PassThrough} from 'node:stream';
import {spawnSync} from 'node:child_process';
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createSessionLog} from '../_harbor/session-log.mjs';

const adapter=new URL('../../benchmarks/copy_trading_zeroshot/pi-agent-session+GPT-6-Luna-Medium/adapter.mjs',import.meta.url);
const F='__memebenchZeroShotPiNativeFixture';
const sha=text=>createHash('sha256').update(text,'utf8').digest('hex');
const observation='\nObservation: {"fixture":true}';
const model='gpt-6.3-astra';
const dataModule=source=>'data:text/javascript,'+encodeURIComponent(source);

if(process.env.MEMEBENCH_PI_HANDOFF_CHILD==='1'){
  const dir=process.env.MEMEBENCH_PI_HANDOFF_SCRATCH;
  globalThis.fetch=()=>{throw Error('Network forbidden in offline fixture');};
  const fixture=globalThis[F]={
    runtime(){return {
      async refresh(options){assert.equal(options.allowNetwork,false);},isUsingOAuth(){return true;},
      getModel(provider,id){assert.equal(provider,'openai-codex');return {id,provider,api:'openai-codex-responses',
        baseUrl:'https://chatgpt.com/backend-api',reasoning:true,thinkingLevelMap:{medium:'medium'}};},
      async streamSimple(m,ctx,opts){
        assert.equal(m.id,model);const first=ctx.messages[0].content[0].text;
        const payload={model:m.id,reasoning:{effort:'medium'},store:false};
        const wire=await opts.onPayload(payload,m);
        assert.equal(wire.model,model);assert.equal(wire.store,false);
        if(first.includes('Parent fixture')||first==='Parent context checkpoint')assert.equal(wire.text.format.name,'memebench_decision');
        else assert.equal(wire.text,undefined);
        await opts.onResponse({status:200,headers:{}},m);
        await opts.onProviderStreamEvent({type:'response.completed',response:{model:m.id,status:'completed',
          usage:{input_tokens:12,output_tokens:3,input_tokens_details:{cached_tokens:2}}}},m);
      }
    };},
    session(options){
      const isParent=options.customTools.some(t=>t.name==='delegate_specialists');
      const s={messages:[],subscribe(){},dispose(){},async abort(){},getCallableToolNames(){return options.tools;},
        async prompt(text,opts){
          assert.equal(opts.expandPromptTemplates,false);
          const turn=async value=>options.modelRuntime.streamSimple(options.model,{messages:[{role:'user',content:[{type:'text',text:value}]}]},{});
          await turn(text);
          if(isParent){
            // Two concurrent consultations of the SAME role each own their
            // own native session and independent request index.
            const relay=options.customTools.find(t=>t.name==='delegate_specialists');
            const result=await relay.execute('fixture-delegate',{tasks:[{role:'coin',prompt:'child A'},{role:'coin',prompt:'child B'}]});
            assert.equal(JSON.parse(result.content[0].text).length,2);
          }else{
            const reply=await options.customTools.find(t=>t.name==='fixture_echo').execute('fixture-tool',{});
            assert.equal(reply.content[0].text,'synthetic evidence');
          }
          // A later native context can differ from the initial user message
          // after a checkpoint. Do not re-run the first-message handoff guard.
          await turn(isParent?'Parent context checkpoint':'Specialist context checkpoint');
          s.messages.push({role:'assistant',stopReason:'stop',content:[{type:'text',text:isParent?'{"prediction":true}':'fixture analysis'}]});
        }};
      return s;
    },
    relay(){
      const child=new EventEmitter();child.stdin=new PassThrough();child.stdout=new PassThrough();
      let pending='';const close=()=>{child.stdout.end();child.emit('close',0);};
      child.kill=()=>child.stdin.end();child.stdin.once('end',close);
      child.stdin.on('data',chunk=>{pending+=chunk;let at;while((at=pending.indexOf('\n'))>=0){
        const req=JSON.parse(pending.slice(0,at));pending=pending.slice(at+1);
        assert.equal(req.role,'coin');assert.equal(req.name,'fixture_echo');
        child.stdout.write(JSON.stringify({id:req.id,role:req.role,parts:[{type:'input_text',text:'synthetic evidence'}]})+'\n');
      }});
      const tool={name:'fixture_echo',description:'Synthetic evidence',input_schema:{type:'object',properties:{},additionalProperties:false}};
      const role={system:'Specialist fixture',user:observation,tools:[tool]};
      queueMicrotask(()=>child.stdout.write(JSON.stringify({parent_observation:observation,roles:{coin:role,wallet:role,timing:role}})+'\n'));
      return child;
    },
    log(){return createSessionLog(join(dir,'session.jsonl'),join(dir,'session-files'));}
  };
  registerHooks({resolve(spec,ctx,next){
    if(ctx.parentURL!==adapter.href)return next(spec,ctx);
    const f=`globalThis.${F}`;
    if(spec==='@earendil-works/pi-coding-agent')return {url:dataModule(`export const ModelRuntime={async create(){return ${f}.runtime()}};
      export const SettingsManager={inMemory(){return {}}},SessionManager={inMemory(){return {}}};
      export class DefaultResourceLoader{async reload(){}}; export async function createAgentSession(o){return {session:${f}.session(o)}};`),shortCircuit:true};
    if(spec==='node:child_process')return {url:dataModule(`export function spawn(){return ${f}.relay()}`),shortCircuit:true};
    if(spec.endsWith('/session-log.mjs'))return {url:dataModule(`export function createSessionLog(){return ${f}.log()}`),shortCircuit:true};
    return next(spec,ctx);
  }});
}else{
  const dir=mkdtempSync(join(tmpdir(),'memebench-zs-pi-native-handoff-'));
  try{
    const instruction='Parent fixture: exact task instruction.';
    mkdirSync(join(dir,'session-files'),{mode:0o700});writeFileSync(join(dir,'session.jsonl'),'',{mode:0o600});
    const trace=join(dir,'trace.jsonl'),meter=join(dir,'provider.jsonl');
    const child=spawnSync(process.execPath,['--import',fileURLToPath(import.meta.url),fileURLToPath(adapter)],{
      input:JSON.stringify({model,effort:'medium',harness:'pi-agent-session',mcp_config:join(dir,'mcp.json'),
        task_instruction:instruction,task_instruction_sha256:sha(instruction),case_timeout_seconds:10,
        local_trace:{path:trace,item:1,sample_id:'synthetic'}}),encoding:'utf8',timeout:15000,
      env:{PATH:process.env.PATH,HOME:dir,MEMEBENCH_PI_HANDOFF_CHILD:'1',MEMEBENCH_PI_HANDOFF_SCRATCH:dir,
        MEMEBENCH_PROVIDER_METER:meter,MEMEBENCH_PI_AUTH_MODE:'oauth'}});
    assert.ifError(child.error);
    assert.equal(child.status,0,child.stderr+'\n'+child.stdout);
    const answer=JSON.parse(child.stdout);
    assert.equal(answer.status,'decided');assert.equal(answer.follow,true);
    assert.equal(answer.task_instruction_sha256,sha(instruction));
    assert.equal(answer.first_user_message_sha256,sha(instruction+observation));
    assert.equal(answer.usage.requests,6);assert.equal(answer.usage.metered_requests,6);
    const rows=readFileSync(trace,'utf8').trim().split('\n').map(JSON.parse);
    const firstStatuses=rows.filter(x=>x.event==='provider_status'&&x.http_status===200&&x.terminal_event===null);
    assert.deepEqual(firstStatuses.filter(x=>x.role==='main').map(x=>x.request_index),[1,2]);
    assert.deepEqual(firstStatuses.filter(x=>x.role==='coin').map(x=>x.request_index).sort(),[1,1,2,2]);
    const events=readFileSync(meter,'utf8').trim().split('\n').map(JSON.parse);
    assert.equal(events.filter(x=>x.event==='http'&&x.status===200).length,6);
    const terms=events.filter(x=>x.event==='response.completed');assert.equal(terms.length,6);
    assert.ok(terms.every(x=>x.model===model));assert.equal(new Set(terms.map(x=>x.request)).size,6);
    console.log('PASS production ZeroShot Pi: exact first handoff, subsequent native turn, two independent same-role sessions, six actual mock stream receipts, one final Boolean; zero network');
  }finally{rmSync(dir,{recursive:true,force:true});}
}
