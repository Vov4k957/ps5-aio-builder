"""One private donor, one public base and at most one new private object."""
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import archive
import donor
import gate
import packer
import scratch
import source
import wire


def build(api, public, repo, snap, lock, out, issued, proof, add):
    # No public XL request or write transaction until the actual donor passes.
    archive.authorize(snap, issued, proof)
    archive.permission(api, repo)
    archive.quota(api, repo, snap)
    coords = donor.mapping()
    with source.source(repo, donor.FILE, snap.head, donor.SIZE, donor.SHA, private=True) as f:
        try:
            private = donor.read_private(f, out, lock, coords)
        except donor.Mismatch:
            raise
        except ValueError:
            raise archive.Block("donor-body") from None
    archive.guard(archive.inspect(api, repo, lock) == snap, "head-moved")
    archive.authorize(snap, issued, proof)
    archive.upstream(public.model_info(archive.UPSTREAM, revision=archive.REVISION,
                                       files_metadata=True, timeout=60))
    with source.source(archive.UPSTREAM, archive.PART1, archive.REVISION,
                       wire.BASE.size, wire.BASE.sha) as f:
        try:
            result = donor.complete(f, out, private, lock, coords)
        except ValueError:
            raise archive.Block("base-body") from None
    archive.guard(result["bytes"] == wire.PACKED and
                  result["packed_sha256"] == lock["packed_sha256"] and
                  result["logical_sha256"] == lock["logical_sha256"] and
                  result["routes_sha256"] == lock["routes_sha256"] and
                  result["map_sha256"] == lock["map_sha256"], "readback")
    archive.commit(api, repo, snap, lock, out, issued, proof, add)
    return result


def execute():
    issued, proof = gate.preflight()
    lock = packer.identity()
    os.umask(0o077)
    root = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    archive.guard(root.is_dir() and not root.is_relative_to(gate.ROOT), "runner")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp)
        os.environ["HF_HOME"] = str(folder / "hub")
        api, add = archive.connect()
        repo = archive.repo_name(api)
        snap = archive.inspect(api, repo, lock)
        archive.authorize(snap, issued, proof)
        from huggingface_hub import HfApi
        public = HfApi(endpoint=archive.HOST, token=False)
        from contextlib import ExitStack
        with ExitStack() as stack:
            try:
                out = stack.enter_context(scratch.scratch(folder))
            except (OSError, ValueError):
                raise archive.Block("capacity") from None
            result = build(api, public, repo, snap, lock, out, issued, proof, add)
    return ("One private first split verified. " + str(result["bytes"]) + " bytes. SHA256 " +
            result["packed_sha256"] + ". Reconstructed SHA256 " + result["logical_sha256"] +
            ". 90 full-01 digests, aggregate, 821 unchanged and 30720 expert slices verified.")


if __name__ == "__main__":
    sys.exit(archive.guarded(execute))
