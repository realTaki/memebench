import { spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { once } from 'node:events';
import { readFileSync, readlinkSync, writeFileSync } from 'node:fs';
import { dirname, resolve, join, sep } from 'node:path';
import assert from 'node:assert/strict';
import {withoutKeys} from './auth.mjs';
import {nativeMeter} from './native-meter.mjs';
const profile='memebench_role';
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
export function sandboxOverrides(cwd,bin){
  assert.equal(resolve(bin),bin);
  assert.equal(resolve(cwd),cwd);
  return [`permissions.${profile}.filesystem=`+toml({':minimal':'read',[dirname(bin)]:'read',[cwd]:'write'}),
    `permissions.${profile}.network.enabled=false`];
}
export async function probeSandbox({cwd,hidden,env,signal}){
  const bin=env.BENCH_CODEX_BIN;
  // Test the actual boundary with a throwaway same-user process carrying a
  // unique non-secret marker, not every unrelated process visible in /proc.
  const wantsCredentialProbe = Boolean(env.CODEX_API_KEY || env.STEP5_API_KEY);
  const marker = wantsCredentialProbe ? randomUUID() : '';
  const holder = wantsCredentialProbe ? spawn('/usr/bin/sleep',['45'],{
    env:{MEMEBENCH_PROBE_MARKER:marker},stdio:'ignore'
  }) : null;
  try {
    if (holder) await once(holder,'spawn');
    const argv=['sandbox','-P',profile,'-c','features.plugins=false',...sandboxOverrides(cwd,bin).flatMap(x=>['-c',x]),'-C',cwd,'--','/usr/bin/python3','-c',
      `import os, sys
with open(os.path.join(sys.argv[1], "native-probe"), "w") as f: f.write("ok")
os.unlink(os.path.join(sys.argv[1], "native-probe"))
assert os.readlink("/proc/self/ns/net") != sys.argv[2]
assert all(not os.access(path, os.R_OK) for path in sys.argv[5:])
if sys.argv[3]:
    assert all(not os.environ.get(k) for k in ("STEP5_API_KEY", "CODEX_API_KEY", "OPENAI_API_KEY"))
    try:
        with open("/proc/%s/environ" % sys.argv[3], "rb") as stream:
            variables = set(stream.read(131072).split(b"\\0"))
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        pass
    else:
        assert ("MEMEBENCH_PROBE_MARKER=" + sys.argv[4]).encode() not in variables
`,cwd,readlinkSync("/proc/self/ns/net"),holder ? String(holder.pid) : '',marker,...hidden];
    await new Promise((res,rej)=>{
      const p=spawn(bin,argv,{env:withoutKeys(env),signal,stdio:'ignore'});p.on('error',rej);
      p.on('close',c=>c===0?res():rej(Error('Codex native sandbox preflight failed')));
    });
    assert.ok(!holder || holder.exitCode===null, 'Credential isolation fixture exited before verification');
  } finally { holder?.kill(); }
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

export function makeLauncher(Codex, {env, hidden, signal, root, provider=null, authMode='oauth'}){
  assert.ok(env.CODEX_HOME&&env.HOME&&env.PATH);
  assert.ok(!env.OPENAI_API_KEY);
  assert.ok(['oauth','api-key','step5-api-key'].includes(authMode));
  if(authMode==='api-key'){
    assert.ok(!provider && env.CODEX_API_KEY?.trim());
    assert.equal(env.CODEX_HOME,join(root,'api-codex-home'));
  } else assert.ok(!env.CODEX_API_KEY);
  return async (role,spec,opts)=>{
    const cwd=opts.workingDirectory, bin=env.BENCH_CODEX_BIN;
    const binDir=dirname(bin);
    assert.ok(hidden.every(p=>p!==binDir && !p.startsWith(binDir+sep)), 'Codex binary must be in its own installation directory');
    const harbor=env.MEMEBENCH_HARBOR==="1";
    if(harbor){
      assert.equal(provider,null);
      assert.equal(authMode,'oauth');
      return nativeThread(Codex,{env,role,spec,opts});
    }
    await probeSandbox({cwd,hidden,env,signal});
    const overrides=[...sandboxOverrides(cwd,bin),`default_permissions="${profile}"`,
      'approval_policy="never"','web_search="disabled"',
      'features.multi_agent=false','features.plugins=false','shell_environment_policy.inherit="none"','project_root_markers=[]','project_doc_max_bytes=0',
      'projects='+toml({[cwd]:{trust_level:'trusted'}}),
      ...(authMode==='oauth'?['cli_auth_credentials_store="file"']:[]),
      ...(authMode==='api-key'?['model_provider="openai"','forced_login_method="api"','cli_auth_credentials_store="file"']:[]),
      ...(provider?['model_provider="memebench_step5"','model_providers.memebench_step5='+toml(provider)]:[]),
      mcpOverride(role,authMode==='oauth'?spec:{...spec,env_vars:[],env:{...spec.env,CODEX_API_KEY:'',OPENAI_API_KEY:'',STEP5_API_KEY:''}})];
    // Pass safety-critical CLI flags explicitly, even on SDK releases that discard
    // unknown constructor fields. The wrapper and MCP config are outside native scratch.
    const quote=v=>"'" + v.split("'").join("'"+String.fromCharCode(34)+"'"+String.fromCharCode(34)+"'") + "'";
    const shim=join(root,'codex-'+role+'-'+randomUUID());
    const flags=[...overrides.flatMap(x=>['-c',x]),'--ephemeral','--ignore-user-config','--ignore-rules'];
    writeFileSync(shim,'#!/bin/sh\nset -eu\n[ "$1" = exec ] || exit 64\nexec '+quote(bin)+' "$@" '+flags.map(quote).join(' ')+'\n',{mode:0o700,flag:'wx'});
    return new Codex({codexPathOverride:shim,env}).startThread(opts);
  };
}
