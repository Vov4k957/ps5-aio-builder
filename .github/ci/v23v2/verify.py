"""Host-only consistency checks. No network, no benchmark generation."""
from pathlib import Path
import sys
ci=Path(__file__).resolve().parent
sys.path.insert(0,str(ci.parent/'v23'))
import analyze
f=Path("quant-v22.tsv")
stream=f.read_text()
assert '\nU2\t' in stream
for marker,version in [('U2','final-v2'),('M','final')]:
    seq=stream.replace('\nU2\t','\n'+marker+'\t').splitlines(True)
    seq.insert(1,'M\tPS5LM_SEED\t42\n')
    r=analyze.parse(iter(seq))
    assert r['menu']['PS5LM_SEED']=='42' and r['tasks'][2]['execution']
    src=Path("flow.log").read_text().replace('PS5V23.final-v2 run=',f'PS5V23.{version} run=')
    log=Path("version.log")
    log.write_text(src)
    analyze.logs(r,log)
    assert set(r['tasks'])=={2,3} and [x['task'] for x in r['cancelled']]==[1,4,9]
    missing=analyze.parse(iter(x for x in seq if not x.startswith(marker+'\t2\t')))
    analyze.logs(missing,log)
    assert 2 in missing['discarded']
    invalid=analyze.parse(iter(x.replace(marker+'\t2\t2\t',marker+'\t2\t999\t') for x in seq))
    assert 2 in invalid['discarded']
print('Analysis: legacy M, U2, cancellation and missing/wrong epoch checks passed')
