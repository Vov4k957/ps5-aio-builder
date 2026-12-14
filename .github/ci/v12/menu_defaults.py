"""Capture the console's menu before a build, or compile the checked-in defaults in CI."""
import argparse
import ftplib
import io
import json
from pathlib import Path
import re

folder = Path(__file__).resolve().parent
defaults = folder / 'menu-defaults.json'


def unique(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError("Duplicate menu key")
    return obj


def decode(data):
    if not 0 < len(data) <= 16384:
        raise ValueError('Invalid menu snapshot size')
    return json.loads(data.decode('utf-8'), object_pairs_hook=unique)


def capture(host):
    # Executed on the controlling computer, never on a GitHub runner.
    with ftplib.FTP(timeout=6) as ftp:
        ftp.connect(host, 2121)
        ftp.login()
        ftp.voidcmd('TYPE I')
        name = '/data/PS5LM/menu-snapshot.json'
        if not 0 < ftp.size(name) <= 16384:
            raise ValueError('Missing or oversized menu snapshot')
        data = io.BytesIO()
        ftp.retrbinary('RETR ' + name, data.write)
    return decode(data.getvalue())


def validate(obj, schema):
    if set(obj) != {'version', 'menu', 'ui'} or type(obj['version']) is not int or obj['version'] != 1:
        raise ValueError('Unsupported menu')
    menu, ui = obj['menu'], obj['ui']
    if not isinstance(menu, dict) or set(menu) != set(schema):
        raise ValueError('Menu keys do not match this build')
    for key, value in menu.items():
        if not isinstance(value, str) or value not in schema[key]:
            raise ValueError('Invalid menu choice for ' + key)
    if menu['--cache-disk'] == 'off' and int(menu['--ctx-checkpoints']) > 2:
        raise ValueError('Too many RAM checkpoints')
    flags = {'sounds', 'tools', 'introspect', 'report_kernel_log'}
    if (not isinstance(ui, dict) or set(ui) != flags | {'scratch_limit_gib'} or
            any(type(ui[k]) is not bool for k in flags) or type(ui['scratch_limit_gib']) is not int or
            ui['scratch_limit_gib'] not in (1, 2, 5, 10, 20)):
        raise ValueError('Invalid dashboard settings')


def main():
    cli = argparse.ArgumentParser()
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument('--console', metavar='HOST')
    group.add_argument('--snapshot', type=Path)
    group.add_argument('--header', type=Path)
    args = cli.parse_args()
    if args.header:
        # Read the actual menu choices after patch application.
        s = args.header.with_name('profile11.hpp').read_text()
    else:
        s = (folder/'profile.patch').read_text()
        # The menu table is in the patch as a complete block.
        s = '\n'.join(x[1:] for x in s.splitlines() if x.startswith(('+',' ')))
    schema = {k: v.split() for k,v in re.findall(r'^\s*\{\s*"[^"]+","([^"]+)","([^"]+)"',s,re.M)}
    factory = decode(defaults.read_bytes())
    validate(factory, schema)
    if args.header:
        # Only allowlisted ASCII choices get embedded in the executable.
        payload = json.dumps(factory, separators=(',', ':'))
        if ')menu"' in payload:
            raise ValueError('Malformed defaults')
        args.header.write_text('R"menu(' + payload + ')menu"\n')
        return
    obj = capture(args.console) if args.console else decode(args.snapshot.read_bytes())
    status = obj.pop('phase', None)
    if status not in ('ready', 'pending'):
        raise ValueError('Check the console before building: no valid ready/pending snapshot')
    validate(obj,schema)
    print('PS5LM menu:', status)
    for part in ('menu', 'ui'):
        for key, value in factory[part].items():
            if obj[part][key] != value:
                print(key, value, '->', obj[part][key])
    temp = defaults.with_suffix('.tmp')
    temp.write_text(json.dumps(obj,indent=2)+'\n')
    temp.replace(defaults)


if __name__ == '__main__':
    main()
