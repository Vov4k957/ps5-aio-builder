"""Generate 0140 from the actual post-0139 sources on the disposable runner."""
import difflib
from pathlib import Path
import sys

import app
import cache
import checkpoint
import history
import network
import persistence
import sampling244
import stability
import stream
import sd2
import basekv
import reap

HERE = Path(__file__).resolve().parent
TRANSFORMS = {
    'include/llama.h': checkpoint.api,
    'src/llama-context.h': checkpoint.context_h,
    'tools/server/ps5lm-pair.hpp': checkpoint.pair,
    'tools/server/server-queue.h': checkpoint.queue,
    'tools/server/ps5lm-identity232.hpp': cache.identity,
    'tools/server/server-context.cpp': lambda s: basekv.context(reap.server(sd2.context(checkpoint.server(history.server(sampling244.server(cache.server(s))))))),
    'common/common.h': sampling244.params,
    'common/sampling.cpp': sampling244.sampler,
    'tools/server/server-slot-sched.h': lambda s: checkpoint.scheduler_h(cache.header(s)),
    'tools/server/server-slot-sched.cpp': lambda s: checkpoint.scheduler(history.scheduler(stability.scheduler(cache.scheduler(s)))),
    'tools/server/ps5lm-ssd.hpp': lambda s: checkpoint.ssd(history.ssd(s)),
    'common/chat.cpp': stability.chat,
    'tools/server/server-http.cpp': lambda s: sd2.http(network.http(s)),
    'tools/server/server.cpp': sd2.server,
    'tools/server/server-queue.cpp': lambda s: basekv.queue(sd2.queue(s)),
    'src/llama-mmap.cpp': stream.mmap,
    'src/llama-model.h': stream.model_h,
    'src/llama-model.cpp': stream.model,
    'src/llama-moe-cache.h': stream.moe_h,
    'src/llama-moe-cache.cpp': lambda s: reap.cache(stream.moe(s)),
    'src/llama-graph.cpp': reap.graph,
    'ggml/src/ggml-backend.cpp': reap.backend,
    'ggml/include/ps5lm-v22.h': reap.stamp,
    'ggml/include/ps5lm-v23.h': reap.telemetry,
    'tools/server/server-task.h': lambda s: basekv.task(reap.task(s)),
    'src/models/qwen4exp.cpp': stream.ple,
    'src/llama-context.cpp': lambda s: checkpoint.context(sampling244.context(stream.context(s))),
}


def install(root):
    llama = root/'third_party/llama.cpp'
    target = root/'patches/0140-ps5lm-hardening.patch'
    if not (root/'patches/0139-v24-4-a.patch').is_file() or target.exists():
        raise ValueError('expected 0139 and no previous hardening patch')
    persistence.check_framing((llama/'src/llama-context.cpp').read_text())
    chunks = []
    def emit(name, old, new):
        if not new.endswith('\n'):
            new += '\n'
        if new == old:
            raise ValueError('unchanged source '+name)
        chunks.extend(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                           'a/'+name if old else '/dev/null', 'b/'+name))
    header = 'ggml/include/ps5lm-weights244.hpp'
    if (llama/header).exists():
        raise ValueError('unexpected weight guard')
    emit(header, '', (HERE/'identity.hpp').read_text())
    for name, transform in TRANSFORMS.items():
        old = (llama/name).read_text()
        emit(name, old, transform(old))
    emit('ggml/include/ps5lm-menu6.hpp', '', sd2.text('menu6.hpp'))
    emit('ggml/include/ps5lm-base-kv.hpp', '', sd2.text('base-kv-io.hpp'))
    emit('ggml/include/ps5lm-sd2.hpp', '', sd2.text('sd2.hpp'))
    for name, source in reap.HEADERS.items():
        if (llama/name).exists():
            raise ValueError('unexpected expert telemetry header '+name)
        emit(name, '', (HERE/source).read_text())
    app.install(root/'ps5/app')
    sd2.title(root/'ps5/app')
    with target.open('x') as out:
        out.writelines(chunks)


if __name__ == '__main__':
    install(Path(sys.argv[1]).resolve())
