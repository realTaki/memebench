// Check installed runtimes before opening a Secret. No model or login calls.
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
import {dirname, join, resolve} from 'node:path';
import {mkdtempSync, mkdirSync, readFileSync, realpathSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {probeSandbox} from '../../../../benchmarks/copy_trading_zeroshot/codex-sdk+GPT-6-Luna-Medium/agent/launcher.mjs';

const root = fileURLToPath(new URL('../../../../', import.meta.url));
const base = root;
const req = createRequire(join(base, 'package.json'));
const pkg = file => JSON.parse(readFileSync(file, 'utf8'));
const deps = pkg(join(base, 'package.json')).dependencies;
const [harness, data, taskData] = process.argv.slice(2);
const [major,minor] = process.versions.node.split('.').map(Number);
if (major < 22 || (major === 22 && minor < 19)) throw Error('Use Node.js 22.19 or later');
const pi = harness === 'pi-agent-session';
if (!pi && harness !== 'codex-sdk') throw Error('Unknown runtime');
for (const name of pi ? ['@earendil-works/pi-ai','@earendil-works/pi-coding-agent'] : ['@openai/codex-sdk']) {
  const manifest = join(base, 'node_modules', name, 'package.json');
  if (pkg(manifest).version !== deps[name]) throw Error('Runtime version mismatch');
  await import(name);
}
if (!pi) {
  const arch = {arm64:'aarch64', x64:'x86_64'}[process.arch];
  if (process.platform !== 'linux' || !arch) throw Error('Unsupported Codex host');
  const installation = dirname(req.resolve('@openai/codex-linux-' + process.arch + '/package.json'));
  const bin = realpathSync(join(installation, 'vendor', arch+'-unknown-linux-musl','bin','codex'));
  const dir = mkdtempSync(join(tmpdir(), 'mb-sdk-'));
  try {
    const cwd=join(dir,'scratch'), home=join(dir,'home'), sentinel=join(dir,'private');
    mkdirSync(cwd,{mode:0o700}); mkdirSync(home,{mode:0o700});
    writeFileSync(sentinel,'private',{mode:0o600});
    // A non-secret marker selects the same process-isolation checks as live.
    // The native sandbox probe strips all provider credentials before spawn.
    await probeSandbox({cwd,hidden:[join(root,'tasks'),resolve(data),...(taskData?[resolve(taskData)]:[]),sentinel],
      env:{BENCH_CODEX_BIN:bin,PATH:'/usr/bin:/bin',HOME:home,CODEX_HOME:home,STEP5_API_KEY:'no-credential'},
      signal:AbortSignal.timeout(30000)});
  } finally { rmSync(dir,{recursive:true,force:true}); }
}
