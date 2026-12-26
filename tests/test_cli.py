import argparse
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

import bench


class ReportTests(unittest.TestCase):
    def row(self, arm, i, tag, score):
        return dict(arm=arm, bench="genevalpp", id=i, repeat=1, category=tag,
                    status="ok", score=score, psnr=None, ssim=None, ssim_masked=None,
                    used_draft=False, requests=1)

    def test_macro_not_micro_and_incomplete(self):
        rows = [self.row("direct", "a", "one", 1), self.row("direct", "b", "one", 1),
                self.row("direct", "c", "two", 0)]
        stats = bench.summarize(rows)["genevalpp/direct"]
        self.assertEqual(stats["macro"], .5)
        self.assertAlmostEqual(stats["micro_valid_only"], 2/3)
        rows[1]["score"] = None
        self.assertIsNone(bench.summarize(rows)["genevalpp/direct"]["macro"])

    def test_pairing_by_id_ignores_missing_scores(self):
        rows = [self.row("direct", 1, "one", 0), self.row("agent", 2, "two", 0),
                self.row("direct", 2, "two", None), self.row("agent", 1, "one", 1)]
        result = bench.paired(rows)["genevalpp/agent-direct"]["score"]
        self.assertEqual(result, dict(n=1, wins=1, losses=0, ties=0, delta=1))

    def test_resume_and_failure_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "input.png"
            Image.new("RGB", (5, 6), "green").save(source)
            folder = root / "job"
            args = argparse.Namespace(turns=1, image_budget=1, retry_incomplete=False)
            call = ({"prompt": "test"}, {"arm":"direct", "job":"test"}, folder, args)
            with patch.object(bench.backend, "run_one", side_effect=RuntimeError("offline")):
                with self.assertRaises(RuntimeError):
                    bench.one_image(*call)
            self.assertEqual(bench.read(folder/"generation.json")["status"], "failed")
            with self.assertRaises(ValueError):
                bench.one_image(*call)
            args.retry_incomplete = True
            with patch.object(bench.backend, "run_one", return_value=source) as run:
                bench.one_image(*call)
                bench.one_image(*call)
                run.assert_called_once()
                self.assertTrue((folder/"attempt-01/record.json").exists())
                (folder/"final.png").write_bytes(b"altered")
                with self.assertRaises(ValueError):
                    bench.one_image(*call)

    def test_prepare_disallows_draft_for_editing(self):
        args = argparse.Namespace(bench="imgedit", per_category=1, ids=None, arms="draft", repeats=1)
        with patch.object(bench.imgedit, "prepare", return_value=[{"source":"edit.png"}]):
            with self.assertRaises(ValueError):
                bench.prepare(args, Path("."))
