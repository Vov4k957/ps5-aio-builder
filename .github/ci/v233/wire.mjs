import {state,headers,bind} from "./session.mjs";
// Read-only exact count. No generation, peer redirect, transcript or body logging.
export async function count(base,cfg,w,signal,deadline,fetcher=fetch){
 const key=headers(cfg);
 if(!key["X-PS5LM-View"])return;
 const signals=[signal,deadline,AbortSignal.timeout(2300)].filter(Boolean);
 const raw=JSON.stringify(w);
 const result=await fetcher(base+"/chat/completions/input_tokens",{
  method:"POST",body:raw,credentials:"omit",cache:"no-store",redirect:"error",
  headers:{"content-type":"application/json",...key},signal:AbortSignal.any(signals)
 });
 if(!result.ok||JSON.stringify(w)!==raw)return;
 const data=await result.json();
 if(!Number.isSafeInteger(data.input_tokens)||data.input_tokens<1||!data.ps5lm233)return;
 return {n:data.input_tokens,...data.ps5lm233};
}
export function install(cfg,pipeline,base,trace,arm,restore){
 const preview=async(req,turn,deadline)=>{
  const ctx=pipeline.createRequestContext(req,true);
  const candidate=await pipeline.buildRequest(req,turn,ctx,true);
  if(candidate.model!==cfg.getModel?.())return;
  restore(cfg,candidate,req,{confirmed:cfg.getReasoningEffort?.()==="xhigh"});
  arm(base,cfg,turn,candidate,req,true);
  return count(base,cfg,candidate,req.config?.abortSignal,deadline);
 };
 return bind(cfg,cfg.getModel(),preview,trace);
}
export async function prepareSummary(cfg,w,req,base,turn,probe=count){
 const s=state(cfg);
 if(!s||w.model!==s.model||req.promptCacheSharing!==true)throw Error("PS5LM: summary route mismatch");
 const window=cfg.getContentGeneratorConfig?.()?.contextWindowSize;
 const limit=w.max_completion_tokens??w.max_tokens;
 if(!(limit>0)||!(window>0))throw Error("PS5LM: unknown summary budget");
 if(w.tools?.length){w.tool_choice="none";w.parallel_tool_calls=false}
 w.cache_prompt=true;
 const original=JSON.stringify(w);
 const v=await probe(base,cfg,w,req.config?.abortSignal);
 req.config?.abortSignal?.throwIfAborted?.();
 const fit=!!v?.epoch&&v.past>0&&v.past<=v.common&&v.past<v.n&&v.n+limit<=window&&original===JSON.stringify(w);
 s.trace?.(turn,"summary233",{fit,n:v?.n??0,common:v?.common??0,past:v?.past??0,limit});
 if(!fit)throw Error("PS5LM: no compatible summary prefix");
}
// Never forward a bare progress frame as assistant text. The progress stream
// belongs to one OpenAI iterator, and its completion ID must stay constant.
export function meter(expected,notify){
 let id,total,cache,processed=0,closed=false,ms=-1;
 return chunk=>{
  const p=chunk?.prompt_progress,c=chunk?.choices?.[0];
  const d=c?.delta;
  if(!p||c?.finish_reason||d?.content||d?.tool_calls?.length||d?.reasoning_content||d?.reasoning||chunk?.usage){
   if(d?.content||d?.tool_calls?.length||d?.reasoning_content||d?.reasoning||c?.finish_reason)closed=true;
   if(!closed&&!chunk?.usage&&!c?.finish_reason&&(!d||Object.keys(d).every(k=>k==="role"||d[k]==null||d[k]==="")))return 0;
   return -1;
  }
  if(closed||!chunk.id||id&&chunk.id!==id||![p.total,p.cache,p.processed].every(Number.isSafeInteger)||
     !Number.isFinite(p.time_ms)||p.time_ms<ms||p.total<=0||p.total<=p.cache||p.cache<0||
     p.processed>p.total||p.processed<p.cache||expected&&expected!==p.total||
     total!==undefined&&(p.total!==total||p.cache!==cache))return 0;
  id=chunk.id;total=p.total;cache=p.cache;
  const fresh=p.processed-cache;
  if(fresh<=processed)return 0;
  ms=p.time_ms;processed=fresh;
  notify?.({processed,total,cache,ms});return 1;
 };
}
export function progress(cfg,turn,w,expected){
 const s=state(cfg);if(!s)return;
 let last=-1;
 return meter(expected,o=>{
  if(last<0||o.ms-last>=5000||o.processed+o.cache===o.total){
   last=o.ms;s.trace?.(turn,"progress233",o);
  }
 });
}
