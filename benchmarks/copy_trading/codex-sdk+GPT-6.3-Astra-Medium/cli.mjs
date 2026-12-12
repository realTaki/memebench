// Use an isolated native CLI for this arm, not the SDK's older bundled CLI.
import {execFileSync} from 'node:child_process';
import {realpathSync} from 'node:fs';
import {homedir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

export function astraCli() {
  const arch = {arm64:'aarch64', x64:'x86_64'}[process.arch];
  if (process.platform !== 'linux' || !arch) throw Error('Native Linux Codex sandbox required.');
  const version = '0.177.3';
  const bin = realpathSync(process.env.MEMEBENCH_CODEX_BIN || join(homedir(), '.local/lib/codex-cli',
    version, 'node_modules/@openai', 'codex-linux-'+process.arch, 'vendor', arch+'-unknown-linux-musl', 'bin/codex'));
  const actual = execFileSync(bin, ['--version'], {
    encoding:'utf8', timeout:15000, env:{PATH:'/usr/bin:/bin', HOME:homedir()}
  }).trim();
  if (actual !== 'codex-cli '+version) throw Error('Astra requires the native Codex CLI '+version);
  return bin;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  astraCli();
  console.error('Astra: verified Codex CLI 0.177.3');
}
