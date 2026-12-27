"""Offline layer study tests. Set GC_TEST_BROWSER=1 to exercise compose.js."""
import json
import os
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from benches import imgedit
from layers import score, segment


class LayerScoreTests(unittest.TestCase):
    def setUp(self):
        archive = score.read(score.HERE / "results.json")
        self.rows = archive["rows"]
        self.summary = archive["summary"]

    def test_frozen_summary_pairs_by_id_and_counts_both_arms_for_agreement(self):
        direct = [r for r in self.rows if r["arm"] == "direct"]
        code = [r for r in self.rows if r["arm"] == "code"]
        summary = score.report(direct + code[::-1])
        self.assertEqual(summary, self.summary)
        by_category = summary["by_category"]
        self.assertEqual(set(by_category), {"remove", "replace", "background", "adjust"})
        for group, n in [(summary["all"], 12)] + [(v, 3) for v in by_category.values()]:
            self.assertEqual(group["agreement"]["n"], 2 * n)
            for stats in [group["primary"], group["second"], *group["pixels"].values()]:
                self.assertEqual(stats["n"], n)
                self.assertEqual(stats["wins"] + stats["ties"] + stats["losses"], n)
                self.assertAlmostEqual(stats["delta"], stats["code"] - stats["direct"])

    def test_frozen_labels_inputs_and_raw_ratings(self):
        labels = {r["label"]: r for r in self.rows}
        self.assertEqual(len(labels), len(self.rows))
        score.check_mapping(labels, score.plan())
        pairs = {}
        for row in self.rows:
            with self.subTest(label=row["label"]):
                inputs = row["inputs"]
                self.assertEqual(inputs["after.png"], row["sha256"])
                shared = (inputs["before.jpg"], inputs["rubric.txt"], row["mask_sha256"],
                          row["original_prompt"], row["pixels"]["preserved_fraction"])
                self.assertEqual(pairs.setdefault(row["id"], shared), shared)
                self.assertEqual(set(row["judgments"]), {"primary", "second"})
                for review in row["judgments"].values():
                    ratings = imgedit._ratings(review["raw"])
                    self.assertEqual(ratings, review["ratings"])
                    self.assertEqual(round(sum(ratings.values()) / 3, 2), review["score"])

    def test_invalid_pairs_or_arm_rejected(self):
        row, *rest = self.rows
        for bad in [rest, self.rows + [row], rest + [dict(row, arm="guided")],
                    rest + [dict(row, id="ie-99999")]]:
            with self.subTest(last=bad[-1]["id"], count=len(bad)), self.assertRaises(ValueError):
                score.report(bad)

    def test_wrong_category_even_with_balanced_counts(self):
        a = self.rows[0]
        b = next(r for r in self.rows if r["category"] != a["category"] and r["arm"] == a["arm"])
        a["category"], b["category"] = b["category"], a["category"]
        with self.assertRaisesRegex(ValueError, "category"):
            score.report(self.rows)

    def test_missing_scores_cannot_shrink_the_denominator(self):
        row = self.rows[0]
        for obj, key in [(row["judgments"]["second"], "score"), (row["pixels"], "unchanged")]:
            with self.subTest(key=key), patch.dict(obj, {key: None}):
                with self.assertRaisesRegex(ValueError, "Missing score"):
                    score.report(self.rows)

    def test_duplicate_mapping_or_unknown_label_rejected(self):
        mapping = {r["label"]: r for r in self.rows}
        with self.assertRaises(ValueError):
            score.check_mapping(dict(mapping, s01=mapping["s02"]), score.plan())
        mapping["s25"] = mapping.pop("s01")
        with self.assertRaises(ValueError):
            score.check_mapping(mapping, score.plan())

    def test_changed_packet_rejected_before_grading(self):
        row = self.rows[0]
        fields = ("id", "arm", "size", "sha256", "mask_sha256", "inputs")
        frozen = {key: row[key] for key in fields}
        changed = dict(frozen, mask_sha256="0" * 64)
        answers = {j: review["raw"] for j, review in row["judgments"].items()}
        with (patch.object(score, "packet", return_value=(None, {}, changed)),
              patch.object(score.evaluate, "grade") as grade):
            with self.assertRaisesRegex(ValueError, "Inputs changed"):
                score.make_row({}, None, row["label"], frozen, answers)
            grade.assert_not_called()

    def test_unchanged_requires_all_channels_and_inverts_background(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        case = dict(id="test", source="src.png", meta={"mask": "mask.png"}, category="remove")
        src = Image.new("RGB", (4, 1))
        src.save(root / "src.png")
        src.putpixel((0, 0), (0, 0, 1))
        src.save(root / "edit.png")
        mask = Image.new("L", (2, 1), 128)
        mask.putpixel((0, 0), 129)
        mask.save(root / "mask.png")
        with patch.object(score, "ROOT", root):
            self.assertEqual(score.unchanged(case, root / "edit.png"), 0.5)
            case["category"] = "background"
            self.assertEqual(score.unchanged(case, root / "edit.png"), 1.0)


class LayerProgramTests(unittest.TestCase):
    def test_plans_and_layer_order(self):
        lines = (score.HERE / "plans.jsonl").read_text(encoding="utf8").splitlines()
        plans = [json.loads(line) for line in lines]
        targets = score.read(score.HERE / "new_objects.json")
        self.assertEqual(set(targets), {p["id"] for p in plans if p["op"] == "replace"})
        self.assertEqual(Counter(p["op"] for p in plans),
                         {"erase": 3, "replace": 3, "background": 3, "tint": 3})
        self.assertEqual(len({p["id"] for p in plans}), 12)
        for item in plans:
            with self.subTest(case=item["id"]):
                self.assertRegex(item["id"], r"^ie-\d+$")
                self.assertTrue(item["boxes"])
                boxes = item["boxes"] + targets.get(item["id"], [])
                if item["roi"] is not None:
                    boxes.append(item["roi"])
                for x1, y1, x2, y2 in boxes:
                    self.assertTrue(0 <= x1 < x2 <= 1000 and 0 <= y1 < y2 <= 1000)
                stack = item["stack"]
                self.assertEqual([layer["z"] for layer in stack], list(range(len(stack))))
                self.assertTrue(all(0 <= layer["opacity"] <= 1 for layer in stack))
                self.assertNotIn("mask", stack[0])
                self.assertEqual(stack[-1]["mask"], "matte")
                if item["op"] == "background":
                    expected = ["plate"] + ["shadow"] * (len(stack) - 2) + ["source"]
                else:
                    expected = ["source", "tint" if item["op"] == "tint" else "plate"]
                self.assertEqual([layer["src"] for layer in stack], expected)

    def test_invalid_prompt_boxes_rejected_before_inference(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        src, out = root / "src.png", root / "out.png"
        with patch.object(segment, "_encode") as encode:
            for box in [[1, 2, 3], [1, 1, 1, 2], [0, 5, 9, 2], [-1, 0, 2, 3], [0, 0, 3, 1001]]:
                with self.subTest(box=box), self.assertRaisesRegex(ValueError, "positive area"):
                    segment.segment(src, box, out)
            with self.assertRaisesRegex(ValueError, "separate"):
                segment.segment(src, [0, 0, 1000, 1000], src)
            encode.assert_not_called()
        self.assertFalse(out.exists())

    def test_box_scaling_and_highest_iou_mask_without_model_weights(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        src, out = root / "src.png", root / "out.png"
        Image.new("RGB", (8, 4)).save(src)
        # Only the second candidate has a foreground, in the top-left quadrant.
        logits = -np.ones((1, 1, 2, 2, 2), dtype=np.float32)
        logits[0, 0, 1, 0, 0] = 1
        with (patch.object(segment, "_encode", return_value=((8, 4), (1024, 512), {})),
              patch.object(segment, "_session") as session):
            decoder = session.return_value
            decoder.run.return_value = np.array([[[0.1, 0.9]]]), logits
            meta = segment.segment(src, [250, 0, 750, 1000], out)
            boxes = decoder.run.call_args.args[1]["input_boxes"]
            np.testing.assert_array_equal(boxes, [[[256, 0, 768, 512]]])
        self.assertEqual(meta["predicted_iou"], 0.9)
        with Image.open(out) as mask:
            self.assertEqual((mask.mode, mask.size), ("L", (8, 4)))
            self.assertEqual(set(mask.tobytes()), {0, 255})
            self.assertEqual(mask.getpixel((0, 3)), 255)
            self.assertEqual(mask.getpixel((7, 0)), 0)

    @unittest.skipUnless(os.getenv("GC_TEST_BROWSER") == "1", "Set GC_TEST_BROWSER=1 for Chromium")
    def test_canvas_replacement_unions_masks_and_obeys_z_and_opacity(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel=os.getenv("GC_CHANNEL") or None, args=["--disable-gpu"])
            page = browser.new_page()
            page.route("**/*", lambda route: route.abort())
            assets = page.evaluate("""() => {
              const c = document.createElement('canvas');
              c.width = c.height = 1024;
              const ctx = c.getContext('2d');
              const stripe = (color, x, width) => {
                ctx.fillStyle = 'black'; ctx.fillRect(0, 0, 1024, 1024);
                ctx.fillStyle = color; ctx.fillRect(x, 0, width, 1024);
                return c.toDataURL();
              };
              return {source: stripe('red', 0, 1024), plate: stripe('blue', 0, 1024),
                      old0: stripe('white', 0, 256), new0: stripe('white', 256, 256)};
            }""")
            plan = dict(op="replace", expand=0, feather=0)
            stack = [dict(src="plate", z=1, opacity=0.5, mask="matte"),
                     dict(src="source", z=0, opacity=1)]
            result = page.evaluate((score.HERE / "compose.js").read_text(encoding="utf8"),
                                   dict(assets=assets, plan=plan, stack=stack))
            old, new, outside = page.evaluate("""async url => {
              const img = new Image(); img.src = url; await img.decode();
              const c = document.createElement('canvas'); c.width = c.height = 1024;
              const ctx = c.getContext('2d'); ctx.drawImage(img, 0, 0);
              return [128,384,768].map(x => [...ctx.getImageData(x,500,1,1).data]);
            }""", result["image"])
            browser.close()
        self.assertEqual(outside, [255, 0, 0, 255])
        self.assertEqual(old, new)
        # Chromium rounds the source-over blend to 8 bits.
        np.testing.assert_allclose(old, [127, 0, 128, 255], atol=1)


if __name__ == "__main__":
    unittest.main()
