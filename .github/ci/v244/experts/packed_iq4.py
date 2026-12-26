"""Convert andrewting Swift v2 IQ4_XS into one private Swift Packed v1 main shard.

The authenticated upstream GGUF contains PLE. Stream that tensor into a hash
of the canonical *second* shard and never write or upload a second copy.
"""
from dataclasses import dataclass, replace
from hashlib import sha256
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packed_main as main
from pack import CHUNK, Stream, require, run
from packed_main import Header, directory_entry, enc, text

MODEL = "Swift-Qwen4-35B-A3B-Abliterated"
REVISION = "283ac72fc536cc976e976cabead66300469597ad"
URL = f"https://huggingface.co/andrewting/{MODEL}-GGUF/resolve/{REVISION}/{MODEL}-IQ4_XS.gguf"
OUTPUT = f"packed-v1/{MODEL}-v2-IQ4_XS-00001-of-00002.gguf"
WHOLE_SIZE = 32_036_540_544
WHOLE_SHA = "674981d0147b60277b738143ee4ab6c15d4e9ba8b36788b4b89c831291855491"
HEAD_SIZE = 11_006_592
HEAD_SHA = "831ce4b48f76adb3a63dc937ee4e51d530cc0219e4d3c79d8fac355ebc8092cf"
PLE = "per_layer_token_embd.weight"
PLE_BYTES = 11_520_258_048
PLE_SHA = "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4"
FIRST_SIZE = 20_516_282_528
FIRST_HEADER_SHA = "1834bf39becd41f7839dbf8c1619af6911690d7a32475663ede22bdf640915b4"
PACKED_SIZE = 20_516_343_296
PROJECTIONS = ("gate", "up", "down")


@dataclass(frozen=True)
class IQ4:
    OFFSETS: tuple
    SOURCE_SHA: str
    SOURCE_BYTES = FIRST_SIZE
    PAYLOAD = 17_448_304_640

    @staticmethod
    def widths(layer):
        require(0 <= layer < 40, "invalid expert layer")
        # 4096 blocks per projection, IQ4_XS gate/up and Q4_K down.
        return 4096 * 136, 4096 * 136, 4096 * 144


def split_fields(index):
    return (text("split.no") + enc("IH", 2, index) +
            text("split.count") + enc("IH", 2, 2) +
            text("split.tensors.count") + enc("Ii", 5, 912))


def aligned(data):
    return data + bytes(-len(data) % 32)


def split_headers(raw):
    require(len(raw) == HEAD_SIZE and sha256(raw).hexdigest() == HEAD_SHA, "unexpected upstream header")
    whole = Header(raw, file_size=WHOLE_SIZE, whole=True)
    require(whole.start == HEAD_SIZE and list(whole.tensors) == whole.ordered, "noncanonical source order")
    dims, kind, offset = whole.tensors[PLE]
    require(dims == (128, 160003584) and kind == 20 and whole.spans[PLE] == PLE_BYTES and
            whole.start + offset == 432_673_408, "unexpected IQ4_NL PLE")
    second = aligned(enc("4sIQQ", b"GGUF", 3, 1, 3) + split_fields(1) + directory_entry(PLE, dims, kind, 0))
    require(len(second) == 192 and sha256(second).hexdigest() ==
            "32f2c96b5a92756a497112459f901baf16d8f3d27729c412b6cbd9b8dfd114ad", "PLE header")
    # Keep every remaining byte, including arbitrary tokenizer metadata and
    # the complete NextN layer. Only the directory offsets after PLE change.
    entries = []
    for name in whole.ordered:
        if name != PLE:
            shape, typ, off = whole.tensors[name]
            entries.append(directory_entry(name, shape, typ, off if off < offset else off - PLE_BYTES))
    first = aligned(enc("4sIQQ", b"GGUF", 3, main.NT, len(whole.raw) + 3) +
                    b"".join(whole.raw.values()) + split_fields(0) + b"".join(entries))
    require(len(first) + WHOLE_SIZE - HEAD_SIZE - PLE_BYTES == FIRST_SIZE and
            sha256(first).hexdigest() == FIRST_HEADER_SHA, "first shard header")
    logical = Header(first, file_size=FIRST_SIZE)
    require(logical.start == len(first) and list(logical.tensors) == logical.ordered and
            all(logical.spans[k] == whole.spans[k] for k in logical.ordered), "non-PLE span changed")
    offsets = tuple(tuple(logical.start + logical.tensors[f"blk.{il}.ffn_{part}_exps.weight"][2]
                          for part in PROJECTIONS) for il in range(40))
    profile = IQ4(offsets, "0"*64)
    plan = main.source_plan(logical, profile)
    require(len(plan) == 120 and len(logical.tensors) - len(plan) == 791 and
            all(max(a) < min(b) for a, b in zip(offsets, offsets[1:])), "expert order")
    return first, second, whole.start + offset, logical, profile


def public_chunks():
    """Resume only a confirmed byte prefix, always at the same public revision."""
    import httpx
    cursor = 0
    with httpx.Client(timeout=180, follow_redirects=True, headers={"Accept-Encoding": "identity"}) as client:
        for attempt in range(5):
            if attempt:
                time.sleep(2**attempt)
            try:
                headers = {"Range": f"bytes={cursor}-"} if cursor else {}
                with client.stream("GET", URL, headers=headers) as res:
                    if res.status_code in (408, 429, 500, 502, 503, 504):
                        continue
                    require(res.url.scheme == "https" and
                            ((not cursor and res.status_code == 200) or
                             (res.status_code == 206 and res.headers.get("content-range") ==
                              f"bytes {cursor}-{WHOLE_SIZE-1}/{WHOLE_SIZE}")), "upstream range mismatch")
                    for block in res.iter_bytes(chunk_size=CHUNK):
                        require(0 < len(block) <= WHOLE_SIZE - cursor, "upstream length")
                        cursor += len(block)
                        yield block
            except httpx.TransportError:
                pass
            if cursor == WHOLE_SIZE:
                return
    require(False, "incomplete public download")


def without_ple(src, first, second, at):
    for start in range(0, len(first), CHUNK):
        yield memoryview(first)[start:start+CHUNK]
    while src.used < at:
        yield src.take(min(CHUNK, at-src.used), True)
    digest = sha256(second)
    while src.used < at + PLE_BYTES:
        digest.update(src.take(min(CHUNK, at+PLE_BYTES-src.used), True))
    require(digest.hexdigest() == PLE_SHA, "PLE differs from the original second shard")
    print("Existing PLE verified, no second copy will be written.", flush=True)
    while src.used < WHOLE_SIZE:
        yield src.take(min(CHUNK, WHOLE_SIZE-src.used), True)
    require(not src.data and next(src.chunks, None) is None and src.digest.hexdigest() == WHOLE_SHA,
            "upstream GGUF checksum")


def convert(chunks, dest):
    src = Stream(chunks, WHOLE_SIZE)
    first, second, at, logical, profile = split_headers(src.take(HEAD_SIZE, True))
    stream = without_ple(src, first, second, at)
    # The canonical first-shard hash becomes known only at EOF. Reserve its
    # fixed-width field, then seal the header after both upstream hashes pass.
    provisional, digest = main.write_main(stream, dest, profile)
    profile = replace(profile, SOURCE_SHA=digest)
    header = main.make_header(logical, main.source_plan(logical, profile), profile)
    require(len(header) == len(provisional) and digest != "0"*64 and
            dest.stat().st_size == PACKED_SIZE, "invalid header update or size")
    with dest.open("r+b") as output:
        require(output.write(header) == len(header), "short header update")
    return header, profile


def verify(path, expected):
    header, profile = expected
    result = main.verify(path, header, profile)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as out:
        print("Verified andrewting IQ4_XS v2 and the complete existing PLE. "
              "No new PLE or PKG. First-shard SHA-256 before packing "
              f"\x60{profile.SOURCE_SHA}\x60. Logical size {FIRST_SIZE} bytes. "
              f"Packed expert bytes {profile.PAYLOAD}.", file=out)
    return result


if __name__ == "__main__":
    run(OUTPUT, convert, verify, PACKED_SIZE, "Swift IQ4_XS v2 packed main v1",
        public_source=public_chunks)
