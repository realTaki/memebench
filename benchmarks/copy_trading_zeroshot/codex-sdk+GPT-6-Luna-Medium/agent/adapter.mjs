import assert from 'node:assert/strict';
import topics from "../../../../tasks/copy_trading_zeroshot/agent/topics.json" with {type:"json"};
const tools=Object.freeze(Object.values(topics).flat());
export const toolsByRole=Object.freeze({coin:tools,wallet:tools,timing:tools});
const roles=Object.keys(toolsByRole);
export function threadOptions(treatment,cwd){
  return {workingDirectory:cwd,skipGitRepoCheck:true,...(treatment.model?{model:treatment.model}:{}),...(treatment.effort?{modelReasoningEffort:treatment.effort}:{})};
}
export function validateInventory(inventory,binding){
  assert.equal(inventory.binding,binding);
  for(const r of roles)assert.deepEqual(inventory.roles[r].tools.map(x=>x.name).sort(),[...toolsByRole[r]].sort());
}
export function meter(usage){
  for(const k of ['input_tokens','cached_input_tokens','output_tokens'])assert.ok(Number.isSafeInteger(usage[k])&&usage[k]>=0,'invalid '+k);
  assert.ok(usage.cached_input_tokens<=usage.input_tokens);
  return Object.fromEntries(['input_tokens','cached_input_tokens','output_tokens','cache_write_input_tokens','reasoning_output_tokens'].filter(k=>usage[k]!=null).map(k=>{assert.ok(Number.isSafeInteger(usage[k])&&usage[k]>=0);return [k,usage[k]];}));
}
