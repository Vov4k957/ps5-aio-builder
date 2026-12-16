"""Public, pinned inputs. Download only the BF16 byte ranges needed for this recipe."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import math
import os
import re
import time
import urllib.request
from codec import require

BASE = 'https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B-GGUF/resolve/660ec6cb76afef682697c24d03c331ee2d9c0d05/Q2_K_XL/'
ORIG = 'https://huggingface.co/andrewting/Swift-Qwen4-35B-A3B-Abliterated/resolve/2e050aed36a45369c7b7b7d54f4fdb84606e24b6/'
IMAT = 'https://huggingface.co/mradermacher/Swift-Qwen4-35B-A3B-i1-GGUF/resolve/ecc3a3b4ebf26a01ec7c05b3ee38e7da8753190d/Swift-Qwen4-35B-A3B.imatrix.gguf'
WEIGHTS = 'e1b7e9d361e9b7c5fcbda5351ed4440fda4de7df4d473dd538c8b0e7def4f1dc'
PRIMARY = (BASE+'Swift-Qwen4-35B-A3B-Q2_K_XL-00001-of-00002.gguf',16161538016,'643956455b5084210e58643072411bae8c511d905be5c68b19beb6000b60ca9f')
TABLE = (BASE+'Swift-Qwen4-35B-A3B-Q2_K_XL-00002-of-00002.gguf',11520258240,'419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4')
IMPORTANCE = (IMAT,399235776,'6490b18c58eca5bf93968fb3022bd095b570d02208bc676f2778a003358620b3')
LICENSE_SHA = 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30'
PART = 64*1024**2
WORKERS = 4

def digest(path):
    h=sha256()
    with open(path,'rb') as f:
        for buf in iter(lambda:f.read(8<<20),b''):
            h.update(buf)
    return h.hexdigest()

def fetch(url,off=0,size=None):
    """Do not accept an ignored Range, a mismatched response or a short read."""
    fields={'User-Agent':'Swift-Q2-XL/1.0','Accept-Encoding':'identity'}
    if size is not None:
        fields['Range']=f'bytes={off}-{off+size-1}'
    for attempt in range(7):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=fields),timeout=140) as r:
                if size is not None:
                    ran=r.headers.get('Content-Range','')
                    require(r.status==206 and ran.startswith(f'bytes {off}-{off+size-1}/'),f'bad range {ran}')
                    data=r.read(size+1)
                    require(len(data)==size,'short range')
                else:
                    require(r.status==200,'expected a full metadata file')
                    data=r.read(8<<20)
                    require(len(data)<8<<20,'oversized metadata')
                return data
        except Exception as exc:
            what=f'{url.split("/")[-1]} @{off} {type(exc).__name__} {getattr(exc,"code","")}'
            if attempt==6:
                raise RuntimeError('download failed: '+what) from None
            delay=min(60,2**(attempt+1))
            if getattr(exc,'code',0)==429:
                delay=max(delay,60)
            print('Retry',what,delay,flush=True)
            time.sleep(delay)

def chunks(off,n):
    return [(pos,min(PART,n+off-pos)) for pos in range(off,off+n,PART)]

def download(path,spec):
    url,total,expected=spec
    path=Path(path)
    require(not path.exists(),f'output exists {path}')
    temp=path.with_suffix('.partial')
    print('Fetching',path,total,flush=True)
    with temp.open('xb') as f:
        def save(arg):
            off,n=arg
            data=fetch(url,off,n)
            require(os.pwrite(f.fileno(),data,off)==n,'short write')
        with ThreadPoolExecutor(WORKERS) as pool:
            for no,_ in enumerate(pool.map(save,chunks(0,total)),1):
                if no%32==0: print('Downloaded',path.name,no,'blocks',flush=True)
    require(temp.stat().st_size==total and digest(temp)==expected,'SHA-256 mismatch '+path.name)
    temp.rename(path)
    print('Verified',path.name,expected,flush=True)

def mapping():
    result={}
    for i in range(40):
        attention=('self_attn.o_proj.weight','attn_output') if i%4==3 else ('linear_attn.out_proj.weight','ssm_out')
        for hf,gg in (attention,('mlp.shared_expert.down_proj.weight','ffn_down_shexp'),('mlp.experts.down_proj','ffn_down_exps')):
            result[f'model.language_model.layers.{i}.{hf}']=f'blk.{i}.{gg}.weight'
    return result

def read_index():
    m=json.loads(fetch(ORIG+'model.safetensors.index.json'))['weight_map']
    files={m[key] for key in mapping()}
    require(all(re.fullmatch(r'model-\d{5}-of-00033\.safetensors',p) for p in files),'shard name')
    def hfhead(filename):
        b=fetch(ORIG+filename,0,262144)
        end=int.from_bytes(b[:8],'little')+8
        require(8<end<=len(b),'bad safetensors header')
        return filename,(end,json.loads(b[8:end]))
    with ThreadPoolExecutor(WORKERS) as pool:
        headers=dict(pool.map(hfhead,sorted(files)))
    out={}
    for key,name in mapping().items():
        fn=m[key]
        start,entries=headers[fn]
        e=entries[key]
        a,b=e['data_offsets']
        shape=tuple(e['shape'])
        require(e['dtype']=='BF16' and b-a==math.prod(shape)*2 and a>=0,'BF16 layout '+name)
        out[name]=(ORIG+fn,start+a,b-a,shape)
    require(len(out)==120,'writer count')
    return out

def read_tensor(spec,pool):
    url,off,n,shape=spec
    require(0<n<=536870912 and n==math.prod(shape)*2,'unexpected tensor size')
    dest=bytearray(n)
    def read_at(arg):
        start,count=arg
        dest[start-off:start-off+count]=fetch(url,start,count)
    list(pool.map(read_at,chunks(off,n)))
    return dest
