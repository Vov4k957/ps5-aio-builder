from pathlib import Path
import sys
from qbench import audit,layout
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'v23'))
import analyze

marker='1324567890abcdef'
call=dict(marker=marker,exact=True,xhigh=True,fresh=4,cache=296,output=4)
m=dict(version='1.5',benchmark='Q10',calls=[call],stage='completed',requests=1,
       format=False,completed=True,truncated=False,exact=True,elapsed_ms=1500)
answer='intro\n\n'+'\n'.join(f'{n}. []' for n in (1,3,5,7,9,12,14,16,18,20))
lines=['13.03.12 I PS5V23.12 run=331 at_ms=120 '+x for x in (
    'choice2311 task=2 attempt=0 src=2 past=296 predicted_us=4500 priced=1 input=300 full_est_us=9800',
    'live2312 task=2 rev=9 seed_ok=-1 min_ok=1',
    'exit2311 task=2 picked=2 closed=0 forced=0 observed=2 unavailable=0',
    'exit2311 task=2 picked=3 closed=1 forced=0 observed=3 unavailable=0',
    'tokens22 task=2 valid=1 thinking=2 other=1 markers=1 open=0',
    'end23 task=2 epoch=9 complete=1 cancelled=0',
    'bench_end2 task=2 marker='+marker+' output=4 fresh=4 cancelled=0',
    'timing2311 task=2 first_us=9200 route_us=3100 prefill_us=2300 total_us=12000',
    'depth2312 task=2 rev=9 depth_ok=1')]
r=audit(m,answer,lines)
assert r['layout']['prefix_lines']==2 and r['layout']['blank_prefix']==1 and not r['original_format']
assert layout(answer+'\nextra')['suffix_lines']==1
assert layout('1. []')['numbering']=='ambiguous_or_incomplete'
assert r['requests'][0]['forecast_error_us']==900
assert r['requests'][0]['picked']==3 and r['requests'][0]['closed']==1
assert r['requests'][0]['menu']['seed_ok']==-1
assert audit(m,answer,[lines[0].replace('input=300','input=301')]+lines[1:])['priced_pairs']==0
for bad in (lines[1:6],lines+[lines[6]],lines[:-1]+[lines[-1].replace('rev=9','rev=8')],
            [x.replace('cancelled=0','cancelled=1') for x in lines]):
    try:audit(m,answer,bad)
    except ValueError:pass
    else:raise AssertionError('unverified data')
def parse(lines):
    f=Path('test12.log')
    f.write_text('\n'.join(lines))
    data=dict(run=331,tasks={2:dict(epoch=9,execution={},batches={},cached=296,evaluated=4,thinking=2)},discarded=[],cancelled=[])
    analyze.logs(data,f)
    return data
data=parse(lines)
assert data['forecast']==dict(pairs=1,under=1,mean_absolute_us=900)
assert data['tasks'][2]['estimated_saving_us']==5300 and data['tasks'][2]['menu_observed']['depth_ok']==1
assert 'forecast' not in parse(lines+[lines[0]])
assert 'forecast' not in parse([x.replace('input=300','input=299') for x in lines])
assert 'forecast' not in parse([x.replace('attempt=0','attempt=1') for x in lines])
assert parse([x.replace('PS5V23.12','PS5V23.11') for x in lines])['version']=='11'
