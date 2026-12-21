// Optional passive wire observer for an approved Qwen 0.30.8 adapter.
// Call begin on the final serialized request. Never alter messages or tool definitions.
import {createHash} from 'node:crypto';
import {performance} from 'node:perf_hooks';
const cache=new WeakMap();
const hash=x=>createHash('sha256').update(x).digest('hex');
const digest=x=>hash(JSON.stringify(x)??'');
export function begin(session,wire,{seq,kind='chat',revision=0,profile,epoch}={}){
 if(!session || !profile || epoch==null || !Number.isSafeInteger(seq))return;
 const body=typeof wire==='string'?JSON.parse(wire):wire;
 if(!Array.isArray(body?.messages))return;
 const previous=cache.get(session);
 const old=previous?.profile===profile && previous.epoch===epoch?previous:null;
 const now=performance.now(),m=body.messages;
 const keys=m.map(digest),roles=m.map(x=>x.role);
 const tools=digest(body.tools),options=digest([body.model,body.tool_choice,
    body.chat_template_kwargs,body.response_format,body.parallel_tool_calls]);
 let common=0;
 if(old)while(common<keys.length&&keys[common]===old.keys[common])++common;
 const shape={seq,kind,revision,previous:old?.seq??null,count:m.length,
    sameTools:old?tools===old.tools:null,sameTemplateOptions:old?options===old.options:null,
    sameRole:old&&common<keys.length&&common<old.keys.length?roles[common]===old.roles[common]:null,
    commonMessages:old?common:null,changedAt:old&&(keys.length!==old.keys.length||common<keys.length)?common:null,
    firstTokenMs:null,firstVisibleMs:null};
 let done=false;
 const request={seq,keys,roles,profile,epoch,tools,options};
 cache.set(session,request);
 return {
   delta(d){
    if(done||!d)return;
    if(d.content||d.reasoning||d.reasoning_content||d.tool_calls?.length)shape.firstTokenMs??=performance.now()-now;
    if(typeof d.content==='string'&&d.content.trim())shape.firstVisibleMs??=performance.now()-now;
   },
   finish({cancelled=false,verified=false,prior=0,fresh,output,cached}={}){
    if(done)return;
    done=true;
    const current=cache.get(session)===request;
    if(current&&cancelled)cache.delete(session);
    const measured=performance.now()-now;
    return {...shape,current,cancelled,verified,wallMs:measured,chainMs:prior+measured,fresh,output,cached};
   }
 };
}
export function forget(session){cache.delete(session)}
