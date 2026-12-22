"""Private analysis input from successful PS5 title compilations only."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import zipfile

ws = Path(os.environ["GITHUB_WORKSPACE"])
root = ws / "ps5lm"
stage = ws / ".ps5ide"
src = {".cpp", ".c", ".cxx", ".cc", ".c++"}
headers = {".h", ".hpp", ".hh", ".hxx", ".inc", ".inl", ".ipp", ".tpp", ".def"}
trees = ("ps5/app", "third_party/llama.cpp", "third_party/ps5-homebrew-ui/src",
         "third_party/ps5-homebrew-ui/third_party", "build/app-ps5/llama")
omit = {"tests", "examples", "node_modules", "cmakefiles", "cmakescratch", "compileridc",
        "compileridcxx", "title", "sdk", "models-data", "bin", "secrets", "credentials"}
sensitive = re.compile(r'(?i)private.key|api[_-]?key=|authorization[:=]|access.token=|password=|-----BEGIN .*PRIVATE KEY')

def sha(b):
    return hashlib.sha256(b).hexdigest()

def encode(x):
    return (json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"))+"\n").encode()

def absolute(name):
    return Path(os.path.abspath(name))

def expand(args, limits, level=0):
    if level > 5:
        raise ValueError()
    for arg in args:
        limits[0] -= len(arg)+1
        if limits[0] < 0:
            raise ValueError()
        if arg.startswith("@"):
            p = absolute(arg[1:])
            if not p.resolve().is_relative_to(root) or p.stat().st_size > 1048576:
                raise ValueError()
            yield from expand(shlex.split(p.read_text()), limits, level+1)
        else:
            yield arg

def record(argv):
    args = list(expand(argv, [2097152]))
    if "-c" not in args or any("CMakeScratch" in a or "CompilerId" in a for a in args):
        return
    sources = [absolute(a) for a in args[1:] if not a.startswith("-") and Path(a).suffix.lower() in src]
    if len(sources) != 1 or not sources[0].is_relative_to(root) or not Path.cwd().is_relative_to(root):
        raise ValueError()
    if any(sensitive.search(a) or "\n" in a or "\r" in a for a in args):
        raise ValueError()
    row = dict(file=str(sources[0]), directory=os.getcwd(), arguments=args)
    if "-o" in args:
        row["output"] = str(absolute(args[args.index("-o")+1]))
    with tempfile.NamedTemporaryFile(dir=stage/"rows",delete=False) as f:
        f.write(encode(row))

def command(*args):
    return subprocess.check_output(args, stderr=subprocess.DEVNULL, timeout=15, text=True).strip()

def revision(p):
    try:
        if (p/".git").exists():
            return command("git","-C",str(p),"rev-parse","HEAD")
    except (OSError,subprocess.SubprocessError):
        pass
    return None

def external_dirs(row):
    args = row["arguments"]
    for i,a in enumerate(args[:-1]):
        for key in ("--sysroot=", "-isysroot", "-isystem", "-idirafter", "-iquote", "-I", "-resource-dir="):
            if a.startswith(key):
                val = a[len(key):] or args[i+1]
                p = absolute(Path(row["directory"])/val)
                if not any(p.is_relative_to(root/t) for t in trees):
                    yield str(p)
                break

def anchors(index, label, content):
    # Candidate provenance only. A matching literal does not prove execution.
    patch = label.endswith((".patch",".diff"))
    for number,line in enumerate(content.splitlines(),1):
        if patch:
            if not line.startswith(b"+") or line.startswith(b"+++"):
                continue
            line=line[1:]
        text=line.strip()
        if 28<=len(text)<=1536 and (len(index)<180000 or text in index):
            loc=index.setdefault(text,[])
            if len(loc)<4:
                loc.append([label,number])

def matches(index, source):
    for number,line in enumerate(source.splitlines(),1):
        possible=index.get(line.strip())
        if possible and len(possible)<=3:
            yield [number,possible]

def export():
    rows, skipped, files, missing, case = [], set(), {}, set(), set()
    for p in (stage/"rows").iterdir():
        try:
            rows.append(json.loads(p.read_bytes()))
        except ValueError:
            missing.add("malformed_record")
    if not rows:
        raise ValueError("No compiler records")
    if (stage/"incomplete").exists():
        missing.add("recorder_failure")
    rows.sort(key=encode)
    db = encode(rows)
    built = {r["file"] for r in rows}
    essential = ["ps5/app/"+s+".cpp" for s in ("main","settings","dashboard")]
    missing.update(n for n in essential if str(root/n) not in built)
    cmake = root/"build/app-ps5/llama/compile_commands.json"
    declared = set()
    if cmake.is_file():
        for row in json.loads(cmake.read_bytes()):
            declared.add(str(absolute(Path(row["directory"])/row["file"])))
    else:
        missing.add("no_cmake_reference")
    inputs, candidates, origins = {}, {}, {}
    for folder in (ws/".github/ci", root/"patches", root/"scripts"):
        for p in folder.rglob("*"):
            if p.suffix in {".patch",".py",".sh",".diff",".hpp",".cpp",".h",".c",".cmake"} and p.is_file() and p.resolve()==p:
                path = str(p.relative_to(ws))
                payload = p.read_bytes()
                inputs[path] = sha(payload)
                if len(payload)<=4194304:
                    anchors(candidates,path,payload)
    # Hash the actual workflow from sparse checkout. Do not copy workflow or SDK.
    wf = (stage/"workflow").read_bytes()
    anchors(candidates,".github/workflows/ps5lm-context.yml",wf)
    steps = re.findall(r'\.github/ci/(v[0-9a-z]+/prepare\.sh)', wf.decode())
    deps = sorted({v for r in rows for v in external_dirs(r)})
    fingerprints = {}
    for s in deps:
        d=Path(s)
        if not d.is_relative_to(root) or not d.is_dir():
            continue
        for marker in ("include/vulkan/vulkan.h","vulkan/vulkan.h","stdio.h","stdlib.h","vector","include/stdio.h","c++/v1/vector","include/c++/v1/vector"):
            p=d/marker
            if p.is_file() and p.resolve().is_relative_to(root) and p.stat().st_size<=2097152:
                fingerprints[str(p)] = sha(p.read_bytes())
    paths = set()
    for tree in trees:
        for directory, children, names in os.walk(root/tree,followlinks=False):
            children[:] = [s for s in children if not s.startswith(".") and s.lower() not in omit]
            for name in names:
                p=Path(directory)/name
                if p.suffix.lower() in headers|{".comp",".glsl"} or str(p) in built:
                    paths.add(p)
    total=0
    with zipfile.ZipFile(stage/"data.zip","x",zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for p in sorted(paths):
            rel=p.relative_to(root).as_posix()
            if p.resolve()!=p or not p.is_file() or p.stat().st_size>16777216 or rel.casefold() in case:
                skipped.add(rel)
                continue
            b=p.read_bytes()
            if b"\0" in b or b"-----BEGIN PRIVATE KEY" in b:
                skipped.add(rel)
                continue
            total+=len(b)
            if total>314572800 or len(files)>=20000:
                raise ValueError("CLion export budget")
            case.add(rel.casefold())
            files[rel]=sha(b)
            if rel.startswith(("ps5/app/","third_party/llama.cpp/")) and len(b)<=4194304:
                hints=list(matches(candidates,b))
                if hints:
                    origins[rel]=hints
            z.writestr("source/"+rel,b)
        unfetched=sorted(n for n in built if str(Path(n).relative_to(root)) not in files)
        vk = root/".deps/src/PS5_Vulkan"
        meta=dict(schema=1, root=str(root), build=json.loads((stage/"build.json").read_bytes()),
                  git={str(p.relative_to(root)):revision(p) for p in
                       (root,root/"third_party/llama.cpp",root/"third_party/ps5-homebrew-ui",vk,vk/".deps/native/ps5-payload-sdk")},
                  compiler=command("clang","--version").splitlines()[0],
                  pins=(ws/".github/ci/fast/pins.sh").read_text().splitlines(),
                  generator_inputs=inputs, preparation_order=steps, workflow_sha256=sha(wf),
                  database=sha(db), files=files, external_dirs=deps, external_samples=fingerprints,
                  coverage=dict(commands=len(rows), sources=len(built), missing=sorted(missing),
                                skipped=sorted(skipped), outside_snapshot=unfetched,
                                cmake_declared_only=sorted(declared-built),
                                scope="PS5 title only, no host tools or Mesa build, external headers unverified"))
        hints=encode(origins)
        if len(hints)<=8388608:
            meta["origin_candidates"]=origins
        else:
            meta["coverage"]["missing"].append("origin_index_over_budget")
        z.writestr("compile_commands.json",db)
        z.writestr("snapshot.json",encode(meta))

if __name__=="__main__":
    if sys.argv[1]=="record":
        record(sys.argv[2:])
    elif sys.argv[1]=="export":
        export()
    else:
        raise SystemExit(2)
