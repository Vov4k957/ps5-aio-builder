from pathlib import Path
import shutil,sys,zipfile
HERE=Path(__file__).resolve().parent
def bundle(schema,out):
    base=HERE.parent/'v2315/client'
    out.mkdir(exist_ok=True,parents=True)
    for f in (HERE/'client').iterdir():
        if f.is_file():shutil.copyfile(f,out/f.name)
    shutil.copyfile(schema,out/'schema.tsv')
    shutil.copyfile(base/'sweep.pub',out/'sweep.pub')
    (out/'key.ps1').write_text((base/'key.ps1').read_text().replace('^S15','^S24'))
    q=(HERE.parent/'v2312/qbench.py').read_text()
    q=q.replace(r'PS5V23\.(11|12|13|14|15|16)',r'PS5V(23\.(?:11|12|13|14|15|16)|24\.3)').replace("v=='11'","v=='23.11'").replace("version='23.'+v","version=v")
    (out/'qbench.py').write_text(q)
    v=(HERE.parent/'v23/analyze.py').read_text()
    v=v.replace(r'PS5V23\.([^\s]+)',r'PS5V((?:23|24)\.[^\s]+)').replace('version=match.group(1)',"version=match.group(1).removeprefix('23.')").replace("'15','16'","'15','16','24.3'")
    (out/'analyze.py').write_text(v)
    s=(base/'sweep.py').read_text()
    def clip(a,b):return s[s.index(a):s.index(b)]
    t=clip('import argparse','CHOICES =')+clip('MIB =','def plan(')+clip('def key(','@dataclasses')+clip('def get(','def snapshot(')
    t+=clip('def evidence(','    def inspect(')+clip('    def probe(','def wait_ready(')
    t=t.replace(r'PS5V23\.1[56]',r'PS5V24\.3').replace('self.host,8081','self.host,self.port')
    t=t.replace("if self.request('/health')",'''self.port=int(expected['--port'])
        if expected['--host']=='127.0.0.1':return None
        if self.request('/health')''')
    a=t.index('require(len(slots)==1');b=t.index('metrics =',a)
    t=t[:a]+'''require(len(slots)==int(expected['-np']) and all(s['is_processing'] is False for s in slots)
                and (len(slots)>1 or slots[0]['n_ctx']==int(expected['-c'])), 'slot occupied or changed')
        '''+t[b:]
    (out/'transport.py').write_text(t)
if __name__=='__main__':
    out=Path(sys.argv[2])
    bundle(Path(sys.argv[1]),out)
    with zipfile.ZipFile(out.with_suffix('.zip'),'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.is_file():z.write(f,f.name)
