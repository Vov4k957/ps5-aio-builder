"""Create the title ZIP for Dump Forge on PS5 after native verification."""
import json
import os
from pathlib import Path
import re
import secrets
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

TITLE = 'PPSA99575'
CONTENT = 'UP9000-PPSA99575_00-PS5LMVULKAN00001'
STAMP = TITLE + '/ps5lm-pack.id'
README = Path(__file__).with_name('README-RU.txt')
EXECUTABLES = ('eboot.bin', 'sce_module/libc.prx')


def numbered(variant):
    return re.fullmatch(r'v[0-9]+(?:[.]r[0-9]+)?(?:-control)?', variant)


def release_title(variant):
    return ('PS5 LM ' if numbered(variant) else 'PS5LM ') + variant


def release_filename(variant):
    return ('PS5 LM ' if numbered(variant) else 'PS5LM-') + variant + '.zip'


def archive(root, output, variant):
    param = json.loads((root / 'sce_sys/param.json').read_text())
    if root.name != TITLE or param['titleId'] != TITLE or param['contentId'] != CONTENT:
        raise ValueError('Unexpected PS5LM package identity, refusing to publish')
    identity = {key: param[key] for key in ('titleId', 'contentId', 'contentVersion', 'masterVersion')}
    if 'PS5LM_BUILD_NUMBER' in os.environ:
        number = int(os.environ['PS5LM_BUILD_NUMBER'])
        attempt = int(os.environ['PS5LM_BUILD_ATTEMPT'])
        expected = f'01.{11+number-60:03d}.{attempt-1:03d}'
        if (param['contentVersion'] != expected or param['masterVersion'] != '01.00'
                or not re.fullmatch(r'01\.[0-9]{3}\.[0-9]{3}', expected)):
            raise ValueError('packaged version differs from the Actions build')
        print('Archive', variant, expected)
    assert param['localizedParameters']['en-US']['titleName'] == release_title(variant)
    models = root / 'models'
    models.mkdir(exist_ok=True)
    experts = root / 'experts'
    if experts.is_symlink() or (experts.exists() and (not experts.is_dir() or any(experts.iterdir()))):
        raise ValueError('The release archive must not contain expert weights')
    config = root / 'config'
    assert not config.exists() or (config.is_dir() and not any(config.iterdir()))
    assert not any(models.iterdir())
    for rel in EXECUTABLES:
        f = root / rel
        assert f.is_file() and not f.is_symlink() and f.stat().st_size > 0
        f.chmod(0o755)

    # Generate after cache restores, even for a rerun of the same commit.
    # Only the ZIP gets the ID. Never reuse a marker from the build tree.
    marker = b'PS5LM13\n' + secrets.token_hex(16).encode('ascii') + b'\n'
    info = ZipInfo(STAMP)
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    with ZipFile(output, 'w', ZIP_DEFLATED) as z:
        z.write(README, README.name)
        for path in sorted(root.rglob('*')):
            assert path.name.lower() not in ('app-args.txt', 'env.txt', 'ps5lm-pack.id')
            assert path.suffix.lower() not in ('.cmd', '.bat', '.ps1', '.py', '.gguf')
            if path not in (config, experts):
                z.write(path, path.relative_to(root.parent))
        z.writestr(info, marker)
    with ZipFile(output) as z:
        assert z.testzip() is None
        packed = json.loads(z.read(TITLE + '/sce_sys/param.json'))
        if packed['localizedParameters']['en-US']['titleName'] != release_title(variant):
            raise ValueError('Title changed during archiving')
        if any(packed.get(k) != v for k, v in identity.items()):
            raise ValueError('Package identity changed during archiving')
        names = z.namelist()
        assert z.getinfo(README.name).file_size > 0
        assert names.count(STAMP) == 1 and z.read(STAMP) == marker
        assert re.fullmatch(rb'PS5LM13\n[0-9a-f]{32}\n', z.read(STAMP))
        assert (z.getinfo(STAMP).external_attr >> 16) & 0o777 == 0o644
        for rel in EXECUTABLES:
            e = z.getinfo(TITLE + '/' + rel)
            assert e.create_system == 3 and (e.external_attr >> 16) & 0o777 == 0o755
            assert e.file_size > 0
        assert z.getinfo(TITLE + '/models/').is_dir()
        assert not any(n.startswith(TITLE + '/experts/') for n in names)
        assert not any(n.startswith(TITLE + '/config/') for n in names)
    return identity


if __name__ == '__main__':
    variant = sys.argv[1]
    identity = archive(Path('build/app-ps5/title') / TITLE, release_filename(variant), variant)
    report = Path('build/native-ci/result.json')
    result = json.loads(report.read_text())
    result.update(package_identity=identity, variant=variant, iq_grid=os.environ['IQ_GRID_0109'], ftp=os.environ['PS5LM_V19_FTP'])
    report.write_text(json.dumps(result, indent=2) + '\n')
