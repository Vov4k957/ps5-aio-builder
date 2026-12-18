from pathlib import Path
import sys
ll,tmp=map(Path,sys.argv[1:])
model=(ll/'src/llama-model.cpp').read_text()
moe=(ll/'src/llama-moe-cache.cpp').read_text()
i=model.index('struct ps5_ampr_cb {')
j=model.index('\n};',model.index('struct ps5_apr_engine {',i))+3
k=moe.index('struct moe_cache_lru {')
(tmp/'native.inc').write_text('extern "C" {\n'+model[i:j]+'\n'+moe[k:moe.index('\n};',k)+3]+'\n')
