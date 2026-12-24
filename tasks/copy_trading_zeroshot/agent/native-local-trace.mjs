// Local native tool observation only. Never record prompts, model reasoning,
// arbitrary command literals, private rows or credentials; never affect scoring.
import {openSync,closeSync,writeSync,fstatSync,constants} from 'node:fs';
import {createHash,randomUUID} from 'node:crypto';
export const NATIVE_TRACE_PATH='/tmp/memebench-native-tools.jsonl';
const LIMIT=262144,PREFIX=8192;
const WORDS=new Set('python python3 sqlite3 pandas numpy sklearn scipy statistics json csv pd np read_json read_csv json_normalize dataframe groupby agg aggregate mean median sum min max std quantile describe value_counts sort_values rolling corr fit predict print import from as for in if else open with jq awk grep sed cat head tail wc sort uniq cut tr ls find bash sh node rscript cd pwd echo printf join paste select where count order limit offset group by distinct avg round case when then end linearregression randomforestclassifier'.split(' '));
const ERRORS=['ModuleNotFoundError','ImportError','Permission denied','FileNotFoundError','command not found','SyntaxError','TypeError','ValueError','MemoryError','No space left on device','timed out','Traceback'];
const AGG=/^\s*["']?(rows|count|mean|median|sum|std|min|max|unique|win_rate|mean_return|median_return|drawdown|pnl|total)\b["']?\s*[:= ]\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*[,}]?\s*$/gim;
const digest=b=>createHash('sha256').update(b).digest('hex');
const prefix=s=>Buffer.from(s.slice(0,PREFIX*2)).subarray(0,PREFIX);
export function commandSummary(s){
  if(typeof s!=='string')return null;
  const b=prefix(s),words=(s.slice(0,PREFIX).match(/[A-Za-z_][A-Za-z_0-9]*/g)||[]).map(w=>w.toLowerCase()).filter(w=>WORDS.has(w));
  return {bytes:Buffer.byteLength(s),prefix_sha256:digest(b),hashed_bytes:b.length,shape:words.slice(0,64).join(' ')};
}
function pathSummary(p){
  if(typeof p!=='string')return null;
  const kind=p==='/work'||p.startsWith('/work/')?'work':p==='/query'||p.startsWith('/query/')?'query':p.startsWith('/tmp/')?'case-scratch':p.startsWith('/')?'absolute':'relative';
  return {kind,exact:p==='/work'||p==='/query'?p:null,prefix_sha256:digest(prefix(p)),bytes:Buffer.byteLength(p)};
}
function argsSummary(args){
  if(!args||typeof args!=='object')return {};
  const o={};
  if(typeof args.command==='string')o.command=commandSummary(args.command);
  if(typeof args.path==='string')o.path=pathSummary(args.path);
  for(const k of ['offset','limit'])if(Number.isSafeInteger(args[k]))o[k]=args[k];
  if(typeof args.content==='string')o.content_bytes=Buffer.byteLength(args.content);
  if(Array.isArray(args.edits))o.edits_count=args.edits.length;
  return o;
}
export function outputSummary(value){
  const chunks=typeof value==='string'?[value]:Array.isArray(value)?value.filter(c=>c?.type==='text'&&typeof c.text==='string').map(c=>c.text):null;
  if(chunks===null)return null;
  let bytes=0,used=0;const parts=[];
  for(const s of chunks){bytes+=Buffer.byteLength(s);if(used<PREFIX){const b=prefix(s).subarray(0,PREFIX-used);parts.push(b);used+=b.length;}}
  const b=Buffer.concat(parts),text=b.toString('utf8');
  return {bytes,prefix_sha256:digest(b),hashed_bytes:b.length,truncated:bytes>b.length,
    errors:ERRORS.filter(k=>text.toLowerCase().includes(k.toLowerCase())),
    aggregates:[...text.matchAll(AGG)].slice(0,8).map(m=>({name:m[1].toLowerCase(),value:m[2]}))};
}
export function createNativeLocalTrace(path){
  const active=new Map();let limited=false;
  function emit(row){
    if(!path||limited)return;
    try{
      const b=Buffer.from(JSON.stringify({...row,at:new Date().toISOString()})+'\n');
      if(b.length>8192)return;
      const fd=openSync(path,constants.O_WRONLY|constants.O_APPEND|constants.O_NOFOLLOW);
      try{
        const size=fstatSync(fd).size;
        if(size+b.length<=LIMIT-128)writeSync(fd,b);
        else{const marker=Buffer.from('{"event":"trace_limit"}\n');if(size+marker.length<=LIMIT)writeSync(fd,marker);limited=true;}
      }finally{closeSync(fd);}
    }catch{}
  }
  function start(key,tool,role,cwd,args){
    if(!path||active.has(key)||active.size>=512)return;
    const token={id:randomUUID(),started:performance.now()};active.set(key,token);
    emit({event:'tool_start',id:token.id,tool,role,cwd:pathSummary(cwd),args:argsSummary(args)});
  }
  function end(key,tool,role,cwd,details){
    if(!path)return;
    const token=active.get(key);active.delete(key);
    emit({event:'tool_end',id:token?.id??randomUUID(),tool,role,cwd:pathSummary(cwd),
      start_missing:!token,elapsed_ms:token?Math.round(performance.now()-token.started):null,...details});
  }
  return {
    pi(role,e,cwd){try{
      if(!['read','bash','write','edit'].includes(e?.toolName))return;
      const key='pi:'+role+':'+String(e.toolCallId);
      if(e.type==='tool_execution_start')start(key,e.toolName,role,cwd,e.args);
      if(e.type==='tool_execution_end'){
        const details=e.result?.details,structured=e.result?.structuredContent;
        // Pinned native Pi Bash returns structuredContent.exit_code,
        // wall_time_seconds and output; native read may expose only text.
        const exit=structured?.exit_code??details?.exitCode??details?.exit_code;
        end(key,e.toolName,role,cwd,{
          is_error:typeof e.isError==='boolean'?e.isError:typeof e.result?.isError==='boolean'?e.result.isError:null,
          exit_code:Number.isSafeInteger(exit)?exit:null,
          actual_duration_ms:Number.isFinite(e.durationMs)?Math.round(e.durationMs):Number.isFinite(structured?.wall_time_seconds)?Math.round(structured.wall_time_seconds*1000):null,
          tool_truncated:typeof structured?.truncated==='boolean'?structured.truncated:null,
          combined_text:outputSummary(typeof structured?.output==='string'?structured.output:e.result?.content),stdout:null,stderr:null});
      }
    }catch{}},
    sdk(role,e,cwd){try{
      const i=e?.item;if(!i||!['command_execution','file_change'].includes(i.type))return;
      const key='sdk:'+role+':'+String(i.id);
      if(e.type==='item.started')start(key,i.type,role,cwd,{command:i.command});
      if(e.type==='item.completed'){
        const exit=Number.isSafeInteger(i.exit_code)?i.exit_code:null;
        end(key,i.type,role,cwd,{status:['completed','failed','in_progress'].includes(i.status)?i.status:null,
          is_error:i.status==='failed'||(exit!==null&&exit!==0),exit_code:exit,
          command:commandSummary(i.command),combined_text:outputSummary(i.aggregated_output),
          stdout:null,stderr:null,changes_count:Array.isArray(i.changes)?i.changes.length:null});
      }
    }catch{}},
  };
}
