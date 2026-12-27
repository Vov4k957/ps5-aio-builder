"""Synthetic fixtures only. Does not read console data or invoke an engine."""
import json
from pathlib import Path
import tempfile
import unittest

import perfetto244


TIMING = ('timing2311 task=7 prepare_us=20 queue_us=30 route_us=50 '
          'prefill_us=400 first_us=500 total_us=1500')
ROWS = [
    'begin23 task=7 epoch=2 single=1 sample=1',
    'cache244 task=7 src=system used=1024 reason=hit',
    'first task=7 slot=0 cached=1024 eval=64 prefill_ms=0',
    'span244 task=7 phase=1 op=system count=1 start_us=2110 end_us=2130',
    'span244 task=7 phase=1 op=host count=5 start_us=2140 end_us=2410',
    'span244 task=7 phase=1 op=apr count=9 start_us=2150 end_us=2220',
    'span244 task=7 phase=1 op=copy count=2 start_us=2210 end_us=2300',
    'timeline244 task=7 epoch=2 entered_us=2000 spans=4',
    'tailspan244 task=7 phase=1 split=1 layer=8 start_us=2150 end_us=2300 '
    'earliest_us=2200 latest_us=2240',
    'gap244 task=7 phase=1 split=1 measured=1 unknown=0 failed=0 covered=0 '
    'lo_us=60 hi_us=100 peak_hi_us=100 span_us=150',
    'role22 task=7 cached=1024 eval=64 output=5 cancelled=0 held=0',
    'end23 task=7 epoch=2 complete=1 cancelled=0 dropped=0',
    TIMING,
]


class PerfettoTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.log = Path(tmp.name) / 'app.log'
        self.quant = Path(tmp.name) / 'quant-v22.tsv'

    def trace(self, rows, quant=None, suffix=''):
        self.log.write_text(''.join(f'PS5V24.4-A run=1000 at_ms=3 {row}\n' for row in rows)
                            + suffix, encoding='utf-8')
        if quant is not None:
            self.quant.write_text(quant, encoding='utf-8')
        return perfetto244.convert(self.log, '1000', '7',
                                   self.quant if quant is not None else None)['traceEvents']

    def test_overlap_redaction_and_bounds(self):
        events = self.trace(ROWS + ['request task=7 prompt=PRIVATE',
                                    'timing2311 task=71 first_us=99',
                                    'wall244 task=71 path=PRIVATE'])
        self.assertNotIn('PRIVATE', json.dumps(events))
        slices = {e['name']: (e['ts'], e['dur']) for e in events if e['ph'] == 'X'}
        self.assertEqual(slices['Prefill (includes cache work)'], (100, 400))
        self.assertEqual(slices['Generation and finalization'], (500, 1000))
        self.assertEqual(slices['SSD: APR demand wait'], (150, 70))
        self.assertEqual(slices['CPU: expert / row copy'], (210, 90))
        self.assertEqual(slices['Fence transition window'], (200, 40))
        args = next(e['args'] for e in events if e['name'] == 'Demand to last copy')
        self.assertEqual((args['wait_lower_us'], args['wait_upper_us']), (60, 100))
        self.assertEqual(next(e['ts'] for e in events if e['name'] == 'First token'), 500)
        self.assertNotIn('gap244', slices)
        self.assertEqual(max(e['ts'] + e.get('dur', 0) for e in events if 'ts' in e), 1500)

    def test_legacy_and_late_fence(self):
        legacy = self.trace([TIMING, ROWS[9]])
        self.assertFalse(any(e['name'] == 'Demand to last copy' for e in legacy))
        self.assertTrue(any('No timed samples' in e['name'] for e in legacy))
        rows = [r.replace('earliest_us=2200 latest_us=2240', 'earliest_us=2301 latest_us=0')
                .replace('lo_us=60 hi_us=100 peak_hi_us=100', 'lo_us=0 hi_us=0 peak_hi_us=0')
                .replace('covered=0', 'covered=1') for r in ROWS]
        events = self.trace(rows)
        self.assertTrue(any('pending at final copy' in e['name'] for e in events))
        self.assertFalse(any('observed signalled' in e['name'] for e in events))

    def test_reject_ambiguous_incomplete_or_impossible_data(self):
        for old, new in [('spans=4', 'spans=5'), ('end_us=2300', 'end_us=9999'),
                         ('dropped=0', 'dropped=1'), ('epoch=2 complete', 'epoch=3 complete'),
                         ('peak_hi_us=100', 'peak_hi_us=98'), ('first_us=500', 'first_us=499'),
                         ('used=1024', 'used=1023'), ('op=host', 'op=PRIVATE')]:
            with self.subTest(field=old), self.assertRaises(ValueError):
                self.trace([r.replace(old, new) for r in ROWS])
        with self.assertRaises(ValueError):
            self.trace(ROWS + [TIMING])
        with self.assertRaises(ValueError):
            self.trace(ROWS, suffix='PS5V24.4-A run=9999 at_ms=1 boot\n')

    def test_r6_and_r6d_require_matching_frame(self):
        for fmt, src in [('R6', '0:0:1,0:1:1,0:2:1'), ('R6D', '0:0:1:3,0:1:1:3,0:2:1:3')]:
            data = (f'PS5LM22\t1000\n{fmt}\t7\t2\t99\t1\t8\t0\t8\t8\t{src}\t0a\t0a0b0c0d0e0f1011\n'
                    'T\t7\t99\t1\t1\t3100\nZ\t7\t2\t1\t0\n')
            events = self.trace(ROWS, data)
            self.assertNotIn('0a0b0c0d', json.dumps(events))
            sample = next(e for e in events if e['name'] == fmt)
            self.assertEqual(sample['ph'], 'i')
            self.assertEqual(sample['args'], dict(phase=1, visits=1, routes=8, misses=1))
            for bad in (data.replace('1000', '1001'), data.replace('Z\t7\t2', 'Z\t7\t3'),
                        data.split('Z')[0], data.replace('0a0b', '0a0a')):
                with self.assertRaises(ValueError):
                    self.trace(ROWS, bad)


if __name__ == '__main__':
    unittest.main()
