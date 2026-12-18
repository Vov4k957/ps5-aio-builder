import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
import * as sess from "./session.mjs";
import * as h from "./history.mjs";
import * as wire from "./wire.mjs";
const cfg={getModel:()=>"m",getSessionId:()=>"s",getContentGeneratorConfig:()=>({contextWindowSize:98304})};
const s=sess.bind(cfg,"m",undefined,()=>{});
const user={role:"user",parts:[{text:"Выполни задание из каталога work"}]};
sess.start(cfg,1,[],user);
const file="C:\\work\\task.md",code="C:\\work\\program.py";
const parts=(id,name,args,output)=>[{role:"model",parts:[{functionCall:{id,name,args}}]},
 {role:"user",parts:[{functionResponse:{id,name,response:{output}}}]}];
const read=(id,file_path,t,a={})=>parts(id,"read_file",{file_path,...a},t);
const txt="definitions\n"+"constraint\n".repeat(1400);
assert(sess.pin(cfg,"read_file",{args:{file_path:file},callId:"a"},txt));
assert(!sess.pin(cfg,"read_file",{args:{file_path:code},callId:"b"},txt));
assert(sess.exempt(cfg,[{callId:"a"}]));
const req=read("a",file,txt);
sess.pinPairs(cfg,req);
assert.deepEqual(sess.recover(cfg,req,[user]),[user,...req]);
assert.throws(()=>sess.recover(cfg,read("a",file,txt+"changed"),[user]));
const stat={mtimeMs:1,ctimeMs:1,ino:3,size:2000,dev:1};
const rows=Array.from({length:40},(_,i)=>"row "+i+" abc".repeat(30));
function range(id,a,b){
 const args={file_path:code,offset:a,limit:b-a}, t=rows.slice(a,b).join("\n");
 sess.recordRead(cfg,args,stat,t);
 return read(id,code,t,args);
}
const view=[...req,...range("b",0,25),...range("c",17,40),...range("d",0,25),user,user];
const orig=JSON.stringify(view);
const reduced=h.variants(view,s,[],p=>sess.protect(cfg,p)).find(v=>v.id===17);
const ps=sess.pairList(reduced.h);
assert(ps[0].text===txt&&ps[2].text.includes("lines 18-25")&&ps[2].text.includes("row 39 "));
assert.equal(JSON.stringify(view),orig);
const args={file_path:code,offset:0,limit:25};
assert(!sess.cacheHit(cfg,args,stat));
sess.commit(cfg,{messages:[{role:"tool",content:rows.slice(0,25).join("\n")}]});
assert(sess.cacheHit(cfg,args,stat));
assert(!sess.cacheHit(cfg,args,{...stat,ctimeMs:2}));
sess.changed(cfg);assert(!sess.cacheHit(cfg,args,stat));
const result=rows.join("\n");
sess.recordRead(cfg,{file_path:code},stat,result);
const written=parts("g","write_file",{file_path:code,content:result},"File written successfully");
const versions=[...written,...read("i",code,result),user,user,user,user];
assert(h.variants(versions,s,[],()=>false).some(v=>v.id===18));
assert(!h.variants([...written,user,user,user,user],s,[],()=>false).some(v=>v.id===18));
const bad=structuredClone(versions);bad[1].parts[0].functionResponse.response.output="Error: write failed";
assert(!h.variants(bad,s,[],()=>false).some(v=>v.id===18));
const log="x\n".repeat(8000)+"FATAL test failed\nExit code: 1\n"+"x\n".repeat(8000);
assert(h.limits(cfg,"shell",log,{threshold:50000},()=>({estimatedTokens:26000})).threshold<50000);
assert(h.diagnostics(cfg,log,"start...end").includes("Exit code: 1"));
const chatter={role:"model",parts:[{text:"Проверяю."},{functionCall:{id:"f",name:"test",args:{}}}]};
const kept={role:"model",parts:[{text:"Решение принято из-за ошибки."}]};
assert(h.variants([chatter,kept,user,user,user],s,[],()=>false).find(x=>x.id===21).h[1].parts[0].text===kept.parts[0].text);
function step(i,change=false,observe=false){
 const x=parts("x"+i,"run_shell_command",{command:"python tmp-"+i+".py"},"ERROR: E"+(change?i:1)+" PGID: "+(1000+i));
 return sess.loop(cfg,[x[0]],x[1],observe);
}
for(let j=1;j<=3;j++)assert.equal(step(j),"ok");
assert.equal(step(4,false,true),"observe");assert.equal(step(5),"warn");
assert.equal(step(6),"stop");
sess.start(cfg,2,[],user);
for(let k=1;k<15;k++)assert.equal(step(k,true),"ok");
const q={id:0,n:46000,past:25000,common:26000,per:1,cost:1000,epoch:3,lost:0};
const alt={...q,id:17,n:32000,cost:9000};
assert.equal(h.choose([q,alt],44000,80000,98304,32000).id,0);
assert.equal(h.choose([{...q,n:65304},alt],44000,80000,98304,32000).id,17);
assert.equal(h.choose([{...q,n:65304},alt],44000,80000,98304,16000).id,17);
assert.equal(h.choose([{...q,n:80000},alt],44000,80000,98304,4000),undefined);
assert.equal(h.choose([q,{...alt,epoch:4}],44000,80000,98304,4000),undefined);
const ac=new AbortController();ac.abort();
await assert.rejects(wire.count("",cfg,{},ac.signal,AbortSignal.timeout(100),async(_,o)=>o.signal.throwIfAborted()));
const summary={tools:[{}],model:"m",max_tokens:4000};
await wire.prepareSummary(cfg,summary,{promptCacheSharing:true},"",1,async()=>q);
assert.equal(summary.tool_choice,"none");
await assert.rejects(wire.prepareSummary(cfg,summary,{promptCacheSharing:true},"",1,async()=>({...q,past:0})));
const p=(processed,id="x")=>({id,prompt_progress:{cache:199,total:210,processed,time_ms:processed},choices:[{delta:{}}]});
const m=wire.meter(210);
assert.deepEqual([m(p(199)),m(p(200)),m(p(200)),m(p(201,"y")),m(p(211)),m(p(203))],[0,1,0,0,0,1]);
const token={choices:[{delta:{content:"a"}}]};
assert.equal(m(token),-1);assert.equal(m(p(205)),0);
if(process.argv[2]){
 const {withStreamGuards}=await import(pathToFileURL(process.argv[2]).href);
 const clock=globalThis.performance;
 let now=0;
 try{
  Object.defineProperty(globalThis,"performance",{configurable:true,value:{now:()=>now}});
  const run=async(frames,signal)=>{
   now=0;
   async function* send(){for(const [t,item] of frames){now=t;yield item}}
   const out=[];
   for await(const chunk of withStreamGuards(send(),100,550,()=>{},signal,()=>1,wire.meter(210)))out.push(chunk);
   return out;
  };
  assert.deepEqual(await run([[45,p(201)],[90,p(207)],[165,token]]),[token]);
  await assert.rejects(run([[40,p(199)],[101,p(199)]]));
  await assert.rejects(run([[75,p(200)],[137,p(204)],[205,p(207)]]));
  await assert.rejects(run([[10,p(201)]],ac.signal));
 }finally{Object.defineProperty(globalThis,"performance",{configurable:true,value:clock})}
}
console.log("v23.3 synthetic checks passed");
