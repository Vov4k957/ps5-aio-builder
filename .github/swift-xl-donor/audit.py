"""Second reader. No import from the writer or its GGUF implementation.
Table parser adapted from the audited b761fab7. Directory offsets are absolute.
"""
from dataclasses import dataclass
import hashlib
import json
from math import prod
import re
import struct


@dataclass(frozen=True)
class Pin:
    size: int
    sha: str
    prefix: int
    header_sha: str


@dataclass(frozen=True)
class Entry:
    at: int
    n: int
    dims: tuple
    kind: int


BASE = Pin(16_161_538_144, "ba1ed0ef5fb65487e798b3cda07960e525329a6de4f99370507962f0cf124e70",
           11_006_560, "2769eb306ec68649a04acc90ed23395138715c1bf36727c37693c1f87ee33a51")


HEAD = 11_067_392
SIZE = 16_161_598_976
BASE_PACKED_HEAD = "4a132057115d62cef9891f80c063bf2272e2c88ee93eaa5cf9f8b2a4a75f98b2"


UNITS = {0: (1, 4), 1: (1, 2), 8: (32, 34), 12: (256, 144), 13: (256, 176),
         14: (256, 210), 18: (256, 98), 20: (32, 18), 21: (256, 110),
         23: (256, 136), 24: (1, 1), 30: (1, 2)}
FIRST_BASE = "blk.0.ffn_gate_inp.weight"


FIRST_PACKED = "ps5lm.blk.0.ffn_gate_exps.weight"


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tag(name):
    return struct.pack("<Q", len(name)) + name.encode("ascii")


def packed_claim(data):
    # The only variable in the canonical plus90 header is the 64-byte claim.
    key = tag("ps5lm.source_sha256") + struct.pack("<IQ", 8, 64)
    need(len(data) == HEAD and data.count(key) == 1, "packed header")
    pos = data.index(key) + len(key)
    value = data[pos:pos+64]
    need(re.fullmatch(b"[a-f0-9]{64}", value), "invalid logical claim")
    normalized = data[:pos] + BASE.sha.encode("ascii") + data[pos+64:]
    expected = BASE_PACKED_HEAD
    need(sha(normalized) == expected, "noncanonical packed header")
    return value.decode("ascii")


def directory(data, size, first):
    """Parse only the tensor table of a previously pinned GGUF v3."""
    need(struct.unpack_from("<4sIQ", data) == (b"GGUF", 3, 911), "GGUF header")
    pos = data.rindex(tag(first))
    cursor = len(data)
    index = {}
    for _ in range(911):
        length, = struct.unpack_from("<Q", data, pos)
        pos += 8
        need(0 < length < 256, "tensor name length")
        name = data[pos:pos+length].decode("ascii")
        pos += length
        rank, = struct.unpack_from("<I", data, pos)
        pos += 4
        need(name not in index and 1 <= rank <= 4, "tensor rank or duplicate")
        dims = struct.unpack_from("<" + "Q"*rank, data, pos)
        pos += rank*8
        kind, off = struct.unpack_from("<IQ", data, pos)
        pos += 12
        need(kind in UNITS and all(dims), "type or shape")
        block, unit = UNITS[kind]
        n = prod(dims) // block * unit
        need(dims[0] % block == 0 and n % 32 == 0 and off+len(data) == cursor,
             "gap, overlap or quantization block " + name)
        index[name] = Entry(cursor, n, dims, kind)
        cursor += n
    need(0 <= len(data)-pos < 32 and not any(data[pos:]) and cursor == size, "directory extent")
    return index


def physical(index, pk):
    """Build absolute (first, width, count, stride) runs from the wire directory."""
    names = list(pk)
    runs = {}
    for layer in range(40):
        group = names[3*layer:3*layer+3]
        first = pk[group[0]].at
        stride = sum(pk[k].n for k in group) // 256
        at = first
        for key, label in zip(group, ("gate", "up", "down")):
            name = f"blk.{layer}.ffn_{label}_exps.weight"
            row = pk[key]
            src = index[name]
            need(key == "ps5lm."+name and row.kind == 24 and row.dims == (src.n,)
                 and src.n == row.n and src.dims[-1] == 256 and row.n % (4096*256) == 0,
                 "expert run " + key)
            width = row.n // 256
            runs[name] = at, width, 256, stride
            at += width
        need(at == first + stride and first + 256*stride == pk[names[3*layer+3]].at,
             "expert boundary")
    need(names[120:] == [k for k in index if k not in runs] and len(names) == 911,
         "ordinary tensor order")
    for name in names[120:]:
        a, b = pk[name], index[name]
        need((a.dims, a.kind, a.n) == (b.dims, b.kind, b.n), "ordinary tensor " + name)
        runs[name] = a.at, a.n, 1, 0
    return runs


ROUTE_DIGEST = "8249167098a85faaea11d338d1602a5bcc2873d2dbd246ef48d32f27c37cd39e"
PAYLOAD = 13_270_777_856


def choice():
    """Expected writer order and GGML types, derived without the fragment table."""
    names = {}
    for layer in range(10, 40):
        prefix = f"blk.{layer}."
        names[prefix + ("attn_output" if (layer + 1) % 4 == 0 else "ssm_out") + ".weight"] = 8
        names[prefix + "ffn_down_shexp.weight"] = 13
        names[prefix + "ffn_down_exps.weight"] = 21 if layer in (*range(10, 16), *range(24, 32)) else 23
    return names


def check_runs(index, runs, fragments, lock):
    chosen = choice()
    need(list(fragments) == list(chosen) and len(lock["fragments"]) == 90, "selection identity")
    need(set(lock["replaced_xl"]) == set(chosen)
         and set(lock["unchanged"]) == set(index) - set(chosen)
         and len(lock["unchanged"]) == 821, "partition")
    cursor = 0
    for name, kind in chosen.items():
        f, entry = fragments[name], index[name]
        need((f["offset"], f["size"], f["xl_at"], f["ggml"]) ==
             (cursor, entry.n, entry.at, entry.kind) and kind == entry.kind
             and f["sha256"] != lock["replaced_xl"][name], "selected origin")
        cursor += entry.n
    need(cursor == 4_185_522_176 == lock["full01_bytes"] and
         BASE.size - BASE.prefix - cursor == lock["preserved_bytes"], "byte totals")
    routes = hashlib.sha256()
    cursor = HEAD
    count = 0
    for layer in range(40):
        iq4 = layer in (*range(16, 24), *range(32, 40))
        widths = (401408, 401408, 557056 if iq4 else 450560)
        types = (18, 18, 23 if iq4 else 21)
        for expert in range(256):
            for slot, label in enumerate(("gate", "up", "down")):
                k = f"blk.{layer}.ffn_{label}_exps.weight"
                first, width, n, stride = runs[k]
                row = index[k]
                source = row.at + expert * width
                dims = (512, 2048, 256) if slot == 2 else (2048, 512, 256)
                need((row.dims, row.kind, n, width, stride) ==
                     (dims, types[slot], 256, widths[slot], sum(widths)), "geometry")
                need(cursor == first + expert * stride and cursor % 4096 == width % 4096 == 0
                     and source % 32 == 0 and source + width <= row.at + row.n, "expert address")
                routes.update(struct.pack("<IIIQQQ", layer, expert, slot, source, cursor, width))
                cursor += width
                count += 1
    need(count == 30_720 and cursor == HEAD + PAYLOAD
         and routes.hexdigest() == ROUTE_DIGEST == lock["routes_sha256"], "route proof")
    provenance = []
    ordinary = kept = 0
    for k, row in index.items():
        selected = k in chosen
        origin = fragments[k]["offset"] if selected else row.at
        provenance.append([k, "full-01" if selected else "xl", origin, row.n, row.kind, *runs[k]])
        if not selected:
            kept += row.n
        if runs[k][2] == 1:
            need(runs[k] == (cursor, row.n, 1, 0) and cursor % 32 == 0, "ordinary address")
            cursor += row.n
            ordinary += 1
    need(ordinary == 791 and cursor == SIZE and kept == lock["preserved_bytes"], "output coverage")
    mapping = sha(json.dumps(provenance, separators=(",", ":")).encode("ascii"))
    need(mapping == lock["map_sha256"], "source/destination map")
    return mapping


def inspect(raw, head, lock):
    need(len(raw) == BASE.prefix and sha(raw) == BASE.header_sha, "XL header")
    need(sha(head) == lock["header_sha256"] and packed_claim(head) == lock["logical_sha256"],
         "header or logical claim")
    index = directory(raw, BASE.size, FIRST_BASE)
    disk = directory(head, SIZE, FIRST_PACKED)
    runs = physical(index, disk)
    frags = {row["name"]: row for row in lock["fragments"]}
    check_runs(index, runs, frags, lock)
    return index, runs, frags


def read_exact(f, n):
    b = f.read(n)
    need(len(b) == n, "short readback")
    return b


def inverse(f, raw, index, runs, frags, lock):
    """Walk real output back in XL order, including all 821 untouched tensors."""
    logical = hashlib.sha256(raw)
    kept = changed = 0
    for name, row in index.items():
        start, width, count, stride = runs[name]
        tensor = hashlib.sha256()
        need(width * count == row.n, "inverse size")
        for i in range(count):
            at = start + i * stride
            need(f.seek(at) == at, "bad seek")
            left = width
            while left:
                data = read_exact(f, min(left, 4 << 20))
                tensor.update(data)
                logical.update(data)
                left -= len(data)
        if name in frags:
            expected = frags[name]["sha256"]
            changed += 1
        else:
            expected = lock["unchanged"][name]
            kept += 1
        need(tensor.hexdigest() == expected, "tensor mismatch: " + name)
    need(kept == 821 and changed == 90 and logical.hexdigest() == lock["logical_sha256"],
         "inverse logical digest")
    return logical.hexdigest()


def readback(f, raw, lock):
    need(f.seek(0, 2) == SIZE and f.seek(0) == 0, "wrong packed length")
    head = read_exact(f, HEAD)
    index, runs, frags = inspect(raw, head, lock)
    physical_hash = hashlib.sha256(head)
    left = SIZE - HEAD
    while left:
        data = read_exact(f, min(4 << 20, left))
        physical_hash.update(data)
        left -= len(data)
    need(not f.read(1) and physical_hash.hexdigest() == lock["packed_sha256"], "physical digest")
    logical = inverse(f, raw, index, runs, frags, lock)
    return dict(packed_sha256=physical_hash.hexdigest(), logical_sha256=logical, bytes=SIZE,
                map_sha256=lock["map_sha256"], routes_sha256=ROUTE_DIGEST, routed=30720,
                kept=821, replaced=90, ordinary=791, routed_tensors=120)
