"""Read-only analysis of the optional R6 sample in quant-v22.tsv. Never opens a GGUF."""
from collections import Counter,defaultdict,OrderedDict
import hashlib,json,sys
from itertools import combinations
from pathlib import Path
PAGE=4096
MIB=1024**2
def up(n):return (n+PAGE-1)//PAGE*PAGE

def regions(parts,ids,order=None,aligned=False,gate=False):
    result=[]
    for e in sorted(set(ids)):
        pos=0
        for p,(file,base,width) in enumerate(parts):
            if gate and len(parts)>1 and p==len(parts)-1:break
            if order is None:off=base+width*e
            else:
                stride=sum(w for _,_,w in parts)
                off=(up(stride) if aligned else stride)*order[e]+pos
                file=0
            result.append((file,off//PAGE*PAGE,up(off+width)))
            pos+=width
    return result

def merge(rs,gap=0,cap=12*MIB):
    out=[]
    for f,a,b in sorted(rs):
        if out and f==out[-1][0] and a<=out[-1][2]+gap and max(b,out[-1][2])-out[-1][1]<=cap:
            out[-1]=(f,out[-1][1],max(b,out[-1][2]))
        else:out.append((f,a,b))
    return out
def cost(rs,gap=0,cap=12*MIB):
    packets=merge(rs,gap,cap)
    return len(packets),sum(b-a for _,a,b in packets)
def wave(rs,cap):
    fill=count=0
    for _,a,b in merge(rs,cap=cap):
        if b-a>cap:raise ValueError('fallback')
        if not fill or fill+(b-a)>cap:count+=1;fill=0
        fill+=b-a
    return count

def rows(ids,k):
    if len(ids)%k:raise ValueError('partial token')
    groups=defaultdict(list)
    for i,e in enumerate(ids):groups[e].append(divmod(i,k))
    return groups
def layout(parts,order,pkg):
    return hashlib.sha256(json.dumps([1,pkg,PAGE,parts,order],separators=(',',':')).encode()).hexdigest()
def windows(start,n,ub,checkpoints,paired):
    # Without proof of all five collectors the paired route stays at one ubatch.
    end=start+n
    while start<end:
        last=min(end,start+ub*(1 if paired else 2))
        last=min([last]+[p for p in checkpoints if start<p<last])
        yield start,last
        start=last
def colocate(pairs):
    # Train on earlier requests only. Ties keep the original ordering.
    remaining=set(range(256));order={};e=0
    while remaining:
        order[e]=len(order);remaining.remove(e)
        if remaining:e=max(remaining,key=lambda j:(pairs[min(j,e),max(j,e)],-j))
    return order
def load(path):
    lines=Path(path).read_text().splitlines()
    if not lines or not lines[0].startswith('PS5LM22\t'):raise ValueError('missing header')
    pending=defaultdict(list)
    for line in lines[1:]:
        r=line.split('\t')
        if r[0]=='Z' and len(r)==5:
            yield from pending.pop((r[1],r[2]),[])
        if r[0]!='R6':continue
        if len(r)!=12:raise ValueError('partial sample')
        _,task,epoch,pkg,phase,il,group,slots,k,src,miss,ids=r
        parts=[tuple(map(int,s.split(':'))) for s in src.split(',')]
        m=bytes.fromhex(miss);route=bytes.fromhex(ids)
        if not int(pkg) or not route or not int(k) or not set(m)<=set(route) or any(
            len(s)!=3 or s[0]<0 or s[1]<0 or s[2]<=0 for s in parts):raise ValueError('invalid sample')
        pending[task,epoch].append((int(pkg),int(phase),int(il),int(group),int(slots),int(k),parts,m,route))
def analyze(sample):
    results=Counter()
    last={};pairs=defaultdict(Counter);freq=defaultdict(Counter);maps={}
    pools=defaultdict(OrderedDict)
    for pkg,phase,il,g,slots,k,src,miss,ids in sample:
        tag=pkg,phase,il
        if tag in maps and maps[tag]!=src:raise ValueError('changed GGUF map')
        maps[tag]=src
        by_id=rows(ids,k)
        if len(by_id)>slots:raise ValueError('unsafe pin count')
        results['visits']+=1;results['routes']+=len(ids);results['unique']+=len(by_id)
        results['compact_ids_B']+=4*(len(miss)+1);results['ids_B']+=4*len(ids)
        results['hot' if not miss else 'all_miss' if len(miss)==len(by_id) else 'partial']+=1
        candidates=[e for e,_ in freq[tag].most_common(12)]
        results['freq_candidates']+=len(candidates);results['freq_matches']+=len(set(candidates)&set(miss))
        if tag in last and phase==1:
            results['window_shared_upper']+=len(last[tag]&set(by_id))
        last[tag]=set(by_id);freq[tag].update(ids)
        size=sum(w for _,_,w in src)
        for extra in (-96,0,96):
            pool=pools[pkg,g,extra]
            for e in by_id:
                if (il,e) not in pool:results[f'g{g}_cold_miss_{extra}MiB']+=1
                pool[il,e]=1;pool.move_to_end((il,e))
            while len(pool)>max(256,slots+extra*MIB//size):pool.popitem(last=False)
        original=regions(src,miss)
        seq={e:e for e in range(256)}
        options={'native':(original,0),'gap16':(original,16384),'expert':(regions(src,miss,seq),0),
            'aligned':(regions(src,miss,seq,True),0),'gate_up':(regions(src,miss,gate=True),0)}
        if pairs[tag] and miss:
            rank=colocate(pairs[tag])
            options['colocated']=(regions(src,miss,rank,True),0)
            options['control_for_colocated']=(original,0)
        for name,(rs,gap) in options.items():
            calls,b=cost(rs,gap)
            results[name+'_ranges']+=calls;results[name+'_aligned_B']+=b
        for mb in (8,12):results[f'waves_{mb}MiB']+=wave(original,mb*MIB)
        for a,b in combinations(sorted(miss)[:32],2):pairs[tag][a,b]+=1
    return dict(results)
def selftest():
    for w in [(328,328,392),(328,328,440),(392,392,440)]:
        p=[(0,10*MIB*j,v*1024) for j,v in enumerate(w)]
        m=bytes(range(8))
        assert cost(regions(p,m))[1]==sum(w)*8*1024
        assert wave(regions(p,m),8*MIB)>=2 and wave(regions(p,m),12*MIB)==1
        assert layout(p,list(m),1)!=layout(p,list(m),2)
        x=(1,1,0,0,300,8,p,m,m+m)
        y=analyze([x,x]);assert y['window_shared_upper']==8 and y['freq_matches']==8
        order=rows(m+m,8);assert sorted(t*8+k for v in order.values() for t,k in v)==list(range(16))
    assert list(windows(12,10,4,[16,20],False))==[(12,16),(16,20),(20,22)]
    assert list(windows(12,10,4,[],True))==[(12,16),(16,20),(20,22)]
    assert list(windows(12,10,4,[],False))==[(12,20),(20,22)]
    print('236 replay: ok')
if __name__=='__main__':
    if sys.argv[1]=='--test':selftest()
    else:print(json.dumps(analyze(load(sys.argv[1])),indent=2,sort_keys=True))

