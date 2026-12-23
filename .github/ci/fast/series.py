"""CI only. Reuse a checked patch prefix when the fleet suffix is independent."""
from pathlib import Path
import hashlib
import os
import stat
import subprocess
import sys
import tempfile

script = Path("scripts/apply-patches.sh")
llama = Path("third_party/llama.cpp").resolve()


def git(*args):
    return subprocess.check_output(["git", *args])


def install():
    original = git("show", "HEAD:scripts/apply-patches.sh")
    marker = b"\npatches=()\n"
    if script.read_bytes() != original or original.count(marker) != 1:
        raise ValueError("unexpected upstream patch script")
    # Keep the upstream state digest, including its checks of untracked files.
    hook = rb'''
if [[ -f "$stamp" && "$(head -n 1 "$stamp")" == "$(state)" ]]; then
    if python3 "$GITHUB_WORKSPACE/.github/ci/fast/series.py" append "$tree" "$stamp" "$@"; then
        { state; cat "$stamp.next"; } > "$stamp"
        rm -f "$stamp.next"
        exit 0
    else
        rc=$?
        # Only a pre-mutation refusal may fall back to upstream.
        [[ $rc == 42 ]] || exit "$rc"
    fi
fi
'''
    script.write_bytes(original.replace(marker, hook + marker))


def files(patches):
    # Ask git for all paths regardless of diff format. Reject operations
    # that can also affect a second path not shown by --numstat.
    for patch in patches:
        data = patch.read_bytes()
        if b"\nrename from " in data or b"\ncopy from " in data:
            sys.exit(42)
    data = git("-C", llama, "apply", "--numstat", "-z", *patches)
    names = {row.split(b"\t", 2)[2] for row in data.split(b"\0") if row}
    if not names or b"" in names:
        sys.exit(42)
    return names


def append(tree, stamp, *paths):
    paths = [Path(p).resolve() for p in paths]
    fleet_dir = Path("patches/fleet").resolve()
    fleet = [p for p in paths if p.parent == fleet_dir]
    n = len(fleet)
    if (Path(tree).resolve() != llama or not n or paths[-n:] != fleet
            or any(not p.is_file() for p in paths)):
        sys.exit(42)
    old = Path(stamp).read_bytes().splitlines()[1:]
    current = git("hash-object", "--", *paths).splitlines()
    pos = len(old) - n
    if (len(current) != len(paths) or pos <= 0 or len(current) <= len(old)
            or old[:pos] != current[:pos] or old[-n:] != current[-n:]):
        sys.exit(42)
    new = paths[pos:-n]
    if files(new) & files(fleet):
        sys.exit(42)
    for patch in new:
        command = ["git", "-C", llama, "apply"]
        check = subprocess.run(command + ["--reverse", "--check", patch], stderr=subprocess.DEVNULL)
        if check.returncode:
            subprocess.run(command + [patch], check=True)
    Path(stamp + ".next").write_bytes(b"\n".join(current) + b"\n")
    print(f"Patch prefix verified, reused {len(old)}, inserted {len(new)} before fleet")


def manifest(root):
    result = {}
    for path in root.rglob("*"):
        rel = path.relative_to(root)
        if rel.parts[0] == ".git":
            continue
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            value = os.readlink(path)
        elif stat.S_ISREG(mode):
            with path.open("rb") as f:
                value = hashlib.file_digest(f, "sha256").digest()
        elif stat.S_ISDIR(mode):
            continue
        else:
            raise ValueError(f"unexpected file type at {rel}")
        result[rel] = (mode, value)
    return result


def verify(patches):
    # The native build sees the unmodified upstream helper. Never publish a
    # result that differs from a clean, ordered replay of all selected patches.
    script.write_bytes(git("show", "HEAD:scripts/apply-patches.sh"))
    with tempfile.TemporaryDirectory() as tmp:
        ref = Path(tmp) / "reference"
        git("-C", llama, "worktree", "add", "-q", "--detach", ref, "HEAD")
        try:
            subprocess.run(["bash", script, ref, *patches], check=True)
            actual, expected = manifest(llama), manifest(ref)
            if actual != expected:
                mismatch = sorted(p for p in actual.keys() | expected.keys()
                                  if actual.get(p) != expected.get(p))
                raise ValueError(f"patch replay disagrees at {mismatch[:5]}")
            print(f"Reference replay verified {len(actual)} paths, modes and contents")
        finally:
            git("-C", llama, "worktree", "remove", "--force", ref)


if __name__ == "__main__":
    if sys.argv[1] == "install":
        install()
    elif sys.argv[1] == "append":
        append(*sys.argv[2:])
    elif sys.argv[1] == "verify":
        verify(sys.argv[2:])
    else:
        raise SystemExit(2)
