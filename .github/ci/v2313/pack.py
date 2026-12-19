"""Final PS5LM package using the official Dump Forge CLI. Python 3.9+."""
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import urllib.request
from zipfile import ZipFile

BASE = Path(__file__).resolve().parent
TITLE = 'PPSA99575'
STAMP = 'ps5lm-pack.id'
RELEASE = 'ps5-dump-forge-0.5.4-windows-x86-64'
ZIP = RELEASE + '.zip'
URL = 'https://github.com/quer3q/ps5-dump-forge/releases/download/v0.5.4/' + ZIP
ZIP_SHA = '94bd7eb34b946aff91d6b33302d324ce244185d0b8bff6b3074ac46608277209'
EXE = 'ps5-dump-forge.exe'
EXE_SHA = 'c9e085714013f87c71e8ea6132a275aa63a1261a3644e211662c8ca34a0e71dd'

def verify(data, sha):
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError('Dump Forge 0.5.4 failed SHA-256 verification')
    return data

def get_cli(work):
    # An offline copy may be placed next to the launcher. Never run an
    # executable from the source folder or search the working directory.
    if (BASE / EXE).is_file():
        binary = (BASE / EXE).read_bytes()
    else:
        if (BASE / ZIP).is_file():
            data = (BASE / ZIP).read_bytes()
        else:
            print('Downloading Dump Forge 0.5.4 from GitHub...', flush=True)
            with urllib.request.urlopen(URL, timeout=60) as r:
                data = r.read(13552019)
        with ZipFile(io.BytesIO(verify(data, ZIP_SHA))) as z:
            binary = z.read(RELEASE + '/' + EXE)
    exe = work / EXE
    exe.write_bytes(verify(binary, EXE_SHA))
    return exe

def validate(title):
    if title.name != TITLE or not (title / 'eboot.bin').is_file():
        raise ValueError('Select the PPSA99575 directory containing eboot.bin')
    meta = json.loads((title / 'sce_sys/param.json').read_text(encoding='utf-8-sig'))
    name = meta['localizedParameters']['en-US']['titleName']
    if meta['titleId'] != TITLE or name not in ('PS5LM V23.13', 'PS5LM V23.13-control'):
        raise ValueError('PS5LM V23.13 required')
    if (title / STAMP).exists():
        raise ValueError('Unexpected package ID. Use a fresh PS5LM archive.')
    for path in title.rglob('*'):
        if path.is_symlink() or getattr(path.lstat(), 'st_file_attributes', 0) & 0x400:
            raise ValueError('Linked paths are not supported: ' + str(path))
    parts = {}
    for path in (title / 'models').iterdir():
        if path.name.startswith('.') or path.suffix.lower() != '.gguf' or not path.is_file():
            continue
        stat = path.stat()
        with path.open('rb') as f:
            if stat.st_size < 24 or f.read(4) != b'GGUF':
                raise ValueError('Invalid GGUF header: ' + path.name)
        parts[path] = (stat.st_size, stat.st_mtime_ns)
    if not parts:
        raise ValueError('Copy GGUF files into PPSA99575/models first')
    return name.replace(' ', '-'), parts

def pack(title):
    title = title.resolve(strict=True)
    name, parts = validate(title)
    nonce = secrets.token_hex(16)
    out = title.parent / (name + '-' + nonce[:12] + '.pkg')
    if out.exists():
        raise FileExistsError(out)
    # Stage only beside the title. On NTFS weights are hard-linked read-only
    # inputs to convert. No --delete-source, no persistent ID in the GUI tree.
    def stage_file(src, dst):
        if Path(src) in parts:
            try:
                os.link(src, dst)
                return dst
            except OSError:
                print('No hard links. Copying ' + Path(src).name, flush=True)
        return shutil.copyfile(src, dst)
    with TemporaryDirectory(prefix='ps5lm-', dir=title.parent) as tmp:
        root = Path(tmp)
        cli = get_cli(root)
        stage = root / TITLE
        shutil.copytree(title, stage, copy_function=stage_file)
        (stage / STAMP).write_bytes(('PS5LM13\n' + nonce + '\n').encode('ascii'))
        result = root / out.name
        subprocess.run([str(cli), 'convert', str(stage), '--to', 'pkg',
                        '--kraken', 'fast', '-o', str(result)], cwd=root, check=True)
        if not result.is_file() or not result.stat().st_size:
            raise RuntimeError('Dump Forge produced no PKG')
        if validate(title) != (name, parts):
            raise RuntimeError('Files changed during packaging. Run again.')
        if out.exists():
            raise FileExistsError(out)
        result.rename(out)
    return out

if __name__ == '__main__':
    try:
        if len(sys.argv) > 2:
            raise ValueError('Pass one PPSA99575 folder')
        print('PKG ready:', pack(Path(sys.argv[1]) if len(sys.argv) == 2 else BASE / TITLE))
    except Exception as e:
        print('Packaging failed:', e, file=sys.stderr)
        sys.exit(1)
