// SDK usage is one completed native turn, not one HTTP response.
import {sdkBlock} from '../../../../tasks/_harbor/provider-block.mjs';
import {appendFileSync} from 'node:fs';
import {randomUUID} from 'node:crypto';
export const NATIVE_METER_PATH='/tmp/memebench-provider.jsonl';

export function nativeMeter(thread,{model,role,webSearchMode,configuredProvider,path=NATIVE_METER_PATH}){
  async function runStreamed(...args){
    const request=randomUUID();
    const base={request,requested_model:model,source:'codex-sdk-turn',role,...(webSearchMode?{web_search_mode:webSearchMode}:{}),
      ...(configuredProvider?{configured_provider:configuredProvider}:{})};
    let webSearchObserved=false;
    const record=(event,extra={})=>appendFileSync(path,JSON.stringify({...base,event,...extra})+'\n',{mode:0o600});
    record('native.turn.requested');
    const interrupted=()=>role==='modeling'&&args[1]?.signal?.aborted&&args[1].signal.reason==='memebench_fit_deadline';
    // For an incomplete turn absence of a search item is unknown, not proof.
    const observation=()=>webSearchObserved?true:null;
    const failure=(block)=>interrupted()&&!block?record('native.turn.interrupted',{reason:'fit_deadline',web_search_observed:observation()}):record('native.turn.failed',{web_search_observed:observation(),...(block?{provider_block:block}:{})});
    let result;
    try{result=await thread.runStreamed(...args);}
    catch(error){failure();throw error;}
    async function* observed(){
      let terminal=false;
      try {
        for await(const event of result.events){
          if(!webSearchObserved&&['item.started','item.updated','item.completed'].includes(event.type)&&event.item?.type==='web_search'){
            webSearchObserved=true;
            // Do not retain the query, result, text or other item payload.
            record('native.web_search.observed',{item_event:event.type,web_search_observed:true});
          }
          if(event.type==='turn.completed'&&!terminal){
            const usage={};
            for(const k of ['input_tokens','cached_input_tokens','output_tokens','cache_write_input_tokens','reasoning_output_tokens'])
              if(Number.isSafeInteger(event.usage?.[k])&&event.usage[k]>=0)usage[k]=event.usage[k];
            record('native.turn.completed',{usage,web_search_observed:webSearchObserved});
            terminal=true;
          }else if(event.type==='turn.failed'&&!terminal){
            failure(sdkBlock(event));terminal=true;
          }
          yield event;
        }
      }catch(error){
        if(!terminal){failure();terminal=true;}
        throw error;
      }
      if(!terminal&&interrupted())record('native.turn.interrupted',{reason:'fit_deadline',web_search_observed:observation()});
      // A stream closed by a deadline without a terminal has no measured usage.
      // Only a deliberate fit transition is marked interrupted; otherwise leave
      // the request incomplete without inventing usage or a provider error.
    }
    return {...result,events:observed()};
  }
  return {runStreamed};
}
