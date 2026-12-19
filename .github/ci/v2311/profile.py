"""Retain V23.11 manual startup paths and the validated Ready snapshot."""
import os,sys,json
from pathlib import Path
ci=Path(__file__).resolve().parent
sys.path.insert(0,str(ci.parent/'v23v2'))
import profile as legacy
legacy.menu.defaults=ci/'menu-defaults.json'
if sys.argv[1]=='--snapshot':
    legacy.capture(Path(sys.argv[2]),Path(sys.argv[3]))
else:
    app=Path(sys.argv[1])
    legacy.menu.import_menu('--header',app)
    p=app/'sce_sys/param.json'
    data=json.loads(p.read_text())
    title=data['localizedParameters']['en-US']
    suffix={'enabled':'','disabled':'-control'}[os.environ['IQ_GRID_0109']]
    assert data['titleId']=='PPSA99575' and title['titleName']=='PS5LM V23.final-v2'+suffix
    assert os.environ['PS5LM_VARIANT']=='V23.11'+suffix
    title['titleName']='PS5LM V23.11'+suffix
    p.write_text(json.dumps(data,indent=2)+'\n')
