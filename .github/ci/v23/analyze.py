"""Offline v23.1 through v23.16, including both v23.final variants. Input is quant-v22.tsv plus optional app.log from the same run.
Only committed, single-slot requests have a Z row. The older moment file and
uncommitted calibration rows cannot establish completeness and are not pooled.
"""
from pathlib import Path
import sys, re, json
fields="""calls rows wall_us split_a split_b plain zero_miss plans hot partial cold
logical_ranges read_B read_finish_us copy_us sync_wait_us pf_wait_us drain_us pf_hits
pf_misses submitted_B predicted_B pending_bank_waits evicted_unused_ranges evicted_unused_B
sync_ranges pf_ranges dispatches host_submit_us ready_events gap_to_submit_us
sampled_dispatches sampled_submit_us vk_recorded vk_used vk_aborted sparse_choices
dense_choices draft_heads draft_head_rows min_rows max_rows""".split()
layer="""calls routes hit miss evicted bytes io_us cpu plan_us predicted matched actual predict_us""".split()
phase=['other','prefill','decode','verify','draft']
shape=['unresolved','1-8','9-31','32-64','65+']

def parse(src):
    head=next(src).split()
    if len(head)!=2 or head[0]!='PS5LM22':raise ValueError('unexpected stream')
    result=dict(run=int(head[1]),tasks={},discarded=[],groups={},cancelled=[],menu={})
    pending={};seen=set();profiles=set();epochs=set()
    for line in src:
        if not line.endswith('\n'):break
        row=line.rstrip('\n').split('\t')
        typ=row[0]
        if typ=='G':
            result['groups'][row[1]]=int(row[2]);continue
        if typ=='M' and len(row)==3 and not row[1].isdecimal():
            if row[1] in result['menu']:raise ValueError('duplicate option')
            result['menu'][row[1]]=row[2]
            continue
        if typ in ('M','U2'):
            if len(row)!=27 or not all(x.isdecimal() for x in row[1:]):raise ValueError('microbatch schema')
        if typ not in ('M','U2','B','R','L','E','Z','T'):continue
        task=int(row[1])
        if task in seen:raise ValueError('reused task ID')
        pending.setdefault(task,[]).append(row)
        if typ!='Z':continue
        seen.add(task)
        try:
            epoch,sample,shadow=map(int,row[2:])
            if epoch in epochs or epoch<=0:raise ValueError('epoch')
            epochs.add(epoch)
            trace={};hist={};chunks={};executed={};meta=None;request=None
            for r in pending.pop(task):
                if r[0]=='T':
                    if meta or len(r)!=6 or not int(r[2]) or int(r[4])!=sample:raise ValueError('profile')
                    meta=r
                if r[0]=='R':
                    if request or len(r)!=16:raise ValueError('request')
                    request=r
                if r[0] in ('M','U2'):
                    e,p,k=map(int,r[2:5])
                    if e!=epoch or not 1<=p<=4 or not 0<=k<=4:raise ValueError('execution epoch')
                    key=phase[p]+':'+shape[k]
                    if key in executed:raise ValueError('duplicate execution')
                    v=list(map(int,r[5:]))
                    sizes={shape[j]:dict(zip(('calls','tokens','experts'),v[3*j:3*j+3])) for j in range(5)}
                    executed[key]=dict(buckets=sizes,**dict(zip(('ready','pending','pairs','tails','rejected','measure_us','probe_us'),v[15:])))
                if r[0]=='B':
                    e,p,k=map(int,r[2:5]);v=list(map(int,r[5:]))
                    if e!=epoch or not 1<=p<=4 or not 0<=k<=4 or len(v)!=len(fields):raise ValueError('batch')
                    key=phase[p]+':'+shape[k];b=dict(zip(fields,v))
                    if key in trace or min(v)<0 or b['plans']!=b['hot']+b['partial']+b['cold'] or b['split_a']!=b['split_b']:
                        raise ValueError('inconsistent phases')
                    trace[key]=b
                if r[0] in ('L','E'):
                    p,l=map(int,r[2:4]);key=(p,l)
                    if not 1<=p<=4 or not 0<=l<64:raise ValueError('unassigned layer')
                    if r[0]=='L':
                        if key in hist or len(r)!=18:raise ValueError('layer')
                        hist[key]=dict(zip(layer,map(int,r[5:])))
                    else:
                        offset=int(r[4]);chunk=chunks.setdefault(key,{})
                        if len(r)!=37 or offset in chunk or offset not in range(0,256,32):raise ValueError('expert')
                        chunk[offset]=list(map(int,r[5:]))
            if not meta or not request or meta[3]!=request[2] or set(hist)!=set(chunks):raise ValueError('missing metadata')
            layers=[]
            for (p,l),h in sorted(hist.items()):
                c=chunks[p,l]
                freq=[x for j in sorted(c) for x in c[j]]
                if len(freq)!=256 or min(freq)<0 or sum(freq)!=h['routes']:raise ValueError('incomplete expert histogram')
                layers.append(dict(phase=phase[p],layer=l,group=result['groups'].get(str(l)),freq=freq,**h))
            if executed and executed.keys()!=trace.keys():raise ValueError('incomplete execution')
            profiles.add((meta[2],sample,shadow))
            result['tasks'][task]=dict(epoch=epoch,role=int(meta[3]),cached=int(request[4]),evaluated=int(request[5]),
                generated=int(request[6]),thinking=int(request[7]),total_us=int(request[10]),batches=trace,layers=layers,execution=executed)
        except (ValueError,IndexError):
            result['discarded'].append(task)
    result['discarded']+=sorted(pending)
    if len(profiles)!=1:raise ValueError('no complete data or mixed profiles')
    fp,sample,shadow=next(iter(profiles))
    result.update(fingerprint=fp,sample=bool(sample),shadow=bool(shadow))
    return result

def logs(data,path):
    latest={};versions=set()
    for line in path.open(errors='replace'):
        match=re.search(r'\bPS5V23\.([^\s]+) run=',line)
        if not match:continue
        nums=dict(re.findall(r'(\w+)=(-?\d+)',line))
        if int(nums.get('run',0))!=data['run']:continue
        task=int(nums.get('task',-1));fields={k:int(v) for k,v in nums.items() if k not in ('task','run')}
        version=match.group(1)
        if version not in ('1','2','3','6','10','11','12','13','14','15','16','final','final-v2'):raise ValueError('unrecognized log version')
        versions.add(version)
        if ' end23 ' in line and fields.get('cancelled')==1:
            data['cancelled'].append(dict(task=task,epoch=fields.get('epoch')))
        if ' pool23 ' in line and fields.get('complete') and 'sampled_peak_B' in fields:
            data['sampled_peak_B']=max(data.get('sampled_peak_B',0),fields['sampled_peak_B'])
        if task not in data['tasks']:continue
        item=data['tasks'][task]
        event=re.search(r'at_ms=\d+ (\w+) ',line)
        if not event:continue
        event=event[1]
        if event=='end23' and fields.get('epoch')==item['epoch']:
            if task in latest:raise ValueError('duplicate end')
            latest[task]=0 if fields.get('cancelled') else fields.get('complete')
        if event in ('span','storage','sampling','tokens22','reason23','reasoning_end','begin23','end23','draft22','request_end','exit2311','timing2311','choice2311','price2311','rank232','live2312','depth2312','isolate2311','vk22','pool23','layout23'):
            tag=re.search(r'phase=(\w+)',line)
            if tag:fields['phase']=tag[1]
            item.setdefault('events',{}).setdefault(event,[]).append(fields)
    if len(versions)!=1:raise ValueError('missing or mixed versions')
    data['version']=versions.pop()
    for task in list(data['tasks']):
        row=data['tasks'][task]
        if (data['version'].startswith('final') or data['version'] in ('11','12','13','14','15','16')) and row['execution'].keys()!=row['batches'].keys():
            latest[task]=0
        events=row.get('events',{})
        route=events.get('timing2311',[])
        chosen=events.get('choice2311',[])
        if len(route)==1 and route[0].get('first_us',0):
            r=route[0]
            row['first_us']=r['first_us']
            row['route_prefill_us']=r['route_us']+r['prefill_us']
            if len(chosen)==1 and not chosen[-1].get('attempt') and chosen[-1].get('priced') and chosen[-1].get('past')==row['cached'] and (
                    data['version'] not in ('12','13','14','15','16') or chosen[-1].get('input')==row['cached']+row['evaluated']):
                # No queue or request preparation in the estimate. Writer waits
                # are included in these stages, not added again.
                row['kv_forecast_error_us']=r['route_us']+r['prefill_us']-chosen[-1]['predicted_us']
                cold=chosen[-1].get('full_est_us',-1)
                if cold>=0:
                    row['full_prefill_estimate_us']=cold
                    row['estimated_saving_us']=cold-chosen[-1]['predicted_us']
        actual=events.get('live2312',[])
        depth=events.get('depth2312',[])
        if len(actual)==1:
            live=actual[0]
            row['menu_observed']={key:live.get(key,-1) for key in ('rev','seed_ok','min_ok')}
            row['menu_observed']['depth_ok']=depth[0]['depth_ok'] if len(depth)==1 and depth[0].get('rev')==live.get('rev') else -1
        if latest.get(task)!=1:
            del data['tasks'][task];data['discarded'].append(task)
    if not data['tasks']:raise ValueError('no matching complete request in app.log')
    errors=[r['kv_forecast_error_us'] for r in data['tasks'].values() if 'kv_forecast_error_us' in r]
    if errors:
        data['forecast']=dict(pairs=len(errors),under=sum(e>0 for e in errors),
                              mean_absolute_us=round(sum(map(abs,errors))/len(errors)))
    data['longest_thinking_task']=max(data['tasks'],key=lambda k:data['tasks'][k]['thinking'])

def test(path):
    lines=path.read_text().splitlines(True)
    report=parse(iter(lines))
    assert set(report['tasks'])=={2,3} and report['tasks'][2]['layers'][0]['calls']==2
    assert report['tasks'][2]['batches']['prefill:65+']['logical_ranges']==2
    assert parse(iter(lines[:-1]))['discarded']==[3]
    missing=next(x for x in lines if x.startswith("E\t2\t"))
    assert parse(iter(x for x in lines if x!=missing))['discarded']==[2]
    assert parse(iter(lines+[missing.replace('E\t2\t','E\t9\t')]))['discarded']==[9]

if __name__=='__main__':
    if sys.argv[1]=='selftest':test(Path(sys.argv[2]))
    else:
        directory=Path(sys.argv[1])
        with (directory/'quant-v22.tsv').open() as f:report=parse(f)
        if (directory/'app.log').exists():logs(report,directory/'app.log')
        print(json.dumps(report))
