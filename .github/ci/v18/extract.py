from pathlib import Path
import sys
source,app,tmp=map(Path,sys.argv[1:])
s=source.read_text()
assert 'inc_pcell_ptr' not in s and s.count('kpool_lay->inc_valid = false;')>=3
def extract(file, start, stop):
    i=s.index(start)
    (tmp/file).write_text(s[i:s.index(stop,i)]+'\n')
extract('shadow.inc','mutable bool                     inc_valid','\n};')
extract('store.inc','lay.inc_valid = false;\n            lay.inc_pcell.assign','\n        } else {')
extract('copy.inc','std::memcpy(pcell, lay.inc_pcell.data()', 'inc_hit = true;')
extract('guard.inc','if (st.n_pool_real == sq_n_pool && sq_n_pool <= n_pool &&','uint32_t i_new = 0;')
a=app.read_text()
assert a.index('setenv("GGML_VK_PREALLOC_X"') < a.index('log_memory("at start"') < a.index('renderer.init()')
