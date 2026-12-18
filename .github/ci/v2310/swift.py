"""Offline reader for one PS5LM22 run. Never opens GGUFs or changes precision."""
import json, math, sys
from pathlib import Path
from collections import defaultdict
MiB=1<<20

def nextn():
    plan={'nextn.eh_proj':(4096,2048),'nextn.enorm':(2048,),'nextn.hnorm':(8192,),
          'nextn.hc_head_down':(8192,256),'nextn.hc_head_up':(256,8192),'nextn.hc_head_norm':(8192,),
          'attn_q':(2048,8192),'attn_k':(2048,512),'attn_v':(2048,512),'attn_output':(4096,2048),
          'ffn_gate_inp':(2048,256),'ffn_gate_inp_shexp':(2048,)}
    for name in ('attn','ffn'):
        plan.update({'hc_'+name+'_down_inject':(8192,260),'hc_'+name+'_norm':(8192,),
                     'hc_'+name+'_up':(256,8192)})
    for name in ('q','k'):
        plan['attn_'+name+'_norm']=(256,)
        plan['indexer.'+name+'_norm']=(128,)
        plan['indexer.'+name+'_proj']=(2048,128 if name=='k' else 512)
    for name in ('gate','up','down'):
        shape=(512,2048) if name=='down' else (2048,512)
        plan['ffn_'+name+'_exps']=shape+(256,)
        plan['ffn_'+name+'_shexp']=shape
    return {'blk.40.'+k+'.weight':v+(1,)*(4-len(v)) for k,v in plan.items()}

def size(strides,n,align):
    # CPU share=0, one extra scratch slot per projection
    return sum(((s*(n+1)+align-1)//align)*align for s in strides)

def layout(groups,alignment=256,shift=False):
    total=sum(layers*sum(strides) for layers,strides in groups)
    result=[]
    for i,(layers,strides) in enumerate(groups):
        cap=7680*MiB*layers*sum(strides)//total
        if shift:
            if [g[0] for g in groups]!=[24,8,8]:raise ValueError('unexpected partition')
            cap+=(i-1)*96*MiB
        n=min(layers*256,cap//sum(strides)-1)
        while n>0 and size(strides,n,alignment)>cap:n-=1
        if n<256:raise ValueError('cannot hold a full layer')
        # Conservative independent reads, unknown new offsets, 4 KiB APR ranges.
        apr=[((s+4095+4095)//4096)*4096 for s in strides]
        result.append(dict(slots=n,allocated=size(strides,n,alignment),stride=list(strides),
                           bank_per_projection=[9*MiB//s for s in apr],bank_complete=9*MiB//sum(apr)))
    return result

def analyze(text,shift=False):
    rows=defaultdict(list)
    for line in text.splitlines():
        key,*values=line.split('\t')
        if key=='U2' or (key=='M' and values and values[0].isdecimal()):
            if len(values)!=26 or not all(x.isdecimal() for x in values):raise ValueError('microbatch schema')
            continue
        if key=='M' and len(values)!=2:raise ValueError('menu schema')
        rows[key].append(values)
    if len(rows['PS5LM22'])!=1 or len(rows['P'])!=1:raise ValueError('need one complete boot')
    p=rows['P'][0]
    if p[1]!='98304' or p[-1]!='1':raise ValueError('missing identity or context')
    # W records may include tensors from the draft under the same names.
    # Never guess from row order. Only read the projections we can attribute.
    wanted=set(nextn())|{'per_layer_token_embd.weight'}|{r[3] for r in rows['G']}
    tensors=[r for r in rows['W'] if r[2] in wanted]
    w={r[2]:(r[3].lower(),tuple(map(int,r[4:8])),int(r[8])) for r in tensors}
    if len(w)!=len(tensors):raise ValueError('ambiguous tensor')
    need=nextn()
    absent=sorted(k for k in need if k not in w or w[k][1]!=need[k] or w[k][2]<=0)
    active={r[0] for r in rows['D']}
    types={k:w[k][0] for k in need if k in w}
    by_layer=defaultdict(dict)
    for layer,g,index,k,fmt,s,n in rows['G']:
        f,shape,b=w[k]
        if f!=fmt.lower() or shape[2:]!=(256,1) or b!=int(s)*256 or math.prod(shape[:2])!=1048576:
            raise ValueError('projection mismatch '+k)
        row=by_layer[int(layer)]
        if int(index) in row:raise ValueError('duplicate projection')
        row[int(index)]=(int(g),f,int(s),int(n))
    if set(by_layer)!=set(range(40)):raise ValueError('need 40 base layers')
    signature={};count=defaultdict(int)
    for layer in by_layer.values():
        if set(layer)!={0,1,2}:raise ValueError('missing projection')
        r=tuple(layer[i] for i in range(3))
        g=r[0][0]
        if len({(v[0],v[3]) for v in r})!=1 or signature.setdefault(g,r)!=r:
            raise ValueError('mixed group')
        count[g]+=1
    base=[(count[i],[v[2] for v in signature[i]]) for i in range(len(signature))]
    original=layout(base,shift=shift)
    if [g['slots'] for g in original]!=[signature[i][0][3] for i in range(len(base))]:
        raise ValueError('slot mismatch: check alignment, CPU share, budget and split')
    what_if={}
    for i,group in signature.items():
        if not any(v[1]=='iq2_s' for v in group):continue
        for q,b in [('q3_K',110),('q4_K',144)]:
            changed=base.copy()
            changed[i]=(count[i],[4096*b if v[1]=='iq2_s' else v[2] for v in group])
            what_if[str(i)+'/'+q]=layout(changed,shift=shift)
    # Only completed tasks with matching identities are usable.
    complete={r[0] for r in rows['Z']}&{r[0] for r in rows['T'] if r[1]==p[0]}
    jobs=[r for r in rows['R'] if r[0] in complete and r[1]=='1' and int(r[5])>0]
    out=sum(int(r[5]) for r in jobs)
    return dict(identity=p[0],flags=p[1:],menu=sorted(rows['M']),ple=w.get('per_layer_token_embd.weight'),
                nextn_missing_or_shape=absent,nextn_types=types,nextn_loaded=len(active&need.keys()),
                nextn_bytes=sum(w[k][2] for k in need if k in w),mtp_admitted=False,
                blockers=['paired MTP loader and continuation unverified','peak UMA unverified'],
                calibrated_tasks=sum(r[0] in complete and r[2]=='1' for r in rows['Z']),
                precision_change=False,formats=[[t[1] for t in signature[i]] for i in range(len(base))],
                groups=original,scenarios=what_if,tasks=len(jobs),output=out,
                slot_us_per_token=sum(int(r[9]) for r in jobs)/out if out else None)

def compare(a,b,ma,mb):
    # A matching PLE shape alone is insufficient. Require independent metadata.
    required='build client ple_sha256 prompts_sha256 tools_sha256 sampling seed limits draft XHigh moe_mib'.split()
    if any(ma.get(k) in ('',None) or ma[k]!=mb.get(k) for k in required):raise ValueError('unpaired controls')
    if ma['XHigh']!=True or ma['moe_mib']!=7680 or not a['ple'] or not a['tasks'] or not b['tasks']:
        raise ValueError('missing controls')
    if a['identity']==b['identity'] or any(a[k]!=b[k] for k in ('ple','flags','menu')):
        raise ValueError('identity or settings')
    if {ma.get('model'),mb.get('model')}!={'IQ2_S','Q2_K_XL'}:raise ValueError('Swift model labels')
    for x,m in ((a,ma),(b,mb)):
        if str(m.get('identity'))!=x['identity']:raise ValueError('profile identity')
    return {m['model']:{k:x[k] for k in ('identity','formats','tasks','output','slot_us_per_token','groups')}
            for x,m in ((a,ma),(b,mb))}

if __name__=='__main__':
    args=sys.argv[1:]
    if args==['--test']:
        g=[(24,[335872,335872,401408]),(8,[335872,335872,450560]),(8,[401408,401408,450560])]
        assert [x['slots'] for x in layout(g)]==[4316,1438,1438]
        assert sum(x['allocated'] for x in layout(g,shift=True))<=7680*MiB
        assert len(nextn())==30 and size([257],1,256)==768
        try:compare({}, {}, {}, {})
        except ValueError:pass
        else:raise AssertionError('incomplete pair accepted')
    else:
        shift='--shift' in args
        if shift:args.remove('--shift')
        def read(i):return Path(args[i]).read_text(encoding='utf-8')
        if len(args) not in (1,4):sys.exit('swift.py [--shift] run.tsv [other.tsv run.json other.json]')
        result=analyze(read(0),shift)
        if len(args)==4:result=compare(result,analyze(read(1),shift),json.loads(read(2)),json.loads(read(3)))
        print(json.dumps(result,indent=2))
