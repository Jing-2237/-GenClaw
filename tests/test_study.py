"""Offline checks for the paired mini32 study and its archived scores."""
import unittest
from unittest.mock import Mock, patch

from study import evaluate


class StudyTests(unittest.TestCase):
    def setUp(self):
        archive = evaluate.read(evaluate.ARCHIVE)
        self.rows = archive["rows"]
        self.summary = archive["summary"]

    def test_archived_summary_uses_pairs_and_fixed_denominators(self):
        # Put the arms in opposite orders so positional pairing would be wrong.
        direct = [r for r in self.rows if r["arm"] == "direct"]
        guided = [r for r in self.rows if r["arm"] == "guided"]
        summary = evaluate.report(direct + guided[::-1])
        self.assertEqual(summary, self.summary)
        for judge in ("primary", "second"):
            self.assertEqual({k: v["n"] for k, v in summary[judge].items()},
                             {"genevalpp": 7, "imgedit9": 9, "imgedit7": 7})
        for metric in ("psnr", "ssim", "ssim_masked"):
            self.assertEqual(summary["pixels"][metric]["n"], 6)
        self.assertEqual(summary["ge_agreement"]["n"], 14)
        self.assertEqual(summary["ie_agreement"]["n"], 18)

    def test_reject_duplicate_or_incomplete_pairs(self):
        rows = self.rows
        with self.assertRaises(ValueError):
            evaluate.report(rows + [rows[0]])
        for arm in ("direct", "guided"):
            missing = next(r for r in rows if r["arm"] == arm)
            with self.subTest(arm=arm), self.assertRaisesRegex(ValueError, "Incomplete pair"):
                evaluate.report([r for r in rows if r is not missing])
        with self.assertRaisesRegex(ValueError, "Missing or duplicate categories"):
            evaluate.report([r for r in rows if r["category"] != "add"])

    def test_swapped_categories_preserve_counts_but_break_pairs(self):
        a, b = [r for r in self.rows if r["arm"] == "guided"][:2]
        a["category"], b["category"] = b["category"], a["category"]
        with self.assertRaisesRegex(ValueError, "Different categories"):
            evaluate.report(self.rows)

    def test_missing_scores_cannot_shrink_denominator(self):
        row = next(r for r in self.rows if r["category"] == "replace")
        for scores, key in ((row["judgments"]["second"], "score"), (row["pixels"], "ssim")):
            with self.subTest(key=key), patch.dict(scores, {key: None}):
                with self.assertRaisesRegex(ValueError, "Missing score"):
                    evaluate.report(self.rows)

    def test_changed_image_or_rubric_rejected_before_grading(self):
        case = {"id": "ge-001", "bench": "genevalpp"}
        path = Mock()
        files = {"rubric.txt": b"original"}
        entry = {"sha256": evaluate.digest(b"image"), "inputs": evaluate.checksums(files)}
        with (patch.object(evaluate, "inputs", return_value=(path, {}, [1, 1])),
              patch.object(evaluate, "materialize", return_value=files),
              patch.object(evaluate, "grade") as grade):
            for image, rubric in ((b"changed", b"original"), (b"image", b"changed")):
                path.read_bytes.return_value = image
                files["rubric.txt"] = rubric
                with self.subTest(image=image), self.assertRaisesRegex(ValueError, "changed"):
                    evaluate.make_row(case, "direct", None, entry, {"primary": "raw"})
            grade.assert_not_called()

    def test_imgedit_dimensions_must_match_category_rubric(self):
        case = {"id": "ie-97", "bench": "imgedit", "category": "add"}
        rubric = ("Prompt Compliance: A number from 1 to 5\n"
                  "Visual Naturalness: A number from 1 to 5\n"
                  "Physical & Detail Coherence: A number from 1 to 5")
        row = next(r for r in self.rows if r["id"] == case["id"])
        result = row["judgments"]["primary"]
        with patch.object(evaluate.imgedit, "score", return_value=result):
            self.assertEqual(evaluate.grade(case, None, result["raw"], rubric), result)
            replace_rubric = rubric.replace("Coherence", "Integrity")
            with self.assertRaisesRegex(ValueError, "Unexpected dimensions"):
                evaluate.grade(case, None, result["raw"], replace_rubric)


if __name__ == "__main__":
    unittest.main()
