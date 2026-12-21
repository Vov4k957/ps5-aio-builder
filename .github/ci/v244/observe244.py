"""Redacted, per-task evidence. No quality verdict is inferred from processing speed."""
from collections import defaultdict
import re
from link_wire import validate_task24,Stop,_records,require

def measured(t,c):
    """Reconcile server counters. A common prefix is not a cache hit count."""
    def single(key):
        items=t.get(key,[])
        return items[0] if len(items)==1 else {}
    role=single('role22')
    first=single('first')
    inp=single('request').get('in')
    end=single('request_end')
    timing=single('timing2311')
    cached,fresh,out=[role.get(k) for k in ('cached','eval','output')]
    valid=(all(type(x) is int and x>=0 for x in (cached,fresh,out,inp)) and
           cached+fresh==inp and out>0 and role.get('cancelled')==0 and
           role.get('held')==0 and first.get('slot')==0 and
           (first.get('cached'),first.get('eval'))==(cached,fresh) and
           end.get('aborted')==end.get('cancelled')==0 and end.get('first')==1 and
           end.get('shared_batch')==0 and single('begin23').get('single')==1)
    aligned=all(c.get(k) is None or c[k]==v for k,v in
                (('fresh',fresh),('cache',cached),('output',out)))
    times=[timing.get(k) for k in ('prefill_us','first_us','total_us')]
    timed=all(type(x) is int for x in times) and 0<=times[0]<=times[1]<=times[2]
    window=times[2]-times[1] if timed else 0
    # End-to-end interval after first token, including finalization.
    return dict(consistent=valid and aligned,input=inp,cached=cached,fresh=fresh,output=out,
                timed=timed,timing=timing,after_first_us=window if timed else None,
                after_first_tps=(out-1)*1e6/window if valid and aligned and window and out>1 else None)

def phases(t):
    """#49 emits phase labels, coarse cache hits and separate APR intervals."""
    result={}
    for row in t.get('moe',[]):
        key=row.get('phase')
        if key not in ('prefill','decode') or key in result or row.get('valid')!=1:return {}
        for total,hit,miss in [('probes','hit','miss'),('routes','route_hit','route_miss')]:
            if not all(type(row.get(k)) is int and row[k]>=0 for k in (total,hit,miss)):return {}
            if row[hit]+row[miss]!=row[total]:return {}
        result[key]=row
    return result

def task_report(t,c,linked):
    def once(key):
        a=t.get(key,[])
        return a[0] if len(a)==1 else {}
    wall=once('wall244');bank=once('bank244')
    micro=t.get('micro244',[])
    actual=[x for x in micro if x.get('draft')==0]
    moe=t.get('moe244',[])
    stamped=t.get('wait244',[])
    counts=measured(t,c)
    legacy=phases(t)
    fresh=counts['fresh'] if counts['consistent'] else c.get('fresh')
    depth=t.get('commit24',[])
    shadow=t.get('shadow244',[])
    verified=t.get('read',[])
    end=once('end23')
    cov=once('coverage244')
    pool=[x for x in t.get('pool23',[]) if x.get('complete')==x.get('valid')==1 and
          x.get('rc')==0 and 0<=x.get('largest_B',-1)<=x.get('free_B',-1)<=x.get('pool_B',-1)]
    issues=[]
    sp=once('spine244')
    if t.get('spine244'):
        fields=('rounds','offered','commits','kept','first','partial','full','skips','failed','draft_us')
        if (not all(type(sp.get(k)) is int and sp[k]>=0 for k in fields) or sp['failed'] or
            sp['rounds']==0 or sp['draft_us']==0 or sp['commits']!=sp['rounds'] or
            sp['first']+sp['partial']+sp['full']!=sp['rounds'] or
            not sp['rounds']<=sp['offered']<=7*sp['rounds'] or sp['kept']>sp['offered']):
            issues.append('dspine2_unconfirmed')
    if not counts['consistent']:issues.append('token_accounting')
    if not counts['timed']:issues.append('timing')
    if t.get('moe') and not legacy:issues.append('moe_accounting')
    if any(x.get('invalid')!=0 or x.get('routes')!=8*x.get('groups',-1)*x.get('rows',0)
           for x in t.get('route24',[])):issues.append('expert_routes')
    if not linked or end.get('complete')!=1 or end.get('cancelled')!=0 or end.get('dropped')!=0:
        issues.append('unverified_run')
    if any(x.get('failed',0) for x in micro) or any(x.get('hi',0)>512 for x in actual):
        issues.append('microbatch')
    if bank and (bank.get('failed') or bank.get('taken')!=bank.get('released')):
        issues.append('bank_generation')
    if any(x.get('invalid') or x.get('miss',0)>x.get('demand',0) for x in moe):
        issues.append('moe')
    if t.get('coverage244') and (not cov or cov.get('expected')!=cov.get('observed')):
        issues.append('adapter_coverage')
    # No depth2312 is emitted with the draft disabled. A tail graph may
    # still produce a commit24 row with zero rounds.
    attempted=any(d.get('rounds',0)>0 for d in depth)
    if (once('live2312').get('seed_ok')!=1 or once('live2312').get('min_ok')!=1 or
            (attempted and once('depth2312').get('depth_ok')!=1) or
            any(d.get('depth_ok')==0 for d in t.get('depth2312',[]))):issues.append('effective_settings')
    try:
        rows=[k+' '+' '.join(f'{a}={b}' for a,b in x.items())
              for k in ('features24','draft22','commit24','quant22','end23') for x in t.get(k,[])]
        validate_task24(rows)
    except Stop:issues.append('draft_accounting')
    if pool and any(x['free_B']<384*1048576 or x['largest_B']<128*1048576 for x in pool):
        issues.append('reserve')
    begin=once('begin23')
    if 'epoch' not in begin or begin['epoch']!=end.get('epoch'):issues.append('epoch')
    ok=not issues
    price=[]
    for d in depth:
        r=d['rounds'];use=d['committed']
        if ok and r and use:
            price.append(dict(depth=d['depth'],rounds=r,positions=use,
                              pos_per_round=use/r,verify_us_per_position=d['verify_us']/use))
    for x in shadow:
        n=x.get('model_n',0)
        if ok and n:
            x['predicted_mean']=x['predicted_u']/(1e6*n)
            x['actual_mean']=x['actual']/n
    bounds=t.get('boundary',[])
    observed=dict(T1=counts['timed'],T2=bool(moe),T3=bool(stamped and bank),
                  T4=bool(pool),T5=bool(counts['consistent'] and bounds and
                      all(x.get('input')==counts['input'] for x in bounds)),
                  T6=bool(verified),T7=bool(wall and actual))
    partial=dict(T2=bool(legacy) and not observed['T2'],
                 T7=counts['timed'] and not observed['T7'])
    return dict(issues=issues,observed=observed,partial=partial,usable=ok,counts=counts,boundaries=bounds,
                legacy_moe=legacy,apr_intervals=t.get('apr',[]),routes=t.get('route24',[]),
                fresh=fresh,spine=sp,coverage=cov,wall=wall,bank=bank,moe=moe,
                expert_waits=stamped,actual_ubatches=micro,price=price,shadow=shadow,restores=verified,
                sampled_min_free_B=min((x['free_B'] for x in pool),default=None),
                sampled_largest_floor_B=min((x['largest_B'] for x in pool),default=None),
                cutoffs=t.get('choice2311',[]),observed_peak_rows=wall.get('peak_rows'))

def direct(log,run,task):
    """No QBench marker needed for live Qwen/Link. Require independently known run/task."""
    require(re.fullmatch('[0-9]{1,20}',str(task)),'invalid task')
    rows=[(ts,m) for ts,m in _records(log,str(run)) if m.partition(' ')[2].split(' ',1)[0]=='task='+str(task)]
    validate_task24([x for _,x in rows])
    out=defaultdict(list)
    for at,m in rows:
        name=m.partition(' ')[0]
        d={k:int(v) for k,v in re.findall(r'\b(\w+)=(-?\d+)(?= |$)',m)}
        if name in ('read','disk','boundary','moe'):
            for k,v in re.findall(r'\b(reason|result|src|phase)=([a-zA-Z_][a-zA-Z0-9_]*)(?= |$)',m):d[k]=v
        out[name].append(dict(d,at_ms=at))
    return task_report(out,{},len(out['end23'])==1)
