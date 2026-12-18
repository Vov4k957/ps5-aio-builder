// PS5LM v23.3. Per-config short-lived state, shared by the pinned desktop chunks.
// Do not log text, IDs, headers, token streams, file names or content digests.
import {createHash,randomBytes} from "node:crypto";
import {win32} from "node:path";
const sessions=new WeakMap();
const hash=s=>createHash("sha256").update(s).digest("hex");
const path=p=>typeof p==="string"&&p?win32.normalize(p).toLowerCase():"";
const ver=s=>s&&Number.isFinite(s.mtimeMs)&&Number.isFinite(s.ctimeMs)&&s.ino?
 [s.dev,s.ino,s.size,s.mtimeMs,s.ctimeMs].join("/"):null;
const base=p=>win32.basename(p).toLowerCase();
const output=r=>typeof r?.response?.output==="string"?r.response.output:
 typeof r?.response?.content==="string"?r.response.content:"";
const failed=t=>/^\s*(?:error\b|failed\b|cancel[le]ed|denied\b|ошибка|отменено)|permission denied|exit code:\s*[1-9]/im.test(t);
const shortened=t=>/\[CONTENT TRUNCATED\]|Output too large|full output (?:saved|stored)|\[PS5:|Wasted call.*unchanged since/i.test(t);
const read=n=>n==="read_file";
const write=n=>n==="write_file"||n==="edit"||n==="replace";
function pairList(h){
 const pending=new Map(),pairs=[];
 for(let i=0;i<h.length;i++)for(const p of h[i]?.parts??[]){
  const c=p.functionCall,r=p.functionResponse;
  if(c?.id)pending.set(c.id,{c,i});
  if(!r?.id||!pending.has(r.id))continue;
  const {c:call,i:start}=pending.get(r.id);
  pending.delete(r.id);
  if(call.name!==r.name)continue;
  const text=output(r), file=path(call.args?.file_path??call.args?.path);
  pairs.push({id:r.id,c:call,r,i:start,end:i,name:r.name,file,text,ok:!!text&&!r.response?.error&&!failed(text)});
 }
 return pairs;
}
function setText(pair,t){
 const z=pair.r.response;
 if(typeof z.output==="string")z.output=t;else z.content=t;
}
function rawGoal(u){
 return (u?.parts??[]).filter(p=>typeof p.text==="string"&&!p.thought&&!p.partMetadata?.systemReminder)
  .map(p=>p.text.replace(/<system-reminder>[\s\S]*?<\/system-reminder>/gi,"")).join("\n").slice(-16384);
}
function state(cfg){
 const s=sessions.get(cfg);
 return s&&cfg.getSessionId?.()===s.sid&&cfg.getModel?.()===s.model?s:undefined;
}
export function bind(cfg,model,preview,trace){
 if(!cfg||cfg.getModel?.()!==model)return;
 let s=state(cfg);
 if(!s){
  s={sid:cfg.getSessionId?.(),model,key:randomBytes(16).toString("hex"),seen:new Map(),resident:new Map(),reads:new Map()};
  sessions.set(cfg,s);
 }
 if(preview)s.preview=preview;if(trace)s.trace=trace;
 return s;
}
export function start(cfg,turn,h,u){
 const s=state(cfg);if(!s)return;
 const tool=(u?.parts??[]).some(p=>p.functionResponse);
 if(!s.task||!tool && (s.task.turn!==turn||s.task.goal!==rawGoal(u))){
  s.resident.clear();
  s.task={turn,goal:rawGoal(u),pins:new Map(),seen:new Set(),trail:[],warn:false,last:"",recent:[],active:true};
 }
 const t=s.task;
 if(tool && t.last && !h.some(x=>x.parts?.some(p=>p.functionResponse?.id===t.last)) && !t.summary){
  t.seen.clear();t.trail=[];t.warn=false;t.last="";t.pins.clear();s.resident.clear();
 }
 t.summary=false;
 t.turn=turn;
 return t;
}
function selects(t,file){
 if(!t?.active||!file)return false;
 const g=t.goal.toLowerCase().replaceAll("/","\\"),name=base(file);
 if(!/(задан|услови|инструкци|требован|выполн|реши|сделай|поруч|task|assignment|instructions?|implement|follow|requirements?)/iu.test(g))return false;
 if(g.includes(name)||g.includes(file))return true;
 const dir=win32.basename(win32.dirname(file));
 return !!dir && g.includes(dir) && /^(?:readme|task[s]?|instructions?|assignment|задани[ея]|услови[ея]|тз|requirements?)(?:[._ -]|$)/iu.test(name);
}
export function protect(cfg,file){
 const t=state(cfg)?.task;
 return !!t?.active && (selects(t,path(file))||[...t.pins.values()].some(p=>p.file===path(file)));
}
export function recordRead(cfg,args,stats,text){
 const s=state(cfg),f=path(args?.file_path),v=ver(stats);
 if(!s||!f||!v||!text||typeof text!=="string"||args.pages!==undefined)return;
 const key=[f,args.offset??0,args.limit??"*"].join("|");
 if(s.reads.size>=192)s.reads.delete(s.reads.keys().next().value);
 s.reads.set(key,{f,v,d:hash(text)});
 const versions=s.readVersions??=new Map();
 if(versions.size>=192)versions.delete(versions.keys().next().value);
 versions.set(hash(key+"\0"+text),{v});
 s.resident.delete(key);
}
export function cacheHit(cfg,args,stats){
 const s=state(cfg);if(!s)return true;
 const key=[path(args.file_path),args.offset??0,args.limit??"*"].join("|");
 const r=s.reads.get(key);
 return !!(r&&ver(stats)===r.v&&s.resident.get(key)===r.d&&!protect(cfg,args.file_path));
}
export function commit(cfg,w){
 const s=state(cfg);if(!s)return;
 const present=new Set(w.messages.filter(m=>m.role==="tool"&&typeof m.content==="string"&&!shortened(m.content)).map(m=>hash(m.content)));
 s.resident.clear();
 for(const [k,v] of s.reads)if(present.has(v.d))s.resident.set(k,v.d);
}
export function exempt(cfg,entries){
 const t=state(cfg)?.task;
 if(!t?.active)return false;
 return entries.some(e=>t.pins.has(e.callId)||e.responseParts?.some(p=>t.pins.has(p.functionResponse?.id)));
}
export function pin(cfg,name,request,text){
 const t=state(cfg)?.task, file=path(request?.args?.file_path);
 if(!read(name)||!selects(t,file)||!request.callId||typeof text!=="string"||!text||failed(text))return false;
 if(shortened(text))return false;
 // Only tool outputs which passed permission checks and the normal hooks arrive here.
 t.pins.set(request.callId,{file,d:hash(text)});
 return true;
}
export function pinPairs(cfg,h){
 const s=state(cfg),t=s?.task;
 if(!t?.active)return;
 for(const p of pairList(h)){
  if(!read(p.name)||!p.ok||!selects(t,p.file))continue;
  const known=t.pins.get(p.id);
  if(shortened(p.text))continue;
  if(known?.d && !p.text.includes("[PS5:") && known.d!==hash(p.text) && known.pair)
   throw Error("PS5LM: исходное задание изменилось. Требуется повторное чтение.");
  t.pins.set(p.id,{file:p.file,d:hash(p.text),pair:structuredClone([p.c,p.r])});
 }
}
export function recover(cfg,source,next){
 const s=state(cfg),t=s?.task;
 if(!t?.active)return next;
 const pairs=pairList(source),out=pairList(next);
 const recoveries=[];
 for(const p of pairs){
  const saved=t.pins.get(p.id);
  if(!saved?.pair)continue;
  const present=out.find(x=>x.id===p.id);
  if(present&&hash(present.text)===saved.d)continue;
  if(hash(p.text)!==saved.d||next.some(c=>c.parts?.some(q=>q.functionCall?.id===p.id||q.functionResponse?.id===p.id)))
   throw Error("PS5LM: нельзя подтвердить версию задания после сжатия. Работа не завершена.");
  if(recoveries.some(x=>x.d===saved.d&&x.file===saved.file))continue;
  recoveries.push(saved);
 }
 if(!recoveries.length)return next;
 const extra=[];
 for(const v of recoveries){
  const [c,r]=structuredClone(v.pair);
  extra.push({role:"model",parts:[{functionCall:c}]},{role:"user",parts:[{functionResponse:r}]});
 }
 return [...next,...extra];
}
export function changed(cfg,summary=false){
 const s=state(cfg);if(!s)return;
 s.resident.clear();
 if(s.task)s.task.summary=summary;
}
const normalize=t=>t.toLowerCase().replace(/\b(?:p(?:g)?id|timestamp|duration|elapsed|time|wall time|process id)\s*[:=]?\s*[\d.]+\s*(?:ms|s)?/gi,"")
 .replace(/\b[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}\b/ig,"#")
 .replace(/\b(?:temp|tmp)[-_]?[a-z0-9_.-]+/gi,"temp").replace(/\s+/g," ").trim();
function temporary(f){return /(?:^|[\\/])(?:tmp|temp|scratch|\.tmp)(?:[\\/_.-]|$)|(?:^|[\\/])_?(?:tmp|temp|check|probe|debug)[\w.-]*$/i.test(f)}
export function loop(cfg,h,u,observeOnly=false){
 const s=state(cfg),t=s?.task;if(!t?.active)return "ok";
 const pending=new Set(u?.parts?.map(p=>p.functionResponse?.id).filter(Boolean));
 if(!pending.size)return "ok";
 const done=pairList([...h,u]).filter(x=>pending.has(x.id));
 if(!done.length||done.length!==pending.size)return "ok";
 let action="ok";
 for(const p of done){
  if(t.seen.has(p.id))continue;
  t.seen.add(p.id);if(t.seen.size>256)t.seen.delete(t.seen.values().next().value);
  t.last=p.id;
  if(write(p.name)&&p.ok){
   s.resident.clear();
   if(!temporary(p.file))t.artifact=hash(p.file+JSON.stringify(p.c.args));
   continue;
  }
  if(!/^(?:run_shell_command|shell|shell_command)$/.test(p.name))continue;
  const cmd=normalize(p.c.args?.command??"");
  const diagnostics=p.text.split("\n").filter(x=>/error|exception|assert|fail(ed|ure)?|traceback|not found|expected|actual|pass(ed)?|ошиб|не найден|не прош/i.test(x)).slice(-16);
  const bad=!p.ok||diagnostics.some(x=>/error|exception|assert|fail(ed|ure)?|traceback|ошиб/i.test(x)&&!/\b0 (?:failed|errors)|(?:failed|errors): 0/i.test(x));
  const sig=hash(JSON.stringify([cmd,normalize(diagnostics.join(" ")),t.artifact??"",bad]));
  const planned=/(?:повтори|прогон|замер|несколько раз|repeat|benchmark|iterations?)/i.test(t.goal);
  const stable=normalize(p.text).replace(/(?:\d+(?:\.\d+)?\s*(?:sec|seconds|ms)\b)/gi,"");
  const useful=!bad && (diagnostics.length>0||stable.length>100);
  const key=useful?hash(sig+stable):sig;
  t.trail.push(key);if(t.trail.length>16)t.trail.shift();
  const n=t.trail.length;
  const stalled=[1,2,3].some(len=>n>=len*4 && t.trail.slice(-3*len).every((v,i)=>v===t.trail[n-4*len+i]));
  if(!stalled){if(n>1&&t.trail.indexOf(key)===n-1)t.warn=false;continue}
  if(planned)continue;
  action=observeOnly?"observe":t.warn?"stop":"warn";
  if(!observeOnly)t.warn=true;
 }
 if(action!=="ok")s.trace?.(t.turn,"loop233",{steps:t.trail.length,warn:action==="warn",stop:action==="stop",observe:observeOnly});
 return action;
}
export function boundary(cfg,h,u){
 pinPairs(cfg,[...h,u]);
 const decision=loop(cfg,h,u,process.env.PS5LM_LOOP_OBSERVE_233==="1");
 if(decision==="stop")throw Error("PS5LM: цикл инструментов повторился без продвижения. Автоматическое продолжение остановлено. Задача не завершена.");
 if(decision!=="warn")return u;
 const copy=structuredClone(u);
 const r=copy.parts.findLast(p=>p.functionResponse)?.functionResponse;
 if(r&&output(r))setText({r},output(r)+"\n[PS5: repeated operations without progress. Recheck the original task and change approach or report remaining work. Do not repeat this sequence.]");
 return copy;
}
export function headers(cfg){
 const s=state(cfg);return s?{"X-PS5LM-View":s.key}:{};
}
export {state,hash,path,ver,output,pairList,shortened,setText,write,read};
