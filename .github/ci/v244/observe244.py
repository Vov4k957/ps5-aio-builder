"""Redacted, per-task evidence. No quality verdict is inferred from processing speed."""
from collections import defaultdict
import re
from transport import validate_task24,Stop,_records

def task_report(t,c,linked):
    def once(key):
        a=t.get(key,[])
        return a[0] if len(a)==1 else {}
    wall=once('wall244');bank=once('bank244')
    micro=t.get('micro244',[])
    actual=[x for x in micro if x.get('draft')==0]
    moe=t.get('moe244',[])
    stamped=t.get('wait244',[])
    fresh=c.get('fresh')
    depth=t.get('commit24',[])
    shadow=t.get('shadow244',[])
    verified=t.get('read',[])
    end=once('end23')
    cov=once('coverage244')
    pool=[x for x in t.get('pool23',[]) if x.get('complete')==x.get('valid')==1 and
          x.get('rc')==0 and 0<=x.get('largest_B',-1)<=x.get('free_B',-1)<=x.get('pool_B',-1)]
    issues=[]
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
    if any(x.get('seed_ok')!=1 or x.get('min_ok')!=1 for x in t.get('live2312',[])) or any(
           x.get('depth_ok')!=1 for x in t.get('depth2312',[])):issues.append('effective_settings')
    try:
        rows=[k+' '+' '.join(f'{a}={b}' for a,b in x.items())
              for k in ('features24','draft22','commit24','quant22','end23') for x in t.get(k,[])]
        validate_task24(rows)
    except Stop:issues.append('draft_accounting')
    if pool and any(x['free_B']<384*1048576 or x['largest_B']<128*1048576 for x in pool):
        issues.append('reserve')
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
    observed=dict(T1=bool(once('timing2311')),T2=bool(moe),T3=bool(stamped and bank),
                  T4=bool(pool),T5=bool(t.get('boundary') and fresh is not None),
                  T6=bool(verified),T7=bool(wall and actual))
    return dict(issues=issues,observed=observed,fresh=fresh,coverage=cov,wall=wall,bank=bank,moe=moe,
                expert_waits=stamped,actual_ubatches=micro,price=price,shadow=shadow,restores=verified,
                sampled_min_free_B=min((x['free_B'] for x in pool),default=None),
                sampled_largest_floor_B=min((x['largest_B'] for x in pool),default=None),
                cutoffs=t.get('choice2311',[]),observed_peak_rows=wall.get('peak_rows'))

def direct(log,run,task):
    """No QBench marker needed for live Qwen/Link. Require independently known run/task."""
    rows=[(ts,m) for ts,m in _records(log,str(run)) if re.search(r'\btask='+re.escape(str(task))+r'\b',m)]
    validate_task24([x for _,x in rows])
    out=defaultdict(list)
    for at,m in rows:
        name=m.partition(' ')[0]
        d={k:int(v) for k,v in re.findall(r'\b(\w+)=(-?\d+)(?= |$)',m)}
        if name in ('read','disk','boundary'):
            for k,v in re.findall(r'\b(reason|result|src)=([a-zA-Z0-9_]+)(?= |$)',m):d[k]=v
        out[name].append(dict(d,at_ms=at))
    return task_report(out,{},len(out['end23'])==1)
