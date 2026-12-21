from pathlib import Path
import sys
k=bytes.fromhex(Path(sys.argv[1]).read_text().strip())
if len(k)!=32 or not any(k):raise ValueError('bad public key')
Path(sys.argv[2]).write_text('#pragma once\n#include <stdint.h>\ninline constexpr uint8_t link_owner_key[32]={'+','.join(str(x) for x in k)+'};\n')
