"""Lossless v1 split header for the pinned UD 3.5 XL. Adapted from
v244 packed_main (172b4485) and the isolated UD codec (7906c33b).
Only the first split is accepted. Routing uses the logical directory.
"""
from dataclasses import dataclass
import hashlib
from math import prod
import struct
from types import SimpleNamespace


def require(ok, message):
    if not ok:
        raise ValueError(message)


ARCH = "ps5lm-swift-packed"
LAYOUT = "v1:gate,up,down:256:identity"
LIMIT = 64 << 20
NT = 911
U8, STRING, ARRAY, I8 = 0, 8, 9, 24
FIELDS = ("ps5lm.source_architecture", "ps5lm.source_sha256", "ps5lm.layout",
          "ps5lm.source_directory", "ps5lm.pad")


def enc(fmt, *v):
    return struct.pack("<" + fmt, *v)


def text(value):
    b = value.encode("utf8")
    return enc("Q", len(b)) + b


def field(key, value):
    if isinstance(value, bytes):
        return text(key) + enc("IIQ", ARRAY, U8, len(value)) + value
    return text(key) + enc("I", STRING) + text(value)


def directory_entry(name, dims, kind, offset):
    return text(name) + enc("I", len(dims)) + enc("Q"*len(dims), *dims) + enc("IQ", kind, offset)


class Header:
    """Bounded, lossless GGUF v3 reader. Keep token strings and other arrays opaque."""
    def __init__(self, data, packed=False, *, file_size):
        pos = 0
        data = memoryview(data)

        def take(n):
            nonlocal pos
            require(0 <= n <= len(data)-pos, "GGUF header bounds")
            pos += n
            return data[pos-n:pos]

        def number(fmt):
            return struct.unpack("<"+fmt, take(struct.calcsize("<"+fmt)))[0]

        def string():
            return bytes(take(number("Q"))).decode("utf8")

        def numeric(t):
            require(t in (0,1,2,3,4,5,6,7,10,11,12), "unknown GGUF value")
            return "BbHhIif?__Qqd"[t]

        def value(t):
            if t == STRING:
                return string()
            if t != ARRAY:
                return number(numeric(t))
            item, count = number("I"), number("Q")
            require(count <= 3_000_000, "GGUF array length")
            if item == STRING:
                for _ in range(count):
                    take(number("Q"))
                return None
            raw = take(count * struct.calcsize("<"+numeric(item)))
            return bytes(raw) if item == U8 else None

        count = NT
        require(bytes(take(4)) == b"GGUF" and
                number("I") == 3 and number("Q") == count, "GGUF model header")
        nk = number("Q")
        require(0 < nk < 100000, "metadata count")
        self.raw, self.meta = {}, {}
        for _ in range(nk):
            start = pos
            k = string()
            require(k not in self.meta, "duplicate metadata")
            self.meta[k] = value(number("I"))
            self.raw[k] = bytes(data[start:pos])
        m = self.meta
        require(m["general.architecture"] == (ARCH if packed else "qwen4exp") and
                m.get("general.alignment",32) == 32 and m["qwen4exp.block_count"] == 41 and
                m["qwen4exp.nextn_predict_layers"] == 1, "wrong model")
        require((m["split.no"],m["split.count"],m["split.tensors.count"]) == (0,2,912), "wrong split")
        start = pos
        self.tensors = {}
        for _ in range(count):
            name, nd = string(), number("I")
            require(name not in self.tensors and 1 <= nd <= 4, "tensor directory")
            dims = tuple(number("Q") for _ in range(nd))
            typ, off = number("I"), number("Q")
            require(all(dims) and off % 32 == 0, "tensor geometry")
            self.tensors[name] = (dims, typ, off)
        require("per_layer_token_embd.weight" not in self.tensors, "incorrect PLE placement")
        take((-pos) % 32)
        self.directory = bytes(data[start:pos])
        self.start = pos
        self.ordered = sorted(self.tensors, key=lambda k:self.tensors[k][2])
        self.spans = {}
        end = file_size - pos
        for name in reversed(self.ordered):
            offset = self.tensors[name][2]
            require(offset < end, "source tensor overlap")
            self.spans[name] = end-offset
            end = offset
        require(end == 0, "missing first tensor")

    def ordinary_meta(self, arch):
        values = [field(k,arch) if k == "general.architecture" else raw
                  for k,raw in self.raw.items() if k not in FIELDS]
        return len(values), b"".join(values)


def make_header(source, plan, profile):
    require(not set(FIELDS).intersection(source.meta), "already packed")
    nk, raw = source.ordinary_meta(ARCH)
    private = ("qwen4exp", profile.SOURCE_SHA, LAYOUT, source.directory)
    head = (enc("4sIQQ",b"GGUF",3,NT,nk+len(FIELDS)) + raw +
            b"".join(field(k,v) for k,v in zip(FIELDS[:-1],private)))
    entries = []
    offset = 0
    # Three opaque contiguous slices per layer keep the 911+1 split contract.
    # Their boundaries are NOT projection boundaries. Read the joined stream.
    for name in plan.values():
        n = source.spans[name]
        entries.append(directory_entry("ps5lm."+name,(n,),I8,offset))
        offset += n
    require(offset == profile.PAYLOAD, "packed size")
    skip = set(plan.values())
    for name in source.ordered:
        if name in skip:
            continue
        dims, kind, _ = source.tensors[name]
        entries.append(directory_entry(name,dims,kind,offset))
        offset += source.spans[name]
    require(offset == profile.SOURCE_BYTES-source.start, "body size")
    directory = b"".join(entries)
    padding = -(len(head)+len(field(FIELDS[-1],""))+len(directory)) % 4096
    result = head + field(FIELDS[-1],"."*padding) + directory
    require(len(result) % 4096 == 0 and len(result) < LIMIT, "aligned header")
    return result


@dataclass(frozen=True)
class Pin:
    size: int
    sha: str
    prefix: int
    header_sha: str


# Hugging Face Unsloth e1bd2361. Dec 28 replaces the BODY, same GGUF header.
BASE = Pin(16_161_538_144, "ba1ed0ef5fb65487e798b3cda07960e525329a6de4f99370507962f0cf124e70",
           11_006_560, "2769eb306ec68649a04acc90ed23395138715c1bf36727c37693c1f87ee33a51")


PLE = Pin(11_520_258_240, "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4",
          192, "32f2c96b5a92756a497112459f901baf16d8f3d27729c412b6cbd9b8dfd114ad")
PAYLOAD = 13_270_777_856
BODY = BASE.size - BASE.prefix
PACKED = 11_067_392 + BODY
PROJECTIONS = ("gate", "up", "down")
# ggml type -> (elements, bytes). general.file_type=10 is not a tensor type.
BLOCK = {0: (1, 4), 1: (1, 2), 8: (32, 34), 12: (256, 144), 13: (256, 176),
         14: (256, 210), 18: (256, 98), 20: (32, 18), 21: (256, 110),
         23: (256, 136), 30: (1, 2)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def parse(raw, pin):
    require(pin == BASE and len(raw) == pin.prefix and sha(raw) == pin.header_sha,
            "unrecognized source header")
    src = Header(raw, file_size=pin.size)
    require(src.start == len(raw) and pin.size - src.start == BODY, "header size")
    routes(src)
    return src


def routes(src):
    m = src.meta
    require(tuple(m["qwen4exp." + k] for k in ("embedding_length", "expert_count",
            "expert_used_count", "expert_feed_forward_length", "full_attention_interval"))
            == (2048, 256, 8, 512, 4) and m["general.file_type"] == 10, "model geometry")
    end = 0
    for name, (dims, kind, offset) in src.tensors.items():
        require(kind in BLOCK and offset == end and offset % 32 == 0, "offset/type " + name)
        block, size = BLOCK[kind]
        n = prod(dims) // block * size
        require(dims[0] % block == 0 and n == src.spans[name] and n % 32 == 0,
                "tensor size " + name)
        end += n
    require(end == BODY and len(src.tensors) == 911, "incomplete GGUF")
    plan = {}
    for i in range(40):
        down = 23 if 16 <= i < 24 or i >= 32 else 21
        for p, label in enumerate(PROJECTIONS):
            name = f"blk.{i}.ffn_{label}_exps.weight"
            dims = (512, 2048, 256) if p == 2 else (2048, 512, 256)
            require(src.tensors[name][:2] == (dims, (18, 18, down)[p]) and
                    src.spans[name] % (256 * 4096) == 0, "expert layout " + name)
            plan[i, p] = name
    require(sum(src.spans[n] for n in plan.values()) == PAYLOAD, "routed bytes")
    return plan


def packed_header(src, logical_sha):
    profile = SimpleNamespace(SOURCE_SHA=logical_sha, SOURCE_BYTES=src.start + BODY, PAYLOAD=PAYLOAD)
    return make_header(src, routes(src), profile)


def check_header(raw, original, src, logical_sha):
    """Reconstruct the original header including tokenizer, directory and padding."""
    packed = Header(raw, packed=True, file_size=PACKED)
    m = packed.meta
    require(packed.start == len(raw) == PACKED - BODY and packed.start % 4096 == 0
            and tuple(m)[-5:] == FIELDS and m["ps5lm.layout"] == LAYOUT
            and m["ps5lm.source_sha256"] == logical_sha and m["ps5lm.source_architecture"] == "qwen4exp"
            and len(m["ps5lm.pad"]) < 4096 and not m["ps5lm.pad"].strip("."), "packed metadata")
    nk, fields = packed.ordinary_meta("qwen4exp")
    require(enc("4sIQQ", b"GGUF", 3, 911, nk) + fields + m["ps5lm.source_directory"] == original,
            "logical source header mismatch")
    plan = routes(src)
    routed = set(plan.values())
    ordinary = [n for n in src.ordered if n not in routed]
    require(list(packed.tensors) == ["ps5lm." + n for n in plan.values()] + ordinary,
            "packed tensor order")
    cursor = 0
    for name in plan.values():
        n = src.spans[name]
        require(packed.tensors["ps5lm." + name] == ((n,), I8, cursor), "physical slice")
        cursor += n
    require(cursor == PAYLOAD and len(ordinary) == 791, "expert extent")
    for name in ordinary:
        require(packed.tensors[name] == (*src.tensors[name][:2], cursor)
                and packed.spans[name] == src.spans[name], "ordinary tensor " + name)
        cursor += src.spans[name]
    require(cursor == BODY, "body extent")
    return packed
