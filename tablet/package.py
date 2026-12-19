#!/usr/bin/env python3
"""Stage Android runtime dependencies only. Never run foreign executables in CI."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

name, mode, skel = sys.argv[1:]
dest = Path(name)
bins = Path("upstream/build/bin")
ndk = Path(os.environ["ANDROID_NDK_ROOT"])
llvm = ndk / "toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf"
readelf = str(llvm) if llvm.exists() else "readelf"
system = {"libc.so", "libm.so", "libdl.so", "liblog.so", "libandroid.so",
          "libz.so", "libatomic.so", "libstdc++.so", "libmediandk.so", "libjnigraphics.so"}


def elf(path, machine):
    with path.open("rb") as f:
        hdr = f.read(20)
    if hdr[:4] != b"\x7fELF" or hdr[5] != 1 or struct.unpack_from("<H", hdr, 18)[0] != machine:
        raise ValueError(f"Wrong ELF target: {path}")


(dest / "bin").mkdir(parents=True)
(dest / "lib").mkdir()
pending = ["llama-bench", "llama-cli", "llama-server"]
seen = set()
while pending:
    item = pending.pop()
    if item in seen or item in system:
        continue
    if not re.fullmatch(r"[a-zA-Z0-9._+-]+", item) or item in (".", ".."):
        raise ValueError(item)
    seen.add(item)
    binary = bins / item
    if item == 'libc++_shared.so' and not binary.exists():
        binary = llvm.parent.parent / 'sysroot/usr/lib/aarch64-linux-android/libc++_shared.so'
        shutil.copyfile(ndk / 'NOTICE', dest / 'NOTICE-ndk')
    elf(binary, 183)
    folder = 'lib' if item.startswith("lib") else 'bin'
    shutil.copy(binary, dest / folder / item)
    deps = subprocess.check_output([readelf, '-d', str(binary)], text=True)
    pending.extend(re.findall(r"\(NEEDED\)[^\[]*\[([^\]]+)\]", deps))
backend = [n for n in seen if n.startswith('libggml-hexagon.so')]
if len(backend) != 1 or any(n.startswith(('libOpenCL', 'libvulkan')) for n in seen):
    raise ValueError(f"Unexpected dependency closure {seen}")
needle = f"tablet-htp: {mode} batch acknowledged".encode()
if needle not in (dest / 'lib' / backend[0]).read_bytes():
    raise ValueError("Missing patched backend marker")
elf(Path(skel), 164)
shutil.copy(skel, dest / "lib")
shutil.copyfile("upstream/LICENSE", dest / "LICENSE-llama.cpp")
if mode == "fastrpc":
    shutil.copyfile("donor/LICENSE", dest / "LICENSE-ggml-hexagon")
for f in ("run.sh", "README.md", "sources.json", "LICENSE-tandem"):
    shutil.copy(Path("tablet") / f, dest)
(dest / "variant").write_text(mode + "\n")
(dest / "revision").write_text(os.environ.get("GITHUB_SHA", "local") + "\n")
entries = []
for f in sorted(dest.rglob("*")):
    if f.is_file():
        entries.append(hashlib.sha256(f.read_bytes()).hexdigest() + "  " + str(f.relative_to(dest)))
(dest / "SHA256SUMS").write_text("\n".join(entries) + "\n")
print("\n".join(entries))
