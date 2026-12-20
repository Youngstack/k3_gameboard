import csv
from decimal import Decimal
import tempfile
import unittest
from pathlib import Path

from measure_latency import FIELDS, analyze


class Quantiles(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "samples.csv"

    def fixture(self, *, ghost=False, slow=False, missing=False, duplicate=False):
        with self.path.open("w", newline="") as fh:
            out = csv.writer(fh)
            out.writerow(FIELDS)
            for group in ("normal", "contrast"):
                for i in range(1, 21):
                    if missing and i == 5:
                        continue
                    run = 1 if duplicate and i == 2 else i
                    interval = (100 if i >= 19 and slow else i) if group == "normal" else i * 2
                    out.writerow([run, group, 60, 20, 20 + interval,
                                  "yes" if i == 8 and ghost else "no"])
        return self.path

    def test_p95_is_nineteenth_value(self):
        report = analyze(self.fixture())
        self.assertEqual(report["groups"]["normal"]["n"], 20)
        self.assertAlmostEqual(report["groups"]["normal"]["p95_ms"], Decimal(19) * 1000 / 60, places=5)
        self.assertAlmostEqual(report["groups"]["contrast"]["p50_ms"], 350, places=5)
        self.assertTrue(report["meets_recorded_thresholds"])

    def test_does_not_pass_ghosting_or_slow_normal_turn(self):
        self.assertFalse(analyze(self.fixture(ghost=True))["meets_recorded_thresholds"])
        self.assertFalse(analyze(self.fixture(slow=True))["meets_recorded_thresholds"])

    def test_requires_twenty_distinct_samples_per_group(self):
        with self.assertRaisesRegex(ValueError, "20 个样本"):
            analyze(self.fixture(missing=True))
        with self.assertRaisesRegex(ValueError, "唯一"):
            analyze(self.fixture(duplicate=True))


if __name__ == "__main__":
    unittest.main()
