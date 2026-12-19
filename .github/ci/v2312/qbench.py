"""Offline Q10 / QP audit. Pass a QBench report directory and app.log.
Keep the original format verdict. Never run an answer or emit its text.
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

def layout(answer):
    rows=answer.strip().splitlines()
    numbers=(1,3,5,7,9,12,14,16,18,20)
    def block(start):
        return all(rows[start+i].strip().startswith(f'{n}.') for i,n in enumerate(numbers))
    offsets=[i for i in range(len(rows)-9) if block(i)]
    if len(offsets)!=1:return dict(lines=len(rows),numbering='ambiguous_or_incomplete')
    i=offsets[0]
    return dict(lines=len(rows),prefix_lines=i,suffix_lines=len(rows)-i-10,
                blank_prefix=sum(not s.strip() for s in rows[:i]),numbering='in_order')

def audit(meta,answer,lines):
    calls=meta['calls']
    if (meta['version'] not in ('1.4','1.5') or meta['benchmark'] not in ('Q10','QPerf') or
        not calls or meta['requests']!=len(calls) or not meta['exact'] or not meta['completed'] or
        meta['stage']!='completed' or meta['truncated']):
        raise ValueError('expected complete QBench chat with exact counts')
    markers={c['marker'] for c in calls}
    if len(markers)!=len(calls) or not all(re.fullmatch('[a-f0-9]{16}',x) for x in markers):
        raise ValueError('duplicate or malformed markers')
    events=defaultdict(lambda:defaultdict(list))
    ids={}
    for line in lines:
        e=re.search(r'\bPS5V23\.(11|12|13|14|15|16) run=(\d+) at_ms=\d+ (\w+) task=(\d+) ',line)
        if not e:continue
        v,run,name,task=e.groups()
        if name not in ('bench_end2','timing2311','tokens22','end23','exit2311','choice2311','live2312','depth2312'):continue
        key=(v,run,int(task))
        args=dict(re.findall(r'(\w+)=([^\s]+)',line[e.end():]))
        marker=args.pop('marker',None)
        if name=='bench_end2' and marker in markers:
            if marker in ids:raise ValueError('duplicate app.log marker')
            ids[marker]=key
        events[key][name].append({k:int(x) for k,x in args.items() if re.fullmatch('-?[0-9]+',x)})
    if set(ids)!=markers or len(set(ids.values()))!=len(calls) or len({k[:2] for k in ids.values()})!=1:
        raise ValueError('missing markers, duplicate task or mixed launches')
    result=[]
    for c in calls:
        v,run,task=key=ids[c['marker']]
        t=events[key]
        def one(name):
            if len(t[name])!=1:raise ValueError(f'{task} ambiguous {name}')
            return t[name][0]
        end=one('bench_end2')
        timing=one('timing2311')
        tokens=one('tokens22')
        z=one('end23')
        if (not c['exact'] or not c['xhigh'] or end['cancelled'] or z['cancelled'] or not z['complete'] or
            end['fresh']!=c['fresh'] or end['output']!=c['output'] or
            tokens['thinking']+tokens['other']+tokens['markers']!=c['output']):
            raise ValueError(f'{task} incomplete or inconsistent request')
        row=dict(task=task,total_us=timing['total_us'],first_us=timing['first_us'],
                 thinking=tokens['thinking'],generated=c['output'],opened=tokens['open'],
                 valid=tokens['valid'],priced_pairs=0)
        # exit snapshots are cumulative. A selection is not a completed section.
        if t['exit2311']:
            end_exit=t['exit2311'][-1]
            row.update({k:end_exit[k] for k in ('observed','unavailable','picked','closed','forced')})
        if len(t['choice2311'])==1:
            cost=one('choice2311')
            if (not cost['attempt'] and cost['priced'] and cost['past']==c['cache'] and
                (v=='11' or cost.get('input')==c['cache']+c['fresh']) and timing['first_us']):
                row['priced_pairs']=1
                row['forecast_error_us']=timing['route_us']+timing['prefill_us']-cost['predicted_us']
                if cost.get('full_est_us',-1)>=0:row['full_prefill_estimate_us']=cost['full_est_us']
        if t['live2312']:
            live=one('live2312')
            row['menu']={k:live[k] for k in ('rev','seed_ok','min_ok')}
            if t['depth2312']:
                d=one('depth2312')
                if d['rev']!=live['rev']:raise ValueError('mixed menu revisions')
                row['menu']['depth_ok']=d['depth_ok']
        result.append(row)
    report=dict(version='23.'+v,run=run,qbench=meta['version'],requests=result,
                elapsed_ms=meta['elapsed_ms'],original_format=meta['format'],
                thinking=sum(r['thinking'] for r in result),priced_pairs=sum(r['priced_pairs'] for r in result),
                slowest=max(result,key=lambda r:r['total_us'])['task'])
    if meta['benchmark']=='Q10':report['layout']=layout(answer)
    return report

if __name__=='__main__':
    root=Path(sys.argv[1])
    meta=json.loads((root/'chat.json').read_text(encoding='utf-8-sig'))
    answer=(root/'answer.txt').read_text(encoding='utf-8-sig') if meta['benchmark']=='Q10' else ''
    with Path(sys.argv[2]).open(encoding='utf-8',errors='replace') as f:
        print(json.dumps(audit(meta,answer,f),indent=2))
