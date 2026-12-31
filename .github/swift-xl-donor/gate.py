"""Allow-list the additive release. Only an explicit, first branch creation can run."""
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys
import time

BASE = "bbacaff65639a00da6c4f658b3d84ca8ac9b0dcf"
REPO = "Vov4k957/ps5-aio-builder"
BRANCH = "ci/swift-xl-donor-bbacaff"
ROOT = Path(__file__).resolve().parents[2]
PREFIX = ".github/swift-xl-donor/"
WORKFLOW = ".github/workflows/swift-xl-donor.yml"
FILES = {WORKFLOW} | {PREFIX + f for f in (
    "archive.py", "audit.py", "gate.py", "identity.json", "packer.py", "publish.py",
    "donor.py", "donor-map.json", "requirements.txt", "scratch.py", "selftest.py", "source.py", "wire.py"
)}
INDEX = PREFIX + "SHA256SUMS"
SUBJECT = "Swift XL donor one private output no-charge"
MIN_FREE = 18_000_000_000
VALID_FOR = 7200


def need(ok):
    if not ok:
        raise ValueError("release gate")


def verify(root=ROOT):
    directory = root / PREFIX
    need(not directory.is_symlink() and (root / INDEX).is_file() and not (root / INDEX).is_symlink())
    need({p.name for p in directory.iterdir()} ==
         {path[len(PREFIX):] for path in FILES | {INDEX} if path.startswith(PREFIX)})
    listing = []
    for rel in sorted(FILES):
        path = root / rel
        need(path.is_file() and not path.is_symlink() and path.resolve() == root.resolve() / rel
             and path.stat().st_size <= 256 * 1024)
        listing.append(sha256(path.read_bytes()).hexdigest() + "  " + rel + "\n")
    data = "".join(listing).encode("ascii")
    need(data == (root / INDEX).read_bytes())
    return sha256(data).hexdigest()


def git(*args):
    env = {k: os.environ[k] for k in ("PATH", "HOME", "SYSTEMROOT", "LANG") if k in os.environ}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT, timeout=30,
                                   stderr=subprocess.DEVNULL, env=env).decode("ascii").rstrip("\n")


def ticket(issued):
    # Binds an explicit owner acknowledgement to the complete reviewed release.
    # This is not a storage API, private ref, authentication mechanism, or key.
    return sha256(f"{SUBJECT}\n{verify()}\n{MIN_FREE}\n{issued}".encode("ascii")).hexdigest()


def subject(issued, free, no_charge, approved):
    need(free >= MIN_FREE and no_charge is True and approved is True)
    return f"{SUBJECT} {issued} {ticket(issued)}"


def check_subject(message, now):
    m = re.fullmatch(SUBJECT + r" ([0-9]{10}) ([0-9a-f]{64})", message)
    need(m and 0 <= now - int(m[1]) <= VALID_FOR and m[2] == ticket(int(m[1])))
    return int(m[1]), m[2]


def runner(environ):
    required = dict(GITHUB_REPOSITORY=REPO, GITHUB_REPOSITORY_ID="1439485465",
                    GITHUB_REF="refs/heads/" + BRANCH, GITHUB_RUN_ATTEMPT="1",
                    GITHUB_EVENT_NAME="push", GITHUB_ACTOR_ID="19770697", GITHUB_ACTIONS="true",
                    RUNNER_ENVIRONMENT="github-hosted", RUNNER_OS="Linux", RUNNER_ARCH="X64")
    need(all(environ.get(k) == v for k, v in required.items()))
    need(environ.get("RUNNER_DEBUG", "") != "1" and environ.get("ACTIONS_STEP_DEBUG", "") != "true")
    need(re.fullmatch(r"[a-f0-9]{40}", environ.get("GITHUB_SHA", "")))


def preflight():
    runner(os.environ)
    need(sys.version_info[:2] == (3, 12))
    head = os.environ["GITHUB_SHA"]
    need(git("rev-parse", "HEAD") == head and git("show", "-s", "--format=%P", "HEAD") == BASE)
    changed = git("diff", "--no-renames", "--name-only", "-z", BASE, head).rstrip("\0").split("\0")
    need(set(changed) == FILES | {INDEX} and len(changed) == len(FILES) + 1)
    need(not git("diff", "--name-only", head, "--", PREFIX, WORKFLOW))
    verify()
    return check_subject(git("show", "-s", "--format=%B", "HEAD"), int(time.time()))


if __name__ == "__main__":
    try:
        preflight()
    except Exception:
        sys.exit("STOP release guard")
    print("Release scope, base, checksums and runner confirmed.")
