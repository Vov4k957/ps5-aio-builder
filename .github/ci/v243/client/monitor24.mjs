// Runtime-only observations. Nothing extracted from a prompt goes into the event log.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {createHash} from 'node:crypto';
const observers=new WeakMap();
function matches(a,b){
 let n=0;for(const x of a)if(b.has(x))++n;
 return n/Math.max(a.size,b.size,1);
}
export function observe(s,part,trace){
 try{
  let o=observers.get(s);
  if(!o){o={tail:'',last:[],window:[],streak:0};observers.set(s,o)}
  o.tail+=part;
  while(o.tail.length>=192){
   const raw=o.tail.slice(0,192);o.tail=o.tail.slice(192);
   const words=new Set(raw.toLowerCase().match(/[\p{L}_]{3,}/gu)??[]);
   const facts=(raw.match(/\d+(?:\.\d+)?|[-+*\/=<>%&|!^]+|[\p{L}_][\p{L}\d_]*(?=[.(\[])|[a-zA-Z_]\w*|\x60[^\x60]+\x60/gu)??[]).join('\n');
   const prev=o.last.filter(x=>words.size>=6&&matches(words,x.words)>=.75);
   o.window.push({words,facts,repeated:prev.length>0,change:prev.length>0&&!prev.some(x=>x.facts===facts)});
   if(o.window.length===8){
    const hits=o.window.filter(x=>x.repeated).length;
    const progress=o.window.some(x=>x.change||(!x.repeated&&x.facts));
    o.streak=hits>=6&&!progress?o.streak+1:0;
    o.last=o.last.slice(-24).concat(o.window);o.window=[];
    trace({seq:s.seq,blocks:8,hits,progress,streak:o.streak,suspect:o.streak>=2});
   }
  }
 }catch{}
}
const sessions=new WeakMap(),streams=new WeakMap();
function mark(text){return createHash('sha256').update(text).digest('hex')}
export function start(cfg,w,seq,trace){
 try{
  const prev=sessions.get(cfg),sid=cfg.getSessionId?.();
  const next={sid,seq,n:w.messages.length,chars:0,body:createHash('sha256'),reason:createHash('sha256'),rc:0,tools:[]};
  sessions.set(cfg,next);streams.set(w,next);
  if(!prev?.done||!sid||prev.sid!==sid)return;
  const m=w.messages[prev.n],after=w.messages[prev.n+1],found=m?.role==='assistant';
  const calls=m?.tool_calls??[];
  const valid=found&&typeof (m.content??'')==='string'&&typeof (m.reasoning_content??m.reasoning??'')==='string';
  const paired=valid&&after?.role==='tool'&&calls.some(x=>x.id===after.tool_call_id);
  trace({seq,previous:prev.seq,found,paired,visible:prev.chars,thinking:prev.rc,
   bodyChanged:valid&&prev.body!==mark(m.content??''),
   reasonChanged:valid&&prev.reason!==mark(m.reasoning_content??m.reasoning??''),
   callsChanged:valid&&(prev.tools.length!==calls.length||calls.some((x,i)=>prev.tools[i]!==mark(JSON.stringify([x.id,x.function?.name,x.function?.arguments]))))});
 }catch{}
}
export function chunk(w,c){
 try{
  const t=streams.get(w);if(!t||t.done||!c)return;
  const d=c.delta??{},body=d.content??'',reason=d.reasoning_content??d.reasoning??'';
  t.body.update(body);t.reason.update(reason);t.chars+=body.length;t.rc+=reason.length;
  for(const x of d.tool_calls??[]){
   const j=x.index??0;if(!Number.isInteger(j)||j<0||j>=128){streams.delete(w);return}
   const r=t.tools[j]??=['','',''];r[0]+=x.id??'';r[1]+=x.function?.name??'';r[2]+=x.function?.arguments??'';
  }
  if(c.finish_reason){t.body=t.body.digest('hex');t.reason=t.reason.digest('hex');t.tools=t.tools.map(x=>mark(JSON.stringify(x)));t.done=true}
 }catch{}
}
const checked=new Map();
export function pyright(cfg,command,dir){
 try{
  if(process.platform!=='win32'||!/^pyright(?:\s|$)/i.test(command)||cfg.isTrustedFolder?.()!==true||
     cfg.getShellExecutionSandbox?.()||/[\r\n;&|<>$@^%(){}!~\x60]/.test(command))return command;
  const real=p=>fs.realpathSync.native(p).toLowerCase();
  const root=real(path.join(os.homedir(),'Desktop','llm'));
  const wd=real(path.resolve(cfg.getTargetDir(),dir||'.'));
  if(real(cfg.getTargetDir())!==root||!(wd===root||wd.startsWith(root+path.sep)))return command;
  const lsp=path.join(process.env.LOCALAPPDATA,'Programs','PS5LM-LSP');
  const cli=path.join(lsp,'node/node_modules/pyright/index.js'),node='C:\\Program Files\\nodejs\\node.exe';
  for(const [p,hash] of [[node,'86fc4785327db5f5c7558dc6156c543b433c313e813a222e088086222ab4afa6'],
   [cli,'1b6744d5925694667abb3309c7e27611446aa7f1ee645cb99ecb0b9082a4c61e'],
   [path.join(lsp,'node/node_modules/pyright/langserver.index.js'),'f200762078eb9880faf421a5b30f9ef3055b1d85c6f10780d75db4da8d8499f1'],
   [path.join(lsp,'bin/pyright-langserver.cmd'),'54be1dad157433f45f8de13ec827bab8d35ed62ec42b7fc895a0bc984d8b52ce']]){
   const st=fs.statSync(p),id=st.size+':'+st.ctimeMs+':'+st.ino;
   if(real(p)!==p.toLowerCase())return command;
   if(checked.get(p)!==id){if(mark(fs.readFileSync(p))!==hash)return command;checked.set(p,id)}
  }
  return "& '"+node+"' '"+cli.replaceAll("'","''")+"'"+command.slice(7);
 }catch{return command}
}
