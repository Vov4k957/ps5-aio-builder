"""Only import a complete Ready snapshot. CI embeds the result, never reads the console."""
from pathlib import Path
import tempfile, sys, json, subprocess, os, shutil
ci=Path(__file__).resolve().parent
sys.path.insert(0,str(ci.parent/'v23'))
import menu
menu.defaults=ci/'menu-defaults.json'
def capture(snapshot,header):
    obj=json.loads(snapshot.read_text())
    if obj.get('phase')!='ready':raise ValueError('Ready snapshot required')
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        script=root/'menu_defaults.py'
        shutil.copyfile(ci.parent/'v12/menu_defaults.py',script)
        shutil.copyfile(ci.parent/'v23final/menu-defaults.json',root/menu.defaults.name)
        schema=menu.table(header.read_text())
        (root/'profile.patch').write_text('\n'.join('+'+line for line in schema.splitlines())+'\n')
        subprocess.run([sys.executable,script,'--snapshot',snapshot.resolve()],check=True)
        checked=json.loads((root/menu.defaults.name).read_text())
        del obj['phase']
        assert checked==obj and len(obj['menu'])==64 and len(obj['ui'])==5
        menu.defaults.write_text(json.dumps(obj,sort_keys=True,indent=2)+'\n')
def embed(app):
    menu.import_menu('--header',app)
    params=app/'sce_sys/param.json'
    data=json.loads(params.read_text())
    title=data['localizedParameters']['en-US']
    suffix={'enabled':'','disabled':'-control'}[os.environ['IQ_GRID_0109']]
    assert data['titleId']=='PPSA99575' and title['titleName']=='PS5LM V23.final'+suffix
    assert os.environ['PS5LM_VARIANT']=='V23.final-v2'+suffix
    title['titleName']='PS5LM '+os.environ['PS5LM_VARIANT']
    params.write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':
    if sys.argv[1]=='--snapshot':capture(Path(sys.argv[2]),Path(sys.argv[3]))
    else:embed(Path(sys.argv[1]))
