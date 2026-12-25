import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import {nativeMeter} from './native-meter.mjs';
const word=k=>/^[A-Za-z0-9_-]+$/.test(k)?k:JSON.stringify(k);
function toml(x){
  if(x===null||x===undefined)throw Error('unsupported TOML value');
  if(Array.isArray(x))return '['+x.map(toml).join(',')+']';
  if(typeof x==='object')return '{'+Object.entries(x).map(([k,v])=>word(k)+'='+toml(v)).join(',')+'}';
  return JSON.stringify(x);
}
export function mcpOverride(role,spec){
  return 'mcp_servers='+toml({[role==='parent'?'specialists':role]:spec});
}
export function nativeThread(Codex,{env,role,spec,opts}){
  // Container egress cannot remove provider-hosted web search. This one native
  // SDK option is declared in each model × Harness profile for task isolation.
  const configUrl=role==='modeling'?new URL('../../../copy_trading_modeling/codex-sdk+GPT-6-Luna-Medium/config.json',import.meta.url):new URL('../config.json',import.meta.url);
  const nativeProfile=JSON.parse(readFileSync(configUrl,'utf8'));
  assert.equal(nativeProfile.harness,'codex-sdk');
  assert.equal(nativeProfile.model,opts.model);
  assert.equal(nativeProfile.webSearchMode,'disabled');
  const configOverrides=['cli_auth_credentials_store="file"',
    'projects='+toml({[opts.workingDirectory]:{trust_level:'trusted'}}),mcpOverride(role,spec)];
  // Existing Harbor Agent container is the disposable execution boundary.
  // Native tools remain enabled, without a nested custom sandbox or fake provider.
  const thread=new Codex({codexPathOverride:env.BENCH_CODEX_BIN,env,configOverrides})
    .startThread({...opts,webSearchMode:nativeProfile.webSearchMode,sandboxMode:"danger-full-access",approvalPolicy:"never"});
  return nativeMeter(thread,{model:opts.model,role,webSearchMode:nativeProfile.webSearchMode});
}

export function makeLauncher(Codex, {env}) {
  assert.ok(env.CODEX_HOME && env.HOME && env.PATH);
  return async (role,spec,opts)=>nativeThread(Codex,{env,role,spec,opts});
}
