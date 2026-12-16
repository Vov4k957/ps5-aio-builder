"""Re-encode the changed BF16 projections of Swift v2 directly, preserving the Q2_K_XL layout."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import ctypes
import math
import os
import json
import shutil
import numpy as np
from ggheader import header
from codec import Codec, require, prepare, floats, cosine
from source import (PRIMARY,TABLE,IMPORTANCE,ORIG,WEIGHTS,LICENSE_SHA,WORKERS,
                    read_tensor,read_index,fetch,download,digest,mapping)

NAME='Swift-Qwen4-35B-A3B-Abliterated-v2-Q2_K_XL'
OUT=Path('result')
MAIN=OUT/(NAME+'-00001-of-00002.gguf')
PLE=OUT/(NAME+'-00002-of-00002.gguf')
IM=Path('calibration.gguf')
def layout(c,path):
    meta,tt,end=header(path)
    c.lib.tensor_count.argtypes=[ctypes.c_char_p]
    require(c.lib.tensor_count(os.fsencode(path))==len(tt),'native GGUF parse '+str(path))
    for k,(dims,t,start) in sorted(tt.items(),key=lambda x:x[1][2]):
        require(end==start and all(d>0 for d in dims),'alignment '+k)
        length=c.stride(t,dims[0])*math.prod(dims[1:])
        end=start+((length+31)//32)*32
    require(end==path.stat().st_size,'GGUF length '+str(path))
    return meta,tt

def validate(c,main,ple,index):
    m,t=layout(c,main)
    pm,pt=layout(c,ple)
    require(m['general.architecture']=='qwen4exp' and m['qwen4exp.block_count']==41 and
            m['qwen4exp.nextn_predict_layers']==1 and m['qwen4exp.ssm.group_count']==16,'architecture')
    for no,meta in enumerate((m,pm)):
        require((meta['split.no'],meta['split.count'],meta['split.tensors.count'])==(no,2,912),'shard metadata')
    require(len(t)==911 and len(pt)==1 and pt['per_layer_token_embd.weight'][:2]==((128,160003584),20),'PLE')
    require(list(index)==list(mapping().values()),'writer order')
    for k,(_,_,n,shape) in index.items():
        d,ty,_=t[k]
        require(tuple(reversed(shape))==d and math.prod(d)*2==n,'shape '+k)
        if 'ffn_down_exps' in k:
            require(ty in (21,23) and d==(512,2048,256),'experts '+k)
        elif 'ffn_down_shexp' in k:
            require(ty==13 and d==(512,2048),'shared '+k)
        else:
            require(ty==8 and d==(4096,2048),'attention '+k)
    return t

def importance(path,ti,k,ne,n):
    def arr(suffix,width):
        dims,ttype,offset=ti[k+suffix]
        require(ttype==0 and math.prod(dims)==ne*width,'imatrix shape '+k)
        a=np.fromfile(path,dtype='<f4',count=ne*width,offset=offset).reshape(ne,width)
        require(np.isfinite(a).all() and (a>=0).all(),'imatrix values '+k)
        return a
    sums=arr('.in_sum2',n)
    counts=arr('.counts',1)
    # Match llama-quantize: an unseen expert gets unity weights.
    return np.divide(sums,counts,out=np.ones_like(sums),where=counts>0)

def region_hash(path,skip):
    h=sha256()
    with path.open('rb') as f:
        for start,count in sorted(skip)+[(path.stat().st_size,0)]:
            require(start>=f.tell(),'overlapping tensors')
            while f.tell()<start:
                block=f.read(min(8<<20,start-f.tell()))
                require(block,'unexpected EOF')
                h.update(block)
            f.seek(start+count)
    return h.hexdigest()

def encode(c,src,t,weights,prior,write):
    """Check alignment against Swift before replacing one matrix. Validate quantization on sample rows."""
    n=src.shape[1]
    sel=np.array([0,31,97,320,751,1023,1457,len(src)-1])
    x=floats(src)
    score=cosine(x[sel],c.unpack(t,prior[sel],n))
    require(score>0.72,f'base alignment failed {score}')
    if not write:
        return None,score,score
    y=c.pack(t,x,weights)
    newer=cosine(x[sel],c.unpack(t,y[sel],n))
    require(newer>0.72 and newer>score-0.09,f'quantization check failed {score} -> {newer}')
    return y,score,newer

def process(c,pool,path,tt,ti,k,buf,write):
    dims,t,start=tt[k]
    n,m=dims[:2]
    ne=math.prod(dims[2:])
    stride=c.stride(t,n)
    size=ne*m*stride
    data=np.frombuffer(buf,dtype='<u2').reshape(dims[::-1])
    data=prepare(k,data).reshape(ne,m,n)
    im=None if t==8 else importance(IM,ti,k,ne,n)
    old=np.memmap(path,dtype=np.uint8,mode='r',offset=start,shape=(ne,m,stride))
    def one(j):
        return encode(c,data[j],t,None if im is None else im[j],old[j],write)
    parts=list(pool.map(one,range(ne)))
    del old
    record={'name':k,'type':t,'offset':start,'bytes':size,'source_sha256':sha256(buf).hexdigest(),
            'min_alignment':min(x[1] for x in parts),'min_reconstructed':min(x[2] for x in parts)}
    if write:
        h=sha256()
        with path.open('r+b') as f:
            f.seek(start)
            for block,_,_ in parts:
                require(f.write(block)==block.nbytes,'short tensor write')
                h.update(block)
            require(f.tell()==start+size,'tensor length '+k)
        record['encoded_sha256']=h.hexdigest()
    return record

def verify_writes(path,records):
    with path.open('rb') as f:
        for r in records:
            if 'encoded_sha256' not in r: continue
            f.seek(r['offset'])
            require(sha256(f.read(r['bytes'])).hexdigest()==r['encoded_sha256'],'readback '+r['name'])

def changed(k):
    return int(k.split('.')[1])>=10

def build():
    require(shutil.disk_usage('.').free>=30_000_000_000,'need 30 GB free on the ephemeral runner')
    OUT.mkdir()
    c=Codec()
    license_data=fetch(ORIG+'LICENSE')
    require(sha256(license_data).hexdigest()==LICENSE_SHA,'license mismatch')
    (OUT/'LICENSE').write_bytes(license_data)
    index=read_index()
    download(IM,IMPORTANCE)
    ti=layout(c,IM)[1]
    download(MAIN,PRIMARY)
    download(PLE,TABLE)
    tt=validate(c,MAIN,PLE,index)
    skip=[(tt[k][2],c.stride(tt[k][1],tt[k][0][0])*math.prod(tt[k][0][1:])) for k in index if changed(k)]
    require(len(skip)==90,'selection count')
    original=region_hash(MAIN,skip)
    records=[]
    with ThreadPoolExecutor(WORKERS) as io, ThreadPoolExecutor(min(4,os.cpu_count() or 2)) as cpu, ThreadPoolExecutor(1) as prefetch:
        spec=list(index.items())
        future=prefetch.submit(read_tensor,spec[0][1],io)
        for pos,(k,_) in enumerate(spec):
            raw=future.result()
            if pos+1<len(spec):
                future=prefetch.submit(read_tensor,spec[pos+1][1],io)
            record=process(c,cpu,MAIN,tt,ti,k,raw,changed(k))
            del raw
            records.append(record)
            print(f'{pos+1}/120',k,'new' if changed(k) else 'control',round(record['min_reconstructed'],5),flush=True)
    total=sha256(''.join(r['source_sha256'] for r in records).encode()).hexdigest()
    require(total==WEIGHTS,'andrewting v2 writer digest mismatch '+total)
    require(sum('encoded_sha256' in r for r in records)==90,'incomplete replacement')
    require(region_hash(MAIN,skip)==original,'unintended change outside the 90 tensors')
    require(validate(c,MAIN,PLE,index)==tt,'layout changed')
    verify_writes(MAIN,records)
    require(digest(PLE)==TABLE[2],'PLE changed')
    require(MAIN.stat().st_size+PLE.stat().st_size==27681796256,'output size')
    (OUT/'audit.json').write_text(json.dumps(dict(writer_digest=total,base=PRIMARY,table=TABLE,imatrix=IMPORTANCE,
          source=ORIG,untouched_sha256=original,records=records),indent=2)+'\n')
    shutil.copyfile(Path(__file__).with_name('NOTICE.txt'),OUT/'NOTICE.txt')
    sums=''.join(f'{digest(path)}  {path.name}\n' for path in sorted(OUT.iterdir()))
    (OUT/'SHA256SUMS.txt').write_text(sums)
    print('Writer digest and readback passed.',sums,flush=True)
if __name__=='__main__':
    build()
