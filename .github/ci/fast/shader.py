"""Cache the generator's C++ and dependency file together. Always let CMake
regenerate the common header. The first SPIR-V variant's depfile alone is
not enough to describe all variants, so hash the whole shader source tree.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def tree(directory):
    files = []
    for path in sorted(directory.rglob('*')):
        if path.is_symlink():
            raise ValueError('unexpected symlink in Vulkan sources')
        if path.is_file():
            files.append((str(path.relative_to(directory)), digest(path)))
    return hashlib.sha256(json.dumps(files).encode()).hexdigest()


def atomic(path, data):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            temp = Path(f.name)
            f.write(data)
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def generate(argv, cache, toolchain):
    def arg(key):
        return Path(argv[argv.index(key)+1])

    src = arg('--source')
    target = arg('--target-cpp')
    dep = Path(str(target)+'.d')
    # No timestamp shortcuts or cross-workspace depfile rewriting. The
    # generator binary includes its build flags and detected extensions.
    try:
        identity = [toolchain, digest(__file__), digest(argv[0]), digest(arg('--glslc')),
                    tree(src.parent), os.getcwd(), argv]
        key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
        entry = cache/src.name
        def signature(cpp, deps):
            h = hashlib.sha256(key.encode())
            h.update(len(cpp).to_bytes(8, 'big'))
            h.update(cpp)
            h.update(deps)
            return h.hexdigest().encode()
        try:
            cpp = (entry/'source').read_bytes()
            deps = (entry/'depfile').read_bytes()
            if cpp and deps and (entry/'hash').read_bytes() == signature(cpp, deps):
                atomic(target, cpp)
                atomic(dep, deps)
                print('Shader cache hit', src.name)
                return
        except OSError:
            pass
    except (OSError, ValueError) as error:
        print('Shader cache bypass:', error, file=sys.stderr)
        subprocess.run(argv, check=True)
        return
    target.unlink(missing_ok=True)
    dep.unlink(missing_ok=True)
    subprocess.run(argv, check=True)
    if not target.is_file():
        raise RuntimeError(f'missing shader output: {target}')
    # A generator failure must propagate. A cache write failure is harmless.
    try:
        if dep.is_file() and dep.stat().st_size and target.stat().st_size:
            cpp, deps = target.read_bytes(), dep.read_bytes()
            entry.mkdir(parents=True, exist_ok=True)
            atomic(entry/'source', cpp)
            atomic(entry/'depfile', deps)
            atomic(entry/'hash', signature(cpp, deps))
    except OSError as error:
        print('Could not cache shader:', error, file=sys.stderr)


if __name__ == '__main__':
    generate(sys.argv[1:], Path(os.environ['PS5LM_SHADER_CACHE']), os.environ['PS5LM_SHADER_ABI'])
