// PS5LM v23.2. Only the existing main-turn gate in ps5Before22 can enter here.
// Do not normalize message text, process IDs, object key order or tool order.
const ps5Pairs232=new WeakMap(), ps5Fragments232=new WeakMap();
function ps5Restore232(cfg,w,req,g){
 const kw=w.chat_template_kwargs, effort=cfg.getReasoningEffort?.();
 if(!g.confirmed || effort!=="xhigh" || cfg.getModel?.()!==w.model ||
    req?.config?.thinkingConfig?.includeThoughts===false || w.enable_thinking===false ||
    kw?.enable_thinking===false || w.reasoning_control===false ||
    (w.reasoning_effort!=null && w.reasoning_effort!=="xhigh") ||
    (kw?.reasoning_effort!=null && kw.reasoning_effort!=="xhigh"))return false;
 if(kw?.reasoning_effort==="xhigh" && kw.enable_thinking===true)return false;
 w.chat_template_kwargs={...kw,enable_thinking:true,reasoning_effort:"xhigh"};
 return true;
}
function ps5Freeze232(x){
 if(x && typeof x==="object" && !Object.isFrozen(x)){
  for(const v of Object.values(x))ps5Freeze232(v);
  Object.freeze(x);
 }
 return x;
}
function ps5Snapshot232(cfg,key,w){
 const raw=JSON.stringify(w), body=JSON.parse(raw);
 // Reuse only an identical JSON fragment, never token counts or permission decisions.
 // A different session, role, model, template, tools or parameter set misses.
 const {messages,...options}=body;
 const scope=JSON.stringify([key,options]), prev=ps5Fragments232.get(cfg);
 let reused=0;
 if(prev?.scope===scope && prev.tools && body.tools){
  body.tools=prev.tools;reused=1;
 }
 return {raw,body:ps5Freeze232(body),scope,reused};
}
function ps5Budget232(g,wire,n){
 const ceiling=Number.isSafeInteger(g.ceiling)&&g.ceiling>0?g.ceiling:wire;
 const intended=wire===g.clamp?ceiling:Math.min(wire,ceiling);
 return Math.min(32000,intended,g.window-n-10000);
}
async function ps5Exact232(cfg,turn,w,req,g,sample,key,state){
 const signal=req?.config?.abortSignal, version=state.main232=(state.main232??0)+1;
 const guard=()=>{
  signal?.throwIfAborted?.();
  if(cfg.getSessionId?.()!==key || ps5Queue22.get(key)!==state || state.main232!==version)ps5Abort22(signal);
 };
 const start=performance.now();
 const timer=AbortSignal.timeout(4000);
 sample.confirmed=!!g.confirmed;
 sample.repaired=!!g.repaired;
 sample.clamp=g.clamp;
 sample.attempts=0;
 // Recount on a concurrent edit and also after changing the output budget.
 // Never issue a second completion.
 try{
  for(let i=0;i<4;++i){
   guard();
   const s=ps5Snapshot232(cfg,key,w);
   const k=Number.isInteger(s.body.max_completion_tokens)?"max_completion_tokens":"max_tokens";
   if(!Number.isSafeInteger(s.body[k]) || s.body[k]<1)return;
   let candidate=s.body, raw=s.raw;
   const count=async()=>{
    ++sample.attempts;
    const res=await fetch(ps5Base21+"/chat/completions/input_tokens",{
      method:"POST",headers:{"content-type":"application/json"},body:raw,
      credentials:"omit",redirect:"error",cache:"no-store",signal:signal?AbortSignal.any([signal,timer]):timer
    });
    const n=res.ok?(await res.json()).input_tokens:undefined;
    return Number.isSafeInteger(n)&&n>0?n:undefined;
   };
   let n;
   try{n=await count()}catch{guard();return}
   guard();
   if(s.raw!==JSON.stringify(w))continue;
   if(!n)return;
   const limit=ps5Budget232(g,s.body[k],n);
   if(limit<1)throw new RangeError("PS5LM: insufficient context for reply and 10000-token reserve");
   if(limit!==s.body[k]){
    candidate=ps5Freeze232({...s.body,[k]:limit});
    raw=JSON.stringify(candidate);
    let verified;
    try{verified=await count()}catch{guard();return}
    guard();
    if(s.raw!==JSON.stringify(w))continue;
    if(!verified || verified!==n)return;
   }
   Object.assign(w,candidate);
   if(JSON.stringify(w)!==raw)throw new Error("PS5LM: request changed after counting");
   sample.exact=n;sample.limit=limit;sample.reserve=g.window-n-limit;
   sample.reused=s.reused;sample.xhigh=candidate.chat_template_kwargs?.reasoning_effort==="xhigh";
   if(raw.length<=1048576)ps5Fragments232.set(cfg,{scope:s.scope,tools:candidate.tools});
   else ps5Fragments232.delete(cfg);
   if(/^[0-9a-f]{32}$/.test(process.env.PS5LM_COMPARE_232??"") && !state.sent232){
    ps5Pairs232.set(w,process.env.PS5LM_COMPARE_232);
    state.sent232=true;
   }
   return;
  }
  throw new Error("PS5LM: unstable request during token count");
 }finally{
  sample.ms=Math.round(performance.now()-start);
  qt14Trace(cfg,turn,"count22",sample);
 }
}
