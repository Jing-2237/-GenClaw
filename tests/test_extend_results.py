"""Regression checks on the published holdout. Does not need benchmark files."""
import json
import unittest
from pathlib import Path
from collections import Counter
from extend.stats import build_stats


ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/"extend"


def read(f):
    return json.loads(f.read_bytes())


class TestHoldout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=read(HERE/"results.json")["rows"]

    def test_full_design(self):
        plans=[json.loads(s) for s in (HERE/"edits.jsonl").read_text(encoding="utf8").splitlines()]
        self.assertEqual(len(plans),42)
        self.assertEqual(Counter(r["category"] for r in self.rows),
                         {"adjust":28,"remove":28,"replace":28})
        self.assertEqual({r["id"] for r in self.rows},{p["id"] for p in plans})
        self.assertEqual({p["id"] for p in plans if p["op"]=="replace"},
                         set(read(HERE/"new_objects.json")))
        self.assertEqual(84,len({r["label"] for r in self.rows}))
        assets=read(HERE/"assets.json")
        for row in self.rows:
            self.assertEqual(row["sha256"],assets[row["arm"]+"/"+row["id"]+".png"])
            for j in row["judgments"].values():
                a,b,c=j["ratings"].values()
                self.assertTrue(a>=max(b,c))
                self.assertEqual(j["score"],round((a+b+c)/3,2))

    def test_rebuild_statistics(self):
        old=read(ROOT/"photos/results.json")["rows"]
        stats=build_stats(old,self.rows)
        self.assertEqual(stats,read(HERE/"stats.json"))
        self.assertEqual(60,stats["combined"]["n"])
        self.assertEqual(42,stats["new"]["n"])

    def test_same_plate_control(self):
        assets=read(HERE/"assets.json")
        controls=read(HERE/"ablation.json")["rows"]
        self.assertEqual(len(controls),42)
        for c in controls:
            self.assertEqual(c["plate"],assets["plates/"+c["id"]+".png"])
            row=next(r for r in self.rows if r["id"]==c["id"] and r["arm"]=="code")
            self.assertEqual(row["pixels"],c["masked"])
