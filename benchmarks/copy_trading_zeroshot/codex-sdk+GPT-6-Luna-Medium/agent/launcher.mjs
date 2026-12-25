import {nativeProfile as readNativeProfile} from '../../../../tasks/_harbor/native-profile.mjs';
import assert from 'node:assert/strict';
import {step5Profile} from '../../../../tasks/_harbor/step5-provider.mjs';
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
  const task=role==='modeling'?'copy_trading_modeling':'copy_trading_zeroshot';
  const nativeProfile=readNativeProfile(task,'codex-sdk',opts.model);
  assert.equal(nativeProfile.harness,'codex-sdk');
  assert.equal(nativeProfile.model,opts.model);
  assert.equal(nativeProfile.webSearchMode,'disabled');
  const configOverrides=['cli_auth_credentials_store="file"',
    'projects='+toml({[opts.workingDirectory]:{trust_level:'trusted'}}),mcpOverride(role,spec)];
  if(opts.model==='step-5'){
    const profile=step5Profile(task,'codex-sdk');
    if(typeof env.STEP5_API_KEY!=='string'||!env.STEP5_API_KEY.trim())throw Error('step5_runtime_key_missing');
    // Native Codex provider configuration, not SDK's OpenAI API-key fallback.
    // Leave native tools and retries/compaction alone; the provider env key is
    // excluded from spawned shell commands as ordinary credential hygiene.
    configOverrides.push('model_provider="memebench_step5"',
      'model_providers.memebench_step5='+toml({name:'MEMEBench Step 5',
        base_url:profile.provider_base_url,env_key:'STEP5_API_KEY',wire_api:'responses'}),
      'model_context_window='+profile.context_window_tokens,
      'shell_environment_policy.exclude=["STEP5_API_KEY"]');
  }
  // Existing Harbor Agent container is the disposable execution boundary.
  // Native tools remain enabled, without a nested custom sandbox or fake provider.
  const thread=new Codex({codexPathOverride:env.BENCH_CODEX_BIN,env,configOverrides})
    .startThread({...opts,webSearchMode:nativeProfile.webSearchMode,sandboxMode:"danger-full-access",approvalPolicy:"never"});
  return nativeMeter(thread,{model:opts.model,role,webSearchMode:nativeProfile.webSearchMode,...(opts.model==='step-5'?{configuredProvider:nativeProfile.provider}: {})});
}

export function makeLauncher(Codex, {env}) {
  assert.ok(env.CODEX_HOME && env.HOME && env.PATH);
  return async (role,spec,opts)=>nativeThread(Codex,{env,role,spec,opts});
}
