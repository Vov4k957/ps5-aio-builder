import fs from "node:fs";
import assert from "node:assert/strict";
const cfg={getModel:()=>"m",getSessionId:()=>"s",getReasoningEffort:()=>"xhigh"},state={version:2};
const code=fs.readFileSync(new URL("wire.js",import.meta.url),"utf8");
const base={window:98304,clamp:4000,ceiling:32000,confirmed:true};
let count;
const api=Function("ps5Base21","ps5Queue22","fetch","qt14Trace","ps5Abort22",
 code+"\nreturn {ps5Exact232,ps5Restore232,ps5Snapshot232}")("local",new Map([["s",state]]),
 async(...a)=>count(...a),()=>{},()=>{throw Error("abort")});
function fresh(){return {model:"m",messages:[{role:"user",content:"x y"}],max_tokens:4000,tools:[{type:"function",function:{name:"demo"}}]}}
async function check(n,expected,g=base,change){
 const w=fresh(), sample={};let last,calls=0;
 assert.ok(api.ps5Restore232(cfg,w,{},g));
 count=async(url,o)=>{
  assert.equal(url,"local/chat/completions/input_tokens");
  last=o.body;
  if(++calls===1 && change)change(w);
  return {ok:true,json:()=>({input_tokens:n})};
 };
 await api.ps5Exact232(cfg,"t",w,{},g,sample,"s",state);
 assert.equal(JSON.stringify(w),last);
 assert.equal(w.max_tokens,expected);
 if(change)assert.ok(calls>=2);
 assert.equal(sample.exact,n);assert.ok(sample.xhigh);
}
for(const n of [1,56303,56304,56305,65304,84304,88303])await check(n,Math.min(32000,88304-n));
await check(12000,4000,{...base,ceiling:4000});
await check(50000,32000,base,w=>w.tools.push({type:"other"}));
await check(56000,32000,base,w=>w.messages[0].content+=" ");
await check(56000,32000,base,w=>w.chat_template_kwargs.flag=true);
await assert.rejects(check(88304,0),RangeError);
const x=fresh();x.chat_template_kwargs={enable_thinking:false};
assert.equal(api.ps5Restore232(cfg,x,{},base),false);
count=async()=>{throw Error("offline")};
await api.ps5Exact232(cfg,"t",x,{},base,{},"s",state);
assert.equal(x.max_tokens,4000);
await assert.rejects(api.ps5Exact232(cfg,"t",x,{config:{abortSignal:AbortSignal.abort()}},base,{},"s",state));
const a=api.ps5Snapshot232(cfg,"s",fresh()), b=api.ps5Snapshot232(cfg,"s",fresh());
assert.equal(a.raw,b.raw);
assert.throws(()=>{a.body.tools[0].type="changed"});
console.log("V23.2 synthetic request and budget checks passed");
