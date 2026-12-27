"""Offline integrity checks for the photographic sample, no local image files needed."""
from pathlib import Path
import json
import unittest
from unittest.mock import patch

from layers import score


class PhotosTest(unittest.TestCase):
    def test_photos_rebuild_and_pair(self):
        keys = ("BASE","HERE","SCRIPT","CATEGORIES","COUNTS","LABELS")
        with patch.multiple(score, **{key:getattr(score,key) for key in keys}):
            score.use_photos()
            rows = score.read(score.HERE/"results.json")["rows"]
            archive = score.read(score.HERE/"assets.json")
            self.assertEqual(36, len(rows))
            score.check_mapping({r["label"]:r for r in rows}, score.plan())
            self.assertEqual(score.read(score.HERE/"results.json")["summary"], score.report(rows))
            for r in rows:
                self.assertEqual(archive[r["arm"]+"/"+r["id"]+".png"], r["sha256"])
                for review in r["judgments"].values():
                    a,b,c = review["ratings"].values()
                    self.assertTrue(1 <= min(b,c) <= max(b,c) <= a <= 5)
                    self.assertEqual(review["score"],round((a+b+c)/3,2))
            with self.assertRaises(ValueError):
                score.report(rows[:-1])

    def test_photo_requests_match_frozen_instructions(self):
        folder = Path(__file__).resolve().parents[1]/"photos"
        programs = [json.loads(s) for s in (folder/"edits.jsonl").read_text(encoding="utf8").splitlines()]
        prompts = {r["id"]:r["original_prompt"] for r in score.read(folder/"results.json")["rows"]}
        self.assertEqual(set(prompts),set(score.read(folder/"notes.json")))
        self.assertEqual(len(programs),18)
        for p in programs:
            self.assertTrue(p["request"].startswith(prompts[p["id"]]+"\n"))
            self.assertEqual([l["src"] for l in p["stack"]],["source","plate"])
            self.assertEqual(p["stack"][1]["mask"],"matte")
