"""Offline regression including disconnect before acknowledgement. No host key or model."""
import contextlib
import io
import json
from pathlib import Path
import re
import runpy
import sys
import tempfile
from unittest.mock import patch

ci=Path(__file__).resolve().parent
sys.path.insert(0,str(ci/'client'))
import sweep as sw

sys.path.insert(0,str(ci.parent/'v2312'))
old=runpy.run_path(str(ci.parent/'v2312/test.py'))
lines=[s.replace('PS5V23.12','PS5V23.15') for s in old['lines']]
assert old['parse'](lines)['version']=='15'
assert old['audit'](old['m'],old['answer'],lines)['priced_pairs']==1
defaults=json.loads((ci/'menu-defaults.json').read_text())
rows=sw.plan(ci/'client/plan.json')
assert len(rows)==12
for row in rows:
    sw.validate(defaults['menu'],row)
assert set(sw.CHOICES) == set(re.findall(r'"([^"]+)"',(ci/'sweep15.hpp').read_text().split('keys[]={')[1].split('};')[0]))
if len(sys.argv)>1:
    choices=dict(re.findall(r'\{\s*"[^"]+","([^"]+)","([^"]+)"',Path(sys.argv[1]).read_text()))
    assert len(choices)==65
    for k,v in sw.CHOICES.items():
        assert choices[k].split()==v
base={**defaults,'phase':'ready','menu':{**defaults['menu'],'-c':'98304'}}
h=sw.digest(base['menu'])
nonce='1'*32
sample=sw.Status.read(f'R15|{nonce}|91|90|{h}|{h}|-|0|ready\n'.encode(),nonce)
assert sample.command('2'*32,1,{'-ub':'128','-c':'16384'},lambda s:'0'*128).endswith(
    ('|1|-c=16384,-ub=128|'+'0'*128+'\n').encode())
log='\n'.join(lines+[
    'PS5V23.15 run=331 at_ms=90 sweep15 ready step=1 temporary=1',
    'PS5V23.15 run=331 at_ms=92 notify2 kind=ready rc=0 elapsed_us=5',
    'PS5V23.15 run=331 at_ms=105 pool23 task=-1 phase=0 complete=1 valid=1 rc=0 pool_B=13086228480 free_B=1634729984 largest_B=1612709888',
    'PS5V23.15 run=331 at_ms=112 span task=2 slot=0 done gen=4 acc=2/3 done'])
stats,data=sw.evidence(log,'331',1)
assert stats['free_mib']==1559 and stats['ready_ms']==92
resp={'choices':[{'finish_reason':'stop','message':{'content':'51'}}],
      'usage':{'completion_tokens':4},'timings':{'prompt_n':4,'predicted_n':4,'prompt_ms':6,'predicted_ms':13}}
assert sw.measure(data,old['marker'],resp,20)['draft_accepted_offered']==(2,3)

def reject(fn):
    try:fn()
    except sw.Stop:return
    raise AssertionError('unsafe acceptance')

reject(lambda:sw.evidence(log,'33',1))
reject(lambda:sw.evidence(log,'331',2))
v16=log.replace('PS5V23.15','PS5V23.16')
assert sw.evidence(v16,'331',1)[0]==stats
def timed_ready(ms):
    return v16.replace('at_ms=92 notify2',f'at_ms={ms} notify2').replace(
        'at_ms=105 pool23',f'at_ms={ms+1} pool23')
for ms in (8001, 15001, 19999, 20000):
    assert sw.evidence(timed_ready(ms),'331',1)[0]['ready_ms']==ms
reject(lambda:sw.evidence(timed_ready(20001),'331',1))
assert sw.TRANSITION_LIMIT_S==27
current=v16.splitlines()[-4:]
stale='\n'.join((current[0],current[2].replace('105','92'),current[1]))
reject(lambda:sw.evidence(stale,'331',1))
assert sw.evidence(stale,'331',1,restoring=True)[0]['free_mib'] is None
late=stale.replace('at_ms=92 notify2','at_ms=34916 notify2')
reject(lambda:sw.evidence(late,'331',1))
assert sw.evidence(late,'331',1,restoring=True)[0]['ready_ms']==34916
reject(lambda:sw.evidence(late,'331',2,restoring=True))
reject(lambda:sw.evidence(late.replace('rc=0','rc=1'),'331',1,restoring=True))
reject(lambda:sw.evidence(late,'332',1,restoring=True))
reject(lambda:sw.evidence(v16.replace('complete=1 valid=1','complete=0 valid=1'),'331',1))
reject(lambda:sw.measure(data,'f'*16,resp,20))
reject(lambda:sw.measure(data+data,old['marker'],resp,20))
reject(lambda:sw.measure(data+['live2312 task=2 seed_ok=0'],old['marker'],resp,20))
resp['choices'][0]['message']['content']='52'
reject(lambda:sw.measure(data,old['marker'],resp,20))
reject(lambda:sw.private_host('127.0.0.1'))
reject(lambda:sw.validate(base['menu'],{'-fa':'off'}))
reject(lambda:sw.margin(dict(free_mib=832,largest_mib=400),rows[11],base['menu']))
reject(lambda:sw.unique([('a',1),('a',2)]))


class Fake:
    host='192.168.1.1'
    def __init__(self,fail=''):
        self.s=sample
        self.current=base
        self.recorded=[]
        self.fail=fail
        self.done=0
    def inspect(self, *, restoring=False):
        if self.fail=='slow' and self.recorded:
            if self.s.step:
                return self.s,self.current,sw.evidence(late,'331',1,restoring=restoring)[0]
            assert restoring
            return self.s,self.current,sw.evidence(stale,'331',0,restoring=True)[0]
        return self.s,self.current,stats
    def request(self,path):
        return {'data':[{'id':'synthetic'}]}
    def idle(self,menu,empty=False):
        if self.fail=='busy':raise sw.Stop('busy')
        return (0,0)
    def submit(self,s,owner,step,row,current,counts=None):
        assert s==self.s and current==self.current
        self.recorded.append(step)
        m={**base['menu'],**row}
        self.current={**base,'menu':m}
        self.s=sw.Status(nonce,'500',str(int(s.run)+1),h,sw.digest(m),owner if step else '-',step)
        if self.fail=='ack' and step==1:raise OSError('ACK lost')
        if self.fail=='foreign' and step==1:
            self.s=sw.dataclasses.replace(self.s,owner='9'*32)
    def probe(self,s,current,counts,model,session):
        self.done+=1
        if self.fail=='answer' and self.done==3:raise sw.Stop('bad sample')
        if self.fail=='cancel' and self.done==2:raise KeyboardInterrupt
        return {**stats,'cached':0},(1,1)


with patch.object(sw.time,'sleep',lambda n:None):
    for delay in (20, 27, 27.001):
        clock=[0.0]
        fake=Fake()
        def inspect_delayed(*,restoring=False):
            if fake.s.step and not restoring:
                clock[0]+=delay
            return Fake.inspect(fake,restoring=restoring)
        fake.inspect=inspect_delayed
        with tempfile.TemporaryDirectory() as d, patch.object(sw.time,'monotonic',lambda:clock[0]), contextlib.redirect_stdout(io.StringIO()):
            if delay<=27:
                sw.run(fake,Path(d),rows[:1])
                assert fake.done==2
            else:
                reject(lambda:sw.run(fake,Path(d),rows[:1]))
                assert fake.done==0
            assert fake.current==base and fake.recorded==[1,0]
    class PartialPool(Fake):
        def inspect(self, *, restoring=False):
            sw.evidence(timed_ready(6123).replace('complete=1 valid=1 rc=0 pool_B=', 'complete=0 valid=1 rc=-4 pool_B='),'331',1)
    with patch.object(sw.time,'monotonic',side_effect=[0,0,28]):
        try:
            sw.wait_ready(PartialPool(),timeout=27)
        except sw.Stop as exc:
            assert 'Ready observed, no complete memory sample' in str(exc)
        else:
            raise AssertionError('partial pool accepted')
    for fail in ('','ack','cancel','answer','busy','foreign','slow'):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d)
            fake=Fake(fail)
            try:
                # The foreign-owner branch intentionally prints an alarm.
                with contextlib.redirect_stdout(io.StringIO()):
                    sw.run(fake,home,rows)
            except (sw.Stop,KeyboardInterrupt,OSError):
                assert fail
            else:
                assert not fail and fake.done==24 and fake.recorded==list(range(1,13))+[0]
            assert (home/'session.json').exists()==(fail=='foreign')
            if fail=='slow':
                assert fake.done==0 and fake.recorded==[1,0]
            if fail=='foreign':
                assert fake.recorded==[1]
            elif fail=='busy':
                assert not fake.recorded
            else:
                assert fake.current==base and fake.recorded[-1]==0

def sse(*events):
    return ''.join('data: '+json.dumps(x)+'\n\n' for x in events).encode()
wire=sse({'choices':[{'delta':{'reasoning_content':'ignored'}}]},
         {'choices':[{'delta':{'content':'51'},'finish_reason':'stop'}],
          'timings':{'prompt_n':4,'predicted_n':4}},
         {'usage':{'completion_tokens':4},'choices':[]})
reject(lambda:sw.stream_result(wire))
assert sw.stream_result(wire+b'data: [DONE]\n\n')['choices'][0]['message']['content']=='51'

print("Offline: 12 profiles, 24 probes and restore, cancel, busy, lost ACK and foreign owner passed")

lines16=[s.replace('PS5V23.15','PS5V23.16') for s in lines]
assert old['parse'](lines16)['version']=='16'
assert old['audit'](old['m'],old['answer'],lines16)['priced_pairs']==1
