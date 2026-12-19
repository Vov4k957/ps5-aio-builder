"""No network, no model and no executable needed."""
import json
from pathlib import Path
import re
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import pack

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base.parent / 'v2312'))
# Feed the same QBench records through both parsers with v23.13 log tags.
old = runpy.run_path(str(base.parent / 'v2312/test.py'))
lines = [s.replace('PS5V23.12', 'PS5V23.13') for s in old['lines']]
assert old['parse'](lines)['version'] == '13'
assert old['audit'](old['m'], old['answer'], lines)['priced_pairs'] == 1
assert 'forecast' not in old['parse']([x.replace('input=300','input=299') for x in lines])
try:
    pack.verify(b'bad exe',pack.EXE_SHA)
except ValueError:
    pass
else:
    raise AssertionError('unverified CLI')
with TemporaryDirectory(prefix='PS5LM test ') as tmp:
    title = Path(tmp) / pack.TITLE
    (title / 'models').mkdir(parents=True)
    (title / 'sce_sys').mkdir()
    (title / 'eboot.bin').write_bytes(b'test')
    (title / 'sce_sys/param.json').write_text(json.dumps(dict(titleId=pack.TITLE,
        localizedParameters={'en-US': dict(titleName='PS5LM V23.13')})))
    ids = []
    def forge(argv,cwd,check):
        assert check and argv[1]=='convert' and argv[3:8]==['--to','pkg','--kraken','fast','-o']
        folder = Path(argv[2])
        assert folder.parent==cwd and folder!=title
        assert (folder / 'models/test.gguf').read_bytes()==b'GGUF'+bytes(24)
        marker = (folder / pack.STAMP).read_bytes()
        assert re.fullmatch(rb'PS5LM13\n[0-9a-f]{32}\n',marker)
        assert not (title / pack.STAMP).exists()
        ids.append(marker)
        Path(argv[-1]).write_bytes(b'package')
    with patch.object(pack,'get_cli',return_value='test'), patch.object(pack.subprocess,'run',side_effect=forge):
        try: pack.pack(title)
        except ValueError: pass
        else: raise AssertionError('no model')
        (title / 'models/test.gguf').write_bytes(b'GGUF'+bytes(24))
        one,two=pack.pack(title),pack.pack(title)
        assert one!=two and one.is_file() and two.is_file()
        assert len(ids)==2 and ids[0]!=ids[1]
        with patch.object(pack.subprocess,'run',side_effect=RuntimeError('test')):
            try: pack.pack(title)
            except RuntimeError: pass
            else: raise AssertionError('failed conversion accepted')
        assert sorted(Path(tmp).iterdir())==sorted((one,two,title))
        assert not (title / pack.STAMP).exists()
