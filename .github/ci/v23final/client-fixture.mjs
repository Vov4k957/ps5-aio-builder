// Run with node --input-type=module from the v23.3 module directory, no live client.
import assert from "node:assert/strict";
import {bind,start,pairList,pinPairs,recover} from "./session.mjs";
import {variants} from "./history.mjs";
const model="/app0/models/fixture";
const cfg={getModel:()=>model,getSessionId:()=>"offline"};
const state=bind(cfg,model,null,()=>{});
const goal={role:"user",parts:[{text:"fixture"}]};
start(cfg,"fixture",[],goal);
for(const shell of [false,true]){
 const calls=[1,2].map(i=>({id:"call_"+i,name:shell?"run_shell_command":i===1?"alpha":"beta",
                             args:shell?{command:"fake-"+i}:{arg:i}}));
 const history=[goal,{role:"model",parts:[{text:"checking"},...calls.map(functionCall=>({functionCall}))]},
 {role:"user",parts:calls.map(({id,name},i)=>({functionResponse:{id,name,
    response:{output:"stub "+i+"\nExit Code: "+i+"\nSignal: (none)"}}}))},
 {role:"model",parts:[{text:"done"}]},goal];
 pinPairs(cfg,history);
 const rows=variants(history,state,structuredClone(history),()=>false);
 assert(rows.some(x=>x.id===21||x.id===22));
 for(const row of rows){
   const pairs=pairList(recover(cfg,history,row.h));
   assert.deepEqual(pairs.map(p=>p.c),calls);
   assert.deepEqual(pairs.map(p=>p.id),["call_1","call_2"]);
   assert(pairs.every((p,i)=>p.text.startsWith("stub "+i)));
 }
}
console.log("Qwen Auto-fast before/after: both calls and result bindings OK");
