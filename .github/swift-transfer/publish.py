"""Publish only the two approved Swift v2 first shards. Never create a repo."""
import hashlib
import os
from pathlib import Path
import sys
import time

# Do not put the private account or model URL into public workflow logs.
DESTINATION = "7019159721cd1c7f22059811c9081a50eb4b837b5a4a11077aee9b177c71edfb"
SHARDS = {
    "IQ2_S": (14020075488, "3c9904f4b51fe6df328a21b0e5efce3d70caa2660b1c8cfd3f8061c7142d7554"),
    "Q2_K_XL": (16161538016, "6d0180d9aaa58d45e02812fbe0d8dbf6a4a0da922eafc7e691f5530e84ca4c2a"),
}


class Refused(Exception):
    """Only static, safe messages are sent to Actions."""


def require(condition, reason):
    if not condition:
        raise Refused(reason)


def local_file(folder, size, expected):
    paths = list(folder.rglob("*"))
    require(not any(p.is_symlink() for p in paths), "Unexpected symlink.")
    files = [p for p in paths if p.is_file()]
    require(len(files) == 1, "Expected exactly one downloaded file.")
    path = files[0]
    require(path.stat().st_size == size, "Unexpected file size.")
    with path.open("rb") as stream:
        require(stream.read(4) == b"GGUF", "Missing GGUF signature.")
        stream.seek(0)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    require(digest == expected, "Local SHA-256 mismatch.")
    return path


def destination(api):
    repo = api.whoami()["name"] + "/PS5LM-GGUF"
    require(hashlib.sha256(repo.lower().encode()).hexdigest() == DESTINATION,
            "The token belongs to a different account.")
    return repo


def inspect(api, repo, name, size, digest):
    info = api.model_info(repo, files_metadata=True)
    require(info.id.lower() == repo.lower() and info.private is True,
            "Private destination not confirmed. Stopping.")
    require(info.sha and info.siblings is not None, "Missing repository metadata.")
    for entry in info.siblings:
        if entry.rfilename == name:
            require(entry.size == size and entry.lfs and entry.lfs.sha256 == digest,
                    "Existing remote file differs. Refusing to overwrite.")
            return info.sha, True
    return info.sha, False


def transfer(api, quant, mode, folder):
    size, digest = SHARDS[quant]
    name = f"Swift-Qwen4-35B-A3B-Abliterated-v2-{quant}-00001-of-00002.gguf"
    repo = destination(api)
    _, exists = inspect(api, repo, name, size, digest)
    if exists:
        return "verified"
    api.auth_check(repo, repo_type="model", write=True)
    if mode == "check":
        return "ready"
    require(mode == "upload", "Unexpected operation.")
    path = local_file(folder, size, digest)
    # The two jobs may finish concurrently. Never replace a different file.
    for attempt in range(3):
        head, exists = inspect(api, repo, name, size, digest)
        if exists:
            return "verified"
        try:
            api.upload_file(repo_id=repo, repo_type="model", path_or_fileobj=path,
                            path_in_repo=name, parent_commit=head,
                            commit_message=f"Add verified Swift v2 {quant} first shard")
        except Exception as err:
            status = getattr(getattr(err, "response", None), "status_code", None)
            if status in (400, 409, 412) and attempt < 2:
                new_head, exists = inspect(api, repo, name, size, digest)
                if exists:
                    return "verified"
                if new_head != head:
                    time.sleep(2)
                    continue
            raise
        for delay in (0, 2, 5, 10):
            time.sleep(delay)
            if inspect(api, repo, name, size, digest)[1]:
                return "verified"
        raise Refused("Remote SHA-256 could not be confirmed.")
    raise Refused("Concurrent changes to the destination.")


def main():
    token = os.environ.get("HF_TOKEN")
    require(token, "Missing HF_TOKEN repository secret.")
    from huggingface_hub import HfApi
    api = HfApi(endpoint="https://huggingface.co", token=token)
    quant = os.environ["QUANT"]
    result = transfer(api, quant, sys.argv[1], Path("incoming"))
    if sys.argv[1] == "check":
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print("needed=" + ("true" if result == "ready" else "false"), file=out)
    if result == "verified":
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            print(f"**{quant}** · private file verified · {SHARDS[quant][0]} bytes · SHA-256 `{SHARDS[quant][1]}`", file=out)
    return result


if __name__ == "__main__":
    # Suppress third-party output, including HTTP error bodies and signed URLs.
    with os.fdopen(os.dup(1), "w") as report, open(os.devnull, "w") as sink:
        os.dup2(sink.fileno(), 1)
        os.dup2(sink.fileno(), 2)
        try:
            outcome = main()
        except Refused as err:
            print("::error::" + str(err), file=report)
            sys.exit(1)
        except Exception as err:
            status = getattr(getattr(err, "response", None), "status_code", None)
            code = f" HTTP {status}" if isinstance(status, int) else ""
            print(f"::error::Hub {sys.argv[1]} failed ({type(err).__name__}{code}). "
                  "Check token scope, private repository and storage.", file=report)
            sys.exit(1)
        print("Private Hub check: " + outcome, file=report)
