"""Install over the verified V23.15 build and import its complete Ready profile."""
import json
import os
from pathlib import Path
import sys

ci = Path(__file__).resolve().parent
sys.path.insert(0, str(ci.parent / 'v2314'))
sys.path.insert(0, str(ci.parent / 'v23'))
import profile as importer
import menu

importer.menu.defaults = menu.defaults = ci / 'menu-defaults.json'


def install(root):
    app = root / 'ps5/app'
    main = app / 'main.cpp'
    text = main.read_text()
    for label in ('boot version=23.15 grid=', 'V23.15 package:', 'V23.15 draft candidates='):
        if text.count(label) != 1:
            raise ValueError(label)
        text = text.replace(label, label.replace('23.15', '23.16'))
    main.write_text(text)
    menu.import_menu('--header', app)
    param = app / 'sce_sys/param.json'
    data = json.loads(param.read_text())
    suffix = {'enabled': '', 'disabled': '-control'}[os.environ['IQ_GRID_0109']]
    title = data['localizedParameters']['en-US']
    assert data['titleId'] == 'PPSA99575' and title['titleName'] == 'PS5LM V23.15' + suffix
    assert os.environ['PS5LM_VARIANT'] == 'V23.16' + suffix
    title['titleName'] = 'PS5LM V23.16' + suffix
    param.write_text(json.dumps(data, indent=2) + '\n')


if __name__ == '__main__':
    if sys.argv[1] == '--snapshot':
        importer.capture(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        install(Path(sys.argv[1]))
