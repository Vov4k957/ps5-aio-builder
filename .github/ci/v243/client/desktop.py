"""Qwen Code Desktop 0.30.3. Offline, pinned, reversible. No changes without --apply."""
import argparse,hashlib,json,os,shutil,subprocess,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
PINS={
'ps5lm-chat13.mjs':'4b26262cad82873f5f7bdf14a163c62430f4f613efb0b22fa7bc7c0b2cf5e716',
'acpAgent-33FULPQO.js':'ee04d3af83f5aeead1b28b7a6aedbc9f8ed524f0c7a1fe45ce5342872997bd55',
'chunk-H3RW7P7M.js':'bf1f2c67a654474dacca5defb5b633a6a711b1b608fc07583cf975062b2d91cc',
'chunk-P46F56PY.js':'77706349d53cb3c16124caa2f28d76463be5a0981e91ec2d7f795dfd7ecafb8f',
'ps5lm-v233/history.mjs':'ab990a4fcbe458c075d2fe61b5cbefb1180a9f68e4f7382baed4b40949e7b482',
'ps5lm-v233/wire.mjs':'8b9d5c7a9f366379eb612e3a1b57eae9c51fc2c139223d132307d44696f9db6d'}
def sub(s,a,b):
    if s.count(a)!=1: raise ValueError(f'anchor {a[:45]} count {s.count(a)}')
    return s.replace(a,b)

def modify(k,s):
    if k.startswith('acpAgent'):
        return sub(s,'extractTurnPromptText(params.prompt),ps5Bench15)',
            'extractTurnPromptText(params.prompt),ps5Bench15,(params.retry===true||params._meta?.[DAEMON_RETRY_META_KEY]===true)&&!params._meta?.[DAEMON_CONTINUE_META_KEY]&&!params._meta?.[DAEMON_RESTORE_ASK_USER_QUESTION_META_KEY])')
    if k.startswith('chunk-'):
        s='import * as ps5mon24 from "./monitor24.mjs";\n'+s
        if k.startswith('chunk-P'):
            return sub(s,'const commandToExecute=processedCommand;','const commandToExecute=ps5mon24.pyright(this.config,processedCommand,this.params.directory);')
        s=sub(s,'const confirmed=guard2311.confirm(s,reasoning,run);','ps5mon24.observe(s,reasoning,x=>qt14Trace(cfg,turn,"progress24",x));\n  const confirmed=guard2311.confirm(s,reasoning,run);')
        s=sub(s,'qt14Trace(cfg,turn,"prefix20",delta);','ps5mon24.start(cfg,w,seq,x=>qt14Trace(cfg,turn,"prefix24",x));\n  qt14Trace(cfg,turn,"prefix20",delta);')
        return sub(s,'const s=ps5Loops21.get(w);\n  if(!s)return;\n  const c=chunk?.choices?.[0],d=c?.delta;',
          'ps5mon24.chunk(w,chunk?.choices?.[0]);\n  const s=ps5Loops21.get(w);\n  if(!s)return;\n  const c=chunk?.choices?.[0],d=c?.delta;')
    if k.endswith('history.mjs'):
        s=sub(s,'const stop=AbortSignal.timeout(5500);','''const stop=AbortSignal.timeout(5500);
 const memo={cache:new Map(),hits:0,sends:0,encodeMs:0,waitMs:0,cloneMs:performance.now()-t};
 try{''')
        s=sub(s,'const contents=project(structuredClone(o.h),structuredClone(u));','''const copyStart=performance.now();
  const contents=project(structuredClone(o.h),structuredClone(u));
  memo.cloneMs+=performance.now()-copyStart;''')
        s=sub(s,'}},turn,stop);','}},turn,stop,memo);')
        return sub(s,'ms:Math.round(performance.now()-t)});\n return best;\n}', '''ms:Math.round(performance.now()-t)});
 return best;
 }finally{
  memo.cache.clear();
  try{s.trace(turn,"plan24",{hits:memo.hits,sends:memo.sends,cloneMs:memo.cloneMs,
   encodeMs:memo.encodeMs,waitMs:memo.waitMs,ms:performance.now()-t})}catch{}
 }
}''')
    if k.endswith('wire.mjs'):
        s=sub(s,'deadline,fetcher=fetch){','deadline,fetcher=fetch,memo){')
        s=sub(s,'const raw=JSON.stringify(w);','''const t=performance.now(),raw=JSON.stringify(w);
 const id=memo&&JSON.stringify([base,key,raw]);
 if(memo){
  memo.encodeMs+=performance.now()-t;
  if(signal?.aborted||deadline?.aborted)return;
  if(memo.cache.has(id)){memo.hits++;return {...memo.cache.get(id)}}
  memo.sends++;
 }
 const started=performance.now();''')
        s=sub(s,'if(!result.ok||JSON.stringify(w)!==raw)return;', '''if(memo)memo.waitMs+=performance.now()-started;
 if(!result.ok||JSON.stringify(w)!==raw)return;''')
        s=sub(s,'return {n:data.input_tokens,...data.ps5lm233};','''const answer={n:data.input_tokens,...data.ps5lm233};
 if(memo&&!deadline?.aborted&&!signal?.aborted&&JSON.stringify(headers(cfg))===JSON.stringify(key))
  memo.cache.set(id,{...answer});
 return answer;''')
        s=sub(s,'const preview=async(req,turn,deadline)=>','const preview=async(req,turn,deadline,memo)=>')
        return sub(s,'candidate,req.config?.abortSignal,deadline);','candidate,req.config?.abortSignal,deadline,fetch,memo);')
    if k!='ps5lm-chat13.mjs':raise ValueError(k)
    s=sub(s,'function begin(cfg,record,text,meta){','''const prior24=new WeakMap(),pending24=new Map();
  function begin(cfg,record,text,meta,retry=false){''')
    s=sub(s,"if(!meta||typeof text!=='string')return;",'''const prev=prior24.get(cfg);
      prior24.delete(cfg);pending24.delete(sid);
      if(!meta&&!retry)return;
      if(typeof text!=='string')return;''')
    s=sub(s,'const seed=consume(project,root,text,meta);','''const profile=JSON.stringify([cfg.getModel?.(),cfg.getReasoningEffort?.(),cfg.getApprovalMode?.(),key(cwd)]);
      let seed;
      if(retry){
        if(!prev||prev.sid!==sid||!prev.logical||!record?.promptId||prev.ids.has(record.promptId)||
           !prev.closed||prev.profile!==profile||!validTask(project,prev.benchmark)||
           (text.trim()&&text.trim()!==(prev.benchmark==='QPerf'?perfPrompt():prompt()))||
           (meta&&(meta.id!==prev.id||meta.benchmark!==prev.benchmark))){
          if(prev){prev.gap=true;publish24(prev)}
          return;
        }
        seed={id:prev.id,dir:path.join(prev.dir,'attempt-'+(prev.list.length+1)),benchmark:prev.benchmark,start:Date.now()};
      }else seed=consume(project,root,text,meta);''')
    s=sub(s,'sessions.set(sid,t);\n      flush(t);return t;', '''const chain=t.chain=retry?prev:{sid,dir:seed.dir,profile,id:seed.id,benchmark:seed.benchmark,list:[],ids:new Set()};
      chain.closed=false;chain.ids.add(t.promptId);t.ordinal=chain.list.length;
      prior24.set(cfg,chain);
      if(retry){pending24.set(sid,t);return t}
      sessions.set(sid,t);
      flush(t);return t;''')
    s=sub(s,'if(!t||sessions.get(t.sid)!==t)return;', '''if(t&&pending24.get(t.sid)===t){pending24.delete(t.sid);t.chain.gap=true;publish24(t.chain);return}
      if(!t||sessions.get(t.sid)!==t)return;''')
    s=sub(s,'if(!sessions.size||!r||r.backgroundTurn||r.isSidechain||r.agentId)return;', '''if(!r||r.backgroundTurn||r.isSidechain||r.agentId)return;
      const wait=pending24.get(r.sessionId);
      if(wait){
        if(r.subtype!=='turn_attempt'&&r.type!=='user')return;
        pending24.delete(r.sessionId);
        if(r.type!=='system'||r.subtype!=='turn_attempt'||r.promptId!==wait.chain.logical||r.daemonPromptId!==wait.promptId||
           r.gitBranch!==wait.chain.branch||r.cwd!==wait.chain.cwd){
          wait.chain.gap=true;publish24(wait.chain);return
        }
        fs.mkdirSync(wait.dir);sessions.set(wait.sid,wait);flush(wait);return
      }''')
    s=sub(s,'t.gotUser=true;', '''t.gotUser=true;
        if(!t.ordinal&&typeof r.promptId==='string'&&r.promptId&&(!r.daemonPromptId||r.daemonPromptId===t.promptId)){
          t.chain.logical=r.promptId;t.chain.branch=r.gitBranch;t.chain.cwd=r.cwd
        }''')
    s=sub(s,'sessions.delete(t.sid);','t.chain.closed=true;sessions.delete(t.sid);')
    s=sub(s,'function flush(t,final=false){','''function publish24(c){
  const first=c.list[0],last=c.list.at(-1);if(!first||!last)return;
  const active=c.list.reduce((a,x)=>a+x.elapsed_ms,0),wall=(last.end??last.start+last.elapsed_ms)-first.start;
  atomic(c.dir,'attempts24.json',{version:24,attempts:c.list,active_ms:active,wall_ms:wall,
    idle_ms:Math.max(0,wall-active),gap:!!c.gap,correct:null,first_checked_ms:null});
}
function flush(t,final=false){''')
    s=sub(s,"atomic(t.dir,'progress.json',{...status,updated:Date.now()});", """atomic(t.dir,'progress.json',{...status,updated:Date.now()});
    t.chain.list[t.ordinal]={...status,attempt:t.ordinal+1,visible_chars:t.answer?.length,
      selfCheck:null,checkToolReturned:t.tools.some(x=>x.returned&&!x.error&&['run_shell_command','lsp'].includes(x.name))};
    publish24(t.chain);""")
    s=sub(s,"'stream_error','prefix20','usage22'", "'progress24','prefix24','plan24','loop_guard2311','loop_finish2311','choose233','stream_error','prefix20','usage22'")
    return sub(s,"'seq','commonMsgs'", "'hits','progress','streak','suspect','previous','found','paired','thinking','callsChanged','cloneMs','encodeMs','waitMs','sends','common','past','variants','confirmed','role','oldRole','size','oldSize','seq','commonMsgs'")

def write(p,b):
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        f.write(b)
    os.replace(f.name,p)
def digest(b):return hashlib.sha256(b).hexdigest()
def run(root,apply=False,rollback=False):
    base=root.parent/'ps5lm-24-backup'
    if rollback:
        after=json.loads((base/'after.json').read_text())
        if set(after)!=set(PINS)|{'monitor24.mjs'}:raise ValueError('incomplete manifest')
        for k in after:
            if digest((root/k).read_bytes())!=after[k]:raise ValueError('changed '+k)
        for k,v in PINS.items():
            if digest((base/k).read_bytes())!=v:raise ValueError('backup '+k)
        for k in PINS:write(root/k,(base/k).read_bytes())
        (root/'monitor24.mjs').unlink()
        base.rename(base.with_name('ps5lm-24-restored-'+os.urandom(5).hex()))
        return
    if base.exists() or (root/'monitor24.mjs').exists():raise ValueError('already installed or pending recovery')
    data={'monitor24.mjs':(HERE/'monitor24.mjs').read_bytes()}
    for k,v in PINS.items():
        b=(root/k).read_bytes()
        if digest(b)!=v:raise ValueError('version mismatch '+k)
        data[k]=modify(k,b.decode()).encode()
    node=Path(os.environ['ProgramFiles'])/'nodejs/node.exe'
    with tempfile.TemporaryDirectory() as d:
        for k,b in data.items():
            f=Path(d)/(Path(k).name+'.mjs');f.write_bytes(b)
            subprocess.run([node,'--check',f],check=True)
    if not apply:return
    base.mkdir()
    for k in PINS:
        (base/k).parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(root/k,base/k)
    write(base/'after.json',json.dumps({k:digest(v) for k,v in data.items()}).encode())
    changed=[]
    try:
        for k,b in data.items():
            write(root/k,b);changed.append(k)
    except BaseException:
        for k in reversed(changed):
            if k in PINS:write(root/k,(base/k).read_bytes())
            else:(root/k).unlink()
        raise

if __name__=='__main__':
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group()
    for arg in ['check','apply','rollback']:g.add_argument('--'+arg,action='store_true')
    a=p.parse_args()
    run(Path(os.environ['LOCALAPPDATA'])/'Qwen Code Desktop/runtime/qwen-code/lib/chunks',a.apply,a.rollback)
    print('PS5LM Desktop 24.3 OK')
