// Actual pinned Pi SDK session, synthetic stream only; never reads a login.
import assert from 'node:assert/strict';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createAgentSession,DefaultResourceLoader,ModelRuntime,SessionManager,SettingsManager} from '@earendil-works/pi-coding-agent';
import {InMemoryCredentialStore,createAssistantMessageEventStream} from '@earendil-works/pi-ai';
import {models,codexModel,nativeProfile} from '../_harbor/native-profile.mjs';

globalThis.fetch=()=>{throw Error('Provider network prohibited in this fixture')};
const prompt='Synthetic native matrix fixture';
for(const id of Object.keys(models)){
  const scratch=await mkdtemp(join(tmpdir(),'memebench-pi-native-profile-'));
  let session;
  try{
    const runtime=await ModelRuntime.create({modelsPath:null,modelsStorePath:join(scratch,'catalog'),
      refreshOnCreate:false,allowModelNetwork:false,credentials:new InMemoryCredentialStore()});
    runtime.hasConfiguredAuth=()=>true;
    const model=codexModel(runtime,id);
    let calls=0;
    runtime.streamSimple=(m,ctx)=>{
      calls++;
      assert.equal(m.id,id);
      assert.equal(m.contextWindow,models[id].context_window_tokens);
      assert.equal(ctx.messages.find(x=>x.role==='user').content.map(x=>x.text).join(''),prompt);
      const msg={role:'assistant',api:m.api,provider:m.provider,model:m.id,content:[{type:'text',text:'ok'}],stopReason:'stop',
        timestamp:Date.now(),usage:{input:0,output:0,cacheRead:0,cacheWrite:0,totalTokens:0,cost:{input:0,output:0,cacheRead:0,cacheWrite:0,total:0}}};
      const stream=createAssistantMessageEventStream();
      stream.push({type:'start',partial:msg});stream.push({type:'done',reason:'stop',message:msg});stream.end(msg);
      return stream;
    };
    const settingsManager=SettingsManager.inMemory();
    const resourceLoader=new DefaultResourceLoader({cwd:scratch,agentDir:scratch,settingsManager});
    await resourceLoader.reload();
    ({session}=await createAgentSession({cwd:scratch,agentDir:scratch,modelRuntime:runtime,model,
      thinkingLevel:'medium',settingsManager,resourceLoader,sessionManager:SessionManager.inMemory(),tools:['read','bash','edit','write']}));
    await session.prompt(prompt,{expandPromptTemplates:false});
    assert.equal(calls,1);
    assert.equal(session.messages.at(-1).content[0].text,'ok');
    for(const task of ['copy_trading_zeroshot','copy_trading_modeling'])
      assert.equal(nativeProfile(task,'pi-agent-session',id).model,id);
    console.log('Native Pi session:',id,'medium',model.contextWindow,'one synthetic turn');
  }finally{
    session?.dispose();
    await rm(scratch,{force:true,recursive:true});
  }
}
