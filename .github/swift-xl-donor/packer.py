"""Two sequential sources, one random-access destination, no quantizer."""
from hashlib import sha256
import json
from pathlib import Path
import re

import wire
from wire import require

FULL_SIZE = 4_185_522_176
FULL_SHA = "22185a935145063925a11e13352bd078f62380fcacfb89851851d8ba077db905"
LOCK_SHA = "bbbc64f0661177c92b280e294180c478202028dfcd8cfd15a1675605e54494e1"
CHUNK = 4 << 20


def identity(path=Path(__file__).with_name("identity.json")):
    data = path.read_bytes()
    require(wire.sha(data) == LOCK_SHA, "unknown identity")
    lock = json.loads(data)
    require(lock["schema"] == "ps5lm.swift-xl-full01/v1" and
            (lock["xl_bytes"], lock["base_sha256"]) == (wire.BASE.size, wire.BASE.sha) and
            (lock["full01_bytes"], lock["full01_sha256"]) == (FULL_SIZE, FULL_SHA) and
            (lock["ple_bytes"], lock["ple_sha256"]) == (wire.PLE.size, wire.PLE.sha)
            and lock["header_size"] == wire.PACKED - wire.BODY and lock["size"] == wire.PACKED,
            "profile pins")
    for key in ("logical_sha256", "packed_sha256", "header_sha256", "map_sha256"):
        require(re.fullmatch("[0-9a-f]{64}", lock[key]), "invalid digest")
    return lock


class Input:
    def __init__(self, source, n, digest):
        self.stream, self.n, self.expected = source, n, digest
        self.h, self.pos = sha256(), 0

    def take(self, n):
        require(n > 0 and self.pos + n <= self.n, "read bounds")
        data = self.stream.read(n)
        require(len(data) == n, "short input")
        self.h.update(data)
        self.pos += n
        return data

    def finish(self):
        require(self.pos == self.n and not self.stream.read(1) and
                self.h.hexdigest() == self.expected, "input checksum or extent")


def selection(src, lock):
    allowed = {}
    for i in range(10, 40):
        head = f"blk.{i}."
        attn = "attn_output" if i % 4 == 3 else "ssm_out"
        allowed[head + attn + ".weight"] = 8
        allowed[head + "ffn_down_shexp.weight"] = 13
        allowed[head + "ffn_down_exps.weight"] = 23 if 16 <= i < 24 or i >= 32 else 21
    entries = lock["fragments"]
    require([x["name"] for x in entries] == list(allowed) and len(allowed) == 90, "writer order")
    require(set(lock["replaced_xl"]) == set(allowed) and len(lock["unchanged"]) == 821
            and set(lock["unchanged"]) == set(src.tensors) - set(allowed), "replacement policy")
    total = 0
    for row in entries:
        name = row["name"]
        _, t, at = src.tensors[name]
        require(t == row["ggml"] == allowed[name] and row["size"] == src.spans[name]
                and row["xl_at"] == src.start + at and row["offset"] == total
                and row["sha256"] != lock["replaced_xl"][name], "projection geometry")
        total += row["size"]
    require(total == FULL_SIZE and wire.BODY - total == lock["preserved_bytes"], "replacement size")
    return {row["name"]: row for row in entries}


def addresses(src, packed):
    """The three I8 containers in a layer form one interleaved byte stream."""
    plan = wire.routes(src)
    runs = {}
    for layer in range(40):
        names = [plan[layer, i] for i in range(3)]
        base = packed.start + packed.tensors["ps5lm." + names[0]][2]
        widths = [src.spans[k] // 256 for k in names]
        stride = sum(widths)
        for k, width in zip(names, widths):
            require(base % 4096 == width % 4096 == 0, "alignment")
            runs[k] = (base, width, 256, stride)
            base += width
    for k in src.ordered:
        if k not in runs:
            runs[k] = (packed.start + packed.tensors[k][2], src.spans[k], 1, 0)
    return runs


def put(output, at, buf):
    require(0 <= at and at + len(buf) <= wire.PACKED and at % 32 == len(buf) % 32 == 0,
            "out-of-range write")
    require(output.seek(at) == at and output.write(buf) == len(buf), "short output")


def transfer(reader, output, run, wanted):
    """If output is None, hash the superseded data without writing it."""
    first, width, count, stride = run
    h = sha256()
    for i in range(count):
        off = 0
        while off < width:
            data = reader.take(min(CHUNK, width - off))
            h.update(data)
            if output is not None:
                put(output, first + i * stride + off, data)
            off += len(data)
    require(h.hexdigest() == wanted, "tensor source hash")
    return count * width
