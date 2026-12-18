"""Exact-version installer, never starts or stops a client."""
from pathlib import Path
import os,sys,tempfile,hashlib,subprocess
root=Path(os.environ['LOCALAPPDATA'])
rt=root/'Qwen Code Desktop/runtime/qwen-code'
dest=rt/'lib/chunks'
ci=Path(__file__).resolve().parent
backup=root/'PS5LM-QwenBackup/0.30.3/v233'
sha=lambda b:hashlib.sha256(b).hexdigest()
pins={
 'AL7KKIJQ':'caef4b82ed62bb500b0d9adfb13ce75992c671d16134453da70ad62473d48043',
 'V5LFMDTL':'a738236b28def17cd5b9cdcdf61ededa61710004c90f9cef38cfd39e151d13a6',
 'P46F56PY':'a74e426e3fc54bff22855429579c9855b73fae5d8dfa7e5b6e1b0d51006a7ebf',
 'H3RW7P7M':'83526df8d28ffc9b59a5b92295a09b4c588b717b78a046ec7b26cbfb1881544e'}
def patch(name,data):
    assert sha(data)==pins[name]
    text=data.decode('utf-8')
    def edit(a,b):
        nonlocal text
        if text.count(a)!=1:raise ValueError((name,a[:74],text.count(a)))
        text=text.replace(a,b)
    def before(a,b):edit(a,b+a)
    def after(a,b):edit(a,a+b)
    if name!='V5LFMDTL':
        text+='\nimport * as ps233 from "./ps5lm-v233/session.mjs";\n'
    if name in ('AL7KKIJQ','P46F56PY'):
        text+='import * as hist233 from "./ps5lm-v233/history.mjs";\n'
    if name=='AL7KKIJQ':
        edit('if(hit){debugLogger6.debug("hit"', 'if(hit&&ps233.cacheHit(this.config,this.params,stats)){debugLogger6.debug("hit"')
        before('const toolResult={llmContent,...result.isTruncated?', 'if(!nestedRead&&!isAutoMem)ps233.recordRead(this.config,this.params,result.stats??stats,llmContent);')
        after('async function truncateToolOutput(config,toolName,content,limits,promptId,callId){',
              'limits=hist233.limits(config,toolName,content,limits,measureToolOutput);')
        edit('const truncatedContent=keep===','let truncatedContent=keep===')
        a=text.index('const safeFileName=',text.index('let truncatedContent=keep==='))
        before(text[a:a+66],'truncatedContent=hist233.diagnostics(persistenceConfig,content,truncatedContent);')
    if name=='P46F56PY':
        after('let userContent=createUserContent(params.message);','''
if(!this.isForkedChat&&ps5Enabled17(this.config)&&model===this.config.getModel()&&!ps5State17.scope.getStore()){
 ps233.bind(this.config,model,undefined,(turn,ev,x)=>qt14Trace(this.config,turn,ev,x));
 ps233.start(this.config,prompt_id,this.history,userContent);
 userContent=ps233.boundary(this.config,this.history,userContent);
}
''')
        before('const truncated=await truncateLlmContent(this.config,toolName,content,','const pinned233=ps233.pin(this.config,toolName,scheduledCall.request,content);')
        edit('const truncated=await truncateLlmContent(this.config,toolName,content,','const truncated=pinned233?{content}:await truncateLlmContent(this.config,toolName,content,')
        edit('if((postToolUseAdditionalContext||reminderEnvelope)&&typeof content==="string"&&!',
             'if(!ps233.exempt(this.config,[{callId:scheduledCall.request.callId}])&&(postToolUseAdditionalContext||reminderEnvelope)&&typeof content==="string"&&!')
        after('const slots=collectTextSlots(entries,includeTopLevelText)', '.filter(x=>!ps233.exempt(config,[entries[x.entryIndex]]))')
        key='filePath=>isManagedMemoryPath(filePath,projectRoot,targetDir,owner)'
        assert text.count(key)==4
        for cfg in ['config','this.config','this.config','this.coreConfig']:
            text=text.replace(key,'filePath=>ps233.protect('+cfg+',filePath)||isManagedMemoryPath(filePath,projectRoot,targetDir,owner)',1)
        after('setHistory(history,completedToolCallIds){','ps233.changed(this.config);')
        edit('compressFast(ps5Trigger){this.adoptTokenCountsForRoute();','compressFast(ps5Trigger,choice233){this.adoptTokenCountsForRoute();')
        edit('const mcMeta=mcResult.meta;const newHistory=mcResult.history.map','const mcMeta=choice233?undefined:mcResult.meta;const newHistory=choice233?.h??mcResult.history.map')
        edit('async tryCompressChatFast(ps5Trigger){const{info,microcompactMeta}=this.getChat().compressFast(ps5Trigger);',
             '''async tryCompressChatFast(ps5Trigger,choice233){const{info,microcompactMeta}=this.getChat().compressFast(ps5Trigger,choice233);
if(info.compressionStatus===1){ps233.changed(this.config);if(choice233)this.config.getFileReadCache()?.markAllReadsEvictedFromHistory?.()}''')
        edit('let compacted22=false;', 'let compacted22=false,defer233=false;')
        edit('const fast=await client.tryCompressChatFast("token_limit");',
             '''let picked233;
   if(before<hard && ps5Enabled17(this.config)&&!this.config.getAutoMemoryContext?.()){
    try{
     const keep=f=>!!f&&(ps233.protect(this.config,f)||isManagedMemoryPath(f,this.config.getProjectRoot(),this.config.getTargetDir(),this.config.getProjectMemoryOwner?.()));
     picked233=await hist233.plan(this.config,prompt_id,this.history,userContent,{...this.generationConfig,...params.config},
      auto,hard,contextWindowForClamp,Math.min(32000,outputCeiling),
      h=>microcompactHistory(h,null,this.config.getClearContextOnIdle(),{force:true,preserveReadFileResult:keep})
       .history.map(c=>c.role==="model"?stripThoughtPartsFromContent(c):c).filter(Boolean),
      (h,u)=>projectSessionReferenceHistory(movePromptContextAheadOfUserText(
       slimCompactionInput(this.getRequestHistory(u,[...h,u]),requestModalities).slimmedHistory),this.config,prompt_id),keep);
    }catch(e){params.config?.abortSignal?.throwIfAborted?.();qt14Trace(this.config,prompt_id,"preview233",{fallback:true})}
   }
   params.config?.abortSignal?.throwIfAborted?.();
   defer233=picked233?.id===0;
   const fast=defer233?{compressionStatus:5}:await client.tryCompressChatFast("token_limit",picked233?.id>1?picked233:undefined);''')
        edit('if(exactRoute||isHardTier&&!shouldForceFromHard){','if(exactRoute||defer233&&!isHardTier||isHardTier&&!shouldForceFromHard){')
        edit('const{committedHistory,recordedHistory}=buildRepetitiveHistoryCommit(newHistory,options2,excludeTrailing);',
             '''const protected233=ps233.recover(this.config,this.history,newHistory);
if(protected233!==newHistory)info.newTokenCount+=estimateContentTokens(protected233.slice(newHistory.length));
const{committedHistory,recordedHistory}=buildRepetitiveHistoryCommit(protected233,options2,excludeTrailing);''')
        after('this.setHistory(committedHistory,this.completedToolCallIds);','ps233.changed(this.config,true);')
        edit('const providerSupportsCacheSharing=supportsCompressionCacheSharing(config);',
             '''const allow233=ps5Enabled17(config)&&!!ps233.state(config)&&contentGeneratorConfig.enableCacheControl!==false;
const providerSupportsCacheSharing=supportsCompressionCacheSharing(config)||allow233;''')
        edit('const sharedResult=await config.getBaseLlmClient().generateText({contents:',
             'const shared233=()=>config.getBaseLlmClient().generateText({contents:')
        after('maxAttempts:1,promptCacheSharing:true});',
            '''const sharedResult=await (allow233?ps5State17.scope.run("share233",shared233):shared233());''')
        edit('return runSideQuery(config,{purpose:"chat-compression",',
             'const cold233=()=>runSideQuery(config,{purpose:"chat-compression",')
        edit('abortSignal,promptId})},"runColdCompression")','abortSignal,promptId});return ps5Enabled17(config)?ps5State17.scope.run("side",cold233):cold233()},"runColdCompression")')
    if name=='H3RW7P7M':
        text+='import * as wire233 from "./ps5lm-v233/wire.mjs";\n'
        edit('return {headers:{"X-PS5LM-Task":role,...(pair?', 'return {headers:{"X-PS5LM-Task":role==="share233"?"chat":role,...(w.stream&&["chat","share233","side"].includes(role)?ps233.headers(cfg):{}),...(pair?')
        a='if(!await ps5Before22(this.client?.baseURL,this.config.cliConfig,userPromptId,openaiRequest,request,isStreaming))'
        edit(a,r'''const cfg233=this.config.cliConfig;
const target233=ps5Enabled17(cfg233)&&this.client?.baseURL?.replace(/\/+$/,"")===ps5Base21&&openaiRequest.model===cfg233.getModel();
if(target233&&!ps5State17.scope.getStore()&&isStreaming)
 wire233.install(cfg233,this,ps5Base21,(turn,ev,x)=>qt14Trace(cfg233,turn,ev,x),ps5Arm21,ps5Restore232);
if(target233&&ps5State17.scope.getStore()==="share233"){
 await wire233.prepareSummary(cfg233,openaiRequest,request,ps5Base21,userPromptId);
}else '''+a)
        before('qt14Trace(cfg,turn,"usage22",','if(m22.exact===u.prompt_tokens)ps233.commit(cfg,w);else ps233.changed(cfg);')
        edit('parentSignal,chatChunkContentChars):stream;',
             '''parentSignal,chatChunkContentChars,ps5Options17(this.config.cliConfig,userPromptId,openaiRequest)?.headers?.["X-PS5LM-View"]?
wire233.progress(this.config.cliConfig,userPromptId,openaiRequest,ps5Measure22.get(openaiRequest)?.exact):undefined):stream;''')
    if name=='V5LFMDTL':
        edit('function*withStreamGuards(source,idleMs,maxLifetimeMs,abortRequest,parentSignal,contentChars){',
             'function*withStreamGuards(source,idleMs,maxLifetimeMs,abortRequest,parentSignal,contentChars,meter233){')
        after('const streamStartedAt=performance.now();','''let first233=true,extension233=0,lastData233=streamStartedAt;
const cap233=idleMs>0?Math.min(idleMs,120000):0;''')
        edit('const idleIn=idleMs>0?idleMs:Number.POSITIVE_INFINITY;',
             '''const idleIn=idleMs>0?(meter233?Math.max(0,idleMs+(first233?extension233:0)-(awaitedAt-lastData233)):idleMs):Number.POSITIVE_INFINITY;''')
        edit('yield result.value}}finally{if(timer!==void 0)', 'yield result.value;if(meter233)lastData233=performance.now()}}finally{if(timer!==void 0)')
        before('chunksReceived+=1;if(progressWindow)', '''if(meter233){
 const progress233=meter233(result.value);
 if(progress233>=0){
  if(!first233&&idleMs>0&&performance.now()-lastData233>=idleMs){
   abortRequest();throw new StreamInactivityTimeoutError(idleMs,chunksReceived,performance.now()-streamStartedAt);
  }
  if(first233&&idleMs>0){
   if(performance.now()-streamStartedAt>=idleMs+extension233){
    abortRequest();throw new StreamInactivityTimeoutError(idleMs,chunksReceived,performance.now()-streamStartedAt);
   }
   if(progress233===1)extension233=Math.min(cap233,performance.now()-streamStartedAt);
  }
  if(parentSignal?.aborted)parentSignal.throwIfAborted();
  continue;
 }
 lastData233=performance.now();if(first233){windowStartMs=upstreamMs;first233=false}
}''')
    return text.encode('utf-8')

def install(commit):
    if not __debug__:raise RuntimeError('Assertions required')
    backup.mkdir(parents=True,exist_ok=True)
    files={}
    node=rt/'node/node.exe'
    with tempfile.TemporaryDirectory(dir=backup) as tmp:
        folder=dest/'ps5lm-v233'
        for n in ['session.mjs','history.mjs','wire.mjs']:
            p=folder/n
            new=(ci/n).read_bytes()
            if p.exists():assert p.read_bytes()==new
            else:files[p]=(None,new)
            subprocess.run([node,'--check',ci/n],check=True)
        for name in pins:
            p=dest/('chunk-'+name+'.js')
            b=backup/p.name
            old=p.read_bytes()
            new=patch(name,old)
            if not b.exists():
                with b.open('xb') as f:f.write(old)
            assert b.read_bytes()==old
            trial=Path(tmp)/(name+'.mjs')
            trial.write_bytes(new)
            job=subprocess.run([node,'--check',trial],capture_output=True)
            if job.returncode:
                print(name,[s[:160] for s in job.stderr.decode(errors='replace').splitlines() if 'SyntaxError:' in s][:2])
                raise ValueError(name)
            files[p]=(old,new)
            if name=='V5LFMDTL':
                s=new.decode()
                g=s[s.index('async function*withStreamGuards'):s.index('__name(withStreamGuards,')]
                (Path(tmp)/'guard.mjs').write_text('const __name=x=>x,STREAM_PROGRESS_MIN_CHARS=8,STREAM_PROGRESS_WINDOW_MS=1000;class StreamInactivityTimeoutError extends Error{} class StreamLifetimeExceededError extends Error{} export '+g,encoding='utf8')
        subprocess.run([node,ci/'test.mjs',Path(tmp)/'guard.mjs'],check=True)
        def replace(p,content):
            with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:f.write(content)
            try:os.replace(f.name,p)
            finally:Path(f.name).unlink(missing_ok=True)
        if commit:
            folder.mkdir(exist_ok=True)
            changed=[]
            try:
                for p,(old,new) in files.items():
                    assert (not p.exists() if old is None else p.read_bytes()==old)
                    replace(p,new)
                    changed.append(p)
                for p,(_,new) in files.items():
                    assert p.read_bytes()==new
                    print(p.name,sha(new))
            except BaseException:
                for p in reversed(changed):
                    old,new=files[p]
                    if p.read_bytes()==new:
                        if old is None:p.unlink()
                        else:replace(p,old)
                raise
if __name__=='__main__':install(sys.argv[1:]==['--apply'])
