// Operator-only fixed enums; string matches are hints, never provider attribution.
function text(value) {
  try {
    const s=typeof value==='string'?value:value?.message;
    return typeof s==='string'?s.slice(0,512):'';
  } catch { return ''; }
}
export function scratchHint(error) {
  const s=text(error);
  if(s==='No such scratch file')return 'scratch_missing';
  if(s==='Expected a relative scratch file name')return 'scratch_path_rejected';
  if(/^Offset [0-9]+ is beyond end of file \([0-9]+ lines total\)$/.test(s))return 'scratch_offset_out_of_range';
  return 'unclassified';
}
export function toolHint(result) {
  try {
    if(!Array.isArray(result?.content))return 'unclassified';
    for(const part of result.content.slice(0,4)) {
      if(part?.type!=='text')continue;
      const s=text(part.text);
      if(/^Validation failed for tool "[^"\r\n]{1,128}":/.test(s))return 'hint_schema_validation';
      if(/^Invalid arguments for tool "[^"\r\n]{1,128}":/.test(s))return 'hint_arguments_decode';
    }
  } catch { /* Malformed diagnostic input must not affect the experiment. */ }
  return 'unclassified';
}
export function providerHint(error) {
  const s=text(error);
  if(/^(?:HTTP |HTTP status |Error: )?429\b/.test(s))return 'hint_http_429';
  if(/^(?:HTTP |HTTP status |Error: )?(?:401|403)\b/.test(s))return 'hint_http_auth';
  if(/^(?:Error: )?(?:fetch failed|ECONNRESET|ECONNREFUSED|ETIMEDOUT)\b/.test(s))return 'hint_transport';
  return 'unclassified';
}
export function emitScratchDiagnostic(rootRole,tool,error) {
  try {
    const role=['main','coin','wallet','timing'].includes(rootRole)?rootRole:'unknown';
    const name=['read','write','edit'].includes(tool)?tool:'unknown';
    console.error('Pi scratch diagnostic: '+JSON.stringify({role,tool:name,kind:scratchHint(error)}));
  } catch { /* Logging must never replace the original failure. */ }
}

// Per-request observation only. Never retain provider objects, messages, IDs or headers.
const terminalEvents=['response.completed','response.done','response.incomplete','response.failed','error'];
const responseStatuses=['completed','incomplete','failed','cancelled','in_progress','queued'];
const incompleteReasons=['max_output_tokens','content_filter'];
const errorCodes=['server_error','internal_server_error','rate_limit_exceeded','insufficient_quota',
  'invalid_api_key','authentication_error','permission_denied','context_length_exceeded',
  'invalid_request_error','model_not_found','service_unavailable','overloaded',
  'subscription_sharing_usage_limit_exceeded','subscription_sharing_workplace_individual_usage_limit_exceeded'];
function enumFact(v,allowed){return v==null?null:allowed.includes(v)?v:'other';}
export function providerFacts(value) {
  try {
    return {request_index:Number.isSafeInteger(value?.request_index)&&value.request_index>0?value.request_index:null,
      http_status:Number.isInteger(value?.http_status)&&value.http_status>=100&&value.http_status<=599?value.http_status:null,
      terminal_event:enumFact(value?.terminal_event,terminalEvents),
      response_status:enumFact(value?.response_status,responseStatuses),
      incomplete_reason:enumFact(value?.incomplete_reason,incompleteReasons),
      error_code:enumFact(value?.error_code,errorCodes),
      signal_aborted:value?.signal_aborted===true};
  } catch {return {request_index:null,http_status:null,terminal_event:null,response_status:null,
    incomplete_reason:null,error_code:null,signal_aborted:false};}
}
export function createProviderDiagnostic(requestIndex,signal) {
  let facts=providerFacts({request_index:requestIndex});
  return {
    response(response){try {facts=providerFacts({...facts,http_status:response?.status});}catch {}},
    event(event){try {
      if(!terminalEvents.includes(event?.type))return false;
      facts=providerFacts({...facts,terminal_event:event.type,response_status:event.response?.status,
        incomplete_reason:event.response?.incomplete_details?.reason,
        error_code:event.response?.error?.code??event.error?.code??event.code});
      return true;
    }catch {return false;}},
    snapshot(){let aborted=false;try {aborted=signal?.aborted===true;}catch {}
      return providerFacts({...facts,signal_aborted:aborted});}
  };
}
// A location classifier, not a claim that the provider or model caused the fault.
export function failureLayer(stage,stats) {
  if(stage==='stop-reason'&&['error','aborted','length'].includes(stats?.stop_reason))return 'provider_completion';
  if(stage==='reports-count')return 'specialist_report_guard';
  if(['output-length','json-parse','output-keys','result-type','tool-and-evidence-shape','evidence-map'].includes(stage))return 'report_contract';
  if(stage==='tool-errors')return 'tool_error_guard';
  return 'unclassified';
}
