"""Read-only SSD layout accounting for Swift's PS5LM22 console telemetry.

No model, changes to the GGUF, or simulated token generation. G/L count bytes;
only a completed R6 sample can compare coalesced source spans. Never infer a
physical read count from counters for separate projection requests.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v236"))
import replay
sys.path.insert(0, str(Path(__file__).resolve().parent))
from experts import layout as swift

PROJECTIONS = ("gate", "up", "down")
BANKS = (9, 12)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def demand(regions, cap):
    """Whole projections first. Merge only inside the chosen DMA wave."""
    end = last = None
    used = waves = 0
    chunks = []
    for file, lo, hi in sorted(regions):
        size = hi-lo
        require(0 < size <= cap and size % 4096 == 0, "invalid projection")
        if not used or used + size > cap:
            waves += 1
            used = 0
        if used and file == last and lo == end:
            chunks[-1] += size
        else:
            chunks.append(size)
        used += size
        last, end = file, hi
    return len(chunks), sum((n+4*replay.MIB-1)//(4*replay.MIB) for n in chunks), waves


def samples(path, epochs, sources):
    # Keep the older reader strict. R6D explicitly describes strided storage.
    yield from replay.load(path)
    storage = None
    with Path(path).open(encoding="utf8") as f:
        for line in f:
            if not line.startswith("R6D\t"):
                continue
            r = line.rstrip("\r\n").split("\t")
            require(len(r) == 12, "partial R6D sample")
            if (r[1], r[2]) not in epochs:
                continue
            _, task, epoch, pkg, phase, il, group, slots, k, src, miss, ids = r
            il = int(il)
            require(0 <= il < 40, "invalid packed layer")
            widths = swift.widths(il)
            start = swift.PAGE + 256*sum(sum(swift.widths(j)) for j in range(il))
            physical = [tuple(map(int, s.split(':'))) for s in src.split(',')]
            require(len(physical)==3 and all(len(r)==4 for r in physical), "missing projection")
            file, offset = physical[0][:2]
            header = offset - (start - swift.PAGE)
            require((file == 2 and header == swift.PAGE) or
                    (file == 0 and swift.PAGE <= header < (64 << 20) and header % swift.PAGE == 0),
                    "invalid expert source")
            if storage is None:
                storage = file, header
            require(storage == (file, header), "changed packed file or data origin")
            expected = [(file, offset+sum(widths[:p]), widths[p], sum(widths)) for p in range(3)]
            require(physical == expected, "different expert layout")
            parts = [(0, off, widths[p]) for p, off in enumerate(swift.OFFSETS[il])]
            for name, part in zip(PROJECTIONS, parts):
                require(sources[f"blk.{il}.ffn_{name}_exps.weight"] == part[:2], "different source")
            m, route = bytes.fromhex(miss), bytes.fromhex(ids)
            require(route and set(m) <= set(route), "invalid R6D route")
            yield int(pkg), int(phase), il, int(group), int(slots), int(k), parts, m, route


def report(path):
    shapes = defaultdict(dict)
    layers = defaultdict(list)
    packages = {}
    complete = set()
    epochs, sources, formats = set(), {}, set()
    with Path(path).open(encoding="utf8") as f:
        tag, run = next(f).rstrip().split("\t")
        require(tag == "PS5LM22" and run.isdecimal(), "missing run")
        for line in f:
            row = line.rstrip("\r\n").split("\t")
            if row[0] == "W":
                require(len(row) == 10, "partial weight map")
                if "_exps.weight" in row[3]:
                    location = int(row[1]), int(row[2])
                    require(sources.setdefault(row[3], location) == location, "conflicting weight map")
            elif row[0] in ("R6", "R6D"):
                formats.add(row[0])
            elif row[0] == "G":
                layer, index, width = int(row[1]), int(row[3]), int(row[6])
                require(0 <= index < 3 and width > 0 and
                        row[4] == f"blk.{layer}.ffn_{PROJECTIONS[index]}_exps.weight", "expert map")
                entry = (row[5], width)
                require(shapes[layer].setdefault(index, entry) == entry, "changed layout")
            elif row[0] == "T":
                require(row[1] not in packages and int(row[2]) > 0, "ambiguous task")
                packages[row[1]] = int(row[2])
            elif row[0] == "L":
                require(len(row) == 18 and row[1] not in complete, "layer frame")
                layers[row[1]].append(tuple(int(row[i]) for i in (2, 3, 8, 10)))
            elif row[0] == "Z":
                require(len(row) == 5 and row[1] in packages and row[1] not in complete, "footer")
                complete.add(row[1])
                epochs.add((row[1], row[2]))
    require(len(formats) <= 1, "mixed sources in one boot")
    require(complete and len({packages[t] for t in complete}) == 1, "need one completed profile")
    require(shapes and all(set(s) == {0, 1, 2} for s in shapes.values()), "missing projection")
    widths = {layer: tuple(parts[i][1] for i in range(3)) for layer, parts in shapes.items()}
    layout = []
    for parts, count in sorted(Counter(widths.values()).items()):
        stride = sum(parts)
        aligned = replay.up(stride)
        layout.append(dict(layers=count, projection_B=parts, packed_B=stride,
                           extra_B_per_layer=(aligned-stride)*256,
                           whole_experts={f"{b}MiB": b*replay.MIB//aligned for b in BANKS}))
    totals = defaultdict(Counter)
    for task in complete:
        require(layers[task], "no layer accounting")
        for phase, layer, miss, actual in layers[task]:
            require(miss >= 0 and layer in widths, "invalid layer")
            expected = miss * sum(widths[layer])
            require(actual == expected, "partial projections or CPU path, cannot assume whole experts")
            totals[phase].update(misses=miss, payload_B=actual,
                                 source_pieces=3*miss, packed_pieces=miss)
    comparison = defaultdict(Counter)
    order = list(range(256))
    for pkg, phase, layer, _, slots, k, parts, miss, ids in samples(path, epochs, sources):
        require(pkg == packages[next(iter(complete))] and k == 8 and 0 <= layer < 40 and
                0 < len(ids) <= 4096 and len(set(ids)) <= slots and
                len(ids) % k == 0 and len(set(miss)) == len(miss) and
                tuple(w for _, _, w in parts) == widths[layer] == swift.widths(layer), "inconsistent sample")
        require(all(len(set(ids[i:i+k])) == k for i in range(0, len(ids), k)), "duplicate route")
        for p, (file, offset, _) in enumerate(parts):
            name = f"blk.{layer}.ffn_{PROJECTIONS[p]}_exps.weight"
            require((file, offset) == sources.get(name) == (0, swift.OFFSETS[layer][p]), "source mismatch")
        tally = comparison[phase]
        tally.update(visits=1, misses=len(miss))
        packed = replay.regions(parts, miss, order, True)
        n, commands, waves = demand(packed, 12*replay.MIB)
        original = replay.merge(replay.regions(parts, miss), cap=12*replay.MIB)
        tally.update(D_12MiB_ranges=n, D_12MiB_commands=commands, D_12MiB_waves=waves,
                     original_12MiB_commands=sum((hi-lo+4*replay.MIB-1)//(4*replay.MIB)
                                                 for _, lo, hi in original))
        for method, regions in (("original", replay.regions(parts, miss)),
                                ("packed", replay.regions(parts, miss, order, True))):
            for b in BANKS:
                bank = b * replay.MIB
                n, size = replay.cost(regions, cap=bank)
                waves = replay.wave(regions, bank)
                key = f"{method}_{b}MiB"
                tally.update({key+"_ranges": n, key+"_B": size, key+"_waves": waves})
    return dict(run=run, completed=len(complete), trace_format=next(iter(formats), None),
                layout=layout, before_merge=totals,
                sampled_source_ranges=comparison or None)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: ssd244.py quant-v22.tsv")
    print(json.dumps(report(sys.argv[1]), indent=2, sort_keys=True))
