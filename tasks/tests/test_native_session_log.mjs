// Offline typed native-visible logger fixture; no provider call or credentials.
import {createSessionLog} from '../_harbor/session-log.mjs';
import {mkdtemp,writeFile,mkdir,readFile,readdir,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';

const d=await mkdtemp(join(tmpdir(),'memebench-session-log-'));
try{
  const path=join(d,'session.jsonl'),files=join(d,'session-files');
  await writeFile(path,'',{mode:0o600});await mkdir(files,{mode:0o700});
  const text='Exact native task fixture',sha=createHash('sha256').update(text).digest('hex');
  const log=createSessionLog(path,files);
  log.start({harness:'pi-agent-session',model:'gpt-6-luna',effort:'medium',task_instruction_sha256:sha,fit_seconds:1800},text);
  log.phase({phase:'fit',submitted:0,remaining_seconds:1800});
  log.pi({type:'message_end',message:{role:'user',content:text}});
  log.pi({type:'message_end',message:{role:'assistant',content:[{type:'thinking',thinking:'DO_NOT_PERSIST_REASONING'},{type:'text',text:'Visible answer.'}]}});
  log.pi({type:'tool_execution_start',toolName:'wallet_history',toolCallId:'call1',args:{limit:10}});
  log.pi({type:'tool_execution_end',toolName:'wallet_history',toolCallId:'call1',result:{content:[{type:'text',text:'{"file":"/query/wallet.parquet","sha256":"fixture"}'}]}});
  log.pi({type:'tool_execution_start',toolName:'bash',toolCallId:'credential-test',args:{command:'cat /run/memebench/native-auth.json'}});
  log.pi({type:'tool_execution_end',toolName:'bash',toolCallId:'credential-test',result:{content:[{type:'text',text:'MUST_NOT_SAVE_CREDENTIAL_FILE'}]}});
  log.sdk({type:'turn.started'},'test-codex');
  log.sdk({type:'item.completed',item:{type:'reasoning',id:'private',text:'DO_NOT_PERSIST_REASONING'}},'test-codex');
  log.sdk({type:'item.completed',item:{type:'agent_message',id:'visible',text:'Checked the actual file.'}},'test-codex');
  log.sdk({type:'item.completed',item:{type:'file_change',id:'file',changes:[{path:'/work/model.py',kind:'add'}],status:'completed'}},'test-codex');
  log.sdk({type:'item.started',item:{type:'mcp_tool_call',id:'seal',tool:'seal_fit',arguments:{},status:'in_progress'}},'test-codex');
  log.sdk({type:'item.completed',item:{type:'mcp_tool_call',id:'seal',tool:'seal_fit',status:'completed',arguments:{},result:{structured_content:{result:{phase:'live',fit_transition:'sealed',submitted:0}}}}},'test-codex');
  const large='actual visible long tool output '.repeat(3000);
  for(const id of ['x','y']){log.toolCall(id,'local_shell',{command:'head file'});log.toolResult(id,'local_shell',large);}
  log.toolCall('z','submit_follow',{follow:true,api_key:'SECRET_FIXTURE'});
  log.toolResult('z','submit_follow','{"accepted":true,"access_token":"SECRET_FIXTURE"}');
  const receipt=log.close('complete');assert(receipt.complete);
  const raw=await readFile(path,'utf8'),rows=raw.trim().split('\n').map(JSON.parse);
  assert.equal(rows.length,receipt.events);
  assert(rows.every((r,i)=>r.seq===i+1));
  assert(rows.some(r=>r.event==='task_instruction'&&r.text===text&&r.sha256===sha));
  assert(rows.some(r=>r.event==='user_message'&&r.task_instruction_ref===1));
  assert(rows.some(r=>r.event==='assistant_message'&&r.content[0].text==='Visible answer.'));
  assert(rows.some(r=>r.event==='phase'&&r.phase==='live'&&r.fit_transition==='sealed'));
  assert(rows.some(r=>r.event==='tool_result'&&r.start_missing===true&&r.args.changes[0].path==='/work/model.py'));
  assert(!raw.includes('DO_NOT_PERSIST_REASONING')&&!raw.includes('MUST_NOT_SAVE_CREDENTIAL_FILE')&&!raw.includes('SECRET_FIXTURE'));
  const refs=rows.filter(r=>r.result?.file_ref).map(r=>r.result);
  assert.equal(refs.length,2);assert.equal(refs[0].sha256,refs[1].sha256);
  const names=await readdir(files);assert.equal(names.length,1);
  const blob=await readFile(join(files,names[0]));assert.equal(createHash('sha256').update(blob).digest('hex'),refs[0].sha256);
  assert.equal(JSON.parse(blob.toString()).text,large);
  // The trusted participant appends the actual submission only after the
  // native child exits; exercise the same Python writer against this JSONL.
  const py=new URL('../_harbor/session_log.py',import.meta.url).pathname;
  await new Promise((resolve,reject)=>{const child=spawn('python3',['-c',`import importlib.util,sys
spec=importlib.util.spec_from_file_location('session_log',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
s=m.SessionLog(sys.argv[2],sys.argv[3]);assert s.prior_event=='harness_end'
s.append('tool_call',agent='participant',name='submit_follow',args={'follow':True})
s.append('tool_result',agent='participant',name='submit_follow',result={'accepted':True})
assert s.close('complete',event='session_end')['complete']`,py,path,files],{stdio:'inherit'});child.on('error',reject);child.on('close',code=>code===0?resolve():reject(Error('Python fixture exit '+code)));});
  const final=(await readFile(path,'utf8')).trim().split('\n').map(JSON.parse);
  assert(final.every((r,i)=>r.seq===i+1));
  assert.deepEqual(final.slice(-3).map(r=>r.event),['tool_call','tool_result','session_end']);
  assert.equal(final.at(-2).result.accepted,true);
  console.log('PASS visible typed Pi/Codex/Simple evidence, hidden/credential exclusion, large results de-duplicated, intact sequence and Python participant append; actual model/network calls 0');
}finally{await rm(d,{recursive:true,force:true});}
