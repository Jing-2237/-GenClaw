"""Offline tests. The last test also checks real data when already downloaded."""
import base64
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from benches import genevalpp as ge


class GenEvalPPTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "result.png"
        Image.new("RGBA", (12, 9), (90, 67, 2, 51)).save(self.output)
        rows = [
            {"tag": tag, "prompt": f"Example {tag} {n}",
             "include": [{"class": "toy", "count": 2, "region": "left",
                          "size": "smaller", "color": "red"}],
             "exclude": [{"class": "toy", "count": 3}]}
            for tag in ge.TAGS for n in range(40)
        ]
        texts = {
            ge.PROMPTS: "\n".join(r["prompt"] for r in rows),
            ge.METADATA: "\n".join(json.dumps(r) for r in rows),
            ge.EVALUATOR: 'SYSTEM_PROMPT = "system"\nraise RuntimeError("do not execute")',
        }
        files = {name: text.encode() for name, text in texts.items()}
        digests = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
        for mock in [patch.dict(ge.SHA256, digests),
                     patch.object(ge, "_download", side_effect=files.__getitem__)]:
            mock.start()
            self.addCleanup(mock.stop)
        self.cases = ge.prepare(self.root)

    def test_sampling_and_cache(self):
        self.assertEqual([c["id"] for c in self.cases],
                         [f"ge-{n:03d}" for n in range(1, 281, 40)])
        self.assertEqual({c["category"] for c in self.cases}, set(ge.TAGS))
        self.assertTrue(all(c["source"] is None for c in self.cases))
        self.assertEqual(len(ge.prepare(self.root, 2)), 14)
        self.assertEqual(len(ge.prepare(self.root, 0)), 280)
        self.assertEqual(ge.prepare(self.root, 40)[-1]["id"], "ge-280")
        self.assertEqual(ge._download.call_count, 3)
        for n in (-1, 41, 2.5):
            with self.assertRaises(ValueError):
                ge.prepare(self.root, n)
        (self.root / "data" / "genevalpp" / ge.PROMPTS).write_text("bad cache")
        with self.assertRaisesRegex(ValueError, "checksum"):
            ge.prepare(self.root)

    def test_messages_and_binary_grades(self):
        judge = Mock(return_value='```json\n{"correct":1,"reason":"ok"}\n```')
        result = ge.score(self.root, self.cases[0], self.output, judge)
        self.assertEqual(result["score"], 1.0)
        self.assertEqual(result["line"], 1)
        self.assertEqual(judge.call_args.kwargs, {"temperature": 0.0, "max_tokens": 200})
        system, user = judge.call_args.args[0]
        self.assertEqual(system, {"role": "system", "content": "system"})
        text, image = user["content"]
        self.assertEqual(
            text["text"],
            "Instruction:\nExample color_attr 0\n\nExpectation checklist:\n"
            "This image should contain:\n- red-colored smaller 2 toys located in the left "
            "part of the image.\n- No more than 2 toys should appear.",
        )
        prefix, encoded = image["image_url"]["url"].split(",")
        self.assertEqual(prefix, "data:image/jpeg;base64")
        with Image.open(io.BytesIO(base64.b64decode(encoded))) as decoded:
            self.assertEqual((decoded.format, decoded.mode, decoded.size), ("JPEG", "RGB", (12, 9)))
        judge.return_value = '{"correct":0}'
        self.assertEqual(ge.score(self.root, self.cases[0], self.output, judge)["score"], 0.0)

    def test_invalid_response_or_changed_case_cannot_look_like_a_wrong_answer(self):
        for response in ('{}', 'bad', '{"correct": -1}', '{"correct": true}', '{"correct": "1"}'):
            with self.assertRaises(ValueError):
                ge.score(self.root, self.cases[0], self.output, Mock(return_value=response))
        with self.assertRaises(ValueError):
            ge.score(self.root, dict(self.cases[0], prompt="changed"), self.output, Mock())


class OfficialDataTest(unittest.TestCase):
    def test_all_official_checklists_if_cached(self):
        root = Path(__file__).resolve().parents[1]
        if not all((root / "data" / "genevalpp" / name).is_file() for name in ge.SHA256):
            self.skipTest("Prepare GenEval++ first for the optional full-data check")
        with patch.object(ge, "_download", side_effect=AssertionError("offline")):
            cases = ge.prepare(root, 0)
        self.assertEqual(len(cases), 280)
        # Digest of all 280 strings produced by the pinned upstream checklist function.
        text = "\n".join(ge._checklist(c["meta"]) for c in cases)
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(),
                         "05b2a07b5672e0d7d9f3233152339050ca41a59e2e445a5b621f7451bf5952f0")


if __name__ == "__main__":
    unittest.main()
