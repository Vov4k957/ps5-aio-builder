"""Offline PS5LM V22 telemetry. No network, prompts, device access or inference."""
import collections, json, math, random, re, struct, sys, tempfile
from pathlib import Path
from array import array

def read_exact(f,n):
    b=f.read(n)
    if len(b)!=n: raise ValueError('truncated importance file')
    return b

def vectors(path,run):
    with path.open('rb') as f:
        if read_exact(f,8)!=b'PS5Q22LE' or struct.unpack('<Q',read_exact(f,8))[0]!=run:
            raise ValueError('wrong run or file type')
        while f.peek(1):
            length,phase,role,task,expert,n,width,peak=struct.unpack('<4Ii2If',read_exact(f,32))
            if not (0<length<256 and phase in range(1,5) and 0<n and 0<width<=16384 and
                    0<=role<=5 and -1<=expert<256 and math.isfinite(peak) and peak>=0):
                raise ValueError('bad calibration header')
            name=read_exact(f,length).decode('utf8').removeprefix('moe_cache.')
            v=array('f',read_exact(f,width*4))
            if sys.byteorder!='little':v.byteswap()
            if any(not math.isfinite(x) or x<0 for x in v):raise ValueError('invalid moment')
            yield (name,expert,phase,role),n,peak,v

def merge(path,run):
    # Combine weighted sums, never divide by unseen expert count.
    result={}
    for k,n,peak,v in vectors(path,run):
        if k not in result:result[k]=[0,0.,array('d',[0])*len(v)]
        a=result[k]
        if len(a[2])!=len(v):raise ValueError('shape changed')
        a[0]+=n;a[1]=max(a[1],peak)
        for i,x in enumerate(v):a[2][i]+=x
    return result

def analyze(directory,output):
    data=directory/'quant-v22.tsv'
    counters=collections.defaultdict(collections.Counter)
    routed=collections.defaultdict(collections.Counter)
    names=['calls','routes','hit','miss','evicted','read_bytes','read_us','cpu','plan_us','predicted','matched','actual','prediction_us']
    sizes=collections.Counter()
    group={}
    fps=set()
    with data.open(encoding='utf8') as f:
        tag,run=f.readline().split()
        if tag!='PS5LM22':raise ValueError('unknown format')
        for line in f:
            if not line.endswith('\n'):raise ValueError('unfinished TSV row')
            v=line.strip().split('\t')
            if v[0]=='T':fps.add(v[2])
            if v[0]=='W':sizes[v[4]]+=int(v[-1])
            if v[0]=='G':group[v[1]]=v[2]
            if v[0]=='L':
                if len(v)!=18:raise ValueError('layer row')
                counters[(v[2],v[3])].update(dict(zip(names,map(int,v[5:]))))
            if v[0]=='E':
                if len(v)!=37:raise ValueError('expert row')
                routed[(v[2],v[3])].update({int(v[4])+i:int(x) for i,x in enumerate(v[5:])})
    if len(fps)!=1 or '0' in fps:raise ValueError('need one completed workload and consistent profile')
    rows=[]
    for (phase,layer),c in counters.items():
        n=c['hit']+c['miss']
        if sum(routed[phase,layer].values())!=c['routes']:raise ValueError('incomplete expert counters')
        rows.append(dict(phase=int(phase),layer=int(layer),group=group.get(layer),hit_fraction=c['hit']/n if n else None,
            prediction_recall=c['matched']/c['actual'] if c['actual'] else None,experts_seen=sum(x>0 for x in routed[phase,layer].values()),**c))
    report=dict(run=run,profile=next(iter(fps)),stored_bytes=sizes,layers=rows)
    binary=directory/'importance-v22.bin'
    if binary.exists():
        values=merge(binary,int(run))
        report['sampled_keys']=len(values)
        report['sampled_rows']=sum(a[0] for a in values.values())
        with (output/'moments.jsonl').open('x') as out:
            for (name,expert,phase,role),(n,peak,s) in sorted(values.items()):
                print(json.dumps(dict(tensor=name,expert=expert,phase=phase,role=role,count=n,peak=peak,
                    mean_square=[x/n for x in s]),separators=(',',':')),file=out)
    (output/'summary.json').write_text(json.dumps(report,indent=2))

def account(path):
    groups=collections.defaultdict(collections.Counter)
    ids=set();last={}
    for line in path.read_text(errors='replace').splitlines():
        if 'PS5V22 run=' not in line or ' role22 task=' not in line:continue
        d={k:int(v) for k,v in re.findall(r'(\w+)=(-?\d+)',line)}
        key=(d['run'],d['task'])
        if key in ids:raise ValueError('duplicate task')
        ids.add(key);last[key[0]]=d
        groups[key[0],d['kind']].update({k:d[k] for k in ('cached','eval','output','wait_us','slot_us','cancelled','held')})
    for run,d in last.items():
        a=sum((v for (r,k),v in groups.items() if r==run),collections.Counter())
        ok=(len([1 for r,t in ids if r==run])==d['run_tasks'] and
            [a[x] for x in ('cached','eval','output')]==[d[x] for x in ('all_kv','all_eval','all_gen')])
        print(json.dumps({'run':run,'complete':ok,'groups':{k:v for (r,k),v in groups.items() if r==run}}))
    if not ids:raise ValueError('no V22 task records')

def kv_fixture(n):
    # Generate a deterministic synthetic retrieval fixture. This is a local
    # file generator. No server request and no Q20 data or reused answers.
    if not 100<=n<=10000:raise ValueError('row count')
    rnd=random.Random(170121)
    docs=[f"record-{i:05d} {rnd.getrandbits(48):012x}" for i in range(n)]
    keys=[int((n-1)*f) for f in (.02,.25,.5,.75,.98)]
    return dict(text='\n'.join(docs)+'\nReturn the codes in order for '+', '.join(docs[k].split()[0] for k in keys),
                expected=[docs[k].split()[1] for k in keys])

def selftest():
    with tempfile.TemporaryDirectory() as root:
        f=Path(root)/'importance-v22.bin'
        h=b'PS5Q22LE'+struct.pack('<Q',123)
        row=struct.pack('<4Ii2If',1,3,1,1,117,1,2,4.)+b'w'+struct.pack('<2f',1.,16.)
        f.write_bytes(h+row*2)
        assert list(merge(f,123).values())[0]==[2,4.,array('d',[2.,32.])]
        for b in [h+row[:-1],h+row[:12],h[:10],h+row[:-4]+struct.pack('<f',float('nan'))]:
            f.write_bytes(b)
            try:merge(f,123)
            except ValueError:pass
            else:raise AssertionError('malformed data')
        sample=kv_fixture(1000)
        assert len(set(sample['expected']))==5 and all(v in sample['text'] for v in sample['expected'])
if __name__=='__main__':
    cmd,*args=sys.argv[1:]
    if cmd=='selftest': selftest()
    elif cmd=='kv':print(json.dumps(kv_fixture(int(args[0]))))
    elif cmd=='roles':account(Path(args[0]))
    elif cmd=='stats':
        directory,out=map(Path,args)
        if out.exists():raise ValueError('choose a new output directory')
        out.mkdir()
        analyze(directory,out)
    else:raise ValueError('expected stats, roles, kv or selftest')
