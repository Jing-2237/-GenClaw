"""GenEval++ (Echo-4o), the benchmark in GenClaw Table 1.

The official system message is read as a constant from the pinned evaluator.
No downloaded Python is imported or executed.
"""
from __future__ import annotations

import ast
import base64
import hashlib
import io
import json
import re
import tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from PIL import Image

REVISION = "28f36d76558e5f53b9deceda78bf025ef0d0ea24"
REPO = "yejy53/Echo-4o"
PROMPTS = "Geneval++.txt"
METADATA = "Geneval++.jsonl"
EVALUATOR = "Eval-gpt-4.1-geneval++.py"
SHA256 = {
    PROMPTS: "ae6f0e490a7cafaf61b2e506d3df52777a85d13f07e819363f62d3d32aa8511f",
    METADATA: "9c1216a3f6fe2d99e4ffd63f3a6dba71f3dd7ab30a7c09cb41f03629b35d3e8f",
    EVALUATOR: "59329c7db829f4ee9837a33d90b2e111297752348217401c362407b20bdd6f83",
}
TAGS = (
    "color_attr", "spatial_count_attr", "color_spatial_attr", "color_count_attr",
    "multi_object_count_attr", "size_spatial_attr", "counting",
)


def _verify(data: bytes, name: str) -> None:
    if hashlib.sha256(data).hexdigest() != SHA256[name]:
        raise ValueError(f"GenEval++ checksum mismatch for {name} at {REVISION}")


def _download(name: str) -> bytes:
    path = "test_scripts/" + quote(name)
    urls = [
        f"https://raw.githubusercontent.com/{REPO}/{REVISION}/{path}",
        f"https://api.github.com/repos/{REPO}/contents/{path}?ref={REVISION}",
    ]
    errors = []
    for url in urls:
        try:
            req = Request(url, headers={"User-Agent": "genclaw-reproduction"})
            with urlopen(req, timeout=30) as response:
                data = response.read()
            if url.startswith("https://api.github.com/"):
                data = base64.b64decode(json.loads(data)["content"])
            _verify(data, name)
            return data
        except (OSError, ValueError, KeyError) as exc:
            errors.append(f"{url} ({exc})")
    raise RuntimeError("Could not get official GenEval++ data: " + " | ".join(errors))


def _read(folder: Path, name: str) -> str:
    path = folder / name
    if not path.is_file():
        folder.mkdir(parents=True, exist_ok=True)
        data = _download(name)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            temp = Path(f.name)
            f.write(data)
        try:
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    raw = path.read_bytes()
    _verify(raw, name)
    return raw.decode("utf-8")


def _system_message(source: str) -> str:
    for stmt in ast.parse(source).body:
        if isinstance(stmt, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "SYSTEM_PROMPT" for t in stmt.targets
        ):
            value = ast.literal_eval(stmt.value)
            if isinstance(value, str) and value.strip():
                return value
    raise ValueError("Pinned GenEval++ evaluator has no literal SYSTEM_PROMPT")


def prepare(root: Path, per_category: int = 1) -> list[dict]:
    """Take the first k original rows per tag, in file order. 0 means all 280."""
    if type(per_category) is not int or not 0 <= per_category <= 40:
        raise ValueError("GenEval++ per_category must be 0 (full set) or 1..40")
    folder = root / "data" / "genevalpp"
    prompts = _read(folder, PROMPTS).splitlines()
    rows = _read(folder, METADATA).splitlines()
    _system_message(_read(folder, EVALUATOR))
    if len(prompts) != 280 or len(rows) != 280:
        raise ValueError("Expected 280 aligned GenEval++ instructions")
    seen = Counter()
    cases = []
    for line, (text, row) in enumerate(zip(prompts, rows), start=1):
        item = json.loads(row)
        tag = item["tag"]
        if text != item["prompt"]:
            raise ValueError(f"GenEval++ text/metadata mismatch at line {line}")
        seen[tag] += 1
        if per_category and seen[tag] > per_category:
            continue
        cases.append({
            "id": f"ge-{line:03d}", "bench": "genevalpp", "category": tag,
            "prompt": text, "source": None,
            "meta": {**item, "line": line, "revision": REVISION},
        })
    if seen != Counter({tag: 40 for tag in TAGS}):
        raise ValueError(f"Invalid GenEval++ category counts: {seen}")
    return cases


def _checklist(item: dict) -> str:
    """Preserve the official evaluator's word order and simple pluralization."""
    lines = ["This image should contain:"]
    for kind in ("include", "exclude"):
        for obj in item.get(kind, []):
            n = obj.get("count", 1)
            noun = obj["class"] + ("s" if n > 1 else "")
            if kind == "exclude":
                lines.append(f"- No more than {n - 1} {noun} should appear.")
                continue
            qualifiers = []
            if obj.get("color"):
                qualifiers.append(obj["color"] + "-colored")
            if obj.get("size"):
                qualifiers.append(obj["size"])
            desc = " ".join([*qualifiers, str(n), noun])
            place = (f"located in the {obj['region']} part of"
                     if obj.get("region") else "present in")
            lines.append(f"- {desc} {place} the image.")
    return "\n".join(lines)


def score(root: Path, case: dict, output: Path, judge) -> dict:
    """One GenEval++ judgment. Transport, image and invalid-response errors propagate."""
    meta = case["meta"]
    if (meta["revision"] != REVISION or case["prompt"] != meta["prompt"]
            or case["category"] != meta["tag"] or case["id"] != f"ge-{meta['line']:03d}"):
        raise ValueError("Score the original GenEval++ case, not a rewritten prompt")
    system = _system_message(_read(root / "data" / "genevalpp", EVALUATOR))
    text = f"Instruction:\n{meta['prompt'].strip()}\n\nExpectation checklist:\n{_checklist(meta)}"
    buf = io.BytesIO()
    with Image.open(output) as img:
        img.convert("RGB").save(buf, format="JPEG")
    url = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": [
            {"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": url}},
        ]},
    ]
    response = judge(messages, max_tokens=200, temperature=0.0)
    match = re.search(r"\{.*\}", response, re.DOTALL)
    if not match:
        raise ValueError("No JSON object in GenEval++ judgment")
    parsed = json.loads(match.group())
    correct = parsed.get("correct")
    if type(correct) not in (int, float) or correct not in (0, 1):
        raise ValueError("Expected numeric correct=0 or 1 in GenEval++ judgment")
    return {
        "score": float(correct), "correct": int(correct), "reason": parsed.get("reason", ""),
        "line": meta["line"], "tag": meta["tag"],
    }
