"""Exercise the extension using only the published 18 pairs."""

import copy
import json
from pathlib import Path
import unittest

from extend.stats import build_stats


OLD = json.loads((Path(__file__).resolve().parents[1] / "photos/results.json").read_text(encoding="utf-8"))
ROWS = OLD["rows"]


class TestPairedStats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Split only as a test fixture. No extension data are used.
        cls.stats = build_stats(ROWS[:18], ROWS[18:])

    def test_published_summary(self):
        data = self.stats["combined"]
        metrics = data["metrics"]
        expected = OLD["summary"]["all"]
        for name in ("primary", "second", "psnr", "ssim", "ssim_masked"):
            reference = expected[name] if name in expected else expected["pixels"][name]
            for field, value in reference.items():
                self.assertAlmostEqual(metrics[name][field], value)
        self.assertEqual(data["agreement"]["equal"], 17)
        self.assertEqual(data["agreement"]["pairs"], 18)
        self.assertEqual(data["agreement"]["outputs"], 36)
        self.assertEqual(data["agreement"]["same_direction_including_ties"], 14)
        self.assertEqual(data["agreement"]["opposite_direction"], 0)
        for category, ref in OLD["summary"]["by_category"].items():
            self.assertAlmostEqual(data["by_category"][category]["primary"]["delta"], ref["primary"]["delta"])
        self.assertEqual(metrics["two_round_mean"]["n"], 18)
        self.assertAlmostEqual(metrics["two_round_mean"]["delta"], 0.3788888888888889)
        self.assertAlmostEqual(metrics["prompt"]["delta"], 13 / 18)
        json.dumps(self.stats, allow_nan=False)

    def test_exact_and_resampled_statistics(self):
        primary = self.stats["combined"]["metrics"]["primary"]
        self.assertEqual(primary["sign_p"], 0.3017578125)  # 2 P(Bin(15, .5) <= 5)
        self.assertEqual(self.stats["combined"]["metrics"]["ssim"]["sign_p"], 2 / 2**18)
        self.assertAlmostEqual(primary["ci95"][0], -0.1311111111)
        self.assertAlmostEqual(primary["ci95"][1], 0.8327777778)
        self.assertAlmostEqual(primary["loo_range"][0], 0.2341176471)
        self.assertAlmostEqual(primary["loo_range"][1], 0.45)
        self.assertEqual(self.stats["old"]["n"], 9)
        self.assertEqual(self.stats["new"]["n"], 9)
        self.assertEqual(self.stats["method"]["seed"], 20261227)
        self.assertEqual(self.stats["method"]["draws"], 50_000)
        self.assertEqual(self.stats, build_stats(ROWS[:18][::-1], ROWS[18:][::-1]))

    def test_single_pair_and_ties(self):
        report = build_stats(ROWS[:2], ROWS[2:4])
        tied = report["old"]["metrics"]["primary"]
        self.assertEqual(tied["ci95"], [0, 0])
        self.assertIsNone(tied["sign_p"])
        self.assertIsNone(tied["loo_range"])
        self.assertEqual(report["new"]["metrics"]["primary"]["sign_p"], 1)

    def test_reject_repeats_within_and_across_cohorts(self):
        again = copy.deepcopy(ROWS[:2])
        for row in again:
            row["id"] = "renamed"
        for old, new in [(ROWS[:2] + again, ROWS[2:4]), (ROWS[:2], again)]:
            with self.assertRaisesRegex(ValueError, "repeated source"):
                build_stats(old, new)
        for row in again:
            row["inputs"]["before.jpg"] = "a" * 64
            row["id"] = ROWS[0]["id"]
        with self.assertRaisesRegex(ValueError, "repeated id"):
            build_stats(ROWS[:2], again)

    def test_bad_pairs(self):
        for bad in ([], ROWS[:1], ROWS[:2] + ROWS[:1]):
            with self.assertRaises(ValueError):
                build_stats(bad, ROWS[2:4])
        for field, value in (
            ("arm", "other"), ("category", "different"), ("size", [0, 256]),
            ("mask_sha256", "0" * 64), ("original_prompt", "different"),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                build_stats([ROWS[0], {**ROWS[1], field: value}], ROWS[2:4])

    def test_bad_hash_dimension_or_reading(self):
        for path, value in (
            ("inputs/before.jpg", "a" * 64), ("inputs/before.jpg", "bad"),
            ("inputs/rubric.txt", "b" * 64), ("inputs/after.png", "c" * 64),
            ("judgments/second/ratings", {"Prompt Compliance": 4, "X": 3, "Y": 3}),
            ("judgments/primary/ratings/Prompt Compliance", 6),
            ("judgments/primary/score", float("nan")), ("pixels/ssim_masked", float("inf")),
        ):
            bad = copy.deepcopy(ROWS[:2])
            item = bad[1]
            *keys, last = path.split("/")
            for key in keys:
                item = item[key]
            item[last] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                build_stats(bad, ROWS[2:4])


if __name__ == "__main__":
    unittest.main()
