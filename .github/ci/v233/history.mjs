import {state,path,hash,output,pairList,shortened,setText,write,read,protect} from "./session.mjs";
const diagnostic=/error|fatal|exception|failed|traceback|warning|exit (?:status|code)|ошиб|прерван|предупрежд/i;
export function limits(cfg,tool,text,limits,measure){
 const s=state(cfg);if(!s?.task||typeof text!=="string"||shortened(text)||text.includes("Truncated part of the output:"))return limits;
 const n=measure(text,cfg).estimatedTokens;
 if(!Number.isFinite(n)||n<=0)return limits;
 const recent=s.task.recent, cap=Math.max(1024,Math.min(6144,12288-recent.reduce((a,b)=>a+b,0)));
 recent.push(Math.min(cap,n));if(recent.length>4)recent.shift();
 if(n<=cap)return limits;
 const old=limits?.threshold??cfg.getTruncateToolOutputThreshold();
 if(old<=0)return limits;
 const max=Math.max(768,Math.floor(text.length*cap/n));
 return {...limits,threshold:Math.min(max,old),previewChars:Math.min(limits?.previewChars??old,Math.max(512,max-720))};
}
// Native persistence and recovery headers remain authoritative.
export function diagnostics(cfg,text,preview){
 const t=state(cfg)?.task;
 if(!t||!preview||!text||preview===text||typeof text!=="string")return preview;
 const keywords=t.goal.toLowerCase().match(/[\p{L}\d_./-]{5,}/gu)?.slice(-12)??[];
 const found=[],related=[];let bytes=0;
 for(const line of text.split("\n")){
  if(!line||preview.includes(line))continue;
  if(diagnostic.test(line)){
   const value=line.slice(0,360);
   if(bytes<1600){found.push(value);bytes+=value.length}
   else if(/exit (?:status|code)|fatal/i.test(line))found[found.length-1]=value;
  }else if(related.length<2&&keywords.some(k=>line.toLowerCase().includes(k)))related.push(line.slice(0,140));
 }
 const extra=[...new Set([...found,...related])].join("\n");
 return extra?preview+"\n[PS5: diagnostics and task matches]\n"+extra:preview;
}
function ranges(p,s){
 if(!read(p.name)||!p.file||!p.ok||shortened(p.text)||!p.text||p.c.args?.pages)return;
 const k=[p.file,p.c.args?.offset??0,p.c.args?.limit??"*"].join("|");
 const r=s.readVersions?.get(hash(k+"\0"+p.text));
 if(!r)return;
 const header=/^Showing lines (\d+)-(\d+) of (?:at least )?\d+ total lines\.\r?\n\r?\n---\r?\n\r?\n/.exec(p.text);
 const start=header?Number(header[1])-1:Number(p.c.args?.offset??0);
 const body=header?p.text.slice(header[0].length):p.text;
 const rows=body.split("\n");
 if(rows.at(-1)==="")rows.pop();
 if(!Number.isSafeInteger(start)||start<0||!rows.length||header&&Number(header[2])-start!==rows.length)return;
 return {start,rows,version:r.v};
}
function compressReads(h,s,mode,protectPath){
 const all=pairList(h),seen=new Map();let lost=0;
 const historical=/регресс|откат|сравн|diff\b|rollback|compare|regression|previous version/i.test(s.task.goal);
 const items=all.map(p=>[p,ranges(p,s)]);
 // Keep the earliest identical text; newer versions can only retire a
 // previous fragment if an intervening verified write covers the same range.
 for(const [p,r] of items){
  if(!r||s.task.pins.has(p.id)||protectPath(p.file))continue;
  if(r.rows.length>50000)continue;
  const prior=seen.get(p.file)??new Map();
  seen.set(p.file,prior);
  const covered=new Set();
  if(mode!==20){
   r.rows.forEach((line,i)=>{
    const at=r.start+i,a=prior.get(at);
    if(a?.v===r.version&&a.line===line)covered.add(i);
   });
  }
  if(mode>=20&&!historical){
   for(const [b,n] of items){
    if(!n||b.i<=p.end||b.file!==p.file||r.version===n.version||b.end>=h.length-1)continue;
    if(!all.some(op=>op.file===p.file&&op.ok&&op.i>p.end&&op.end<b.i&&write(op.name)))continue;
    for(let i=0;i<r.rows.length;i++){
     const ix=r.start+i-n.start;
     if(ix>=0&&ix<n.rows.length&&r.rows[i]===n.rows[ix])covered.add(i);
    }
   }
  }
  const lines=[];
  for(let j=0;j<r.rows.length;){
   if(!covered.has(j)){lines.push(r.rows[j++]);continue}
   const a=j;
   while(j<r.rows.length&&covered.has(j))j++;
   lines.push("[PS5: "+p.file+" lines "+(r.start+a+1)+"-"+(r.start+j)+" already present; read_file offset="+(r.start+a)+" limit="+(j-a)+"]");
  }
  const compact=lines.join("\n");
  const use=covered.size>0&&compact.length+48<p.text.length&&p.end<h.length-2;
  if(use){setText(p,compact);lost+=Math.ceil((p.text.length-compact.length)/4)}
  r.rows.forEach((line,i)=>{if(!use||!covered.has(i))prior.set(r.start+i,{v:r.version,line})});
 }
 return lost;
}
function edits(h,s,keep){
 const pairs=pairList(h);let removed=0;
 for(const p of pairs){
  if(!write(p.name)||!p.ok||!p.file||p.end>=h.length-4||keep(p.file)||shortened(p.text))continue;
  const arg=p.c.args, field=p.name==="write_file"?"content":"new_string";
  const code=arg?.[field];
  if(typeof code!=="string"||code.length<1024||!/(?:wrote|written|created|success|edited|applied|updated|записан|изменён)/i.test(p.text))continue;
  const witness=pairs.find(x=>x.i>p.end&&x.file===p.file&&read(x.name)&&x.ok&&
    x.c.args.offset===undefined&&x.c.args.limit===undefined&&!shortened(x.text)&&
    !/^Showing lines/.test(x.text)&&(p.name==="write_file"?x.text===code:x.text.includes(code))&&ranges(x,s));
  if(!witness)continue;
  const ref=ranges(witness,s);
  removed+=Math.ceil(code.length/4);
  arg[field]="[PS5: "+p.name+" completed, "+code.length+" chars; version "+hash(ref.version).slice(0,10)+" present in subsequent read_file of "+p.file+"]";
 }
 return removed;
}
function chatter(h){
 for(const m of h.slice(0,-3)){
  if(m.role!=="model"||!m.parts?.some(p=>p.functionCall))continue;
  m.parts=m.parts.filter(p=>p.thought||Object.keys(p).length!==1||!p.text||
    !/^\s*(?:сейчас проверю|проверяю|продолжаю|запускаю проверку|let me check|checking|working on it|continuing|running the checks)[.!… ]*$/iu.test(p.text));
 }
}
export function variants(history,s,native,keep){
 const result=[{id:0,h:history,lost:0},{id:1,h:native,lost:0}];
 for(const id of [17,18,20,21,22]){
  const h=structuredClone(history);let lost=0;
  if(id===17||id===20||id===22)lost+=compressReads(h,s,id,keep);
  if(id===18||id===22)lost+=edits(h,s,keep);
  if(id===21||id===22)chatter(h);
  result.push({id,h,lost});
 }
 const seen=new Set(),protectedPairs=pairList(history).filter(x=>s.task.pins.has(x.id)||keep(x.file));
 return result.filter(o=>{
  const pairs=pairList(o.h);
  if(!protectedPairs.every(x=>pairs.some(y=>y.id===x.id&&y.text===x.text)))return false;
  const k=hash(JSON.stringify(o.h));if(seen.has(k))return false;
  seen.add(k);return true;
 });
}
export function choose(rows,auto,hard,window,limit){
 const first=rows[0];if(!first||first.id!==0||!first.epoch||first.n>=hard)return;
 const fit=o=>o.n+limit+10000<=window;
 const usable=rows.filter(o=>o.epoch===first.epoch&&o.past>0&&o.past<=o.common&&o.past<o.n&&
   Number.isFinite(o.cost)&&o.cost>=0&&o.per>0&&fit(o)&&(o.id===0||o.n<auto&&o.n<first.n));
 if(!usable.length||!usable.some(o=>o.id!==0))return;
 const score=o=>o.cost+o.per*(o.lost*.10+Math.max(0,o.n-auto+2048));
 const best=usable.reduce((a,b)=>score(a)===score(b)?(a.common>=b.common?a:b):score(a)<score(b)?a:b);
 return best;
}
// A preview builds an ordinary provider request without sending a completion.
// Candidates share a source but no mutable content or read-cache entries.
export async function plan(cfg,turn,h,u,config,auto,hard,window,limit,makeNative,project,keep){
 const s=state(cfg);if(!s?.preview||!s.task?.active||!h.length||!Number.isSafeInteger(limit)||limit<1)return;
 if([...h,u].some(x=>x.parts?.some(p=>p.inlineData||p.fileData||p.partMetadata?.permissionContext)))return;
 const digest=hash(JSON.stringify([turn,h,u,config.tools,config.systemInstruction,s.model,limit]));
 if(s.task.lastPlan===digest)return;
 s.task.lastPlan=digest;
 const t=performance.now(),snapshot=structuredClone(h);
 const native=makeNative(structuredClone(snapshot));
 const options=variants(snapshot,s,native,keep),rows=[];
 const stop=AbortSignal.timeout(5500);
 for(const o of options){
  config.abortSignal?.throwIfAborted?.();
  if(stop.aborted||s!==state(cfg))return;
  const contents=project(structuredClone(o.h),structuredClone(u));
  const q=await s.preview({model:s.model,contents,config:{...config,maxOutputTokens:limit}},turn,stop);
  if(!q?.epoch||q.epoch!==(rows[0]?.epoch??q.epoch))return;
  rows.push({...o,...q});
  if(!o.id&&q.n>=hard)return;
 }
 config.abortSignal?.throwIfAborted?.();
 if(s!==state(cfg)||JSON.stringify(h)!==JSON.stringify(snapshot))return;
 const best=choose(rows,auto,hard,window,limit);
 s.trace(turn,"choose233",{variants:rows.length,id:best?.id??-1,past:best?.past??0,common:best?.common??0,
  input:best?.n??0,ms:Math.round(performance.now()-t)});
 return best;
}
