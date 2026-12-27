"""Convert one local PS5LM request to Chrome Trace JSON for Perfetto."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

# Same boot boundary as evidence._records. No Link installation or network needed.
TAG = re.compile(r'\bPS5V24\.(?:3|4(?:-A)?) run=([0-9]{1,20}) at_ms=([0-9]{1,20}) (.+)')
OPS = {
    'host': 'CPU: process_ubatch (host elapsed)',
    'sync': 'CPU: llama_synchronize',
    'apr': 'SSD: APR demand wait',
    'prefetch': 'SSD: APR prefetch wait',
    'copy': 'CPU: expert / row copy',
    'fallback': 'SSD: fallback read',
    'checkpoint': 'Cache: checkpoint read attempt',
    'system': 'Cache: system restore attempt',
}
TOTALS = {
    'wall244': 'decode_us verify_us replay_us sync_us syncs peak_rows calls',
    'reads244': 'phase waves ranges commands sync_B pf_B pf_commands',
    'traffic244': 'phase requests hits fallback wait_us pf_wait_us copy_us',
    'last244': 'phase split layers partial hot need ready need_B ready_B',
    'gap244': 'phase split measured unknown failed covered lo_us hi_us peak_hi_us span_us',
    'partial244': 'phase split measured lo_us hi_us',
}
KINDS = set(TOTALS) | {'begin23', 'end23', 'timing2311', 'cache244', 'timeline244',
                      'span244', 'tailspan244', 'first', 'request_end', 'role22', 'pool23'}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    check(re.fullmatch(r'[0-9]{1,20}', value or '') is not None, 'invalid or missing unsigned field')
    return int(value)


def values(row, keys):
    return [number(row.get(k)) for k in keys.split()]


def read_log(path, run, task):
    rows = defaultdict(list)
    with path.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            tag = TAG.search(line)
            if not tag:
                continue
            if tag[1] != run:
                rows.clear()
                continue
            parts = tag[3].split()
            if len(parts) < 2 or parts[0] not in KINDS or parts[1] != 'task=' + task:
                continue
            kind = parts[0]
            row = {'at_ms': int(tag[2])}
            for part in parts[2:]:
                key, sep, val = part.partition('=')
                if sep:
                    check(key not in row, 'duplicate field in ' + kind)
                    row[key] = val
            check(len(rows[kind]) < 64, 'too many records for ' + kind)
            rows[kind].append(row)
    for kind in KINDS - set(TOTALS) - {'span244', 'tailspan244', 'pool23'}:
        check(len(rows[kind]) <= 1, 'ambiguous task: duplicate ' + kind)
    check(rows['timing2311'], 'no request timing in the last run segment')
    return rows


def read_quant(path, run, task, epoch):
    """R6 precedes T and Z. It is an untimed sample, not a series of disk reads."""
    counts = defaultdict(Counter)
    profile = format_name = None
    drained = complete = False
    with path.open(encoding='utf-8', errors='replace') as stream:
        check(stream.readline().rstrip('\r\n') == 'PS5LM22\t' + run, 'wrong quant run')
        for line in stream:
            cols = line.rstrip('\r\n').split('\t')
            kind = cols[0]
            check(kind != 'PS5LM22', 'multiple quant runs')
            if kind not in ('T', 'Z', 'R6', 'R6D') or cols[1:2] != [task]:
                continue
            check(line.endswith('\n') and not complete, 'truncated or duplicate quant frame')
            if kind == 'Z':
                check(drained and len(cols) == 5 and cols[2] == epoch, 'wrong quant footer')
                complete = True
                continue
            check(not drained, 'duplicate T or sample after T')
            if kind == 'T':
                check(len(cols) == 6 and (profile is None or cols[2] == profile), 'wrong T profile')
                drained = True
                continue
            check(len(cols) == 12 and cols[2] == epoch, 'invalid R6 epoch or width')
            check(format_name in (None, kind) and profile in (None, cols[3]), 'mixed R6 sources')
            format_name, profile = kind, cols[3]
            phase, layer, _, slots, k = map(number, cols[4:9])
            check(number(profile) and phase <= 4 and layer < 40 and slots and k == 8,
                  'unexpected Swift sample')
            parts = cols[9].split(',')
            width = 4 if kind == 'R6D' else 3
            check(len(parts) == 3 and all(len(p.split(':')) == width and
                  all(re.fullmatch('[0-9]{1,20}', v) for v in p.split(':')) for p in parts),
                  'invalid R6 source layout')
            check(len(cols[10]) <= 512 and len(cols[11]) <= 8192 and
                  all(re.fullmatch(r'(?:[0-9a-fA-F]{2})*', x) for x in cols[10:]),
                  'bad R6 hex')
            miss, ids = map(bytes.fromhex, cols[10:])
            check(0 < len(ids) <= 4096 and len(ids) % k == 0 and
                  len(set(miss)) == len(miss) and set(miss) <= set(ids) and
                  len(set(ids)) <= slots and
                  all(len(set(ids[i:i+k])) == k for i in range(0, len(ids), k)),
                  'inconsistent R6 experts')
            counts[phase].update(visits=1, routes=len(ids), misses=len(miss))
    check(complete, 'missing quant footer')
    return format_name, counts


class Trace:
    def __init__(self, task):
        self.events = [dict(ph='M', pid=1, tid=0, name='process_name',
                            args={'name': 'PS5LM task ' + task})]
        self.tracks = {}

    def add(self, track, name, start, end=None, **args):
        if track not in self.tracks:
            self.tracks[track] = len(self.tracks) + 1
            self.events.append(dict(ph='M', name='thread_name', pid=1, tid=self.tracks[track],
                                    args={'name': track}))
        event = dict(pid=1, tid=self.tracks[track], name=name, cat='ps5lm', ts=start, args=args)
        if end is None or end == start:
            event.update(ph='i', s='t')
        else:
            check(end > start, 'negative interval')
            event.update(ph='X', dur=end - start)
        self.events.append(event)

    def export(self):
        # A peak can end before another track's earlier-starting peak. Sort by
        # start so the JSON importer does not need a large reordering window.
        return {'traceEvents': sorted(self.events, key=lambda event: event.get('ts', -1)),
                'displayTimeUnit': 'ms'}


def add_totals(trace, rows, at):
    """Keep overlapping sums as arguments on a marker, never lay them end-to-end."""
    gaps = {}
    seen = set()
    for kind, keys in TOTALS.items():
        for row in rows[kind]:
            data = dict(zip(keys.split(), values(row, keys)))
            phase, split = data.get('phase', 0), data.get('split', 0)
            check(phase <= 4 and split <= 1, 'invalid phase or split')
            if kind in ('reads244', 'traffic244'):
                check(row.get('source') in ('moe', 'ple', 'other'), 'invalid source')
                data['source'] = row['source']
            key = kind, phase, split, data.get('source')
            check(key not in seen, 'duplicate summary row')
            seen.add(key)
            if kind in ('gap244', 'partial244'):
                check(data['lo_us'] <= data['hi_us'] and (split or data['lo_us'] == data['hi_us']),
                      'invalid expert wait bounds')
            if kind == 'gap244':
                check(data['peak_hi_us'] <= data['hi_us'] <= data['span_us']
                      and data['covered'] <= data['measured'], 'inconsistent gap counters')
                gaps[phase, split] = data
            trace.add('Totals (overlap possible)', kind, at, **data)
    return gaps


def add_samples(trace, rows, origin, total, gaps):
    """Emit one longest host call and one worst gap witness per bucket."""
    def offset(stamp):
        check(origin <= stamp <= origin + total, 'sample outside request')
        return stamp - origin

    seen = set()
    for row in rows['span244']:
        op = row.get('op')
        phase, n, start, end = values(row, 'phase count start_us end_us')
        check(phase <= 4 and op in OPS and n and (op, phase) not in seen, 'invalid host peak')
        seen.add((op, phase))
        trace.add('Peak / ' + OPS[op], OPS[op], offset(start), offset(end), phase=phase, calls=n)

    witnesses = set()
    for row in rows['tailspan244']:
        phase, split, layer, start, end, early, late = values(
            row, 'phase split layer start_us end_us earliest_us latest_us')
        key = phase, split
        gap = gaps.get(key)
        check(gap and gap['measured'] and key not in witnesses and layer < 40 and end >= start,
              'invalid expert witness')
        witnesses.add(key)
        args = dict(phase=phase, layer=layer, split=split)
        lo = hi = end - start
        if split:
            check(early >= start and (late >= early or (not late and early >= end)),
                  'invalid fence evidence')
            lo, hi = max(0, end - late) if late else 0, max(0, end - early)
            if late:
                trace.add('Vulkan bounds', 'Fence transition window', offset(early), offset(late),
                          **args)
                trace.add('Vulkan observations', 'Fence observed signalled', offset(late), **args)
            else:
                trace.add('Vulkan observations', 'Fence pending at final copy', offset(early), **args)
        else:
            check(not early and not late, 'unexpected fence in serial path')
        check(hi == gap['peak_hi_us'] and lo <= gap['lo_us'], 'peak disagrees with gap244')
        trace.add('Expert readiness', 'Demand to last copy', offset(start), offset(end),
                  wait_lower_us=lo, wait_upper_us=hi, **args)
    missing = [OPS[k] for k in OPS if not any(op == k for op, _ in seen)]
    for key, gap in gaps.items():
        if gap['measured'] and key not in witnesses:
            trace.add('Coverage', 'Missing expert witness', total, phase=key[0], split=key[1])
    if not any(split for _, split in witnesses):
        missing.append('Vulkan fence window')
    if not witnesses:
        missing.append('Expert readiness')
    return missing


def convert(log, run, task, quant=None):
    run, task = str(run), str(task)
    number(run)
    number(task)
    rows = read_log(Path(log), run, task)
    timing = rows['timing2311'][0]
    prepare, queue, route, prefill, first, total = values(
        timing, 'prepare_us queue_us route_us prefill_us first_us total_us')
    check(prepare + queue + route + prefill == first and 0 < first <= total < 2**53,
          'inconsistent timing2311 or missing first token')
    if rows['request_end']:
        check(values(rows['request_end'][0], 'aborted cancelled first shared_batch') == [0, 0, 1, 0],
              'request was aborted, incomplete or shared')

    epoch = None
    if rows['begin23'] or rows['end23']:
        check(rows['begin23'] and rows['end23'], 'missing task boundary')
        begin, end = rows['begin23'][0], rows['end23'][0]
        epoch = begin.get('epoch')
        check(number(epoch) > 0 and end.get('epoch') == epoch and begin.get('single') == '1'
              and values(end, 'complete cancelled dropped') == [1, 0, 0], 'incomplete task epoch')

    trace = Trace(task)
    info = dict(run=run, task=task, epoch=epoch or 'unconfirmed', first_us=first, total_us=total)
    if rows['role22']:
        cached, fresh, output, cancelled, held = values(rows['role22'][0],
                                                        'cached eval output cancelled held')
        check(output and not cancelled and not held, 'unsuccessful token accounting')
        info.update(cached=cached, fresh=fresh, output=output)
        if total > first and output > 1:
            info['after_first_tps_including_finalization'] = (output - 1) * 1e6 / (total - first)
    if not epoch:
        trace.add('Coverage', 'Task epoch unconfirmed', 0)
    pool = [values(row, 'pool_B free_B largest_B') for row in rows['pool23']
            if (row.get('complete'), row.get('valid'), row.get('rc')) == ('1', '1', '0')]
    if pool:
        check(all(largest <= free <= size for size, free, largest in pool), 'invalid pool counters')
        trace.add('Totals (overlap possible)', 'Memory samples', total, samples=len(pool),
                  sampled_peak_used_B=max(size - free for size, free, _ in pool),
                  min_free_B=min(free for _, free, _ in pool),
                  min_largest_B=min(largest for _, _, largest in pool))
    else:
        trace.add('Coverage', 'No valid pool sample', total)
    at = 0
    for name, duration in [('Prepare', prepare), ('Queue', queue), ('Route', route),
                           ('Prefill (includes cache work)', prefill)]:
        trace.add('Request', name, at, at + duration)
        at += duration
    trace.add('Tokens', 'First token', first)
    trace.add('Request', 'Generation and finalization', first, total)
    if rows['cache244']:
        cache = rows['cache244'][0]
        used = number(cache.get('used'))
        source = cache.get('src')
        check(source in ('live', 'snapshot', 'system', 'disk_rewind', 'memory_point',
                         'checkpoint', 'recompute'), 'unknown cache source')
        check((used == 0) == (source == 'recompute'), 'inconsistent cache source')
        if rows['first']:
            check(number(rows['first'][0].get('cached')) == used, 'inconsistent cache counters')
        check(info.get('cached', used) == used, 'reuse disagrees with role22')
        trace.add('Cache accounting', 'Reuse at first token', first, source=source, tokens=used)
    else:
        trace.add('Coverage', 'No cache source recorded', first)

    gaps = add_totals(trace, rows, total)
    if rows['timeline244']:
        header = rows['timeline244'][0]
        origin, count = values(header, 'entered_us spans')
        check(epoch and epoch == header.get('epoch') and origin >= int(run)
              and count == len(rows['span244']), 'missing spans or wrong timeline epoch')
        info['boot_offset_us'] = origin - int(run)
        check(info['boot_offset_us'] + total < (timing['at_ms'] + 1) * 1000,
              'request end after timing record')
        missing = add_samples(trace, rows, origin, total, gaps)
        if missing:
            trace.add('Coverage', 'No sample (not zero)', total, operations=', '.join(missing))
    else:
        check(not rows['span244'] and not rows['tailspan244'], 'missing timeline header')
        trace.add('Coverage', 'No timed samples (legacy or sampling off)', total)

    if quant is not None:
        check(epoch, 'R6 requires an independently confirmed task epoch')
        fmt, counts = read_quant(Path(quant), run, task, epoch)
        for phase, data in sorted(counts.items()):
            trace.add('Route totals (untimed)', fmt, total, phase=phase, **data)
        if not counts:
            trace.add('Coverage', 'No R6 samples in completed frame', total)
    else:
        trace.add('Coverage', 'No quant file supplied', total)
    trace.add('Identity', 'Request received', 0, **info)
    return trace.export()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', required=True, type=Path, help='local app.log')
    parser.add_argument('--run', required=True, help='PS5LM boot identifier')
    parser.add_argument('--task', required=True, help='numeric PS5 task identifier')
    parser.add_argument('--quant', type=Path, help='matching local quant-v22.tsv')
    parser.add_argument('--out', required=True, type=Path, help='new Chrome Trace JSON file')
    args = parser.parse_args()
    try:
        result = convert(args.log, args.run, args.task, args.quant)
        payload = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2)
        with args.out.open('x', encoding='utf-8') as stream:
            stream.write(payload + '\n')
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
