"""Offline shadow selection over matched measurements. Never writes a profile."""
import argparse,json,statistics,math
from pathlib import Path
KEYS=('--checkpoint-min-step','-ub','--moe-cache-mib','--spec-draft-n-max','PS5LM_APR236',
      'PS5LM_CACHE236','PS5LM_QSA2','PS5LM_PREFILL2','PS5LM_PREFETCH_FINAL','PS5LM_PAIR_FINAL')
CONTEXT=('build','model','task','phase','kv_band','common_band','fresh_band','graph','ssd','cache_state','router','order')
def predict(snapshot,context,pairs,reserve,block,noise):
    requested=snapshot['menu'];base=snapshot['effective24']
    fields=[k for k in KEYS if requested[k]=='auto']
    if not fields:return dict(reason='manual',applied=False)
    if not all(context.get(k) is not None for k in CONTEXT):
        return dict(reason='incomplete_context',forecast=base,applied=False)
    valid={}
    schema=dict(x.split('\t',1) for x in Path(__file__).with_name('schema.tsv').read_text('utf8').splitlines())
    for pair in pairs:
        if pair.get('context')!=context or pair.get('base')!=base:continue
        candidate=pair.get('candidate',{})
        if candidate.keys()!=base.keys() or candidate==base:continue
        if any(candidate[k]!=base[k] and (k not in fields or candidate[k]=='auto' or
                       candidate[k] not in schema[k].split()) for k in base):continue
        key=tuple(sorted(candidate.items()))
        trials=valid.setdefault(key,{})
        a,b=pair['control'],pair['test']
        def ok(r):
            return all(r.get(k) is True for k in ('verified','format','xhigh','same_task','complete','stable')) and \
                all(isinstance(r.get(k),(float,int)) and math.isfinite(r[k]) and r[k]>0 for k in ('wall_ms','free_mib','largest_mib')) and \
                r['free_mib']>=reserve and r['largest_mib']>=block
        name=pair.get('case')
        if not name or not ok(a) or not ok(b):
            trials[None]=False;continue
        changed={k for k in fields if candidate[k]!=base[k]}
        if changed & {'PS5LM_CACHE236','PS5LM_APR236','PS5LM_PREFETCH_FINAL','--moe-cache-mib'} and \
           not (a.get('routes_valid') and b.get('routes_valid') and context['ssd']):continue
        if '--spec-draft-n-max' in changed:
            if candidate['--spec-draft-n-max']!='5' or base['--spec-draft-n-max']!='3':continue
            if any(not r.get('committed') or not r.get('verify_us') or r.get('invalid')!=0 for r in (a,b)):continue
            if b['verify_us']/b['committed']>=a['verify_us']/a['committed']:continue
        cost=b.get('switch_ms')
        if not isinstance(cost,(int,float)) or not math.isfinite(cost) or cost<0:continue
        gain=(a['wall_ms']-b['wall_ms']-cost)/a['wall_ms']
        trials[name]=min(gain,trials.get(name,gain))
    scores=[(statistics.median(v.values()),k,len(v)) for k,v in valid.items()
            if None not in v and len(v)>=2 and min(v.values())>max(0,noise)]
    if not scores:return dict(reason='insufficient_matched_gain',forecast=base,applied=False)
    gain,k,n=max(scores)
    return dict(reason='shadow_only',forecast=dict(k),median_gain=gain,cases=n,applied=False,boundary='next_load')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('evidence',type=Path)
    a=p.parse_args()
    print(json.dumps(predict(**json.loads(a.evidence.read_text('utf8'))),indent=2))
