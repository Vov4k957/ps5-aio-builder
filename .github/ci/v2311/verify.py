"""Regressions at the shader and cache boundaries. No model / no device access."""
import math,random,sys
from pathlib import Path
root=Path(sys.argv[1])
server=root/'tools/server'
ctx=(server/'server-context.cpp').read_text()
assert 'if(!slot.task || slot.task->isolated2311())return;' in ctx
assert 'if(task.isolated2311())task.params.cache_prompt=false;' in ctx
assert 'if(isolated2311){\n                        slot->prompt_clear();' in ctx
assert 'if (task->is_child() || task->is_stateless()' in ctx
assert 'return isolated2311() ||' in (server/'server-task.h').read_text()
assert 'if (exit2311::batch.chain == chain)' in (root/'src/llama-sampler.cpp').read_text()
shader=(root/'ggml/src/ggml-vulkan/vulkan-shaders/argsort.comp').read_text()
assert 'p.ncols == 256 && p.order != ASC && x == y && sh_idx_0.x < sh_idx_1.x' in shader
def check(values):
    # Replay the same compare/exchange order, including the reversed write.
    dst=list(enumerate(values))
    for i in range(1,9):
        k=1<<i
        j=k>>1
        while j:
            for a in range(256):
                b=a^j
                if b<=a:continue
                lo,hi=(b,a) if a&k else (a,b)
                x,y=dst[lo],dst[hi]
                if x[1]>y[1] or (x[1]==y[1] and x[0]<y[0]):dst[lo],dst[hi]=y,x
            j>>=1
    assert dst[::-1]==sorted(enumerate(values),key=lambda x:(-x[1],x[0]))
    return dst[-8][0]
check([1.]*256)
for a,b,v in [(180,252,.218139648),(106,127,.070007324)]:
    x=[1.]*7+[0.]*249
    x[a]=x[b]=v
    assert check(x)==a
    x[b]=math.nextafter(v,math.inf)
    assert check(x)==b
rng=random.Random(42)
for _ in range(40):check([rng.randrange(24) for _ in range(256)])
print('isolation wiring and 45 sorting cases OK')
