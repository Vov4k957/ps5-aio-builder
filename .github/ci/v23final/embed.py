from pathlib import Path
import struct,sys
raw=Path(sys.argv[1]).read_bytes()
words=struct.unpack('<%dI'%(len(raw)//4),raw)
assert words[0]==0x07230203
lines=[','.join(hex(x) for x in words[i:i+8])+',' for i in range(0,len(words),8)]
name='ggml/src/ggml-vulkan/ps5lm-rows.inc'
if len(sys.argv)>2:
    Path(sys.argv[2]).write_text('\n'.join(lines)+'\n')
else:
    print(f'diff --git a/{name} b/{name}\nnew file mode 100644\n--- /dev/null\n+++ b/{name}\n@@ -0,0 +1,{len(lines)} @@')
    for line in lines:print('+'+line)
