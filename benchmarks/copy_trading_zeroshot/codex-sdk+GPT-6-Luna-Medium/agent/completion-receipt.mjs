// Owner-only terminal evidence. Never passed to the answering model or MCP.
import assert from 'node:assert/strict';
import {dirname,join,basename,isAbsolute} from 'node:path';
import {realpathSync,writeFileSync,renameSync} from 'node:fs';
export function completionContext(job,ownerTmp){
  const c=job._owner_completion;
  if(c===undefined)return null;
  assert.deepEqual(Object.keys(c).sort(),['attempt','deadline_ns','path']);
  assert.match(c.attempt,/^[a-f0-9]{64}$/);assert.match(c.deadline_ns,/^[0-9]{1,24}$/);
  assert.ok(isAbsolute(c.path)&&realpathSync(dirname(c.path))===realpathSync(ownerTmp));
  assert.match(basename(c.path),/^codex-completion-[a-f0-9]{32}\.json$/);
  return c;
}
export function sealCompletion(c,completedNs,decision){
  if(!c)return;
  assert.equal(typeof decision.follow,'boolean');
  assert.ok(typeof completedNs==='bigint'&&completedNs<BigInt(c.deadline_ns));
  const row={version:1,attempt:c.attempt,deadline_ns:c.deadline_ns,
    completed_ns:completedNs.toString(),source:'sdk_turn_completed',decision};
  const temp=join(dirname(c.path),basename(c.path)+'.writing-'+process.pid);
  writeFileSync(temp,JSON.stringify(row)+'\n',{mode:0o600,flag:'wx'});
  renameSync(temp,c.path);
}
