"""Offline checks for the ImgEdit Basic adapter. Never call a real judge."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from zipfile import ZipFile

import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity

from benches import imgedit as ie


def _png(img):
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


class ImgEditTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "data" / "imgedit"
        self.folder.mkdir(parents=True)
        edits, meta, prompts = {}, {}, {}
        for i, cat in enumerate(ie.CATEGORIES):
            key = str(i)
            edits[key] = {"prompt": f"edit {i}", "edit_type": cat, "id": "pair/test.png"}
            meta[key] = {"edit_type": cat, "caption": f"edit {i}",
                         "ref_image_path": "singleturn/pair/test.png",
                         "mask_image_path": "singleturn/pair/test_mask.png"}
            prompts[cat] = f"{cat}: <edit_prompt>"
        for file, obj in [("basic_edit.json", edits), ("metafile_imgeditbench.json", meta),
                          ("prompts.json", prompts)]:
            (self.folder / file).write_text(json.dumps(obj), encoding="utf-8")
        ref = Image.new("RGB", (40, 32))
        # A small mask checks nearest-neighbor resize and background inversion.
        mask = Image.new("L", (20, 16), 128)
        mask.paste(129, (0, 0, 10, 16))
        with ZipFile(self.folder / "singleturn.zip", "w") as data:
            data.writestr("singleturn/pair/test.png", _png(ref))
            data.writestr("singleturn/pair/test_mask.png", _png(mask))
            data.writestr("unrelated.png", _png(ref))
        self.out = self.root / "output.png"
        ref.paste((255, 255, 255), (20, 0, 40, 32))
        ref.save(self.out)
        hashes = {file.name: ie._sha(file) for file in self.folder.iterdir()}
        overrides = patch.dict(ie.HASHES, hashes)
        overrides.start()
        self.addCleanup(overrides.stop)
        self.cases = {r["category"]: r for r in ie.prepare(self.root)}

    def test_prepare_is_stable_offline_and_rejects_corruption(self):
        self.assertEqual(list(self.cases.values()), ie.prepare(self.root, 0))
        self.assertEqual(tuple(self.cases), ie.CATEGORIES)
        self.assertFalse((self.folder / "source" / "unrelated.png").exists())
        for k in (-1, 24, True):
            with self.assertRaises(ValueError):
                ie.prepare(self.root, k)
        (self.folder / "singleturn.zip").write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "checksum"):
            ie.prepare(self.root)

    def test_official_message_order_and_rounded_mean(self):
        case = self.cases["replace"]
        judge = Mock(return_value="Brief reasoning: ok\nPrompt Compliance: 4\n"
                                  "Visual Naturalness: 3\nPhysical & Detail Integrity: 3")
        result = ie.score(self.root, case, self.out, judge)
        self.assertEqual(result["score"], 3.33)
        judge.assert_called_once_with([{"role": "user", "content": [
            {"type": "text", "text": "replace: edit 1"},
            {"type": "local_image", "path": str((self.root / case["source"]).resolve())},
            {"type": "local_image", "path": str(self.out.resolve())},
        ]}])
        with self.assertRaises(ValueError):
            ie.score(self.root, dict(case, prompt="rewritten"), self.out, judge)
        judge.assert_called_once()

    def test_refuse_partial_or_bad_scores(self):
        for raw in ("A: 5\nB: 3", "A: 1\nB: 3\nC: 6", "A: 1\nA: 2\nC: 3"):
            with self.assertRaises(ValueError):
                ie.score(self.root, self.cases["remove"], self.out, lambda m: raw)

    def test_masked_psnr_and_window_ssim(self):
        local = ie.preservation(self.root, self.cases["replace"], self.out)
        other = ie.preservation(self.root, self.cases["background"], self.out)
        self.assertEqual(local["psnr"], 100.0)
        self.assertEqual(other["psnr"], 0.0)
        self.assertAlmostEqual(local["ssim_masked"], 1.0)
        self.assertLess(other["ssim_masked"], 0.001)
        self.assertEqual(local["valid_windows"], (20 - 10) * (32 - 10))
        self.assertEqual(local["ssim"], other["ssim"])
        # Reproduce the exact public script's mask= call with scikit-image 0.25.2.
        a = np.zeros((32, 40), dtype=np.float32)
        b = a.copy()
        b[:, 20:] = 1
        value = structural_similarity(b, a, data_range=1.0, win_size=11, gaussian_weights=True,
                                      use_sample_covariance=False, mask=(b == 0))
        self.assertAlmostEqual(local["ssim"], value, places=10)

    def test_skipped_types_and_resize(self):
        for cat in ("style", "extract", "add"):
            self.assertIsNone(ie.preservation(self.root, self.cases[cat], self.out)["psnr"])
        Image.new("RGB", (13, 22)).save(self.out)
        result = ie.preservation(self.root, self.cases["remove"], self.out)
        self.assertEqual(result["psnr"], 100.0)
        self.assertAlmostEqual(result["ssim"], 1.0)


class CachedImgEditTests(unittest.TestCase):
    def test_real_data_if_cached(self):
        root = Path(__file__).resolve().parents[1]
        if not all((root / "data" / "imgedit" / f).is_file() for f in ie.HASHES):
            self.skipTest("No official ImgEdit cache")
        cases = ie.prepare(root)
        self.assertEqual([c["id"] for c in cases], [
            "ie-97", "ie-628", "ie-510", "ie-1082", "ie-281", "ie-1009", "ie-1149", "ie-450", "ie-673"])
        self.assertEqual(len({c["source"] for c in cases}), 9)
        for c in cases:
            for file in (c["source"], c["meta"]["mask"]):
                with Image.open(root / file) as img:
                    img.verify()


if __name__ == "__main__":
    unittest.main()
