#!/usr/bin/env python3
"""Cache host compilations and split simple C++ compile+link commands into cacheable translation units."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

# Resolve the real compiler, preserving the driver name (c++ vs g++).
wrapper = Path(sys.argv[0]).absolute().parent
os.environ['PATH'] = os.pathsep.join(
    p for p in os.environ['PATH'].split(os.pathsep) if Path(p).absolute() != wrapper
)
compiler = shutil.which(Path(sys.argv[0]).name)
if not compiler:
    raise SystemExit('Missing host C++ compiler')
args = sys.argv[1:]

def original():
    os.execv(compiler, [compiler, *args])

def run(argv):
    result = subprocess.run(argv)
    if result.returncode:
        raise SystemExit(result.returncode if result.returncode > 0 else 128-result.returncode)

# Unknown invocations retain the original command line. In particular don't
# move flags across language switches, response files or linker state.
if (not args or args.count('-o') != 1 or not shutil.which('ccache')
        or any(a in args for a in ('-fsyntax-only', '-E', '-S', '-M', '-MM'))):
    original()
out = args.index('-o')
if '-c' in args and len(args) == 2 + out:
    os.execvp('ccache', ['ccache', compiler, *args])
if Path(compiler).name in ("clang", "gcc", "cc") or out != len(args)-2:
    original()
sources = []
flags = []
for i, arg in enumerate(args[:out]):
    if arg.startswith(('-I', '-D', '-U', '-std=', '-O', '-W', '-f')) or arg in ('-w', '-pthread'):
        if not arg.startswith('-Wl,'):
            flags.append(arg)
    elif arg.endswith(('.cpp', '.cc', '.cxx')) and not arg.startswith('-'):
        sources.append(i)
    elif not arg.endswith('.o'):
        original()
if not sources:
    original()
with tempfile.TemporaryDirectory(prefix='ps5lm-objects-') as tmp:
    link = args.copy()
    for i in sources:
        obj = str(Path(tmp)/f'{i}.o')
        run(['ccache', compiler, *flags, '-c', args[i], '-o', obj])
        link[i] = obj
    # Avoid passing preprocessor-only flags to the standalone linker driver.
    link = [a for a in link if not a.startswith(('-I', '-D', '-U', '-std='))]
    run([compiler, *link])
