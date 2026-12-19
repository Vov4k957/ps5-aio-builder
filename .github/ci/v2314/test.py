"""Use the patched transfer loop and check the same log readers as v23.13."""
from pathlib import Path
import runpy
import sys

ci = Path(__file__).resolve().parent
loader = (Path(sys.argv[1]) / 'src/llama-model-loader.cpp').read_text()
assert 'if (use_mmap || check_tensors)' in loader
assert 'return ring.open(dev, host_buft, wide2314, max_alignment, legacy_size);' in loader
a = loader.index('                    size_t offset = weight->offs;', loader.index('                if (upload_backend) {'))
b = loader.index('                } else {\n                    // with direct IO', a)
Path('transfer.inc').write_text(loader[a:b])

sys.path.insert(0, str(ci.parent / 'v2312'))
old = runpy.run_path(str(ci.parent / 'v2312/test.py'))
lines = [s.replace('PS5V23.12', 'PS5V23.14') for s in old['lines']]
lines.insert(0, 'PS5V23.14 run=331 at_ms=20 upload2314 requested=2x2 actual=2x2 chunks=1222')
assert old['parse'](lines)['version'] == '14'
assert old['audit'](old['m'], old['answer'], lines)['priced_pairs'] == 1
assert 'forecast' not in old['parse']([x.replace('input=300','input=299') for x in lines])
