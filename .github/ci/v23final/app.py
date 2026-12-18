"""Carry the complete v23.10 Ready snapshot into the default profile."""
import json,os,sys,shutil,subprocess,tempfile
from pathlib import Path
ci=Path(__file__).resolve().parent
sys.path.insert(0,str(ci.parent/'v23'))
import menu
factory=ci/'menu-defaults.json'
def capture(path,profile):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        script=d/'menu_defaults.py'
        shutil.copyfile(ci.parent/'v12'/script.name,script)
        shutil.copyfile(ci.parent/'v2310'/factory.name,d/factory.name)
        schema=menu.table(profile.read_text())
        (d/'profile.patch').write_text(''.join('+'+line+'\n' for line in schema.splitlines()))
        subprocess.run([sys.executable,script,'--snapshot',path],check=True)
        validated=json.loads((d/factory.name).read_text())
    data=json.loads(path.read_text())
    old=json.loads((ci.parent/'v2310/menu-defaults.json').read_text())
    assert data.pop("phase")=="ready" and set(data)==set(old) and data['version']==1
    assert data==validated
    assert set(data['menu'])==set(old['menu']) and len(data['menu'])==59
    assert set(data['ui'])==set(old['ui'])
    data['menu'].update(PS5LM_HEADLESS="on",PS5LM_PREFETCH_FINAL="base",PS5LM_PAIR_FINAL="base",
                        PS5LM_MEASURE_FINAL="base",PS5LM_ROWS_FINAL="base")
    factory.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
def edit(app):
    menu.defaults=factory
    menu.import_menu('--header',app)
    main=app/'main.cpp'
    s=main.read_text()
    for old in ('V23.10 package:', 'V23.10 draft candidates=', 'boot version=23.10 grid='):
        assert s.count(old)==1
        s=s.replace(old,old.replace('23.10','23.final'))
    main.write_text(s)
    meta=app/'sce_sys/param.json'
    params=json.loads(meta.read_text())
    title=params['localizedParameters']['en-US']
    suffix={'enabled':'','disabled':'-control'}[os.environ['IQ_GRID_0109']]
    assert params['titleId']=='PPSA99575' and title['titleName']=='PS5LM V23.10'+suffix
    assert os.environ['PS5LM_VARIANT']=='V23.final'+suffix
    title['titleName']='PS5LM '+os.environ['PS5LM_VARIANT']
    meta.write_text(json.dumps(params,indent=2)+'\n')
if __name__=='__main__':
    if sys.argv[1]=='--snapshot':capture(Path(sys.argv[2]),Path(sys.argv[3]))
    else:edit(Path(sys.argv[1]))
