// SDK usage is one completed native turn, not one HTTP response.
import {appendFileSync} from 'node:fs';
import {randomUUID} from 'node:crypto';
export const NATIVE_METER_PATH='/tmp/memebench-provider.jsonl';

export function nativeMeter(thread,{model,role,path=NATIVE_METER_PATH}){
  async function runStreamed(...args){
    const request=randomUUID();
    const base={request,requested_model:model,source:'codex-sdk-turn',role};
    const record=(event,extra={})=>appendFileSync(path,JSON.stringify({...base,event,...extra})+'\n',{mode:0o600});
    record('native.turn.requested');
    let result;
    try{result=await thread.runStreamed(...args);}
    catch(error){record('native.turn.failed');throw error;}
    async function* observed(){
      let terminal=false;
      try {
        for await(const event of result.events){
          if(event.type==='turn.completed'&&!terminal){
            const usage={};
            for(const k of ['input_tokens','cached_input_tokens','output_tokens','cache_write_input_tokens','reasoning_output_tokens'])
              if(Number.isSafeInteger(event.usage?.[k])&&event.usage[k]>=0)usage[k]=event.usage[k];
            record('native.turn.completed',{usage});
            terminal=true;
          }else if(event.type==='turn.failed'&&!terminal){
            record('native.turn.failed');terminal=true;
          }
          yield event;
        }
      }catch(error){
        if(!terminal){record('native.turn.failed');terminal=true;}
        throw error;
      }
      // A stream closed by a deadline without a terminal has no measured usage.
      // Leave it as a requested turn with no completion rather than inventing
      // a provider error, terminal response, cache hit, or HTTP status.
    }
    return {...result,events:observed()};
  }
  return {runStreamed};
}
