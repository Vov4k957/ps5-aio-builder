"""Read local QBench records plus app.log. No requests and no execution of answers."""
from pathlib import Path
from collections import defaultdict
import argparse,json,re

def index(lines):
    tasks=defaultdict(lambda:defaultdict(list))
    marks=defaultdict(list)
    for line in lines:
        m=re.search(r'\bPS5V24\.3 run=(\d+) at_ms=(\d+) (\w+) task=(\d+) ',line)
        if not m:continue
        run,at,ev,task=m.groups()
        k=(int(run),int(task))
        fields=dict(re.findall(r'(\w+)=([^\s]+)',line[m.end():]))
        if ev in ('bench2','bench_end2'):
            nonce=fields.pop('marker',None)
            if nonce:marks[nonce].append((k,ev))
        tasks[k][ev].append(dict(at_ms=int(at),**{a:int(b) for a,b in fields.items()
                    if a!='at_ms' and re.fullmatch('-?[0-9]+',b)}))
    return tasks,marks

def one(t,k):
    x=t.get(k,[])
    return x[0] if len(x)==1 else {}

def request(c,idx):
    tasks,marks=idx
    pair=marks.get(c.get('marker'),[])
    if len(pair)!=2 or [x[1] for x in pair]!=['bench2','bench_end2'] or pair[0][0]!=pair[1][0]:
        return {'matched':False}
    key=pair[0][0]
    t=tasks[key]
    start,end=one(t,'bench2'),one(t,'bench_end2')
    timing=one(t,'timing2311')
    valid=bool(start and end and timing and start['at_ms']<=end['at_ms'] and
        c.get('exact') and c.get('xhigh') and not end.get('cancelled',1) and
        end.get('fresh')==c.get('fresh') and end.get('output')==c.get('output'))
    b=one(t,'boundary')
    gap=b['lcp']-c['cache'] if valid and 'lcp' in b and c.get('cache') is not None and b['lcp']>=c['cache'] else None
    depth=[]
    for d in t['commit24']:
        useful=d['committed']
        reliable=valid and not d['invalid'] and useful>0 and useful+d['dropped']==(d['depth']+1)*d['rounds']
        depth.append({**d,'verify_us_per_position':round(d['verify_us']/useful,2) if reliable else None})
    routes=[]
    for r in t['route24']:
        reliable=valid and not r['invalid'] and r['routes']==r['groups']*8*r['rows'] and r['routes']>0
        routes.append({**r,'repeat_pct':round(100*r['repeated']/r['routes'],2) if reliable else None})
    return dict(seq=c.get('seq'),matched=True,valid=valid,run=key[0],task=key[1],timing=timing,
        boundary=b,unreused_common=gap,depth=depth,routes=routes,features=one(t,'features24'),
        path=one(t,'choice2311'),state=one(t,'state2310'),tokens=one(t,'tokens22'),
        depth_live=one(t,'depth2312'),menu=one(t,'live2312'),pool=t['pool23'],phases=t['span'],apr=t['apr'],attention=t['qsa2310'],head=one(t,'head2310'),
        layout=t['layout23'],prefix_plan=t['plan'],volumes=t['buffers'])

def report(root,lines,checks=None):
    idx=index(lines)
    reads=lambda p:json.loads(p.read_text('utf8'))
    f=root/'attempts24.json'
    summary=reads(f) if f.exists() else {'attempts':[reads(root/'chat.json')],'gap':None}
    result=[]
    origin=summary['attempts'][0]['start']
    first=None
    for j,item in enumerate(summary['attempts'],1):
        a=reads((root if j==1 else root/('attempt-'+str(j)))/'chat.json')
        if a['id']!=item['id'] or a['start']!=item['start'] or a['benchmark']!=item['benchmark']:raise ValueError('mixed task records')
        calls=[request(x,idx) for x in a['calls']]
        valid=bool(calls) and all(x.get('valid') for x in calls) and len({(x['run'],x['task']) for x in calls})==len(calls)
        check=(checks or {}).get(str(j),{})
        if check and (check.get('id')!=a['id'] or check.get('end')!=a.get('end')):raise ValueError('wrong verdict')
        ok=check.get('correct') is True and a['stage']=='completed' and a.get('format') is not False
        if ok and isinstance(check.get('checked_at_ms'),int) and check['checked_at_ms']>=a['end']:
            total=check['checked_at_ms']-origin
            first=total if first is None else min(first,total)
        result.append(dict(attempt=j,stage=a['stage'],format=a.get('format'),self_check=check.get('self_check'),
            correct=check.get('correct'),elapsed_ms=a['elapsed_ms'],complete_metrics=valid,
            tool_calls=a.get('toolCalls'),tool_errors=a.get('toolErrors'),retries=a.get('retryEvents'),
            transport_errors=a.get('streamErrors'),visible_chars=item.get('visible_chars'),
            observations=[e for e in a.get('diagnostics',[]) if e.get('ev') in
                          ('prefix20','prefix24','plan24','progress24','loop_guard2311','loop_finish2311','choose233')],
            calls=calls))
    return dict(attempts=result,gap=summary.get('gap'),active_ms=summary.get('active_ms'),
        wall_ms=summary.get('wall_ms'),idle_ms=summary.get('idle_ms'),first_checked_ms=first,
        mixed_runs=len({c['run'] for a in result for c in a['calls'] if c['matched']})>1)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path);p.add_argument('log',type=Path);p.add_argument('--checks',type=Path)
    a=p.parse_args()
    with a.log.open(encoding='utf8',errors='replace') as f:
        print(json.dumps(report(a.folder,f,json.loads(a.checks.read_text('utf8')) if a.checks else None),indent=2))
