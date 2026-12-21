"""Deliver the pinned 24.4-A GGUFs. Never create or change repository visibility."""
import hashlib
import os
from pathlib import Path
import sys
import time

# Do not put the private account or model URL into public workflow logs.
DESTINATION = "7019159721cd1c7f22059811c9081a50eb4b837b5a4a11077aee9b177c71edfb"
PREFIX = "v24.4-A/"
FILES = {
    "PS5LM-SwiftAgent-DFlash2-Q8_0.gguf": (431112416, "b361a8ea4df5234a3b541c0a8bfb1d06d3eaa841a3626636dd01457a91859971"),
    "PS5LM-SwiftAgent-DFlash2-BF16.gguf": (801472736, "cc86fd8e54e0a78c94175f039d3041d6bf24d1231dfd63e096be020b975122ab"),
    "PS5LM-Fable5-LoRA-F16.gguf": (100302208, "52713f1f176c4a798cc247c814bf9afa846a784b86defc6fc169c82abe3a2c74"),
    "PS5LM-OmkarV1-DFlash2-Q8_0.gguf": (431112416, "70c26f37db6e2a805cb5bb157fd9be3991ca9b552079c6b06c427f247031d1ba"),
    "PS5LM-OmkarV1-DFlash2-BF16.gguf": (801472736, "24713fd93fced3ea0be7fba0c74248e603ecbbd795534b17d1b4ed5c794cdf92"),
    "PS5LM-OmkarV3-DFlash2-Q8_0.gguf": (431112416, "bb4f3dca9eb4046969259c534c09188c0ac728c0ba0f286d1de0e7671e865f48"),
    "PS5LM-OmkarV3-DFlash2-BF16.gguf": (801472736, "644708e0a3ebfac5b88d521e2dae4a73dd53759efde58a8be3090c82eb4fba9a"),
    "PS5LM-SwiftMaxDense-LoRA-F16.gguf": (100302272, "a3c0311e68a1a957204fee56809eab4423f57744d6b03d39e3a0b4c2a3823452"),
    "PS5LM-SuperLogic-DFlash2-Q4_0.gguf": (233587520, "09f24bef58f8f4d2ff0cd05c576ff717e1cbede775f1bd6b04a7784f16ec2f72"),
}


if os.getenv("DRAFT_TENCENT_B8") == "1":
    FILES = {
        "PS5LM-Tencent-DSpine2-b8-Q8_0.gguf": (662293536,"d7f67b592062cc00a8c719f8c5874698687c652ccf0bbc426c92f80147de9862"),
    }


class Refused(Exception):
    """Only static, safe messages are sent to Actions."""


def require(condition, reason):
    if not condition:
        raise Refused(reason)



def destination(api):
    repo = api.whoami()["name"] + "/PS5LM-GGUF"
    require(hashlib.sha256(repo.lower().encode()).hexdigest() == DESTINATION,
            "The token belongs to a different account.")
    return repo



def inspect(api, repo):
    info = api.model_info(repo, revision="main", files_metadata=True)
    require(info.id.lower() == repo.lower() and info.private is True,
            "Private destination not confirmed. Stopping.")
    require(info.sha and info.siblings is not None, "Missing repository metadata.")
    entries = {item.rfilename: item for item in info.siblings}
    missing = []
    for name, (size, digest) in FILES.items():
        entry = entries.get(PREFIX + name)
        if entry is None:
            missing.append(name)
        else:
            require(entry.size == size and entry.lfs and entry.lfs.sha256 == digest,
                    "Existing file differs. Refusing to overwrite " + name)
    return info.sha, missing


def sources():
    files = {}
    folder = Path("incoming")
    for p in folder.rglob("*"):
        require(not p.is_symlink(), "Unexpected symlink.")
        if not p.is_file() or p.suffix != ".gguf":
            continue
        require(p.name in FILES and p.name not in files, "Unknown or duplicate GGUF.")
        size, digest = FILES[p.name]
        require(p.stat().st_size == size and size > 100_000_000, "Unexpected byte count.")
        with p.open("rb") as stream:
            require(stream.read(4) == b"GGUF", "Invalid GGUF header.")
            stream.seek(0)
            require(hashlib.file_digest(stream, "sha256").hexdigest() == digest,
                    "Source SHA-256 mismatch for " + p.name)
        files[p.name] = p
    require(files.keys() == FILES.keys(), "Missing source GGUF.")
    return files


def main():
    mode = sys.argv[1]
    if mode == "local":
        sources()
        return "source bytes and SHA-256 verified"
    token = os.environ.get("HF_TOKEN")
    require(token, "Missing HF_TOKEN repository secret.")
    from huggingface_hub import HfApi, CommitOperationAdd
    api = HfApi(endpoint="https://huggingface.co", token=token)
    repo = destination(api)
    head, missing = inspect(api, repo)
    if missing:
        api.auth_check(repo, repo_type="model", write=True)
    if mode == "check":
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print("needed=" + ("true" if missing else "false"), file=out)
        return "ready" if missing else "already present"
    require(mode == "publish", "Unexpected operation.")
    if missing:
        files = sources()
        head, missing = inspect(api, repo)
        if missing:
            operations = [CommitOperationAdd(path_in_repo=PREFIX + key, path_or_fileobj=files[key])
                          for key in missing]
            api.create_commit(repo_id=repo, repo_type="model", revision="main", parent_commit=head,
                              operations=operations, commit_message="Add 24.4-A PS5LM GGUF modules")
    for delay in (0, 2, 5, 10, 20):
        time.sleep(delay)
        _, missing = inspect(api, repo)
        if not missing:
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
                for key, (size, digest) in FILES.items():
                    print(f"- {key} · private · {size} bytes · SHA-256 `{digest}`", file=out)
            return f"verified · private · {len(FILES)} GGUF · {sum(x[0] for x in FILES.values())} bytes · SHA-256 matches"
    raise Refused("Remote metadata not confirmed.")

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
