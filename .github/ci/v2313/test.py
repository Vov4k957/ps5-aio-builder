"""No network, no model and no executable needed."""
import json
from pathlib import Path
import re
import runpy
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from archive import archive

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base.parent / 'v2312'))
# Feed the same QBench records through both parsers with v23.13 log tags.
old = runpy.run_path(str(base.parent / 'v2312/test.py'))
lines = [s.replace('PS5V23.12', 'PS5V23.13') for s in old['lines']]
assert old['parse'](lines)['version'] == '13'
assert old['audit'](old['m'], old['answer'], lines)['priced_pairs'] == 1
assert 'forecast' not in old['parse']([x.replace('input=300','input=299') for x in lines])

# Exercise the real archive step twice on identical inputs, including a rerun.
with TemporaryDirectory(prefix='PS5LM test ') as tmp:
    root = Path(tmp) / 'PPSA99575'
    (root / 'sce_sys').mkdir(parents=True)
    (root / 'sce_module').mkdir()
    (root / 'config').mkdir()
    (root / 'eboot.bin').write_bytes(b'test')
    (root / 'sce_module/libc.prx').write_bytes(b'test')
    variant = 'V23.13'
    (root / 'sce_sys/param.json').write_text(json.dumps({
        'titleId': root.name,
        'localizedParameters': {'en-US': {'titleName': 'PS5LM ' + variant}}
    }))
    target = root.parent / 'title.zip'
    ids = []
    for _ in range(2):
        archive(root, target, variant)
        with ZipFile(target) as z:
            assert [n for n in z.namelist() if not n.startswith('PPSA99575/')] == ['README-RU.txt']
            assert [n for n in z.namelist() if n.startswith('PPSA99575/models/')] == ['PPSA99575/models/']
            marker = z.read('PPSA99575/ps5lm-pack.id')
            assert len(marker) == 41 and re.fullmatch(rb'PS5LM13\n[0-9a-f]{32}\n', marker)
            ids.append(marker)
        assert not (root / 'ps5lm-pack.id').exists()
    assert ids[0] != ids[1]
    for path in ('models/weights.gguf', 'ps5lm-pack.id', 'unexpected.cmd', 'env.txt'):
        f = root / path
        f.write_bytes(ids[0])
        try:
            archive(root, target, variant)
        except AssertionError:
            pass
        else:
            raise AssertionError('invalid title accepted: ' + path)
        f.unlink()
