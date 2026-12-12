import assert from 'node:assert/strict';
export const toolsByRole = Object.freeze({
  coin: ['token_metadata','token_market_summary','token_history','token_replies','token_transfers','token_launches','token_early_buy_signals','token_ohlcv','token_gradual_bundle_evidence','token_bump_evidence','token_comment_bot','token_candlestick_chart'],
  wallet:['wallet_rolling_returns','wallet_closed_projects','wallet_open_positions','wallet_history'],
  timing:['timing_amount_quantity','timing_entry_context']
});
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
