import {readFileSync} from 'node:fs';

export const models=JSON.parse(readFileSync(new URL('./native-models.json',import.meta.url),'utf8'));
const harnesses=['simple-agent','pi-agent-session','codex-sdk'];

export function nativeProfile(task,harness,model){
  if(!['copy_trading_zeroshot','copy_trading_modeling'].includes(task)||!harnesses.includes(harness)||!Object.hasOwn(models,model))
    throw Error('unsupported_native_profile');
  const profile=JSON.parse(readFileSync(new URL(`../../benchmarks/${task}/${harness}+${models[model].label}-Medium/config.json`,import.meta.url),'utf8'));
  if(profile.harness!==harness||profile.model!==model||profile.reasoning_effort!=='medium')throw Error('native_profile_mismatch');
  return profile;
}

// The pinned Pi catalog predates Astra 6.3. Its API descriptor is identical
// to the existing Codex Responses transport; the exact requested 6.3 ID and
// account-catalog context window are used, not inference on the older model.
export function codexModel(catalog,id){
  let model=catalog.getModel('openai-codex',id);
  if(!model&&id==='gpt-6.3-astra'){
    const transport=catalog.getModel('openai-codex','gpt-6.2-astra');
    if(transport) model={...transport,id,name:id,contextWindow:models[id].context_window_tokens};
  }
  if(!model||model.id!==id||model.provider!=='openai-codex'||model.api!=='openai-codex-responses'||
    model.baseUrl!=='https://chatgpt.com/backend-api'||model.thinkingLevelMap?.medium!=='medium')
    throw Error('provider_catalog_missing');
  return model;
}
