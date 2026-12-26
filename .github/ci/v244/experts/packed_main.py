"""Swift Packed v1 common writer and verifier. The IQ2_S entry reads only shard 1."""
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout as L
from pack import CHUNK, Stream, require, run

OUTPUT = "packed-v1/" + L.INPUT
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
    def __init__(self, data, packed=False, file_size=L.SOURCE_BYTES, *, whole=False):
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

        count = NT + int(whole)
        require(not (packed and whole) and bytes(take(4)) == b"GGUF" and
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
        if whole:
            require(not any(k.startswith("split.") for k in m), "expected single-file model")
        else:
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
        require(("per_layer_token_embd.weight" in self.tensors) == whole, "incorrect PLE placement")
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


def source_plan(source, profile=L):
    index = {source.start+off:k for k,(_,_,off) in source.tensors.items()}
    plan = {}
    for layer, offsets in enumerate(profile.OFFSETS):
        for part, off in enumerate(offsets):
            name = index[off]
            dims, kind, _ = source.tensors[name]
            size = profile.widths(layer)[part] * 256
            expected = (512,2048,256) if part == 2 else (2048,512,256)
            projection = ("gate", "up", "down")[part]
            require(name == f"blk.{layer}.ffn_{projection}_exps.weight" and dims == expected and
                    kind == {328:22,392:18,440:21,544:23,576:12}[size//(256*1024)] and
                    source.spans[name] == size, "wrong routed projection")
            plan[layer,part] = name
    require(len(set(plan.values())) == 120, "routed tensor count")
    return plan


def make_header(source, plan, profile=L):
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
    padding = -(len(head)+len(field(FIELDS[-1],""))+len(directory)) % L.PAGE
    result = head + field(FIELDS[-1],"."*padding) + directory
    require(len(result) % L.PAGE == 0 and len(result) < LIMIT, "aligned header")
    return result


def pack(chunks, dest):
    header, digest = write_main(chunks, dest, L)
    require(digest == L.SOURCE_SHA, "wrong IQ2_S first shard")
    return header


def write_main(chunks, dest, profile):
    """Write from one logical first-shard stream. Caller authenticates its digest."""
    src = Stream(chunks, profile.SOURCE_BYTES)
    first = src.take(LIMIT, True)
    source = Header(first, file_size=profile.SOURCE_BYTES)
    plan = source_plan(source, profile)
    header = make_header(source, plan, profile)
    require(source.start < LIMIT < min(profile.OFFSETS[0]), "prefix extent")
    with dest.open("xb") as f:
        def write(buf):
            require(f.write(buf) == len(buf), "short write")

        write(header)
        routed = f.tell()
        f.seek(routed+profile.PAYLOAD)
        write(first[source.start:])
        del first

        def copy_to(end):
            require(src.used <= end, "non-monotone source")
            while src.used < end:
                write(src.take(min(CHUNK,end-src.used),True))

        for layer, offsets in enumerate(profile.OFFSETS):
            widths = profile.widths(layer)
            parts = {}
            for p in sorted(range(3), key=offsets.__getitem__):
                copy_to(offsets[p])
                parts[p] = src.take(256*widths[p],True)
            resume = f.tell()
            f.seek(routed)
            for e in range(256):
                for p,n in enumerate(widths):
                    write(parts[p][e*n:(e+1)*n])
            parts.clear()
            routed = f.tell()
            f.seek(resume)
        copy_to(profile.SOURCE_BYTES)
        require(not src.data and next(src.chunks,None) is None, "trailing source data")
        require(routed == len(header)+profile.PAYLOAD and
                f.tell() == len(header)+profile.SOURCE_BYTES-source.start, "output size")
    return header, src.digest.hexdigest()


def verify(path, expected, profile=L):
    """Rebuild the original SHA-256 from the GGUF alone, including interleaved gaps."""
    size = path.stat().st_size
    with path.open("rb") as f:
        header = f.read(len(expected))
        require(header == expected, "header write")
        packed = Header(header, packed=True, file_size=size)
        m = packed.meta
        require(packed.start == len(header) and packed.start % 4096 == 0 and
                m["ps5lm.layout"] == LAYOUT and m["ps5lm.source_sha256"] == profile.SOURCE_SHA and
                m["ps5lm.source_architecture"] == "qwen4exp", "packed metadata")
        nk, raw = packed.ordinary_meta(m["ps5lm.source_architecture"])
        original = enc("4sIQQ",b"GGUF",3,NT,nk)+raw+m["ps5lm.source_directory"]
        src = Header(original, file_size=profile.SOURCE_BYTES)
        require(len(original) == src.start and size-packed.start == profile.SOURCE_BYTES-len(original),
                "source directory")
        plan = source_plan(src, profile)
        routed = {name:(i,p) for (i,p),name in plan.items()}
        offsets = {}
        cursor = 0
        for il in range(40):
            offsets[il] = packed.start+cursor
            if profile is L:
                lens = (328,328,392) if il < 24 else (328,328,440) if il < 32 else (392,392,440)
            else:
                lens = (544,544,576)
            for p,kib in enumerate(lens):
                length = kib*1024*256
                item = packed.tensors["ps5lm."+plan[il,p]]
                require(item == ((length,),I8,cursor), "physical expert map")
                cursor += length
        require(cursor == profile.PAYLOAD, "expert section")
        digest = hashlib.sha256(original)
        layer = None
        buf = None
        projections = 0
        for name in src.ordered:
            dims,kind,old = src.tensors[name]
            length = src.spans[name]
            if name in routed:
                il,p = routed[name]
                widths = tuple(src.spans[plan[il,k]]//256 for k in range(3))
                stride = sum(widths)
                if layer != il:
                    layer = il
                    buf = None
                    f.seek(offsets[il])
                    buf = memoryview(f.read(256*stride))
                    require(len(buf) == 256*stride, "short layer")
                for e in range(256):
                    at = e*stride+sum(widths[:p])
                    digest.update(buf[at:at+widths[p]])
                    projections += 1
            else:
                require(packed.tensors[name] == (dims,kind,cursor) and
                        packed.spans[name] == length, "ordinary tensor changed")
                f.seek(packed.start+cursor)
                cursor += length
                while length:
                    data = f.read(min(length,CHUNK))
                    require(data, "short tensor")
                    digest.update(data)
                    length -= len(data)
        require(projections == 30720 and cursor+packed.start == size and
                digest.hexdigest() == profile.SOURCE_SHA, "round trip failed")
        f.seek(0)
        return hashlib.file_digest(f,"sha256").hexdigest()


if __name__ == "__main__":
    run(OUTPUT, pack, verify, L.SOURCE_BYTES + LIMIT, "Swift IQ2_S packed main v1")
