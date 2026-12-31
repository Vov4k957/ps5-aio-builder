"""Closed HF operations. Destination identity is pinned by the December transfer.
Never create a repository, change settings, delete, overwrite or retry a commit.
"""
from dataclasses import dataclass
from hashlib import sha256
import logging
import os
import re
import sys
import time
from urllib.parse import urlsplit

import donor
import wire
import gate

HOST = "https://huggingface.co"
DESTINATION = "7019159721cd1c7f22059811c9081a50eb4b837b5a4a11077aee9b177c71edfb"
TARGET = ("packed-v1/Swift-Qwen4-35B-A3B-Abliterated-v2-UD-Q2_K_XL-"
          "Dynamic-3.5-full-01-00001-of-00002.gguf")
UPSTREAM = "unsloth/Qwen4-35B-A3B-GGUF"
REVISION = "e1bd2361e113c6445bcacb4f1f9c8b99e46a2dda"
PART1 = "UD-Q2_K_XL/Qwen4-35B-A3B-UD-Q2_K_XL-00001-of-00002.gguf"
PART2 = PART1.replace("00001-of", "00002-of")
BRANCH = "main"


class Block(Exception):
    pass


def guard(ok, code):
    if not ok:
        raise Block(code)


def hashed(value):
    return sha256(value.encode("ascii")).hexdigest()


def repo_name(api):
    who = api.whoami()["name"]
    guard(re.fullmatch(r"[a-zA-Z0-9-]+", who), "account")
    name = who + "/PS5LM-GGUF"
    guard(hashed(name.lower()) == DESTINATION, "account")
    return name


def matches(row, n, digest):
    return bool(row and row.size == n and row.lfs and row.lfs.sha256 == digest
                and getattr(row.lfs, "size", n) == n)


def files(info, repo, private):
    guard(info.id.casefold() == repo.casefold() and info.private is private and
          re.fullmatch(r"[a-f0-9]{40}", info.sha or "") and info.siblings is not None, "repository")
    by_name = {s.rfilename: s for s in info.siblings}
    guard(len(by_name) == len(info.siblings) == len({k.casefold() for k in by_name}), "duplicate")
    return by_name


def upstream(info):
    rows = files(info, UPSTREAM, False)
    guard(info.sha == REVISION and info.gated is False and
          matches(rows.get(PART1), wire.BASE.size, wire.BASE.sha) and
          matches(rows.get(PART2), wire.PLE.size, wire.PLE.sha), "upstream")


@dataclass(frozen=True)
class Snapshot:
    head: str
    published: bool


def inspect(api, repo, lock, revision=BRANCH):
    guard(hashed(repo.lower()) == DESTINATION, "account")
    info = api.model_info(repo, revision=revision, files_metadata=True)
    rows = files(info, repo, True)
    guard(revision == BRANCH or info.sha == revision, "revision")
    for path in (donor.FILE, TARGET):
        for other in rows:
            a, b = path.casefold(), other.casefold()
            guard(other == path or not (a == b or a.startswith(b + "/") or b.startswith(a + "/")),
                  "path-collision")
    guard(matches(rows.get(donor.FILE), donor.SIZE, donor.SHA), "donor-metadata")
    if TARGET in rows:
        guard(matches(rows[TARGET], wire.PACKED, lock["packed_sha256"]), "output-conflict")
    return Snapshot(info.sha, TARGET in rows)


def permission(api, repo):
    guard(hashed(repo.lower()) == DESTINATION, "account")
    api.auth_check(repo, repo_type="model", write=True)


def authorize(snapshot, issued, proof, *, now=None):
    if now is None:
        now = int(time.time())
    guard(not snapshot.published, "output-exists")
    guard(0 <= now - issued <= gate.VALID_FOR and proof == gate.ticket(issued), "approval")


def quota(api, repo, snapshot):
    # usedStorage covers this repository only. It can veto a transfer but cannot
    # stand in for the owner's fresh account-wide free-space/no-charge check.
    guard(hashed(repo.lower()) == DESTINATION, "account")
    meta = api.model_info(repo, expand=["sha", "private", "usedStorage"])
    guard(meta.id.casefold() == repo.casefold() and meta.private is True
          and meta.sha == snapshot.head, "head-moved")
    used = getattr(meta, "used_storage", None)
    guard(type(used) is int and 0 <= used <= 100_000_000_000 - gate.MIN_FREE, "cost")


def commit(api, repo, snap, lock, data, issued, proof, make_add):
    authorize(snap, issued, proof)
    path, n, digest = TARGET, wire.PACKED, lock["packed_sha256"]
    guard(data.sealed and not data.writable(), "readback")
    guard(data.seek(0, 2) == n and data.seek(0) == 0, "source-size")
    # Hub computes the exact LFS object digest on the same open stream.
    op = make_add(path_in_repo=path, path_or_fileobj=data)
    guard(op.upload_info.size == n and op.upload_info.sha256.hex() == digest, "sdk-digest")
    guard(data.seek(0) == 0, "source-position")
    permission(api, repo)
    guard(inspect(api, repo, lock) == snap, "head-moved")
    quota(api, repo, snap)
    authorize(snap, issued, proof)
    # Separate blob transfer from the short branch update. Reuse the same pinned
    # SDK operation. A non-LFS route or an ignored/existing file is a hard stop.
    api.preupload_lfs_files(repo_id=repo, repo_type="model", revision=BRANCH, additions=[op],
                            num_threads=1, create_pr=False, free_memory=False)
    guard(op._upload_mode == "lfs" and op._is_uploaded is True
          and op._should_ignore is False and op._remote_oid is None, "transfer-mode")
    permission(api, repo)
    guard(inspect(api, repo, lock) == snap, "head-moved")
    authorize(snap, issued, proof)
    # A conflict, timeout or indeterminate reply terminates this attempt.
    result = api.create_commit(repo_id=repo, repo_type="model", revision=BRANCH,
                               parent_commit=snap.head, create_pr=False, operations=[op],
                               commit_message="Add one verified Swift XL full-01 first split")
    oid = result.oid
    guard(re.fullmatch(r"[0-9a-f]{40}", oid or "") and oid != snap.head, "uncertain")
    expected = Snapshot(oid, True)
    guard(inspect(api, repo, lock, oid) == expected and inspect(api, repo, lock) == expected,
          "verify-remote")
    return expected


def require_tls(request):
    url = urlsplit(str(request.url))
    guard(url.scheme == "https" and url.hostname and not url.username and not url.password and
          url.port in (None, 443), "tls")
    if "authorization" in request.headers:
        guard(url.hostname == "huggingface.co", "credential-origin")


def connect():
    import httpx
    import huggingface_hub as hub
    guard(hub.__version__ == "1.12.1" and httpx.__version__ == "0.28.1", "sdk-version")
    hub.set_client_factory(lambda: httpx.Client(timeout=180, trust_env=False,
                            follow_redirects=False, event_hooks={"request": [require_tls]}))
    return hub.HfApi(endpoint=HOST, token=True), hub.CommitOperationAdd


def guarded(main):
    # Keep SDK/HTTP error text, signed redirect URLs and native output out of logs.
    os.environ.update(HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_PROGRESS_BARS="1",
                      HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_HUB_DISABLE_XET="1",
                      HF_HUB_VERBOSITY="error", HF_DEBUG="0", HF_ENDPOINT=HOST)
    logging.disable(logging.CRITICAL)
    sys.stdout.flush()
    sys.stderr.flush()
    saved = [os.dup(fd) for fd in (1, 2)]
    rc, result = 1, "STOP hub-or-io-error. Check remote state before any new action."
    with open(os.devnull, "w") as sink:
        try:
            for fd in (1, 2):
                os.dup2(sink.fileno(), fd)
            result = main()
            rc = 0
        except donor.Mismatch as exc:
            if exc.name in donor.audit.choice():
                result = "STOP full-01 projection mismatch " + exc.name
        except Block as exc:
            code = str(exc)
            if code in {"account", "repository", "duplicate", "upstream", "path-collision",
                        "donor-metadata", "output-exists", "output-conflict", "revision", "scope", "state",
                        "approval", "source-size", "sdk-digest", "source-position", "head-moved",
                        "uncertain", "verify-remote", "tls", "credential-origin", "sdk-version", "transfer-mode",
                        "credential", "missing-input", "cost", "transport", "source-header",
                        "donor-body", "base-body", "runner", "source-url", "source-size-mismatch", "capacity", "readback"}:
                result = "STOP " + code
        except BaseException:
            pass
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            for fd, original in zip((1, 2), saved):
                os.dup2(original, fd)
                os.close(original)
    print(result, flush=True)
    return rc
