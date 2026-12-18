"""Pinned desktop client installer. No process management, settings or history access."""
from pathlib import Path
import hashlib, os, shutil, subprocess, sys, tempfile
root=Path(os.environ['LOCALAPPDATA'])
rt=root/'Qwen Code Desktop/runtime/qwen-code'
backup=root/'PS5LM-QwenBackup/0.30.3/v232'
ci=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
pins={'P46F56PY':'dc39da48d7cb6d465a181e25d8bbe0b6eaa5d3148450cb9fd5307746b53420db',
      'H3RW7P7M':'31a38f7448e205e26640dc9200a1ea9dd34899682ff32d4cfa771eca59859862'}
def patch(name,data):
    assert sha(data)==pins[name]
    text=data.decode('utf-8')
    def edit(a,b):
        nonlocal text
        if text.count(a)!=1:raise ValueError(a[:72])
        text=text.replace(a,b)
    if name=='P46F56PY':
        edit('window:contextWindowForClamp,fast:compacted22}', '''window:contextWindowForClamp,fast:compacted22,
   ceiling:outputCeiling,confirmed:this.config.getReasoningEffort?.()==="xhigh"}''')
        a='this.lastRequestMaxOutputTokens=clampedMaxOutputTokens;'
        edit(a,a+'''try{const g=ps5State17.gates22?.get(this.config.getSessionId());
 if(g && g.turn===prompt_id)g.clamp=clampedMaxOutputTokens;}catch{}''')
    else:
        anchor='async function ps5Before22(base,cfg,turn,w,req) {'
        edit(anchor,(ci/'wire.js').read_text(encoding='utf-8').strip()+'\n'+anchor.replace('w,req)','w,req,stream)'))
        edit('return {headers:{"X-PS5LM-Task":role}};', '''const pair=role==="chat"?ps5Pairs232.get(w):null;
 return {headers:{"X-PS5LM-Task":role,...(pair?{"X-PS5LM-Compare":pair}:{})}};''')
        start=text.index(' // Ask the server about the finalized messages')
        end=text.index('function ps5Review22',start)
        edit(text[start:end],''' g.repaired=ps5Restore232(cfg,w,req,g);
 ps5Arm21(base,cfg,turn,w,req,stream);
 await ps5Exact232(cfg,turn,w,req,g,sample,key,state);
 return true;
}
''')
        call='this.client?.baseURL,this.config.cliConfig,userPromptId,openaiRequest,request'
        limit='attemptContext.maxOutputTokens=getWireOutputBudget(openaiRequest);'
        arm='ps5Arm21('+call+',isStreaming);'
        edit('await ps5Before22('+call+');'+limit+arm,
             'if(!await ps5Before22('+call+',isStreaming))'+arm+limit)
        edit('actual:u.prompt_tokens,error:m22.estimate', 'actual:u.prompt_tokens,delta232:m22.exact-u.prompt_tokens,limit232:m22.limit,error:m22.estimate')
    return text.encode('utf-8')

def install(commit):
    if not __debug__:raise RuntimeError('Assertions required')
    backup.mkdir(parents=True,exist_ok=True)
    files={}
    node=rt/'node/node.exe'
    with tempfile.TemporaryDirectory(dir=backup) as tmp:
        for name in pins:
            p=rt/'lib/chunks'/('chunk-'+name+'.js')
            b=backup/p.name
            old=p.read_bytes()
            new=patch(name,old)
            if not b.exists():
                with b.open('xb') as f:f.write(old)
            assert b.read_bytes()==old
            trial=Path(tmp)/(name+'.mjs')
            trial.write_bytes(new)
            subprocess.run([node,'--check',trial],check=True)
            files[p]=(old,new)
        subprocess.run([node,ci/'test-client.mjs'],check=True)
        def replace(p,content):
            with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
                f.write(content)
            try:os.replace(f.name,p)
            finally:Path(f.name).unlink(missing_ok=True)
        if commit:
            changed=[]
            try:
                for p,(old,new) in files.items():
                    assert p.read_bytes()==old
                    replace(p,new)
                    changed.append(p)
                for p,(_,new) in files.items():
                    assert p.read_bytes()==new
                    print(p.name,sha(new))
            except BaseException:
                for p in reversed(changed):
                    old,new=files[p]
                    if p.read_bytes()==new:replace(p,old)
                raise
if __name__=='__main__':install(sys.argv[1:]==['--apply'])
