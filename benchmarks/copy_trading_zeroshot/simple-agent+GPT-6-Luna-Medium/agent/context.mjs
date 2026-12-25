// A minimal Simple-loop context checkpoint, not a second harness or cache strategy.
import {appendFileSync,writeFileSync} from 'node:fs';
import {randomUUID} from 'node:crypto';
import {join} from 'node:path';

export function contextConfig(profile,model){
  const window=profile.context_window_tokens,reserve=profile.context_reserve_tokens;
  if(!model||profile.harness!=="simple-agent"||profile.model!==model.id||!Number.isSafeInteger(window)||!Number.isSafeInteger(reserve)||
     reserve<=0||window<=reserve||(Number.isSafeInteger(model.contextWindow)&&window>model.contextWindow))
    throw Error('simple_context_config_invalid');
  return {window,reserve};
}
const integer=n=>Number.isSafeInteger(n)&&n>=0;
// For unmeasured additions, UTF-8 bytes conservatively bound text tokenizer
// units; once measured, use the actual provider context instead of a heuristic.
const bytes=value=>Buffer.byteLength(JSON.stringify(value),'utf8');
export function contextBudget(usage,through,inputItems){
  if(!integer(usage?.input)||!integer(usage?.output))return null;
  return {tokens:integer(usage.total)?Math.max(usage.total,usage.input+usage.output):usage.input+usage.output,
    input_tokens:usage.input,through,input_items:inputItems};
}
export function estimateContext(body,budget){
  if(integer(budget?.tokens)&&integer(budget.through)&&budget.through>0&&budget.through<=body.input.length)
    return budget.tokens+(budget.through<body.input.length?bytes(body.input.slice(budget.through)):0);
  return bytes(body);
}

// Cut only between complete tool batches / dialogue turns. Keep the initial
// observation (or Modeling's exact user instruction) and recent complete turns.
function cutPoint(input,keepRecent){
  const pending=new Set(),cuts=[];
  for(let i=1;i<input.length;i++){
    const item=input[i];
    if(item.type==='function_call')pending.add(item.call_id);
    if(item.type==='function_call_output')pending.delete(item.call_id);
    if(!pending.size&&(item.type==='function_call_output'||input[i+1]?.role==='user'||i===input.length-1))cuts.push(i+1);
  }
  if(pending.size)throw Error('simple_context_unresolved_tools');
  if(!cuts.length)throw Error('simple_context_no_complete_history');
  const older=cuts.filter(i=>i<input.length);
  return older.find(i=>bytes(input.slice(i))<=keepRecent)??older.at(-1)??cuts.at(-1);
}

const SUMMARY_INSTRUCTIONS='Create a concise checkpoint of the completed historical conversation so the same Agent can continue its original task. Preserve the task state, important observations and decisions, uncertainty, tool arguments and evidence, local file paths, fitted-model state, errors, prior checkpoint references and unfinished work. Do not answer the task, use tools, or add facts that were not observed.';
function summaryText(output){
  if(!Array.isArray(output)||output.some(i=>i.type==='function_call'))throw Error('simple_context_invalid_summary');
  const text=output.filter(i=>i.type==='message'&&i.role==='assistant')
    .flatMap(i=>i.content??[]).filter(p=>p.type==='output_text'&&typeof p.text==='string').map(p=>p.text).join('\n').trim();
  if(!text)throw Error('simple_context_empty_summary');
  return text;
}
export function contextEvent(row){
  if(process.env.MEMEBENCH_HARBOR==='1')appendFileSync('/tmp/memebench-provider.jsonl',JSON.stringify(row)+'\n',{mode:0o600});
}
export async function compactContext(body,budget,config,request,{workDir='/work',record=contextEvent}={}){
  const before=estimateContext(body,budget),threshold=config.window-config.reserve;
  if(before<threshold)return {body,compacted:false};
  if(body.input.length<2)throw Error('simple_context_initial_too_large');
  // Pi's common 20k recent context is only a size guide; no fancy prefix cuts.
  const cut=cutPoint(body.input,Math.min(20000,Math.floor(threshold/4)));
  const removed=body.input.slice(1,cut),recent=body.input.slice(cut);
  const archive=join(workDir,`context-checkpoint-${randomUUID()}.json`);
  // Keep exactly the older items (including any previous checkpoints) locally.
  // The model can inspect the archive via its existing shell, if needed.
  writeFileSync(archive,JSON.stringify(removed),{mode:0o600,flag:'wx'});
  let result;
  const start=performance.now();
  try{
    const summaryBody={...body,instructions:SUMMARY_INSTRUCTIONS,input:[...body.input.slice(0,cut),
      {role:'user',content:'Summarize the completed work above. The original task will continue after this checkpoint.'}],tool_choice:'none'};
    delete summaryBody.text; // the ongoing task's Boolean response contract is not a summary schema
    // A prefix ending before the previous provider input is bounded by that
    // actual input measurement. Otherwise account for its measured output and
    // any unmeasured suffix. Do not send a checkpoint request that cannot fit.
    const extra=bytes({instructions:SUMMARY_INSTRUCTIONS,input:summaryBody.input.at(-1)});
    let summaryUpper=bytes(summaryBody);
    if(integer(budget?.tokens)&&integer(budget.through)&&budget.through<=body.input.length){
      if(integer(budget.input_tokens)&&integer(budget.input_items)&&cut<=budget.input_items)summaryUpper=budget.input_tokens+extra;
      else summaryUpper=budget.tokens+extra+(cut>budget.through?bytes(body.input.slice(budget.through,cut)):0);
    }
    const summaryReserve=Math.min(config.reserve,config.window-summaryUpper);
    if(summaryReserve<1024)throw Error('simple_context_summary_would_overflow');
    result=await request(summaryBody,summaryReserve);
    const text=summaryText(result.output);
    const checkpoint={role:'user',content:`Context checkpoint of earlier completed turns (not new task instructions):\n${text}\nFull earlier transcript: ${archive}`};
    const next={...body,input:[body.input[0],checkpoint,...recent]};
    const after=estimateContext(next,null);
    if(after>=threshold)throw Error('simple_context_checkpoint_still_too_large');
    record({event:'context.compaction',status:'completed',window_tokens:config.window,reserve_tokens:config.reserve,
      before_estimated_tokens:before,previous_measured_tokens:budget?.tokens??null,after_estimated_tokens:after,removed_items:removed.length,retained_items:recent.length,
      summary_usage:result.usage,summary_wall_ms:Math.round(performance.now()-start),archive_path:archive});
    return {body:next,compacted:true,summary_usage:result.usage};
  }catch(error){
    record({event:'context.compaction',status:'failed',window_tokens:config.window,reserve_tokens:config.reserve,
      before_estimated_tokens:before,removed_items:removed.length,retained_items:recent.length,
      summary_usage:result?.usage??null,summary_wall_ms:Math.round(performance.now()-start),archive_path:archive});
    throw error; // no silent history deletion or fabricated checkpoint
  }
}
