"""Explicit live slot conservation. Never clear the slot or remove a recovery file."""
import http.client,json,re,secrets
from pathlib import Path
import sweep as s
import transport as io

def _call(console,op,name):
    s.require(op in ('save','restore') and re.fullmatch(r'a244-[0-9a-f]{32}\.bin',name),'slot operation')
    c=http.client.HTTPConnection(console.host,console.port,timeout=120)
    try:
        c.request('POST','/slots/0?action='+op,json.dumps({'filename':name}).encode(),{'Content-Type':'application/json'})
        r=c.getresponse()
        s.require(r.status==200,'unconfirmed slot operation')
        return json.loads(r.read(8192),object_pairs_hook=s.unique)
    finally:c.close()

def _measure(console,row,op,name):
    st,doc,_,counts=row
    with console.ftp() as f:
        s.require(doc==s.snapshot(f) and not io.PENDING.intersection(Path(x).name for x in f.nlst()),'busy')
        f.voidcmd('TYPE I')
        before=f.size('app.log')
    s.require(counts==console.idle(doc['menu']),'foreign activity')
    result=_call(console,op,name)
    tokens=result['n_saved' if op=='save' else 'n_restored']
    size=result['n_written' if op=='save' else 'n_read']
    s.require(type(tokens) is int and tokens>0 and type(size) is int and size>0,'empty slot response')
    with console.ftp() as f:
        s.require(doc==s.snapshot(f),'menu changed')
        end=f.size('app.log')
        s.require(0<end-before<=8*io.MIB,'missing or rotated slot log')
        buf=bytearray()
        def collect(b):
            s.require(len(buf)+len(b)<=8*io.MIB,'slot trace exceeded bound')
            buf.extend(b)
        f.retrbinary('RETR app.log',collect,65536,rest=before or None)
        tail=buf.decode('utf8','replace')
        folder=doc['effective24']['--slot-save-path'].rstrip('/')
        s.require(folder.startswith('/data/PS5LM/') and '..' not in folder.split('/'),'nonproject slot')
        s.require(f.size(folder+'/'+name)==size,'snapshot size mismatch')
    if doc.get('build244')=='A':
        rows=[x for _,x in io._records(tail,st.run) if x.startswith('slot244 ')]
        s.require(len(rows)==1 and rows[0].startswith('slot244 op='+op+' '),'missing slot record')
        n,b,points,db=io._counts244(rows[0],('tokens','bytes','points','draft_B'))
        s.require(n==tokens and b==size and db>0,'target/draft mismatch')
    else:
        action='appended' if op=='save' else 'restored'
        matched=[x for x in tail.splitlines() if name in x and action in x]
        s.require(any('the draft state' in x for x in matched),'missing draft')
        nums=[int(m[1]) for x in matched if (m:=re.search(r'(\d+) context checkpoint',x))]
        s.require(len(nums)==1,'checkpoint count unknown')
        points=nums[0]
    after=console.inspect(True)
    s.require(after[0].run==st.run and after[3]==counts,'run or activity changed')
    return dict(tokens=tokens,bytes=size,points=points)

def conserve(console,journal):
    row=console.inspect()
    state,doc,_,counts=row
    e=doc['effective24']
    s.require(not state.step and counts is not None and e['-np']=='1' and
              e['--spec-type']=='draft-dflash2' and e['--slot-save-path']!='off','wrong slot profile')
    rec=dict(name='a244-'+secrets.token_hex(16)+'.bin',profile=state.base,source=state.run,
             status='saving',settings=s.values(doc))
    path=Path(journal)
    with path.open('x',encoding='utf8') as f:json.dump(rec,f)
    rec['image']=_measure(console,row,'save',rec['name'])
    rec['status']='saved'
    s.checkpoint(path,rec)
    return rec

def restore(console,journal,*,expected_run,expected_counts):
    path=Path(journal)
    rec=json.loads(path.read_text('utf8'),object_pairs_hook=s.unique)
    row=console.inspect(True)
    state,doc,_,counts=row
    s.require(rec['status']=='saved' and not state.step and state.run==expected_run and counts is not None and
              counts==expected_counts and state.base==state.active==rec['profile'] and
              s.values(doc)==rec['settings'],'unconfirmed owner or settings')
    with console.ftp() as f:
        folder=doc['effective24']['--slot-save-path'].rstrip('/')
        s.require(re.fullmatch(r'a244-[0-9a-f]{32}\.bin',rec['name']) and
                  f.size(folder+'/'+rec['name'])==rec['image']['bytes'],'missing recovery image')
    rec.update(status='restoring',target=expected_run)
    s.checkpoint(path,rec)
    result=_measure(console,row,'restore',rec['name'])
    s.require(result==rec['image'],'slot recovery mismatch')
    rec.update(status='restored')
    s.checkpoint(path,rec)
    return result
