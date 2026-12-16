"""ctypes adapter for the pinned ggml-base quantizers."""
import ctypes as c
from pathlib import Path
import numpy as np

def require(test, message):
    if not test:
        raise ValueError(message)

def prepare(ggname, bf16):
    # Same input-column permutation as _LinearAttentionVReorderBase in b13269.
    if ggname.endswith('.ssm_out.weight'):
        require(bf16.shape == (2048,4096),'linear attention shape')
        bf16 = bf16.reshape(2048,16,2,128).transpose(0,2,1,3).reshape(2048,4096)
    return np.ascontiguousarray(bf16)

def floats(bf16):
    w=bf16.astype(np.uint32)
    w <<= 16
    x=w.view(np.float32)
    require(np.isfinite(x).all(),'non-finite BF16')
    return x

def cosine(a,b):
    # Row-wise check on a sample of corresponding rows, including edge rows.
    a,b=a.astype(np.float64),b.astype(np.float64)
    denom=(np.square(a).sum(axis=1)*np.square(b).sum(axis=1))**0.5
    require(np.isfinite(denom).all() and (denom>0).any(),'invalid row norms')
    good=denom>0
    return float(np.mean((a*b).sum(axis=1)[good]/denom[good]))

class Codec:
    def __init__(self):
        lib=c.CDLL(str(Path(__file__).resolve().with_name('libswiftcodec.so')))
        self.lib=lib
        v,i,j=c.c_void_p,c.c_int,c.c_int64
        lib.pack_rows.argtypes=[i,v,v,j,j,v]
        lib.unpack_rows.argtypes=[i,v,v,j,j]
        lib.ggml_row_size.argtypes=[i,j]
        lib.ggml_row_size.restype=c.c_size_t
        lib.ggml_quantize_init.argtypes=[i]
        lib.ggml_quantize_init.restype=None
        for t in (8,13,21,23):
            lib.ggml_quantize_init(t)
    def stride(self,t,n):
        return self.lib.ggml_row_size(t,n)
    def unpack(self,t,q,n):
        require(q.ndim==2 and q.dtype==np.uint8 and q.shape[1]==self.stride(t,n),'packed size')
        q=np.ascontiguousarray(q)
        y=np.empty((len(q),n),dtype=np.float32)
        rc=self.lib.unpack_rows(t,q.ctypes.data,y.ctypes.data,len(q),n)
        require(rc==0 and np.isfinite(y).all(),f'dequant {rc}')
        return y
    def pack(self,t,x,im):
        require(x.dtype==np.float32 and x.ndim==2 and x.flags.c_contiguous,'float32 rows')
        m,n=x.shape
        y=np.empty((m,self.stride(t,n)),dtype=np.uint8)
        if im is not None:
            require(im.shape==(n,) and im.dtype==np.float32 and im.flags.c_contiguous,'importance vector size')
        require(t==8 or im is not None,'missing imatrix')
        rc=self.lib.pack_rows(t,x.ctypes.data,y.ctypes.data,m,n,None if im is None else im.ctypes.data)
        require(rc==0,f'quantization failed {rc}')
        return y
