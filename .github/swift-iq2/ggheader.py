"""Small bounded GGUF V3 header reader, also usable on Range responses."""
import struct

def header(path):
    with open(path,'rb') as f:
        def take(n):
            if n>64000000: raise ValueError(n)
            buf=f.read(n)
            if len(buf)!=n: raise EOFError((n,f.tell()))
            return buf
        def num(t): return struct.unpack('<'+t,take(struct.calcsize('<'+t)))[0]
        def st(): return take(num('Q')).decode()
        def value(t):
            if t==8: return st()
            if t==9:
                typ,count=num('I'),num('Q')
                if count>3000000: raise ValueError(count)
                for _ in range(count): value(typ)
                return ('array',count)
            if t in (0,1,2,3,4,5,6,7,10,11,12): return num('BbHhIif?__Qqd'[t])
            raise ValueError((t,f.tell()))
        if take(4)!=b'GGUF' or num('I')!=3: raise ValueError('not GGUF v3')
        nt,nm=num('Q'),num('Q')
        if not (0<nt<100000 and nm<100000): raise ValueError('counts')
        meta,tt={},{}
        for _ in range(nm):
            name=st()
            meta[name]=value(num('I'))
        for _ in range(nt):
            name=st()
            nd=num('I')
            if not (0<nd<=4) or name in tt: raise ValueError(name)
            dims=tuple(num('Q') for _ in range(nd))
            tt[name]=(dims,num('I'),num('Q'))
        a=meta.get('general.alignment',32)
        start=(f.tell()+a-1)//a*a
        return meta,{k:(d,t,x+start) for k,(d,t,x) in tt.items()},start
