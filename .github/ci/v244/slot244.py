"""Optional Link diagnostics for ownership of an empty initial slot."""
import http.client,json,re
from pathlib import Path
import link_wire as s
from profiles import checkpoint
from link_slot import _initial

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
        rows=s._records(s.read_run(f,st.run,0),st.run)
    s.require(rows[0][1].startswith('mode2313 ') and
              not any(x.startswith('slot244 ') for _,x in rows),'incomplete or changed slot history')
    totals=[0,0]
    for kind in ('request','role22','end23','request_end'):
        events=[m for _,m in rows if m.startswith(kind+' ')]
        s.require([s._counts244(m,('task',))[0] for m in events]==tasks,'foreign or missing task')
        for m in events:
            if kind=='role22':
                new,out,cancel,held=s._counts244(m,('eval','output','cancelled','held'))
                s.require(not cancel and not held,'unfinished task')
                totals[0]+=new
                totals[1]+=out
            if kind=='end23':
                s.require(s._counts244(m,('complete','cancelled','dropped'))==(1,0,0),'missing trace')
            if kind=='request_end':
                s.require(s._counts244(m,('aborted','cancelled','shared_batch'))==(0,0,0),'not exclusive')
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
    checkpoint(path,rec)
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
    checkpoint(path,rec)
    return n
