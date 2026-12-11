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
