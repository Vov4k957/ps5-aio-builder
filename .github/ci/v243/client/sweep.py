"""V24.3 owner operations. Read-only unless an action is requested."""
import transport as io24
from transport import (HERE,Console,Stop,TRANSPORT,PENDING,get,put,key,private_host,
                       require,unique,digest,evidence,TRANSITION_LIMIT_S)
import argparse,os,json,re,secrets,time,ftplib
from pathlib import Path
from dataclasses import dataclass

schema=unique([line.split('\t',1) for line in (HERE/'schema.tsv').read_text('utf8').splitlines()])
require(len(schema)==70 and sum(k.startswith('@') for k in schema)==5,'schema mismatch')
def values(d):
    require(d['version']==1 and d['phase']=='ready' and len(d['ui'])==5 and len(d['menu'])==65,'not Ready')
    m={**d['menu'],**{'@'+k:str(int(v)) for k,v in d['ui'].items()}}
    encode(m)
    return m
def encode(m):
    require(m.keys()==schema.keys(),'expected all 70 fields')
    for k,v in m.items():
        require(isinstance(v,str) and v in schema[k].split(),'invalid '+k)
    return ''.join(f'{schema[k].split().index(m[k]):02x}' for k in sorted(schema))
def full(m):
    encode(m)
    return digest({**m,'#schema':digest(schema)})
def snapshot(f):
    d=json.loads(get(f,'menu-snapshot.json'),object_pairs_hook=unique)
    values(d)
    return d
io24.snapshot=snapshot
@dataclass(frozen=True)
class State:
    nonce:str
    stamp:str
    run:str
    base:str
    active:str
    owner:str
    step:int
    deadline:int
    @classmethod
    def read(cls,wire,nonce):
        f=wire.decode('ascii').strip().split('|')
        require(len(f)==11 and f[:2]==['R24',nonce] and f[8]=='ready','busy or unknown protocol')
        require(all(x.isdecimal() for x in [f[2],f[3],f[7],f[10]]) and int(f[2])>=int(f[3])>0 and
                all(re.fullmatch('[a-f0-9]{128}',x) for x in f[4:6]) and
                (re.fullmatch('[0-9a-f]{32}',f[6]) if int(f[7]) else f[6]=='-'),'invalid status')
        return cls(*f[1:7],int(f[7]),int(f[10]))
    def command(self,owner,op,m,lease,sign=key):
        require((not self.step or self.owner==owner) and (self.step or op=='t') and op in ['t','b','r','c'],'wrong trial')
        step=0 if op=='b' else self.step+int(op=='t')
        require(lease>0 and re.fullmatch('[0-9a-f]{32}',owner),'owner or duration')
        if op in ('r','c'):require(self.active==full(m),'wrong profile')
        field=op+str(lease if op in ('t','r') else 0)+'.'+('-' if op=='b' else encode(m))
        raw='|'.join(['S24',self.run,self.nonce,self.stamp,self.base,owner,str(step),field])
        return (raw+'|'+sign(raw)+'\n').encode('ascii')
class Owner(Console):
    def inspect(self,recovery=False):
        with self.ftp() as f:
            d=snapshot(f)
            counts=self.idle(d['menu'])
            require(not PENDING.intersection(Path(n).name for n in f.nlst()),'pending request')
            f.voidcmd('TYPE I')
            nonce=secrets.token_hex(16)
            put(f,'sweep15.ask',(nonce+'\n').encode())
            until=time.monotonic()+4
            while time.monotonic()<until:
                time.sleep(.2)
                try:raw=get(f,'sweep15.status',1536)
                except ftplib.error_perm:continue
                if raw.startswith(('R24|'+nonce+'|').encode()):
                    s=State.read(raw,nonce)
                    break
            else:raise OSError('no owner acknowledgement')
            require(d==snapshot(f) and s.active==full(values(d)) and (s.step or s.active==s.base),'menu changed')
            log=get(f,'app.log',2097152,True).decode('utf8','replace')
            stats,_=evidence(log,s.run,s.step,restoring=recovery)
            return s,d,stats,counts
    def submit(self,row,rec,op,m,lease):
        s,d,stats,counts=row
        require(s.base==full(rec['base']),'base changed')
        require(s.step or op=='t','trial ended')
        token=s.command(rec['owner'],op,m,lease)
        with self.ftp() as f:
            require(d==snapshot(f) and not PENDING.intersection(Path(n).name for n in f.nlst()),'concurrent change')
            require(self.idle(d['menu'])==counts,'foreign request')
            put(f,'sweep15.cmd',token)
    def wait(self,s,rec,op,m):
        until=time.monotonic()+TRANSITION_LIMIT_S
        while time.monotonic()<until:
            time.sleep(.65)
            try:r=self.inspect(op=='b')
            except TRANSPORT:continue
            except Stop as e:
                if str(e) in ['pending request','not Ready','no complete memory sample','Ready not verified in app.log']:continue
                raise
            new=r[0]
            if op in ('t','b') and new.run==s.run:continue
            if op in ('c','r') and new.run!=s.run:raise Stop('unexpected restart')
            if op=='c' and new.step:continue
            if op=='r' and new.deadline==s.deadline:continue
            require(new.active==full(m) and values(r[1])==m,'wrong active profile')
            if op in ('b','c'):require(not new.step and new.base==new.active,'return/save not confirmed')
            else:require(new.base==s.base and new.owner==rec['owner'] and new.step==s.step+(op=='t'),'wrong step')
            return r
        raise Stop('transition unconfirmed, no retransmission')
def checkpoint(file,rec):
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(rec,ensure_ascii=False,indent=2),'utf8')
    os.replace(tmp,file)
def return_base(console,file,rec,lease):
    row=console.inspect(True)
    s=row[0]
    if s.step:
        require(s.owner==rec['owner'],'different session')
        console.submit(row,rec,'b',rec['base'],lease)
        row=console.wait(s,rec,'b',rec['base'])
    require(row[0].base==full(rec['base']) and values(row[1])==rec['base'],'return unconfirmed')
    rec['restored']=True
    checkpoint(file,rec)
    print('Ready, returned 70/70')
def run(a):
    console=Owner(private_host(a.host))
    if not (a.run or a.resume or a.restore):
        with console.ftp() as f:print(json.dumps(snapshot(f),ensure_ascii=False,indent=2))
        return
    require(key()==(HERE/'sweep.pub').read_text().strip(),'owner key mismatch')
    require(a.lease>0,'lease required')
    file=a.state
    old=json.loads(file.read_text('utf8'),object_pairs_hook=unique) if file.exists() else None
    if a.restore:
        require(old is not None and not old.get('saved'),'no open trial')
        return return_base(console,file,old,a.lease)
    rows=json.loads((a.run or a.resume).read_text('utf-8-sig'),object_pairs_hook=unique)
    require(isinstance(rows,list) and rows and all(isinstance(x,dict) and x for x in rows),'expect list of changes')
    row=console.inspect()
    state,doc,stats,counts=row
    if a.resume:
        require(old and old['plan']==rows and old['probe']==a.probe and not old.get('saved'),'wrong series')
        rec=old
        require(state.base==full(rec['base']) and not rec.get('pending'),'ambiguous checkpoint')
        if state.step:
            require(state.owner==rec['owner'] and rec['run']==state.run and rec['step']==state.step and
                    full({**rec['base'],**rows[rec['done']-1]})==state.active,'session changed')
        else:require(rec.get('restored') and values(doc)==rec['base'],'restore before resuming')
    else:
        require(not state.step and (not old or old.get('restored') or old.get('saved')),'session still open')
        rec=dict(base=values(doc),owner=secrets.token_hex(16),plan=rows,done=0,probe=a.probe,results=[])
    for patch in rows:encode({**rec['base'],**patch})
    require(not a.save or len(rows)==1,'use one explicit profile to save')
    require(rec['done']<len(rows),'already complete')
    rec['restored']=False
    checkpoint(file,rec)
    try:
        for i in range(rec['done'],len(rows)):
            state,doc,stats,counts=row
            target={**rec['base'],**rows[i]}
            effective=doc.get('effective24') or doc['menu']
            extra=max(0,int(target['--moe-cache-mib'] if target['--moe-cache-mib']!='auto' else 7680)-int(effective['--moe-cache-mib']))
            require(stats['free_mib']>extra+a.reserve and stats['largest_mib']>a.block,'insufficient measured reserve')
            if a.probe:require(target['--host']!='127.0.0.1','no remote probe on loopback')
            rec['pending']=i+1
            checkpoint(file,rec)
            console.submit(row,rec,'t',target,a.lease)
            row=console.wait(state,rec,'t',target)
            s,d,result,before=row
            require(result['free_mib']>=a.reserve and result['largest_mib']>=a.block,'reserve after load')
            if a.probe:
                models=console.request('/v1/models')['data']
                require(len(models)==1,'model selection')
                if rec.get('model') is None:rec['model']=digest({'model':models[0]['id']})
                require(rec['model']==digest({'model':models[0]['id']}),'model changed')
                result,after=console.probe(s,d,before,models[0]['id'],'sweep-'+rec['owner']+'-'+str(i+1))
                row=console.inspect()
                require(row[3]==after and row[0].run==s.run and row[0].active==s.active,'external interference')
                if row[0].deadline-int(row[0].stamp)<a.lease*500000:
                    console.submit(row,rec,'r',target,a.lease)
                    row=console.wait(row[0],rec,'r',target)
            rec.update(done=i+1,run=s.run,step=s.step,pending=None)
            rec['results'].append(result)
            checkpoint(file,rec)
            print(i+1,result,flush=True)
        if a.save:
            console.submit(row,rec,'c',target,a.lease)
            console.wait(row[0],rec,'c',target)
            rec['saved']=True
            checkpoint(file,rec)
    finally:
        if not rec.get('saved'):
            return_base(console,file,rec,a.lease)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group()
    for arg in ['run','resume']:g.add_argument('--'+arg,type=Path)
    g.add_argument('--restore',action='store_true')
    p.add_argument('--host')
    p.add_argument('--state',type=Path,default=Path('session24.json'))
    for arg,n in [('lease',120),('reserve',384),('block',128)]:p.add_argument('--'+arg,type=int,default=n)
    for arg in ['probe','save']:p.add_argument('--'+arg,action='store_true')
    a=p.parse_args()
    require(a.reserve>=0 and a.block>=0,'negative reserve')
    run(a)
