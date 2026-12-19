import sys
from pathlib import Path
import json
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from sweep import State,encode,values,full,Stop
from forecast24 import predict,KEYS,CONTEXT
from report24 import index,request
import desktop
here=Path(__file__).parent
for name,h in desktop.PINS.items():
    if name.startswith('ps5lm-v233'):
        b=(here.parent/'v233'/Path(name).name).read_bytes()
        assert desktop.digest(b)==h
        Path(Path(name).name).write_text(desktop.modify(name,b.decode()))
d=json.loads((here/'menu-defaults.json').read_text())
d['phase']='ready'
m=values(d)
assert len(encode(m))==140
def bad(fn):
    try:fn()
    except Stop:return
    raise AssertionError('unsafe trial')
bad(lambda:encode(dict(m,other='0')))
bad(lambda:encode(dict(m,**{'-ub':'invalid'})))
owner='b'*32
nonce='a'*32
r=f'R24|{nonce}|110|100|{full(m)}|{full(m)}|{owner}|400|ready|ok|999'
q=State.read(r.encode(),nonce)
bad(lambda:State.read(r.replace('ready','busy').encode(),nonce))
bad(lambda:q.command(nonce,'t',m,30))
for op,step in [('t',401),('b',0),('r',400),('c',400)]:
    wire=q.command(owner,op,m,99,lambda s:'0'*128)
    assert wire.split(b'|')[6]==str(step).encode() and len(wire)<1530
d['effective24']=base=d['menu'].copy()
for k in KEYS:d['menu'][k]='auto'
ctx=dict.fromkeys(CONTEXT,1)
a=dict(verified=True,format=True,xhigh=True,same_task=True,complete=True,stable=True,free_mib=720,
       largest_mib=480,wall_ms=1000,verify_us=20,committed=10,invalid=0)
b=dict(a,verify_us=15,wall_ms=900,switch_ms=10)
p=dict(control=a,test=b,context=ctx,base=base,candidate={**base,KEYS[3]:'5'})
pairs=[dict(p,case=i) for i in ['edit','find']]
score=lambda:predict(d,ctx,pairs,384,128,.02)
assert score()['forecast'][KEYS[3]]=='5' and not score()['applied']
b['wall_ms']=990
assert score()['forecast']==base
b.update(wall_ms=800,format=False)
assert score()['forecast']==base
b.update(format=True)
d['menu'][KEYS[3]]='3'
assert score()['forecast']==base
tag='f'*16
c=dict(marker=tag,output=5,fresh=2,cache=8,xhigh=True,exact=True)
lines=['PS5V24.3 run=321 at_ms=90 '+x for x in [
    'bench2 task=4 marker='+tag,'timing2311 task=4 total_us=70','boundary task=4 lcp=10',
    'commit24 task=4 depth=3 rounds=2 committed=6 dropped=2 invalid=0 verify_us=42',
    'bench_end2 task=4 marker='+tag+' output=5 fresh=2 cancelled=0']]
x=request(c,index(lines))
assert x['valid'] and x['unreused_common']==2 and x['depth'][0]['verify_us_per_position']==7
assert not request(c,index(lines+lines))['matched'] and not request(c,index(lines[:-1]))['matched']
print('24.3 schema, trial, matched forecast, missing and duplicate markers OK')
