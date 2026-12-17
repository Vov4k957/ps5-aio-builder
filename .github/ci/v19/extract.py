from pathlib import Path
import sys
server, tmp, ci=map(Path,sys.argv[1:])
h=(server/'server-slot-sched.h').read_text()
c=(server/'server-slot-sched.cpp').read_text()
def part(src,a,b):
    start=src.index(a)
    return src[start:src.index(b,start)]+'\n'
def function(src,a):
    return part(src,a,'\n}')+'}\n'
(tmp/'state.inc').write_text(part(h,'struct server_prompt_reuse {','// Refcounted')+
    part(h,'struct server_prompt_cache_state {','    uint32_t disk_park_parts')+
    part(h,'    ps5lm19::Seal seal19;', '    size_t disk_size() const')+
    '    size_t disk_size() const {return disk_size_tgt+disk_size_dft+disk_ckpt_size;}\n};\n')
(tmp/'load.inc').write_text(function(c,'server_prompt_reuse server_prompt::get_reuse(')+
    part(c,'struct thread_join_guard {','\n};')+'};\n'+
    ''.join(function(c,x) for x in ('static bool verify18(', 'static bool pair_files18(', 'static bool full_pair18(', 'bool server_prompt_cache::load(')))
(tmp/'pins.inc').write_text(part((ci.parent/'v14/test.cpp').read_text(),'struct Point {','static void hints()'))
