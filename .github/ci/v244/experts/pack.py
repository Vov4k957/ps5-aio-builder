"""One forward source pass, one independent output pass. No local source GGUF."""
from hashlib import sha256
from pathlib import Path
import logging
import os
import shutil
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout as L

DESTINATION = "7019159721cd1c7f22059811c9081a50eb4b837b5a4a11077aee9b177c71edfb"
CHUNK = 1 << 20


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Stream:
    def __init__(self, chunks, limit=L.SOURCE_BYTES):
        self.chunks = iter(chunks)
        self.limit = limit
        self.data = memoryview(b"")
        self.used = 0
        self.digest = sha256()

    def take(self, count, save):
        require(0 <= count <= self.limit - self.used, "invalid source span")
        buf = bytearray(count if save else 0)
        pos = 0
        while pos < count:
            if not self.data:
                self.data = memoryview(next(self.chunks))
                require(0 < len(self.data) <= CHUNK, "invalid stream block")
            n = min(len(self.data), count - pos)
            block = self.data[:n]
            self.digest.update(block)
            if save:
                buf[pos:pos+n] = block
            self.data = self.data[n:]
            pos += n
            self.used += n
        return memoryview(buf)


def pack(chunks, dest):
    src = Stream(chunks)
    expected = {}
    with dest.open("xb") as out:
        out.write(L.header())
        for il, offsets in enumerate(L.OFFSETS):
            widths = L.widths(il)
            data = {}
            for p in sorted(range(3), key=offsets.__getitem__):
                src.take(offsets[p] - src.used, False)
                data[p] = src.take(256 * widths[p], True)
                for e in range(256):
                    expected[il, p, e] = sha256(data[p][e*widths[p]:(e+1)*widths[p]]).digest()
            for e in range(256):
                for p, width in enumerate(widths):
                    require(out.write(data[p][e*width:(e+1)*width]) == width, "short output")
            data.clear()
        src.take(L.SOURCE_BYTES - src.used, False)
        require(not src.data and next(src.chunks, None) is None and
                src.digest.hexdigest() == L.SOURCE_SHA, "wrong or partial source")
        require(out.tell() == L.PAGE + L.PAYLOAD, "invalid output size")
    return expected


def verify(path, expected):
    # Parse the directory rather than seeking using the writer's addresses.
    with path.open("rb") as f:
        h = f.read(4096)
        total = sha256(h)
        pos = 0

        def take(n):
            nonlocal pos
            require(0 <= n <= len(h)-pos, "header bounds")
            pos += n
            return h[pos-n:pos]

        def number(fmt):
            return struct.unpack("<"+fmt, take(struct.calcsize("<"+fmt)))[0]

        def string():
            return take(number("Q")).decode("ascii")

        require(take(4) == b"GGUF" and number("I") == 3 and number("Q") == 40 and
                number("Q") == 7, "header")
        fields = {}
        for _ in range(7):
            key, kind = string(), number("I")
            require(key not in fields and kind in (4, 8), "metadata type")
            fields[key] = number("I") if kind == 4 else string()
        require(fields["general.alignment"] == 4096 and
                fields["ps5lm.source_sha256"] == L.SOURCE_SHA and
                fields["ps5lm.layout"] == "v1:gate,up,down:256:identity" and
                fields["ps5lm.shapes"] == "gate=2048x512;up=2048x512;down=512x2048" and
                fields["ps5lm.types"] == "0-23:iq2_s,iq2_s,iq3_xxs;24-31:iq2_s,iq2_s,iq3_s;32-39:iq3_xxs,iq3_xxs,iq3_s" and
                fields["general.architecture"] == "ps5lm-experts" and h == L.header(), "metadata")
        require(len(expected) == 30720, "source index")
        for il in range(40):
            require(string() == f"blk.{il}.experts" and number("I") == 1, "layer name")
            size, kind, start = number("Q"), number("I"), number("Q")
            lengths = (328,328,392) if il < 24 else (328,328,440) if il < 32 else (392,392,440)
            require(kind == 24 and size == sum(lengths)*1024*256 and
                    start % 4096 == 0 and start+4096 == f.tell(), "layer geometry")
            for expert in range(256):
                for projection, kib in enumerate(lengths):
                    data = f.read(kib*1024)
                    require(len(data) == kib*1024 and sha256(data).digest() ==
                            expected[il, projection, expert], "incorrect expert bytes")
                    total.update(data)
        require(not any(h[pos:]) and f.tell() == 11_458_842_624 and not f.read(1), "file extent")
    return total.hexdigest()


def publish(remote_path, convert, validate, max_size, title, *, public_source=None):
    import httpx
    from huggingface_hub import HfApi, hf_hub_url
    api = HfApi(endpoint="https://huggingface.co", token=os.environ["HF_TOKEN"])
    repo = api.whoami()["name"] + "/PS5LM-GGUF"
    require(sha256(repo.lower().encode()).hexdigest() == DESTINATION, "wrong account")

    def snapshot():
        info = api.model_info(repo, files_metadata=True)
        require(info.private is True and info.id.lower() == repo.lower() and info.sha, "not private")
        files = {f.rfilename: f for f in info.siblings}
        if public_source is None:
            src = files[L.INPUT]
            require(src.size == L.SOURCE_BYTES and src.lfs and src.lfs.sha256 == L.SOURCE_SHA, "wrong source")
        return info.sha, files.get(remote_path)

    def check(file, digest):
        require(file and file.size == size and file.lfs and
                file.lfs.sha256 == digest, "output conflict or unverified transfer")

    rev, _ = snapshot()
    api.auth_check(repo, repo_type="model", write=True)
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
        # No local source shard or upload copy.
        margin = (768 << 20) if max_size > L.SOURCE_BYTES else (2 << 30)
        require(shutil.disk_usage(folder).free >= max_size + margin, "insufficient disk")
        output = Path(folder) / Path(remote_path).name
        headers = {"Authorization": "Bearer " + os.environ["HF_TOKEN"], "Accept-Encoding": "identity"}
        if public_source is None:
            url = hf_hub_url(repo, L.INPUT, revision=rev, endpoint="https://huggingface.co")
            with httpx.stream("GET", url, headers=headers, timeout=180, follow_redirects=True) as response:
                require(response.status_code == 200 and response.url.scheme == "https", "source unavailable")
                expected = convert(response.iter_bytes(chunk_size=CHUNK), output)
        else:
            # Public upstream gets neither a token nor the private repository name.
            expected = convert(public_source(), output)
        digest = validate(output, expected)
        size = output.stat().st_size
        require(0 < size <= max_size, "unexpected file size")
        with output.open("rb") as f:
            prefix = f.read(4096)
        current, previous = snapshot()
        if previous is not None:
            check(previous, digest)
        else:
            require(current == rev, "destination changed")
            api.upload_file(repo_id=repo, repo_type="model", path_or_fileobj=output,
                            path_in_repo=remote_path, parent_commit=rev,
                            commit_message="Add verified " + title)
        final, remote = snapshot()
        check(remote, digest)
        url = hf_hub_url(repo, remote_path, revision=final, endpoint="https://huggingface.co")
        with httpx.stream("GET", url, headers={**headers, "Range": "bytes=0-4095"},
                          timeout=90, follow_redirects=True) as response:
            require(response.status_code == 206 and response.url.scheme == "https" and
                    response.headers.get("content-range") == f"bytes 0-4095/{remote.size}" and
                    next(response.iter_bytes(chunk_size=4096)) == prefix, "private range read failed")
        # Keep account name and signed URLs out of public logs and artifacts.
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as out:
            print(f"Verified private GGUF · `{remote_path}` · {remote.size} bytes · "
                  f"SHA-256 `{digest}` · revision `{final}` · 30,720 projections", file=out)


def run(remote_path, convert, validate, max_size, title, *, public_source=None):
    logging.disable(logging.CRITICAL)
    try:
        publish(remote_path, convert, validate, max_size, title, public_source=public_source)
    except Exception as exc:
        # Remote exception strings can contain credentials and temporary URLs.
        print("Private transfer stopped:", type(exc).__name__, file=sys.stderr)
        if type(exc) is ValueError and exc.__traceback__.tb_next:
            tb = exc.__traceback__
            while tb.tb_next:
                tb = tb.tb_next
            if tb.tb_frame.f_code is require.__code__:
                print(str(exc), file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    run(L.OUTPUT, pack, verify, L.PAGE+L.PAYLOAD, "Swift IQ2_S expert-major GGUF")
