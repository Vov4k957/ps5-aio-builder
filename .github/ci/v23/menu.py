"""Import the complete ready menu using v12 validation, including v22 choices."""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
ci=Path(__file__).resolve().parent
base=ci.parent/'v12'
defaults=ci/'menu-defaults.json'

def table(src):
    # v22 adds entries with leading commas.
    return re.sub(r'(?m)^(\s*),\s*\{',r'\1{',src)

def import_menu(mode,target):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        script=d/'menu_defaults.py'
        shutil.copyfile(base/script.name,script)
        factory=d/defaults.name
        if mode=='--snapshot':
            schema=(base/'profile.patch').read_text()
            extra=(ci.parent/'v22/app.patch').read_text()
            rows=re.findall(r'^\+\s*,\{ "[^"]+","([^"]+)","([^"]+)"',extra,re.M)
            assert len(rows)==9
            old=json.loads((base/defaults.name).read_text())
            old['menu'].update({k:v.split()[0] for k,v in rows})
            factory.write_text(json.dumps(old))
            (d/'profile.patch').write_text(schema+'\n'+re.sub(r'(?m)^\+    ,\{','+    {',extra))
            subprocess.run([sys.executable,script,mode,target],check=True)
            obj=json.loads(factory.read_text())
            assert obj['menu']==json.loads(target.read_text())['menu']
            defaults.write_text(json.dumps(obj,sort_keys=True,indent=2)+'\n')
        elif mode=='--header':
            shutil.copyfile(defaults,factory)
            (d/'profile11.hpp').write_text(table((target/'profile11.hpp').read_text()))
            out=d/'menu-defaults.inc'
            subprocess.run([sys.executable,script,mode,out],check=True)
            assert json.loads(out.read_text().strip()[7:-6])==json.loads(defaults.read_text())
            shutil.copyfile(out,target/out.name)
        else:
            raise ValueError(mode)
if __name__=='__main__':import_menu(sys.argv[1],Path(sys.argv[2]))
