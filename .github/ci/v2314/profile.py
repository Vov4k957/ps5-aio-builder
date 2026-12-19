"""Carry a validated Ready snapshot into the native menu. No console I/O in CI."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ci = Path(__file__).resolve().parent
sys.path.insert(0, str(ci.parent / 'v23'))
import menu

key = 'PS5LM_LOAD_BUFFERS'
menu.defaults = ci / 'menu-defaults.json'


def capture(snapshot, header):
    # Supply the installed version's header. Validate before adding a new key.
    obj = json.loads(snapshot.read_text())
    if obj.get('phase') != 'ready':
        raise ValueError('Ready snapshot required')
    legacy = key not in obj['menu']
    base = ci.parent / 'v2313' if legacy else ci
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        script = root / 'menu_defaults.py'
        shutil.copyfile(ci.parent / 'v12' / script.name, script)
        defaults = root / menu.defaults.name
        shutil.copyfile(base / defaults.name, defaults)
        schema = menu.table(header.read_text())
        (root / 'profile.patch').write_text(''.join('+'+s+'\n' for s in schema.splitlines()))
        subprocess.run([sys.executable, script, '--snapshot', snapshot.resolve()], check=True)
        data = json.loads(defaults.read_text())
    del obj['phase']
    if data != obj or len(data['ui']) != 5 or len(data['menu']) != (64 if legacy else 65):
        raise ValueError('Unexpected PS5LM profile')
    if legacy:
        data['menu'][key] = '2x2'
    menu.defaults.write_text(json.dumps(data, sort_keys=True, indent=2)+'\n')


def embed(app):
    def edit(file, old, new):
        p = app / file
        s = p.read_text()
        if s.count(old) != 1:
            raise ValueError((file, old))
        p.write_text(s.replace(old, new))
    for label in ('boot version=23.13 grid=', 'V23.13 package:', 'V23.13 draft candidates='):
        edit('main.cpp', label, label.replace('23.13', '23.14'))
    # Install this setting after resolving the first-boot recovery profile.
    env = 'setenv(key.c_str(),line.c_str()+eq+1,1);'
    edit('main.cpp', env, 'if (key!="PS5LM_LOAD_BUFFERS") '+env)
    arm = 'if (!profile.prepare_first_draft()) {'
    edit('main.cpp', arm, arm+'''
                profile.active.at("PS5LM_LOAD_BUFFERS")="4x1";''')
    before = 'log_memory("before loading");'
    edit('main.cpp', before, '''if (!args.empty() && setenv("PS5LM_LOAD_BUFFERS",profile.active.at("PS5LM_LOAD_BUFFERS").c_str(),1)) {
            args.clear();
            commit11=false;
            notify("PS5LM: could not configure loader buffers.");
        }
        '''+before)
    text = 'static std::string menu_text_final(const std::string &key,const std::string &value){'
    edit('dashboard.cpp', text, text+'''
    if(key=="PS5LM_LOAD_BUFFERS")return value=="2x2"?"2 по 2 МиБ":"4 по 1 МиБ";''')
    menu.import_menu('--header', app)
    param = app / 'sce_sys/param.json'
    data = json.loads(param.read_text())
    title = data['localizedParameters']['en-US']
    suffix = {'enabled':'', 'disabled':'-control'}[os.environ['IQ_GRID_0109']]
    assert data['titleId'] == 'PPSA99575' and title['titleName'] == 'PS5LM V23.13'+suffix
    assert os.environ['PS5LM_VARIANT'] == 'V23.14'+suffix
    title['titleName'] = 'PS5LM V23.14'+suffix
    param.write_text(json.dumps(data, indent=2)+'\n')


if __name__ == '__main__':
    if sys.argv[1] == '--snapshot':
        capture(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        embed(Path(sys.argv[1]))
