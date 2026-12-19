"""Qwen Code Desktop 0.30.3. Stage both modules before changing the live files."""
from pathlib import Path
import hashlib, os, subprocess, tempfile, json, sys
root=Path(__file__).resolve().parent
pins={'ps5lm-v233/session.mjs':'878c8189a6199c70152775a4f75da9322e3a587943a01bbdae5d4436d34c4035',
      'chunk-H3RW7P7M.js':'ba6d2306344b8639de736e6a69111499af371427c47967b9f567bd1950096101'}
def digest(b): return hashlib.sha256(b).hexdigest()
def patch(name,src):
    if digest(src)!=pins[name]: raise ValueError('unexpected base '+name)
    t=src.decode()
    def edit(a,b):
        nonlocal t
        if t.count(a)!=1: raise ValueError((name,a,t.count(a)))
        t=t.replace(a,b)
    if name.endswith('.mjs'):
        edit(t[t.index('function selects('):t.index('export function protect(')],
             'import {assignment as selects} from "../ps5lm-2311.mjs";\n')
        edit('if(present&&hash(present.text)===saved.d)continue;', '''if(p.file!==saved.file || hash(p.text)!==saved.d)
   throw Error("PS5LM: изменилась версия задания. Повторите чтение.");
  if(present&&present.file===saved.file&&hash(present.text)===saved.d)continue;''')
        edit('if(known?.d &&','if(known?.pair && known.file!==p.file)throw Error("PS5LM: изменился путь задания.");\n  if(known?.d &&')
    else:
        t+='\nimport * as guard2311 from "./ps5lm-2311.mjs";\n'
        edit('if(!s||s.disabled)return;\n  const c=chunk?.choices?.[0],d=c?.delta;', '''if(!s)return;
  const c=chunk?.choices?.[0],d=c?.delta;
  if(s.sent&&c&&!s.done2311&&chunk.choices.length===1&&
     chunk.id===s.id&&(c.index??0)===0&&!s.signal?.aborted){
   const summary=guard2311.outcome(s,c);
   if(summary){s.done2311=true;qt14Trace(cfg,turn,"loop_finish2311",summary)}
  }
  if(s.disabled)return;''')
        edit('  if(run===3){\n   s.sent=true;', '''  const confirmed=guard2311.confirm(s,reasoning,run);
  if(run>=3)qt14Trace(cfg,turn,"loop_guard2311",{seq:s.seq,run,confirmed});
  if(confirmed && !s.signal?.aborted && !s.sent){
   s.sent=true;''')
    return t.encode()
def put(f,b):
    f.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=f.parent,delete=False) as t: t.write(b)
    try:
        if Path(t.name).read_bytes()!=b: raise ValueError('staging')
        os.replace(t.name,f)
    finally: Path(t.name).unlink(missing_ok=True)
def install(mode):
    local=Path(os.environ['LOCALAPPDATA'])
    rt=local/'Qwen Code Desktop/runtime/qwen-code'
    if json.loads((rt/'manifest.json').read_text('utf8'))['qwenCodeVersion']!='0.30.3':raise ValueError('version')
    dest=rt/'lib/chunks'
    backup=local/'PS5LM-QwenBackup/0.30.3/v2311'
    node=rt/'node/node.exe'
    plans={'ps5lm-2311.mjs':(root/'client.mjs').read_bytes()}
    for k in pins:
        b=backup/k
        plans[k]=patch(k,(b if b.exists() else dest/k).read_bytes())
    orig={k:(dest/k).read_bytes() if (dest/k).exists() else None for k in plans}
    for k,b in orig.items():
        if b!=plans[k] and not (k in pins and b and digest(b)==pins[k] or k not in pins and b is None):
            raise ValueError('conflict '+k)
    with tempfile.TemporaryDirectory() as tmp:
        for k,b in plans.items():
            f=Path(tmp)/k
            put(f,b)
            subprocess.run([node,'--check',f],check=True)
        for f in ('history.mjs','wire.mjs'):
            put(Path(tmp)/'ps5lm-v233'/f,(dest/'ps5lm-v233'/f).read_bytes())
        put(Path(tmp)/'ps5lm-v233/test.mjs',((root/'regression.mjs') if (root/'regression.mjs').is_file() else root.parent/'v233/test.mjs').read_bytes())
        subprocess.run([node,Path(tmp)/'ps5lm-v233/test.mjs'],check=True)
        subprocess.run([node,root/'test.mjs'],check=True)
    if mode=='test':return
    if mode=='rollback':
        plans={k:(backup/k).read_bytes() for k in pins}
    else:
        for k in pins:
            if not (backup/k).exists(): put(backup/k,orig[k])
            if digest((backup/k).read_bytes())!=pins[k]:raise ValueError('backup')
    done=[]
    try:
        for k,b in plans.items():
            f=dest/k
            if (f.read_bytes() if f.exists() else None)!=orig[k]:raise ValueError('changed')
            if orig[k]!=b:
                put(f,b);done.append(k)
                if f.read_bytes()!=b:raise ValueError('verify')
    except BaseException:
        for k in reversed(done):
            if orig[k] is not None:put(dest/k,orig[k])
        raise
    print(mode,'verified',[(k,digest(b)[:12]) for k,b in plans.items()])
if __name__=='__main__':
    if sys.argv[1:] not in (['test'],['install'],['rollback']):raise ValueError('test/install/rollback')
    install(sys.argv[1])
