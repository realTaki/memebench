// The historical sponsor's direct OpenAI Responses-compatible endpoint.
// The gateway is configured per model/Harness; no local provider relay.
import {readFileSync} from 'node:fs';
import {homedir} from 'node:os';
import {join,isAbsolute} from 'node:path';
import {nativeProfile} from './native-profile.mjs';

export const STEP5_PROVIDER='memebench-step5';

export function step5Profile(task,harness){
  const p=nativeProfile(task,harness,'step-5');
  const u=new URL(p.provider_base_url);
  if(p.auth_mode!=='api_key'||p.provider!=='stepfun:external-responses'||u.protocol!=='https:'||
     u.username||u.password||u.search||u.hash||p.provider_hosts.length!==1||p.provider_hosts[0]!==u.hostname||
     p.provider_base_url.endsWith('/')||p.runtime_auth_file.split('/').includes('..')||isAbsolute(p.runtime_auth_file))
    throw Error('invalid_step5_profile');
  return p;
}

export function readStep5Key(profile){
  // Harbor mounts a replacement JSON key file only when the owner eventually
  // supplies a new key. No inherited ambient key or fallback account.
  const key=JSON.parse(readFileSync(join(homedir(),profile.runtime_auth_file),'utf8'))?.api_key;
  if(typeof key!=='string'||!key||/\s/.test(key))throw Error('step5_runtime_key_missing');
  return key;
}

export function step5Model(profile){
  return {id:'step-5',name:'Step 5',provider:STEP5_PROVIDER,api:'openai-responses',
    baseUrl:profile.provider_base_url,reasoning:true,input:['text','image'],
    contextWindow:profile.context_window_tokens,maxTokens:profile.context_window_tokens,
    thinkingLevelMap:{medium:'medium'},compat:{supportsMaxOutputTokens:false},
    cost:{input:0,output:0,cacheRead:0,cacheWrite:0}};
}

export async function registerStep5(runtime,profile,key){
  const model=step5Model(profile);
  const {baseUrl,api,provider,...descriptor}=model;
  runtime.registerProvider(provider,{baseUrl,api,apiKey:'STEP5_API_KEY',models:[descriptor]});
  await runtime.setRuntimeApiKey(provider,key);
  const native=runtime.getModel(provider,model.id);
  if(!native||native.id!==model.id||native.api!==api||native.baseUrl!==baseUrl||
     native.contextWindow!==model.contextWindow||native.thinkingLevelMap?.medium!=='medium')
    throw Error('step5_native_descriptor_missing');
  return native;
}

// Native Responses-compatible sponsor gateway's historically validated
// functions are flat names. The trusted task schemas/validator stay intact.
export function step5Wire(body){
  const result={...body};
  if(Array.isArray(body.tools)&&body.tools.some(t=>t.type==='namespace')){
    const flat=body.tools.flatMap(t=>t.type==='namespace'?t.tools:[t]);
    if(new Set(flat.map(t=>t.name)).size!==flat.length)throw Error('step5_duplicate_tool_name');
    result.tools=flat;
    result.input=body.input.map(({namespace,...item})=>item);
    // Prior sponsor responses used plain final JSON; Simple still validates
    // the same authoritative local decision schema before accepting it.
    delete result.text;
  }
  return result;
}

export function step5RestoreOutput(body,output){
  const namespaces=new Map((body.tools??[]).filter(t=>t.type==='namespace').flatMap(t=>t.tools.map(tool=>[tool.name,t.name])));
  return output.map(item=>item.type==='function_call'&&namespaces.has(item.name)?{...item,namespace:namespaces.get(item.name)}:item);
}
