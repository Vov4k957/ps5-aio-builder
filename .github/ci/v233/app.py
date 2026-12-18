"""Keep the full ready menu and the v23.2 file-check setting."""
from pathlib import Path
import json,os,sys
ci=Path(__file__).resolve().parent
sys.path.insert(0,str(ci.parent/'v23'))
import menu
app=Path(sys.argv[1])
menu.defaults=ci/'menu-defaults.json'
menu.import_menu('--header',app)
p=app/'main.cpp'
s=p.read_text()
for tag in ('V23.2 package:', 'V23.2 draft candidates=', 'boot version=23.2 grid='):
    assert s.count(tag)==1
    s=s.replace(tag,tag.replace('23.2','23.3'))
p.write_text(s)
p=app/'sce_sys/param.json'
obj=json.loads(p.read_text())
title=obj['localizedParameters']['en-US']
suffix={'enabled':'','disabled':'-control'}[os.environ['IQ_GRID_0109']]
assert obj['titleId']=='PPSA99575' and title['titleName']=='PS5LM V23.2'+suffix
assert os.environ['PS5LM_VARIANT']=='V23.3'+suffix
title['titleName']='PS5LM '+os.environ['PS5LM_VARIANT']
p.write_text(json.dumps(obj,indent=2)+'\n')
