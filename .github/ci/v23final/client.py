"""Offline patch for Qwen Code Desktop 0.30.3 with PS5LM v23.3."""
import os, subprocess, hashlib, tempfile, json, shutil
from pathlib import Path
base='d7eed914a4c7d86fe9187fd80c08b78f3328a168c28824e46859f6ef15b10743'
hook='if(legacyCommandEcho){llmContent=commandLine+llmContent}'
tag='/* ps5lm-final-pgid */'
insert=tag+r'''
if(!result.aborted && !result.promoted && (Number.isInteger(result.exitCode)||isSignalTermination(result.signal)) && ps5Enabled17(this.config)){
 const suffixFinal=`\nProcess Group PGID: ${result.pid??"(none)"}`;
 if(llmContent.endsWith(suffixFinal))llmContent=llmContent.slice(0,-suffixFinal.length);
}
'''
def patch(data):
    assert hashlib.sha256(data).hexdigest()==base
    text=data.decode()
    assert text.count(hook)==1 and 'function ps5Enabled17(' in text
    where=text.index(hook)
    assert 'returnDisplayMessage=commandLine+llmContent' in text[where-1300:where]
    assert '`Process Group PGID: ${result.pid??"(none)"}`].join' in text[where-2600:where]
    return text.replace(hook,insert+hook).encode()

def tests():
    return r'''
const assert=require('node:assert/strict'),ps5Enabled17=c=>c,isSignalTermination=x=>!!x;
function model(result,scope=true){
const txt="Output: "+result.output+"\nExit Code: "+result.exitCode+"\nSignal: "+result.signal;
let llmContent=txt+"\nProcess Group PGID: "+result.pid;
const ui=llmContent;
(function(){
'''+insert+r'''
}).call({config:scope});
assert(ui.endsWith("PGID: "+result.pid));
return llmContent;
}
const r={pid:5,exitCode:0,output:"stderr\nProcess Group PGID: 5",signal:null};
for(const exitCode of [0,1]){
 const a=model({...r,exitCode});
 assert.equal(a,model({...r,pid:77,exitCode}));
 assert(a.includes(r.output));assert(a.endsWith("Signal: null"));
}
for(const o of [{exitCode:null},{promoted:true},{aborted:true},{aborted:true,timeout:true}])
 assert(model({...r,...o}).endsWith("PGID: 5"));
assert(model(r,false).endsWith("PGID: 5"));
assert(model({...r,exitCode:null,signal:"SIGTERM"}).endsWith("Signal: SIGTERM"));
assert.equal(r.pid,5);
console.log("PGID fixtures OK");
'''
def install():
    local=Path(os.environ['LOCALAPPDATA'])
    rt=local/'Qwen Code Desktop/runtime/qwen-code'
    p=rt/'lib/chunks/chunk-P46F56PY.js'
    assert json.loads((rt/'manifest.json').read_text('utf8'))['qwenCodeVersion']=='0.30.3'
    backup=local/'PS5LM-QwenBackup/0.30.3/v23final'/p.name
    before=p.read_bytes()
    if tag.encode() in before and backup.exists() and patch(backup.read_bytes())==before:
        print('Already installed')
        return
    after=patch(before)
    subprocess.run([str(rt/'node/node.exe'),'-e',tests()],check=True)
    backup.parent.mkdir(parents=True,exist_ok=True)
    if not backup.exists():shutil.copy2(p,backup)
    assert backup.read_bytes()==before
    with tempfile.NamedTemporaryFile(suffix='.js',dir=p.parent,delete=False) as f:
        stage=Path(f.name)
        f.write(after)
    try:
        subprocess.run([str(rt/'node/node.exe'),'--check',str(stage)],check=True)
        assert p.read_bytes()==before
        os.replace(stage,p)
        assert p.read_bytes()==after
        print('installed',hashlib.sha256(after).hexdigest(),'backup verified')
    finally:stage.unlink(missing_ok=True)
if __name__=='__main__':install()
