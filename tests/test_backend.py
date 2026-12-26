"""Offline GenClaw integration tests. Set GC_TEST_BROWSER=1 for real Chromium."""
import base64
import io
import json
import logging
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

import backend


def completion(text="", tool=None, arguments=None):
    message = {"role": "assistant", "content": text}
    if tool:
        message["tool_calls"] = [{
            "type": "function", "id": "call_" + tool,
            "function": {"name": tool, "arguments": json.dumps(arguments)},
        }]
    return {"choices": [{"message": message, "finish_reason": "tool_calls" if tool else "stop"}]}


def draw_response():
    # Upstream checks a minimum SVG length, parses the legend and writes the files.
    circles = "".join(
        f'<circle id="ball-{i}" cx="{15 + 24*i}" cy="42" r="9" fill="#ff0000"/>'
        for i in range(6)
    )
    return completion(
        '{"count":6}\n===SVG_CODE_START===\n'
        '<svg xmlns="http://www.w3.org/2000/svg" width="150" height="90">'
        '<rect width="150" height="90" fill="white"/>' + circles + '</svg>'
    )


class BackendIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(backend, "ROOT", self.root))
        # Keep process-level settings intact (including empty Git config values on Windows).
        self.enterContext(patch.object(os, "environ", os.environ.copy()))
        for key in tuple(os.environ):
            if key.startswith(("OPENAI_", "GEMINI_", "CC_GENCLAW_", "GENCLAW_", "MAIN_LLM_",
                               "CODE_LLM_", "SCENE_DRAFT_", "SVG_", "GC_CHANNEL")):
                del os.environ[key]
        self.addCleanup(logging.disable, logging.root.manager.disable)
        config = self.root / "config.yaml"
        config.write_text(
            'OPENAI_API_KEY: "offline-test"\nOPENAI_BASE_URL: "https://offline.invalid/v1"\n'
            'OPENAI_MODEL_NAME: "fixture-planner"\nGEMINI_I2I_MODEL_NAME: "fixture-image"\n',
            encoding="utf-8",
        )
        # Only the outbound model transports are simulated. Keep GenClaw's own
        # planner loop, hooks, image decoding, path checks and tool dispatch.
        sdk = self.enterContext(patch("openai.OpenAI"))
        self.llm = sdk.return_value.chat.completions.create
        self.post = self.enterContext(patch("requests.post"))
        backend.configure(config, generate=True, planner=True)
        buffer = io.BytesIO()
        Image.new("RGB", (24, 18), "teal").save(buffer, format="PNG")
        self.png = buffer.getvalue()
        data = "data:image/png;base64," + base64.b64encode(self.png).decode()
        self.post.return_value.json.return_value = completion(data)
        self.case = {"source": None, "prompt": "Six red balls on a table.", "meta": {}}
        self.folder = self.root / "case"
        self.audit = {}
        if os.getenv("GC_TEST_BROWSER") != "1":
            self.enterContext(patch.object(backend, "safe_render", self.render_fixture))

    @staticmethod
    def render_fixture(code, output_path, code_type="svg", **kwargs):
        from cc_genclaw.tools._code_scene_draft.render import parse_canvas_size
        Image.new("RGB", parse_canvas_size(code), "red").save(output_path)
        return str(output_path)

    def run_arm(self, arm):
        return backend.run_one(self.case, arm, self.folder, turns=6, image_budget=1, audit=self.audit)

    def wire_images(self):
        self.post.assert_called_once()
        body = self.post.call_args.kwargs["json"]
        self.assertEqual(body["model"], "fixture-image")
        content = body["messages"][0]["content"]
        self.assertEqual(content[0]["text"], self.case["prompt"])
        return [base64.b64decode(x["image_url"]["url"].split(",", 1)[1]) for x in content[1:]]

    def plan(self, *responses):
        responses = iter([completion('{"image_intent":"test"}'), *responses, completion("Done")])

        def answer(**kwargs):
            reply = next(responses)
            if callable(reply):
                reply = reply(kwargs["messages"])
            return Mock(model_dump=Mock(return_value=reply))

        self.llm.side_effect = answer

    def test_direct_and_draft_have_identical_prompt_and_one_image_call(self):
        direct = self.run_arm("direct")
        self.assertEqual(direct.read_bytes(), self.png)
        self.assertEqual(self.wire_images(), [])
        self.llm.assert_not_called()
        self.post.reset_mock()
        self.folder = self.root / "draft-case"
        self.llm.return_value.model_dump.return_value = draw_response()
        result = self.run_arm("draft")
        self.llm.assert_called_once()
        self.assertEqual(result.read_bytes(), self.png)
        row, = self.audit["image_calls"]
        draft = self.folder / row["refs"][0]
        self.assertEqual(self.wire_images(), [draft.read_bytes()])
        self.assertEqual(row["hashes"], [backend.sha(draft)])
        self.assertEqual(self.folder / row["result"], result)
        self.assertTrue((draft.parent / "final.svg").is_file())
        self.assertEqual(json.loads((draft.parent / "layout.json").read_text()), {"count": 6})
        with Image.open(draft) as img:
            self.assertEqual(img.size, (150, 90))
            self.assertEqual(img.convert("RGB").getpixel((15, 42)), (255, 0, 0))

    def test_agent_draft_result_reaches_i2i(self):
        def refine(messages):
            payload = next(json.loads(m["content"]) for m in messages if m["role"] == "tool")
            return completion(tool="i2i", arguments={
                "prompt": self.case["prompt"], "image_path": payload["draft_png_path"],
            })

        self.plan(completion(tool="code_scene_draft", arguments={
            "prompt": self.case["prompt"], "self_review": False,
        }), draw_response(), refine)
        result = self.run_arm("agent")
        self.assertEqual(self.audit["tools"], [
            {"name": "code_scene_draft", "error": False}, {"name": "i2i", "error": False},
        ])
        row, = self.audit["image_calls"]
        draft = self.folder / row["refs"][0]
        self.assertIn("code_scene_draft", draft.parts)
        self.assertEqual(self.wire_images(), [draft.read_bytes()])
        self.assertEqual(self.folder / row["result"], result)
        trace, = self.folder.glob("*/trace.jsonl")
        events = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(events[0]["name"], "perception_snapshot")
        self.assertTrue((trace.parent / "artifacts.jsonl").is_file())

    def test_agent_t2i_stops_at_image_budget(self):
        call = completion(tool="t2i", arguments={"prompt": self.case["prompt"]})
        self.plan(call, call)
        result = self.run_arm("agent")
        self.assertEqual(self.wire_images(), [])
        self.assertEqual(self.audit["tools"], [
            {"name": "t2i", "error": False}, {"name": "t2i", "error": True},
        ])
        self.assertEqual(result.read_bytes(), self.png)
        self.assertEqual(len(self.audit["image_calls"]), 1)

    def test_agent_passes_original_photo_and_detects_changed_source(self):
        src = self.root / "input photo.png"
        Image.new("RGB", (17, 12), "orange").save(src)
        self.case.update(source=src.name, prompt="Replace the cup.", meta={"source_sha256": backend.sha(src)})
        self.plan(completion(tool="i2i", arguments={
            "prompt": self.case["prompt"], "image_path": str(src),
        }))
        result = self.run_arm("agent")
        self.assertEqual(self.wire_images(), [src.read_bytes()])
        self.assertEqual(self.audit["image_calls"][0]["refs"], ["source"])
        self.assertEqual(result.read_bytes(), self.png)
        src.write_bytes(self.png)
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.run_arm("direct")
        self.post.assert_called_once()

    def test_agent_rejects_unrelated_image_before_upload(self):
        other = self.root / "outside.png"
        other.write_bytes(self.png)
        self.plan(completion(tool="i2i", arguments={
            "prompt": self.case["prompt"], "image_path": str(other),
        }), completion("Cannot continue"))
        with self.assertRaisesRegex(RuntimeError, "without producing an image"):
            self.run_arm("agent")
        self.assertEqual(self.audit["tools"], [{"name": "i2i", "error": True}])
        self.assertEqual(self.audit["image_calls"], [])
        self.post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
