"""Cache a shader and its depfile together. Keep every shared input for
all variants, even if the first SPIR-V depfile mentions only some of them.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def tree(src):
    directory = src.parent
    files = {}
    siblings = []
    per_source = src.suffix == '.comp' and src.is_file()
    for path in sorted(directory.rglob('*')):
        if path.is_symlink():
            raise ValueError('unexpected symlink in Vulkan sources')
        if not path.is_file():
            continue
        name = path.relative_to(directory).as_posix()
        if path != src and path.suffix == '.comp':
            siblings.append(name)
            continue
        # The pinned generator compiles one --source per invocation. Keep
        # *all* shared inputs, including includes under inactive #if branches.
        # Only omit sibling .comp contents if every possible include is a
        # simple in-tree shared file. Otherwise keep the full directory hash.
        if path == src or path.suffix == '.glsl':
            data = path.read_bytes()
            files[name] = hashlib.sha256(data).hexdigest()
            data = data.replace(b'\\\r\n', b'').replace(b'\\\n', b'')
            for line in data.splitlines():
                if b'#' not in line or b'include' not in line:
                    continue
                match = re.fullmatch(rb'\s*#\s*include\s+"([\w.-]+\.glsl)"\s*(?://.*)?', line)
                if not match or not (path.parent / os.fsdecode(match[1])).is_file():
                    per_source = False
                    break
        else:
            files[name] = digest(path)
    for name in siblings:
        files[name] = None if per_source else digest(directory / name)
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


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
                    tree(src), os.getcwd(), argv]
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
