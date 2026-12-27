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
    backend=single('sampling').get('backend')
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
    # request_end includes joins before reads and replacements. Per-point
    # writer_wait rows are attribution only, including across task boundaries.
    joined=end.get('wait_us')
    if type(joined) is not int or joined<0:joined=None
    waits=t.get('writer_wait',[])
    traced=sum(x['wait_us'] for x in waits if type(x.get('wait_us')) is int and x['wait_us']>=0)
    residual=joined-traced if joined is not None and joined>=traced else None
    # End-to-end interval after first token, including finalization.
    return dict(consistent=valid and aligned,input=inp,cached=cached,fresh=fresh,output=out,
                backend_selected=bool(backend) if backend in (0,1) else None,
                dflash_sampling=single('sample244') or None,
                writer_wait_us=joined,writer_traced_us=traced,writer_unattributed_us=residual,
                coalesced=t.get('coalesce244',[]),read_overlaps=sum(x.get('overlap')==1 for x in waits),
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

def history_report(t,counts,used,src,manifest):
    """Keep actual use separate from a planned split or a superseded load."""
    events=t.get('history244',[])
    if len(events)!=1:return None
    row=events[0]
    fields=('common','ready','used','replay','fork','edge')
    limit=counts.get('input')
    if (type(limit) is not int or limit<=0 or
        any(type(row.get(k)) is not int or not 0<=row[k]<=limit for k in fields) or
        row['used']!=used or row['replay']!=max(0,row['common']-used) or
        max(row['ready'],row['used'],row['fork'],row['edge'])>=limit):
        return None
    out={k:row[k] for k in fields}
    out['branch']=None
    branches=t.get('branch244',[])
    if len(branches)==1 and src=='snapshot' and manifest is not None:
        b=branches[0]
        keys=('saved','common','restored','manifest','restore_us')
        if (all(type(b.get(k)) is int for k in keys) and
            0<used==b['restored']==row['ready']<=b['common']<=min(b['saved'],limit) and
            b['manifest']==int(manifest) and b['restore_us']>=0):
            out['branch']={k:b[k] for k in keys}
    return out

def cache_report(t,counts):
    """I/O, verification and final reuse are separate observations."""
    reads=t.get('read',[])
    verified=[r for r in reads if r.get('verified')==1]
    checked=[r for r in t.get('restore',[]) if r.get('ok')==1]
    events=t.get('cache244',[])
    final=events[0] if len(events)==1 else {}
    used=final.get('used')
    src=final.get('src')
    consistent=(counts['consistent'] and type(used) is int and used==counts['cached'] and
                (src=='recompute' if not used else src in
                 ('live','snapshot','system','disk_rewind','memory_point','checkpoint')))
    n=final.get('boundary')
    point=any(r.get('n')==n and r.get('source_task')==final.get('source_task') for r in verified)
    system=any(r.get('n')==n for r in checked)
    applied=bool(consistent and used and type(n) is int and 0<used<=n and
                 ((src=='system' and system) or (src=='checkpoint' and point)))
    failures=[x for x in t.get('publish',[]) if x.get('ok')==0]
    failed_prefix=sum(x.get('save')=='failed' for x in t.get('prefix',[]))
    plan=t.get('prefix244',[])
    # A successful disk lookup can be superseded by a rewind or a fallback.
    # Attribute only a final, reconciled snapshot to the startup manifest.
    picks=t.get('snapshot244',[])
    origin=picks[0].get('manifest') if len(picks)==1 else None
    manifest=bool(origin) if consistent and src=='snapshot' and origin in (0,1) else None
    return dict(plan=plan,warm=final.get('warm'),candidate=final.get('candidate'),
                history=history_report(t,counts,used,src,manifest) if consistent else None,
                snapshot_from_manifest=manifest,preflight=t.get('sys_preflight244',[]),
                prefix_writes=t.get('prefix',[]),system_attempts=t.get('restore',[]),
                attempts=len(reads),verified=len(verified),system_verified=len(checked),
                applied_verified=applied,source=src if consistent else None,
                used=used if consistent else None,reason=final.get('reason') if consistent else None,
                boundary=n if consistent else None,publication_failures=len(failures),
                prefix_failures=failed_prefix,storage_errors=bool(failures or failed_prefix or
                any(r.get('verified')==0 for r in reads) or any(r.get('ok')==0 for r in t.get('restore',[]))))

def writer_report(rows,task):
    """Attribute waits to the write they blocked on, even across requests.
    Preserve ambiguous and pending records rather than treating them as zero.
    """
    points=defaultdict(list)
    writes=defaultdict(list)
    waits=defaultdict(list)
    reuse=defaultdict(list)
    idle=[]
    for at,msg in rows:
        kind=msg.partition(' ')[0]
        if kind not in ('capture','publish','writer_wait','cache244','idle_failed','idle_saved','idle_recovered','idle_manifest'):continue
        f=trace_fields(kind,msg)
        if kind.startswith('idle_'):
            idle.append(dict(event=kind,at_ms=at,**f))
        elif kind=='writer_wait' and f.get('source_task')==task:
            waits[f.get('source_n')].append(f)
        elif kind=='cache244' and f.get('src')=='checkpoint' and f.get('source_task')==task:
            reuse[f.get('boundary')].append(f)
        elif f.get('task')==task:
            if kind=='capture':points[f.get('n')].append(f)
            if kind=='publish':writes[f.get('n')].append(f)
    out=[]
    for n in dict.fromkeys([*points,*writes,*waits,*reuse]):
        captures=points[n]
        publications=writes[n]
        unambiguous=len(captures)==len(publications)==1 and type(n) is int
        cap=captures[0] if len(captures)==1 else {}
        published=publications[0] if len(publications)==1 else {}
        out.append(dict(n=n,role=cap.get('role'),optional=cap.get('optional'),
                        capture_us=cap.get('us'),publish_us=published.get('us'),
                        expected_B=published.get('bytes'),ok=published.get('ok'),
                        reason=published.get('reason'),matched=unambiguous,
                        waits_us=[x.get('wait_us') for x in waits[n]],
                        later_tokens=[x.get('used') for x in reuse[n]] if unambiguous else None))
    return dict(points=out,run_idle=idle)

def trace_fields(name,m):
    d={k:int(v) for k,v in re.findall(r'\b(\w+)=(-?\d+)(?= |$)',m)}
    if name=='sys_preflight244':
        skipped=re.search(r'\bskip=(limit|unknown)(?= |$)',m)
        if skipped:d['skip']=skipped[1]
    if name in ('reads244','traffic244'):
        source=re.search(r'\bsource=(moe|ple|other)(?= |$)',m)
        if source:d['source']=source[1]
    if name in ('read','disk','boundary','moe','prefix','publish','cache244','restore','capture','idle_failed','writer_wait','coalesce244'):
        for k,v in re.findall(r'\b(reason|result|src|phase|save|role|warm)=([a-zA-Z_][a-zA-Z0-9_-]*)(?= |$)',m):d[k]=v
    return d

def expert_tail(t):
    """Keep synchronous stalls, split fence bounds and missing coverage distinct."""
    def keyed(name,fields):
        found={}
        for r in t.get(name,[]):
            key=r.get('phase'),r.get('split')
            if (key in found or key[0] not in (1,2,3,4) or key[1] not in (0,1)
                    or any(type(r.get(k)) is not int or r[k]<0 for k in fields.split())):
                raise ValueError('bad readiness frame')
            found[key]=r
        return found
    ready=keyed('last244','layers partial hot need ready need_B ready_B')
    gaps=keyed('gap244','measured unknown failed covered lo_us hi_us peak_hi_us span_us')
    mix=keyed('partial244','measured lo_us hi_us')
    if ready.keys()!=gaps.keys() or mix.keys()!={k for k,r in ready.items() if r['partial']}:
        raise ValueError('missing readiness frame')
    rows=[]
    for (phase,split),r in sorted(ready.items()):
        g=gaps[phase,split]
        m=mix.get((phase,split),dict(measured=0,lo_us=0,hi_us=0))
        count=g['measured']
        if (not r['layers'] or not r['need'] or not r['need_B'] or
                r['ready']>r['need'] or r['ready_B']>r['need_B'] or
                r['hot']+r['partial']>r['layers'] or
                r['hot']+count+g['unknown']+g['failed']!=r['layers'] or
                not g['covered']<=count or not g['lo_us']<=g['hi_us']<=g['span_us'] or
                g['peak_hi_us']>g['hi_us'] or (not count and g['span_us']) or
                (not split and (g['lo_us']!=g['hi_us'] or g['unknown'])) or
                m['measured']>min(count,r['partial']) or
                not m['lo_us']<=m['hi_us']<=g['hi_us'] or m['lo_us']>g['lo_us'] or
                (not m['measured'] and m['hi_us'])):
            raise ValueError('inconsistent readiness counters')
        rows.append(dict(phase=phase,split=bool(split),layers=r['layers'],hot=r['hot'],
                         ready_fraction=r['ready']/r['need'],ready_bytes_fraction=r['ready_B']/r['need_B'],
                         measured=count,unknown=g['unknown'],failed=g['failed'],covered=g['covered'],
                         mean_us=[g[k]/count for k in ('lo_us','hi_us')] if count else None,
                         bounds_us=[g['lo_us'],g['hi_us']] if count else None,
                         peak_upper_us=g['peak_hi_us'] if count else None,
                         partial=r['partial'],partial_measured=m['measured'],
                         partial_bounds_us=[m['lo_us'],m['hi_us']] if m['measured'] else None))
    return rows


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
    storage=cache_report(t,counts)
    end=once('end23')
    cov=once('coverage244')
    pool=[x for x in t.get('pool23',[]) if x.get('complete')==x.get('valid')==1 and
          x.get('rc')==0 and 0<=x.get('largest_B',-1)<=x.get('free_B',-1)<=x.get('pool_B',-1)]
    issues=[]
    if len(t.get('sample244',[]))>1:issues.append('sampling_ambiguous')
    if any(x.get('mismatch',0)>0 for x in t.get('sample244',[])):issues.append('sampling_mismatch')
    try:
        readiness=expert_tail(t)
        if any(row['failed'] for row in readiness):issues.append('expert_copy_incomplete')
    except ValueError:
        readiness=[]
        issues.append('expert_tail_inconsistent')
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
                  T6=storage["applied_verified"] and not storage["storage_errors"],T7=bool(wall and actual))
    partial=dict(T2=bool(legacy) and not observed['T2'],
                 T7=counts['timed'] and not observed['T7'])
    return dict(issues=issues,observed=observed,partial=partial,usable=ok,counts=counts,boundaries=bounds,
                legacy_moe=legacy,apr_intervals=t.get('apr',[]),routes=t.get('route24',[]),
                fresh=fresh,spine=sp,coverage=cov,wall=wall,bank=bank,moe=moe,
                expert_readiness=readiness,apr_reads=t.get('reads244',[]),apr_traffic=t.get('traffic244',[]),
                expert_waits=stamped,actual_ubatches=micro,price=price,shadow=shadow,restores=t.get('read',[]),cache=storage,
                sampled_min_free_B=min((x['free_B'] for x in pool),default=None),
                sampled_largest_floor_B=min((x['largest_B'] for x in pool),default=None),
                cutoffs=t.get('choice2311',[]),observed_peak_rows=wall.get('peak_rows'))

def direct(log,run,task):
    """No QBench marker needed for live Qwen/Link. Require independently known run/task."""
    require(re.fullmatch('[0-9]{1,20}',str(task)),'invalid task')
    run_rows=list(_records(log,str(run)))
    rows=[(ts,m) for ts,m in run_rows if m.partition(' ')[2].split(' ',1)[0]=='task='+str(task)]
    validate_task24([x for _,x in rows])
    out=defaultdict(list)
    for at,m in rows:
        name=m.partition(' ')[0]
        out[name].append(dict(trace_fields(name,m),at_ms=at))
    report=task_report(out,{},len(out['end23'])==1)
    report['writer']=writer_report(run_rows,int(task))
    return report
