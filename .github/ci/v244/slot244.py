"""Explicit backups. A fresh run has a separate, opt-in, guarded return path."""
import http.client,json,re,secrets
from pathlib import Path
import sweep as s
import transport as io

def _call(console,op,name):
    s.require(op in ('save','restore') and re.fullmatch(r'a244-[0-9a-f]{32}\.bin',name),'slot operation')
    # Large paired checkpoints can take several minutes on the console.
    c=http.client.HTTPConnection(console.host,console.port,timeout=900)
    try:
        c.request('POST','/slots/0?action='+op,json.dumps({'filename':name}).encode(),{'Content-Type':'application/json'})
        r=c.getresponse()
        body=r.read(8192)
        if r.status!=200:
            why='incomplete draft state' if b'incomplete draft state' in body else 'unconfirmed'
            raise s.Stop(f'slot {op}: HTTP {r.status}, {why}. Inspect the slot and file before retrying')
        reply=json.loads(body,object_pairs_hook=s.unique)
        s.require(reply.get('id_slot')==0 and reply.get('filename')==name,'wrong slot confirmation')
        return reply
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
    s.require(type(tokens) is int and tokens>0 and type(size) is int and size>0,'invalid slot image')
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

def _initial(console,row,known_new_run):
    st,doc,_,counts=row
    s.require(st.run==str(known_new_run) and not st.step and st.active==st.base and
              counts==(0,0) and doc['menu']['-np']=='1','not a new single-slot run')
    with console.ftp() as f:
        log=io.read_run(f,st.run,0)
    lines=io._records(log,st.run)
    s.require(lines and lines[0][1].startswith('mode2313 ') and
              sum(m.startswith('mode2313 ') for _,m in lines)==1,'incomplete launch history')
    s.require(not any(m.startswith(('request ','begin23 ','role22 ','end23 ','slot244 ',
                  'full_load ','idle_saved ','restore ')) for _,m in lines) and
              not re.search(r'restored .*?(?:checkpoint|draft state)|incomplete draft state',log,re.I),
              'prior activity or uncertain slot operation')
    item=console.request('/slots')[0]
    s.require(item.get('id')==0 and item.get('is_processing') is False and
              'id_task' not in item and console.idle(doc['menu'])==counts,'not a fresh launch')
    modern=doc.get('build244')=='A'
    if modern:
        s.require(item.get('guard244')==f'{st.run}:-1:0:0:0' and
                  item.get('n_prompt_tokens')==item.get('ps5lm_chat_tokens')==0,'nonempty or restored slot')
    return dict(status='empty',run=st.run,profile=st.base,guarded=modern,settings=s.values(doc))

def record_empty(console,journal,*,known_new_run):
    """Explicit fresh start only. Never fall back here after a failed save."""
    rec=_initial(console,console.inspect(),known_new_run)
    with Path(journal).open('x',encoding='utf8') as f:json.dump(rec,f)
    return rec

def review_empty(console,journal,*,owned_tasks):
    """Read-only. Bind every request since boot to a caller-supplied, ordered list."""
    rec=json.loads(Path(journal).read_text('utf8'),object_pairs_hook=s.unique)
    tasks=list(owned_tasks)
    s.require(rec['status']=='empty' and tasks and all(type(i) is int and i>=0 for i in tasks)
              and len(set(tasks))==len(tasks),'need explicit trial tasks')
    st,doc,_,counts=console.inspect(True)
    s.require(not st.step and st.run==rec['run'] and st.base==st.active==rec['profile'] and
              s.values(doc)==rec['settings'] and (doc.get('build244')=='A')==rec['guarded'],
              'profile or run changed')
    with console.ftp() as f:
        rows=io._records(io.read_run(f,st.run,0),st.run)
    s.require(rows[0][1].startswith('mode2313 ') and
              not any(x.startswith('slot244 ') for _,x in rows),'incomplete or changed slot history')
    totals=[0,0]
    for kind in ('request','role22','end23','request_end'):
        events=[m for _,m in rows if m.startswith(kind+' ')]
        s.require([io._counts244(m,('task',))[0] for m in events]==tasks,'foreign or missing task')
        for m in events:
            if kind=='role22':
                new,out,cancel,held=io._counts244(m,('eval','output','cancelled','held'))
                s.require(not cancel and not held,'unfinished task')
                totals[0]+=new
                totals[1]+=out
            if kind=='end23':
                s.require(io._counts244(m,('complete','cancelled','dropped'))==(1,0,0),'missing trace')
            if kind=='request_end':
                s.require(io._counts244(m,('aborted','cancelled','shared_batch'))==(0,0,0),'not exclusive')
    item=console.request('/slots')[0]
    n=item.get('n_prompt_tokens')
    s.require(counts==tuple(totals)==console.idle(doc['menu']) and
              item.get('id')==0 and item.get('id_task')==tasks[-1] and item.get('is_processing') is False
              and type(n) is int and n>0,'unverified final task')
    if rec['guarded']:
        s.require(re.fullmatch(fr"{st.run}:{tasks[-1]}:{n}:[0-9]+:0",item.get('guard244','')),
                  'slot restored or already cleared')
    return rec,item.get('guard244'),n,counts

def return_empty(console,journal,*,owned_tasks):
    """A only. #49 has no scheduler-side comparison, so never automate its erase."""
    path=Path(journal)
    rec,guard,n,counts=review_empty(console,path,owned_tasks=owned_tasks)
    s.require(rec['guarded'] and guard,'no guarded erase on this build')
    rec.update(status='returning',tokens=n)
    s.checkpoint(path,rec)
    c=http.client.HTTPConnection(console.host,console.port,timeout=30)
    try:
        c.request('POST','/slots/0?action=erase',json.dumps({'guard244':guard}).encode(),
                  {'Content-Type':'application/json'})
        reply=c.getresponse()
        s.require(reply.status==200,'unconfirmed return, do not retry')
        result=json.loads(reply.read(8192),object_pairs_hook=s.unique)
        s.require(result.get('id_slot')==0 and result.get('n_erased')==n,'unexpected erase count')
    finally:c.close()
    st,doc,_,after=console.inspect(True)
    slot=console.request('/slots')[0]
    s.require(st.run==rec['run'] and st.base==st.active==rec['profile'] and
              s.values(doc)==rec['settings'] and after==counts and slot.get('n_prompt_tokens')==0
              and slot.get('ps5lm_chat_tokens')==0 and 'id_task' not in slot and
              slot.get('guard244')==f'{st.run}:-1:0:0:1',
              'empty return not confirmed')
    rec.update(status='returned')
    s.checkpoint(path,rec)
    return n
