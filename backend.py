"""Narrow adapter around the pinned upstream. No endpoint is invoked on import."""
from __future__ import annotations

import base64
import contextlib
import hashlib
import logging
import mimetypes
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT / "upstream" / "GenClaw"
PIN = "beaf18ad6d9e01fbba91183bec2612e7da75e66f"
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
sys.path.insert(0, str(UPSTREAM / "src"))


def check_upstream():
    if not (UPSTREAM / "src/cc_genclaw/llm.py").is_file():
        raise RuntimeError("Run git submodule update --init --recursive first")
    if (UPSTREAM / ".git").exists():
        revision = subprocess.check_output(
            ["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"], text=True
        ).strip()
        if revision != PIN:
            raise RuntimeError("Submodule HEAD differs from the pin. Run git submodule update")


def configure(path: Path, *, generate=False, planner=False, vlm=False):
    """Never persist credentials or the gateway URL."""
    check_upstream()
    from cc_genclaw.config import load_genclaw_config
    from cc_genclaw.llm import LLMConfig
    from cc_genclaw.tools._image_gen import core
    from cc_genclaw.tools._code_scene_draft.generate import gen_model

    if not path.is_file():
        raise RuntimeError("Missing config.yaml. Copy config.example.yaml and configure local keys.")
    os.environ["GENCLAW_CONFIG_PATH"] = str(path.resolve())
    load_genclaw_config(str(path.resolve()))
    logging.disable(logging.CRITICAL)
    models = {}

    def check(url, key, model, role):
        if not (url and key and model) or "your-gateway.example" in url:
            raise ValueError("Missing endpoint, key or deployment for " + role)
        if not url.startswith(("https://", "http://127.0.0.1:", "http://localhost:")):
            raise ValueError("Use HTTPS or a local loopback gateway")

    if generate:
        cfg = core._load_default_provider()
        name = core._resolve_model(cfg, False)
        if cfg["protocol"] != "openai_chat" or name != core._resolve_model(cfg, True):
            raise ValueError("Both image routes must use the same openai_chat image model")
        check(cfg["base_url"], cfg["api_key"], name, "image")
        models["image"] = name
        if planner:
            main, code = LLMConfig.from_env(), LLMConfig.for_code_draft()
            check(main.base_url, main.api_key, main.model, "planner")
            check(code.base_url, code.api_key, gen_model(), "code")
            models.update(planner=main.model, code=gen_model())
    if vlm:
        url, key = judge_settings()
        for bench, default in (("genevalpp", "gpt-4.1"), ("imgedit", "gpt-4o")):
            name = os.environ.get(bench.upper() + "_JUDGE") or default
            check(url, key, name, bench)
            models[bench] = name
    return models


def judge_settings():
    return (os.getenv("JUDGE_BASE_URL") or os.getenv("OPENAI_BASE_URL"),
            os.getenv("JUDGE_API_KEY") or os.getenv("OPENAI_API_KEY"))


def make_judge(model):
    from openai import OpenAI
    url, key = judge_settings()
    client = OpenAI(api_key=key, base_url=url, timeout=180, max_retries=0)

    def judge(messages, **kwargs):
        for m in messages:
            if isinstance(m["content"], list):
                for i, block in enumerate(m["content"]):
                    if block["type"] == "local_image":
                        path = Path(block["path"])
                        mime = mimetypes.guess_type(path.name)[0] or "image/png"
                        enc = base64.b64encode(path.read_bytes()).decode()
                        m["content"][i] = {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{enc}"}}
        result = client.chat.completions.create(messages=messages, model=model, **kwargs)
        return result.choices[0].message.content or ""
    return judge


def safe_render(code, output_path, code_type="svg", **kwargs):
    """Use upstream canvas geometry, suppress script execution and network access."""
    from playwright.sync_api import sync_playwright
    from cc_genclaw.tools._code_scene_draft.render import parse_canvas_size, _wrap_svg_in_html
    if code_type != "svg" or "<svg" not in code.lower():
        raise ValueError("Only static SVG drafts are enabled")
    w, h = parse_canvas_size(code)
    with sync_playwright() as pw:
        opts = {"channel": os.getenv("GC_CHANNEL")} if os.getenv("GC_CHANNEL") else {}
        browser = pw.chromium.launch(headless=True, **opts)
        try:
            page = browser.new_page(viewport={"width": w, "height": h},
                                    java_script_enabled=False, offline=True)
            page.route("**/*", lambda route: route.abort())
            page.set_content(_wrap_svg_in_html(code), wait_until="load", timeout=15000)
            page.screenshot(path=str(output_path), timeout=15000)
        finally:
            browser.close()
    return str(Path(output_path).resolve())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _check_image(f, folder, source):
    from PIL import Image
    if not f.is_relative_to(folder) and f != source:
        raise ValueError("Image reference outside this case")
    with Image.open(f, formats=["PNG", "JPEG", "WEBP"]) as img:
        img.verify()


def _guarded(tool, folder, source):
    execute = tool.execute

    def checked(args, signal=None):
        try:
            for k in ("image_path", "draft_png_path", "user_image_path", "reference_image_paths"):
                value = args.get(k)
                for ref in value if isinstance(value, list) else [value]:
                    if ref:
                        _check_image(Path(str(ref).strip()).resolve(), folder, source)
        except (OSError, ValueError, SyntaxError):
            return tool.err("Image input must be the task image or a generated image from this attempt.")
        return execute(args, signal)
    return checked


def run_one(case, arm, folder, turns, image_budget, audit):
    """Serial only. Upstream uses process-global state. Return the selected file."""
    from cc_genclaw.runtime.agent_runner import prepare_agent_run, initialize_perception, run_prompt
    from cc_genclaw.runtime.completion_guard import get_completion_state
    from cc_genclaw.runtime.session_dir import reset_session_dir
    from cc_genclaw.tools import _image_gen, register_tools
    from cc_genclaw.tools._image_gen import core as images
    from cc_genclaw.tools._code_scene_draft import core as drafts, generate

    source = (ROOT / case["source"]).resolve() if case["source"] else None
    if source and sha(source) != case["meta"]["source_sha256"]:
        raise ValueError("Input image checksum changed")
    folder = folder.resolve()
    os.environ["CC_GENCLAW_RUNS_DIR"] = str(folder)
    prompt = case["prompt"]
    calls, tools = [], []
    audit.update(image_calls=calls, tools=tools)
    real_generate = images.generate_image

    def bounded(text, reference_images=None):
        if len(calls) >= image_budget:
            raise RuntimeError("Image request budget exhausted")
        refs = [Path(p).resolve() for p in reference_images or []]
        for f in refs:
            _check_image(f, folder, source)
        row = {"prompt": text, "refs": ["source" if f == source else f.relative_to(folder).as_posix()
                                        for f in refs], "hashes": [sha(f) for f in refs]}
        calls.append(row)
        result = Path(real_generate(text, [str(f) for f in refs])).resolve()
        row["result"] = result.relative_to(folder).as_posix()
        return str(result)

    with contextlib.ExitStack() as stack:
        for target, key, value in [
            (images, "_MAX_RETRIES", 0), (generate, "MAX_RETRIES", 1),
            (drafts, "render_to_png", safe_render), (_image_gen, "generate_image", bounded)
        ]:
            stack.enter_context(patch.object(target, key, value))
        if arm == "direct":
            reset_session_dir(str(folder))
            return Path(bounded(prompt, [source] if source else []))
        if arm == "draft":
            if source:
                raise ValueError("draft is a text-to-image ablation only")
            reset_session_dir(str(folder))
            result = drafts.draft_scene(prompt, str(folder / "draft"), self_review=False)
            if result["status"] != "success":
                raise RuntimeError("SVG draft failed; inspect local artifacts")
            tools.append({"name": "code_scene_draft", "review": "SKIPPED"})
            return Path(bounded(prompt, [result["draft_png_path"]]))
        if arm != "agent":
            raise ValueError("Unknown arm")
        enabled = ["todo_write", "tool_search", "code_scene_draft", "reason",
                   "format_prompt", "vlm_review", "t2i", "i2i"]
        run = prepare_agent_run(enabled_tool_names=enabled, max_turns=turns)
        register_tools(run.context.tools)
        for tool in run.context.tools:
            if tool.name in ("reason", "vlm_review"):
                stack.enter_context(patch.object(tool, "execute", _guarded(tool, folder, source)))
        initialize_perception(prompt, user_image_path=str(source) if source else None, session=run.session)
        def event(e):
            if e.type == "tool_execution_end":
                tools.append({"name": e.tool_name, "error": bool(e.is_error)})
        run_prompt(prompt, run, emit=event)
        last = get_completion_state().latest_final_path
        if not last:
            raise RuntimeError("Agent ended without producing an image")
        output = Path(last).resolve()
        if not any(c.get("result") == output.relative_to(folder).as_posix() for c in calls):
            raise RuntimeError("Untracked agent output")
        return output
