"""Offline checks for history accounting. No console, model or Link runtime."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest
from unittest.mock import Mock, patch


def report_function():
    # Keep the installed transport out of the offline observer fixture.
    src = Path(__file__).resolve().parents[1] / 'observe244.py'
    spec = spec_from_file_location('observe244', src)
    module = module_from_spec(spec)
    with patch.dict('sys.modules', link_wire=Mock()):
        spec.loader.exec_module(module)
    return module.cache_report


report = report_function()


class ReuseReport(unittest.TestCase):
    def setUp(self):
        self.counts = dict(input=12000, cached=8192, consistent=True)
        self.rows = {
            'history244': [dict(common=9500, ready=8192, used=8192, replay=1308, fork=9472, edge=0)],
            'snapshot244': [dict(manifest=1)],
            'branch244': [dict(saved=11000, common=9500, restored=8192, manifest=1, restore_us=120)],
            'cache244': [dict(src='snapshot', used=8192, boundary=0)],
        }

    def test_return_after_restart(self):
        result = report(self.rows, self.counts)
        self.assertTrue(result['snapshot_from_manifest'])
        self.assertEqual(result['history']['branch']['restored'], 8192)
        self.assertEqual(result['history']['replay'], 1308)

    def test_tool_append(self):
        self.rows['cache244'][0]['src'] = 'live'
        self.rows['history244'][0].update(common=8192, replay=0, fork=0, edge=10240)
        result = report(self.rows, self.counts)
        self.assertEqual(result['history']['replay'], 0)
        self.assertIsNone(result['history']['branch'])
        self.assertIsNone(result['snapshot_from_manifest'])

    def test_rewind_supersedes_lookup(self):
        self.rows['cache244'][0].update(src='checkpoint', boundary=8192, source_task=21)
        self.rows['read'] = [dict(n=8192, source_task=21, verified=1)]
        result = report(self.rows, self.counts)
        self.assertTrue(result['applied_verified'])
        self.assertIsNone(result['history']['branch'])
        self.assertIsNone(result['snapshot_from_manifest'])

    def test_failed_restore_is_replay(self):
        self.rows['cache244'][0].update(src='recompute', used=0)
        self.rows['history244'][0].update(ready=0, used=0, replay=9500)
        result = report(self.rows, dict(self.counts, cached=0))
        self.assertEqual(result['history']['replay'], 9500)
        self.assertIsNone(result['history']['branch'])

    def test_ambiguous_or_inconsistent(self):
        self.assertIsNone(report(self.rows, dict(self.counts, cached=8191))['history'])
        for name in ('history244', 'branch244', 'snapshot244'):
            rows = dict(self.rows, **{name: self.rows[name] * 2})
            history = report(rows, self.counts)['history']
            self.assertTrue(history is None or history['branch'] is None)
        self.rows['history244'][0]['replay'] = 1
        self.assertIsNone(report(self.rows, self.counts)['history'])

    def test_legacy_log(self):
        del self.rows['history244']
        result = report(self.rows, self.counts)
        self.assertIsNone(result['history'])
        self.assertEqual(result['used'], 8192)


if __name__ == '__main__':
    unittest.main()
