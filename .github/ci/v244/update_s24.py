"""Install the measurement fix into a *copy* of a V24 desktop client, including #49."""
from pathlib import Path
import sys, shutil
here=Path(__file__).resolve().parent

def patch(t,s):
    log="get(f,'app.log',2097152,True).decode('utf8','replace')"
    if t.count(log)!=1 or s.count(log)!=1 or 'def read_run(' in t:
        raise ValueError('expected original S24 transport and owner client')
    a=t.index('def evidence(')
    b=t.index('def measure(',a)
    t=t[:a]+(here/'evidence.py').read_text()+'\n'+t[b:]
    a=t.index('    require(not any(re.search(',t.index('def measure('))
    b=t.index('    require(any(s.startswith(\'tokens22 ',a)
    t=t[:a]+'    validate_task24(same)\n'+t[b:]
    return t.replace(log,'read_run(f,s.run,s.step)'),s.replace(log,'io24.read_run(f,s.run,s.step)')

def install(out):
    paths=[out/'transport.py',out/'sweep.py']
    data=patch(*(p.read_text('utf8') for p in paths))
    for p,d in zip(paths,data):p.write_text(d,'utf8')

if __name__=='__main__':
    src,out=map(Path,sys.argv[1:])
    out.mkdir(parents=True,exist_ok=False)
    for name in ['transport.py','sweep.py','schema.tsv','sweep.pub','key.ps1','report24.py']:
        shutil.copyfile(src/name,out/name)
    install(out)
    for name in ['slot244.py','observe244.py']:shutil.copyfile(here/name,out/name)
