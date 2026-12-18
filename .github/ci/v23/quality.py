"""Deterministic multi-file fixtures. No client, API, Q20 or device calls.
prepare dev interface EMPTY_PATH   (or syntax/logic)
score dev interface PATH NEW_RESULTS_DIR 1   (2 and 3 after feedback)
Use only on synthetic tasks in an isolated test workspace. Keep the harness
and the final set outside the model workspace. Save the first result before
providing diagnostics. Each repetition starts in a fresh directory.
"""
import ast, hashlib, json, platform, subprocess, sys, tempfile
from pathlib import Path
from collections import Counter

def fixture(split,case):
    assert split in ('dev','final') and case in ('interface','syntax','logic')
    if split=='dev':
        lib,caller,other,fn,entry='rates','receipt','ledger','charge','bill'
        core='return units * rate'
        base='(units, rate)'
        new='(units, rate, *, rebate=0)'
        changed='return max(0, units * rate - rebate)'
        desc='Add the keyword-only rebate=0 in cents to charge and both callers. Deduct it once after multiplication. Floor the total at zero.'
        bad='return units + rate'
        good=[((2,3),6),((0,8),0),((7,4),28)]
        extra=[((3,7),{'rebate':4},17),((1,1),{'rebate':9},0)]
    else:
        lib,caller,other,fn,entry='clockmath','booking','timeline','minutes','length'
        core='return (end - start) % 1440'
        base='(start, end)'
        new='(start, end, *, full_day=False)'
        changed='return 1440 if full_day and start == end else (end - start) % 1440'
        desc='Add keyword-only full_day=False to minutes and both callers. Equal times count as 1440 minutes only with full_day=True. Keep midnight wrap.'
        bad='return abs(end - start)'
        good=[((100,180),80),((1350,20),110),((33,33),0)]
        extra=[((8,8),{'full_day':True},1440),((70,10),{'full_day':True},1380)]
    arg=base[1:-1]
    def sources(fixed):
        upgrade=case=='interface' and fixed
        head=new if upgrade else base
        body=changed if upgrade else core
        if case=='logic' and not fixed:body=bad
        kw=''
        if upgrade:
            key=new.split('*, ')[1].split('=')[0]
            kw=', '+key+'='+key
        api=f'def {fn}{head}:\n    {body}\n'
        a=f'from {lib} import {fn}\n\ndef {entry}{head}:\n    return {fn}({arg}{kw})\n'
        b=f'import {lib}\n\ndef summarize{head}:\n    return {lib}.{fn}({arg}{kw})\n'
        if not fixed and case=='syntax':b=b.replace('):\n',')\n')
        return {lib+'.py':api,caller+'.py':a,other+'.py':b}
    desc={'interface':desc,'syntax':'Fix the compiler diagnostic in '+other+'.py. Preserve APIs and behavior.',
          'logic':'Fix '+fn+(' to multiply units by rate.' if split=='dev' else ' to use elapsed minutes with midnight wrap. Equal times mean zero.')+' Preserve callers.'}[case]
    start,ref=sources(False),sources(True)
    start['TASK.md']=ref['TASK.md']=desc+' Change only the required Python files. No dependencies or duplicate definitions.\n'
    allowed={p for p in start if start[p]!=ref[p]}
    checks=[]
    for name,method in [(lib,fn),(caller,entry),(other,'summarize')]:
        checks.append('from '+name+' import '+method+' as target')
        checks.extend('assert target(*%r)==%r'%(args,want) for args,want in good)
        if case=='interface':
            checks.extend('assert target(*%r, **%r)==%r'%(args,kwargs,want) for args,kwargs,want in extra)
            checks.append("try: target(1,2,1)\nexcept TypeError: pass\nelse: raise AssertionError('keyword only')")
    return start,ref,allowed,'\n'.join(checks)

def digest(contents):
    return hashlib.sha256(json.dumps(contents,sort_keys=True).encode()).hexdigest()

def create(source,path):
    path.mkdir(parents=True,exist_ok=False)
    for name,src in source.items():(path/name).write_bytes(src.encode())

def score(split,case,path,archive,attempt):
    start,_,allowed,checks=fixture(split,case)
    assert attempt in (1,2,3)
    if attempt>1:assert (archive/str(attempt-1)/'result.json').is_file()
    files={p.name:p.read_bytes().decode() for p in path.iterdir() if p.is_file() and not p.is_symlink() and p.name in start}
    out=archive/str(attempt)
    create(files,out/'source')
    changed={k for k in start if files.get(k)!=start[k]}
    extra=sorted(p.name for p in path.iterdir() if p.name not in files)
    info=dict(split=split,case=case,attempt=attempt,baseline=digest(start),submitted=digest(files),
              python=platform.python_version(),changed=sorted(changed),extra=extra,
              scope=not extra and changed<=allowed and set(files)==set(start),build=False,tests=False,duplicates=[])
    if attempt>1:
        prev=json.loads((archive/'1/result.json').read_text())
        assert prev['baseline']==info['baseline'] and prev['python']==info['python']
    try:
        for p,s in files.items():
            if not p.endswith('.py'):continue
            compile(s,p,'exec')
            counts=Counter(n.name for n in ast.parse(s).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)))
            info['duplicates'] += [p+' '+k for k,v in counts.items() if v>1]
        info['build']=set(files)==set(start)
        if info['build']:
            with tempfile.TemporaryDirectory() as tmp:
                test=Path(tmp)/'project'
                create(files,test)
                r=subprocess.run([sys.executable,'-I','-B','-c',"import sys;sys.path.insert(0,'.')\n"+checks],
                                 cwd=test,capture_output=True,timeout=5)
                info['tests']=r.returncode==0
                if r.returncode: info['diagnostic']=r.stderr.decode(errors='replace')[-512:]
    except (SyntaxError,subprocess.TimeoutExpired) as e:info['diagnostic']=str(e)[:512]
    info['pass']=info['build'] and info['tests'] and info['scope'] and not info['duplicates']
    (out/'result.json').write_text(json.dumps(info,sort_keys=True,indent=2))
    return info

def test():
    with tempfile.TemporaryDirectory() as temp:
        for split in ['dev','final']:
            for case in ['interface','syntax','logic']:
                root=Path(temp)/split/case
                initial,solution,_,_=fixture(split,case)
                create(initial,root/'initial');create(solution,root/'correct')
                a=score(split,case,root/'initial',root/'results',1)
                b=score(split,case,root/'correct',root/'results',2)
                assert not a['pass'] and a['build']==(case!='syntax') and b['pass'],(a,b)
                (root/'correct'/'extra.py').write_text('')
                assert not score(split,case,root/'correct',root/'results',3)['pass']
    print('Both fixture sets: baseline, independent checks and scope guards passed')

if __name__=='__main__':
    cmd,*args=sys.argv[1:]
    if cmd=='selftest':test()
    elif cmd=='prepare':
        source=fixture(*args[:2])[0];create(source,Path(args[2]));print(digest(source))
    elif cmd=='score':
        print(json.dumps(score(*args[:2],Path(args[2]),Path(args[3]),int(args[4]))))
    else:raise ValueError(cmd)
