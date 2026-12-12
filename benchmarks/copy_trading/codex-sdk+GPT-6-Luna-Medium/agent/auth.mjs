// Authentication is selected explicitly; ambient keys never change the default route.
import {mkdirSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

export function selectAuth(model, source) {
  if (model === 'step-5') return {mode:'step5-api-key',provider:'memebench_step5'};
  const mode=source.MEMEBENCH_CODEX_AUTH || 'oauth';
  if (!['oauth','api-key'].includes(mode)) throw Error('MEMEBENCH_CODEX_AUTH must be oauth or api-key');
  if (mode==='api-key' && !(typeof source.CODEX_API_KEY==='string' && source.CODEX_API_KEY.trim()))
    throw Error('Explicit Codex api-key mode requires CODEX_API_KEY');
  return {mode,provider:mode==='oauth'?'openai-codex':'openai'};
}

export function applyApiAuth(auth, env, root, source) {
  if (auth.mode!=='api-key') return;
  // A newly created, private file-store home cannot reuse the owner's OAuth or keyring.
  env.CODEX_HOME=join(root,'api-codex-home');
  mkdirSync(env.CODEX_HOME,{mode:0o700});
  env.CODEX_API_KEY=source.CODEX_API_KEY;
}

// 0.174.0 cli/src/login.rs emits this exact line for ChatGPT auth on stderr.
// Retain no raw status output: API-key status can include a masked credential.
export function assertSubscription(env, cwd) {
  const result=spawnSync(env.BENCH_CODEX_BIN,
    ['-c','features.plugins=false','-c','cli_auth_credentials_store="file"','login','status'],
    {env:withoutKeys(env),cwd,encoding:'utf8',timeout:15000,maxBuffer:4096,stdio:['ignore','pipe','pipe']});
  const text=((result.stdout || '')+(result.stderr || '')).trim();
  if(result.status!==0 || text!=='Logged in using ChatGPT')
    throw Error('Codex OAuth mode requires a confirmed local ChatGPT login in CODEX_HOME; select that home or use explicit api-key mode.');
}

export function publicAuth(auth) { return {mode:auth.mode==='oauth'?'subscription_oauth':'api_key',provider:auth.provider}; }
export function safeError(error, source) {
  let message=String(error?.message || 'Codex failed');
  for(const key of [source.STEP5_API_KEY,source.CODEX_API_KEY,source.OPENAI_API_KEY])
    if(key) message=message.split(key).join('[REDACTED]');
  return message;
}
export function withoutKeys(env) {
  const copy={...env};delete copy.CODEX_API_KEY;delete copy.OPENAI_API_KEY;delete copy.STEP5_API_KEY;return copy;
}

// Used by the public GPT arm entry points before loading a dataset or launching a case.
if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  try {
    const auth=selectAuth('gpt',process.env);
    console.error('Codex authentication: '+JSON.stringify(publicAuth(auth)));
  } catch(e) { console.error(e.message);process.exitCode=1; }
}
