// Only redacted benchmark Q&A and metadata about the analyst consultations.
// Never serialize raw SDK events, environment, commands, headers or tool payloads.
import assert from 'node:assert/strict';
import {openSync,closeSync,writeFileSync,realpathSync,statSync,constants} from 'node:fs';
import {basename,dirname,join,resolve} from 'node:path';

const MAX_TEXT=32768, MAX_EVENTS=256;
const redact=text=>text.slice(0,MAX_TEXT)
  .replace(/\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9_]{12,}|xox[baprs]-[A-Za-z0-9-]{12,}|eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)/g,'[REDACTED]')
  .replace(/(\bbearer\s+)[^\s"',;}]+/gi,'$1[REDACTED]')
  .replace(/(\b(?:(?:api[_ -]?key|access[_ -]?token|refresh[_ -]?token|authorization)\s*["']?\s*[:=]\s*["']?))[^\s"',;}]+/gi,'$1[REDACTED]');

// Command text/output stay in memory. These indicators flag review candidates,
// not proof that a credential was accessed.
export function commandAudit(item) {
  const command = typeof item.command === 'string' ? item.command : '';
  const indicators = [];
  if (/\b(?:STEP5_API_KEY|OPENAI_API_KEY|CODEX_API_KEY)\b/.test(command)) indicators.push('provider_key_reference');
  if (/\b(?:printenv|environ|getenv)\b|(?:^|[;|&\s])env(?:$|[;|&\s])/.test(command)) indicators.push('environment_inspection');
  if (/\.env\b|auth\.json\b|UserSecretsClient|kaggle_secrets/.test(command)) indicators.push('credential_store_reference');
  return {event:'command_audit', indicators, status:['completed','failed','in_progress'].includes(item.status)?item.status:null,
    exit_code:Number.isSafeInteger(item.exit_code)?item.exit_code:null};
}

export function openLocalTrace(repo,job){
  const {path,item,sample_id}=job.local_trace;
  const base=join(repo,'processing','runtime','sdk-local-traces');
  const run=dirname(path), name=basename(path);
  assert.ok(Number.isSafeInteger(item)&&item>0&&/^[a-f0-9]{32}$/.test(sample_id));
  assert.ok(resolve(path)===path&&dirname(run)===base&&realpathSync(run)===run);
  assert.match(basename(run),/^run-[A-Za-z0-9_]{8}$/);
  assert.equal(name,String(item).padStart(5,'0')+'.jsonl');
  const dir=statSync(run);
  assert.ok(dir.isDirectory()&&dir.uid===process.getuid()&&(dir.mode&0o077)===0);
  const fd=openSync(path,constants.O_WRONLY|constants.O_CREAT|constants.O_EXCL|constants.O_NOFOLLOW,0o600);
  const meta={item,sample_id,model:job.model,effort:job.effort};
  let events=0,failed=false;
  function write(x){
    if(failed || (++events>MAX_EVENTS && x.event!=='decision'))return;
    try{
      const row={...x};
      if(typeof row.text==='string'){
        row.truncated=row.text.length>MAX_TEXT;
        row.text=redact(row.text);
      }
      writeFileSync(fd,JSON.stringify(row)+'\n');
    }catch{
      failed=true;
      console.error('Local SDK trace could not be written; decision output is unchanged.');
    }
  }
  write({event:'case',...meta});
  return {path,write,close(){try{closeSync(fd);}catch{console.error('Local SDK trace could not be closed.');}}};
}
