import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {observePiProvider} from './provider-observation.mjs';

test('native Pi observation records actual status and terminal usage without copying raw event fields',()=>{
  const dir=mkdtempSync(join(tmpdir(),'memebench-pi-observe-'));
  try {
    const path=join(dir,'provider.jsonl');
    const native=observePiProvider({path,enabled:true});
    native.response({status:503,headers:{authorization:'synthetic-private-never-record',
      'x-codex-primary-used-percent':'101','x-codex-secondary-used-percent':'synthetic-private-never-record'}});
    native.response({status:200,headers:{authorization:'synthetic-private-never-record',
      'x-codex-primary-used-percent':'17.5','x-codex-secondary-used-percent':'0'}});
    native.event({type:'response.completed',response:{model:'gpt-6-luna',status:'completed',
      usage:{input_tokens:17,output_tokens:5,input_tokens_details:{cached_tokens:4}},
      output:[{text:'synthetic-private-never-record'}]}});
    native.event({type:'response.done',response:{model:'gpt-6-luna',status:'completed'}});
    const withoutHttp=observePiProvider({path,enabled:true});
    withoutHttp.event({type:'response.failed',response:{model:'gpt-6-luna',status:'failed',
      error:{code:'server_error',message:'synthetic-private-never-record'}}});
    const raw=readFileSync(path,'utf8');
    assert.ok(!raw.includes('synthetic-private-never-record'));
    const rows=raw.trim().split('\n').map(JSON.parse);
    assert.equal(rows.length,4);
    assert.deepEqual(rows.slice(0,2).map(r=>r.status),[503,200]);
    assert.deepEqual(rows[0].quota,{});
    assert.deepEqual(rows[1].quota,{'x-codex-primary-used-percent':'17.5','x-codex-secondary-used-percent':'0'});
    assert.notEqual(rows[0].request,rows[1].request);
    assert.equal(rows[1].request,rows[2].request);
    assert.deepEqual(rows[2].usage,{input_tokens:17,output_tokens:5,cached_input_tokens:4});
    assert.equal(rows[2].model,'gpt-6-luna');
    assert.equal(rows[3].event,'response.failed');
    assert.equal(rows[3].error_code,'server_error');
    assert.deepEqual(rows[3].usage,{});
    assert.notEqual(rows[2].request,rows[3].request);
    assert.ok(!rows.some(r=>r.event==='http'&&r.request===rows[3].request));
  } finally {rmSync(dir,{recursive:true,force:true});}
});
