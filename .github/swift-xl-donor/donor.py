"""Read the pinned December split once. Never quantize, re-permute, or stage a file.
Only verified intervals enter anonymous scratch. Public XL is opened after full-01 proof.
"""
from hashlib import sha256
import json
from pathlib import Path

import audit
import packer
import wire
from wire import require

FILE = "Swift-Qwen4-35B-A3B-Abliterated-v2-Q2_K_XL-00001-of-00002.gguf"
SIZE = 16_161_538_016
SHA = "6d0180d9aaa58d45e02812fbe0d8dbf6a4a0da922eafc7e691f5530e84ca4c2a"
PREFIX = 11_006_432
HEADER = "17f95d1dff0e9ba79e47a44581d17e1a84e0f8b10aeb1bf6b15b54e7a1295800"
MAP_SHA = "f7890caf8dba6353db40e38ac394cb4d93788a7eb71c799fd72a93125a32f254"
LEGACY_ROUTE = "2479042ae13b359ebfaf3cfbe511d1c53712c3383cd50b7d4a39c9cc159dee58"
MAX_TENSOR = 557056 * 256


class Mismatch(ValueError):
    """Report only a public logical name. No HTTP, header, token or body text."""
    def __init__(self, name):
        self.name = name
        super().__init__("projection hash")


def mapping(path=Path(__file__).with_name("donor-map.json")):
    raw = path.read_bytes()
    require(wire.sha(raw) == MAP_SHA, "unknown donor map")
    return {k: tuple(v) for k, v in json.loads(raw).items()}


def directory(raw, lock, coords):
    require(len(raw) == PREFIX and wire.sha(raw) == HEADER, "unrecognized donor header")
    parsed = wire.Header(raw, file_size=SIZE)
    wire.routes(parsed)
    legacy = audit.directory(raw, SIZE, "output.weight")
    require(parsed.start == PREFIX and parsed.ordered == list(legacy), "donor order")
    for name, row in legacy.items():
        require(parsed.tensors[name] == (row.dims, row.kind, row.at - PREFIX)
                and parsed.spans[name] == row.n, "donor geometry")
    wanted = audit.choice()
    require(set(coords) == set(wanted) and len(coords) == 90
            and [r["name"] for r in lock["fragments"]] == list(wanted), "projection inventory")
    intervals = []
    pos = 0
    for spec in lock["fragments"]:
        name = spec["name"]
        entry = legacy[name]
        at, target, width, count, stride = coords[name]
        experts = name.endswith(".ffn_down_exps.weight")
        align = 4096 if experts else 32
        require(entry.at == at and spec["offset"] == pos and
                entry.kind == spec["ggml"] == wanted[name] and
                entry.n == spec["size"] == width * count <= MAX_TENSOR and
                count == (256 if experts else 1) and
                width > 0 and width % align == target % align == stride % align == 0
                and (stride > width if experts else stride == 0), "projection placement")
        for i in range(count):
            begin = target + i * stride
            require(audit.HEAD <= begin < begin + width <= wire.PACKED, "scratch extent")
            intervals.append((begin, begin + width))
        pos += entry.n
    intervals.sort()
    require(pos == packer.FULL_SIZE and len(intervals) == 7740
            and all(a[1] <= b[0] for a, b in zip(intervals, intervals[1:])), "projection overlap")
    return parsed, legacy


def advance(reader, end):
    require(reader.pos <= end <= reader.n, "source order or extent")
    while reader.pos < end:
        reader.take(min(packer.CHUNK, end - reader.pos))


def scatter(reader, out, specs, coords):
    """Skip non-selected bytes through the whole-file hash. Buffer at most one projection."""
    for spec in sorted(specs, key=lambda row: coords[row["name"]][0]):
        name = spec["name"]
        at, target, width, count, stride = coords[name]
        require(0 < spec["size"] == width * count <= MAX_TENSOR, "bounded tensor")
        advance(reader, at)
        tensor = bytearray(spec["size"])
        view = memoryview(tensor)
        h = sha256()
        for start in range(0, len(tensor), packer.CHUNK):
            chunk = reader.take(min(len(tensor) - start, packer.CHUNK))
            view[start:start+len(chunk)] = chunk
            h.update(chunk)
        if h.hexdigest() != spec["sha256"]:
            raise Mismatch(name)
        for expert in range(count):
            packer.put(out, target + expert * stride, view[expert*width:(expert+1)*width])
        del view, tensor
    advance(reader, reader.n)
    reader.finish()
    out.flush()


def full01(out, specs, coords, size, expected):
    """Hash the actual bytes in full-01 writer order, never the list of hashes."""
    all_bytes = sha256()
    pos = 0
    for spec in specs:
        name = spec["name"]
        _, target, width, count, stride = coords[name]
        require(spec["offset"] == pos and width * count == spec["size"], "writer position")
        h = sha256()
        for i in range(count):
            at = target + i * stride
            require(out.seek(at) == at, "fragment seek")
            data = audit.read_exact(out, width)
            h.update(data)
            all_bytes.update(data)
            pos += width
        if h.hexdigest() != spec["sha256"]:
            raise Mismatch(name)
    require(pos == size and all_bytes.hexdigest() == expected, "full-01 digest")
    return all_bytes.hexdigest()


def read_private(stream, out, lock, coords):
    reader = packer.Input(stream, SIZE, SHA)
    parsed, legacy = directory(reader.take(PREFIX), lock, coords)
    scatter(reader, out, lock["fragments"], coords)
    full01(out, lock["fragments"], coords, packer.FULL_SIZE, packer.FULL_SHA)
    return parsed, legacy


def bind(raw, private, lock, coords):
    """Bind the pinned December table to both independent views of XL and the packed layout."""
    old, legacy = private
    src = wire.parse(raw, wire.BASE)
    selected = packer.selection(src, lock)
    allowed = {"general.tags", "general.name", "general.quantized_by", "general.repo_url",
               "quantize.imatrix.file"}
    require(all(src.raw.get(k) == old.raw.get(k) for k in (src.raw.keys() | old.raw.keys()) - allowed),
            "model metadata")
    head = wire.packed_header(src, lock["logical_sha256"])
    require(wire.sha(head) == lock["header_sha256"], "physical header")
    parsed = wire.check_header(head, raw, src, lock["logical_sha256"])
    runs = packer.addresses(src, parsed)
    index, independent, frags = audit.inspect(raw, head, lock)
    require(runs == independent and frags == selected and set(legacy) == set(index)
            and set(selected) == set(coords), "tables disagree")
    routes = []
    for name, row in index.items():
        donor = legacy[name]
        require((row.n, row.dims, row.kind) == (donor.n, donor.dims, donor.kind), "source layout")
        use_old = name in selected
        if use_old:
            require(coords[name] == (donor.at, *independent[name]), "donor-to-packed address")
        routes.append([name, "swift" if use_old else "base", donor.at if use_old else row.at,
                       row.at, row.kind, row.dims, *independent[name]])
    require(wire.sha(json.dumps(routes, separators=(",", ":")).encode("ascii")) == LEGACY_ROUTE,
            "December provenance map")
    return src, selected, runs, head


def complete(stream, out, private, lock, coords):
    reader = packer.Input(stream, wire.BASE.size, wire.BASE.sha)
    raw = reader.take(wire.BASE.prefix)
    src, selected, runs, head = bind(raw, private, lock, coords)
    packer.put(out, 0, head)
    written = len(head)
    for k in src.ordered:
        require(reader.pos == src.start + src.tensors[k][2], "XL position")
        if k in selected:
            packer.transfer(reader, None, runs[k], lock["replaced_xl"][k])
        else:
            written += packer.transfer(reader, out, runs[k], lock["unchanged"][k])
    reader.finish()
    require(written == wire.PACKED - packer.FULL_SIZE, "base coverage")
    out.seal()
    result = audit.readback(out, raw, lock)
    require(result["packed_sha256"] == lock["packed_sha256"] and
            result["logical_sha256"] == lock["logical_sha256"] and
            (result["kept"], result["replaced"], result["routed"]) == (821, 90, 30720), "readback")
    return result
