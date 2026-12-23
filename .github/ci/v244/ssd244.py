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

PROJECTIONS = ("gate", "up", "down")
BANKS = (9, 12)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def report(path):
    shapes = defaultdict(dict)
    layers = defaultdict(list)
    packages = {}
    complete = set()
    with Path(path).open(encoding="utf8") as f:
        tag, run = next(f).rstrip().split("\t")
        require(tag == "PS5LM22" and run.isdecimal(), "missing run")
        for line in f:
            row = line.rstrip("\r\n").split("\t")
            if row[0] == "G":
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
    for pkg, phase, layer, _, _, k, parts, miss, ids in replay.load(path):
        require(pkg == packages[next(iter(complete))] and 0 < k <= 256 and
                len(ids) % k == 0 and len(set(miss)) == len(miss) and
                tuple(w for _, _, w in parts) == widths[layer], "inconsistent sample")
        tally = comparison[phase]
        tally.update(visits=1, misses=len(miss))
        for method, regions in (("original", replay.regions(parts, miss)),
                                ("packed", replay.regions(parts, miss, order, True))):
            for b in BANKS:
                bank = b * replay.MIB
                n, size = replay.cost(regions, cap=bank)
                waves = replay.wave(regions, bank)
                key = f"{method}_{b}MiB"
                tally.update({key+"_ranges": n, key+"_B": size, key+"_waves": waves})
    return dict(run=run, completed=len(complete), layout=layout, before_merge=totals,
                sampled_source_ranges=comparison or None)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: ssd244.py quant-v22.tsv")
    print(json.dumps(report(sys.argv[1]), indent=2, sort_keys=True))
