"""ImgEdit Basic single-turn adapter and CoCoEdit preservation diagnostics."""
from __future__ import annotations

import hashlib
import json
import tempfile
import time
from pathlib import Path
from zipfile import ZipFile

from PIL import Image


REVISION = "b79848168744c8db8389086d01fe3def1758aa45"
MASK_REVISION = "35434fda9af1db75f78901f7d2cbd028f7dad377"
BASE = "https://raw.githubusercontent.com/PKU-YuanGroup/ImgEdit/{}/Benchmark/Basic/"
MASK_BASE = "https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask/resolve/{}/imgedit/"
HASHES = {
    "basic_edit.json": "5ee9b7d61e918692416f79896300f738598c83adff8de737b25be4aaff72dc69",
    "prompts.json": "f9468dc848776ee0a6c2e2c31e678c7224e9cb61b013747c8c52d4a05627b5a0",
    "metafile_imgeditbench.json": "67da444e892e7a47fe883a1b1af98ba3e54686ae26a232cf2b59a2bba79e147d",
    "singleturn.zip": "10b46c0da323d2ca9cc55acbdeb964fe52e5d620081af42a078aaa7e8d6ae892",
}
CATEGORIES = ("add", "replace", "remove", "adjust", "background", "action", "compose", "extract", "style")
SKIP = {"style", "extract", "add"}


def _sha(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _asset(folder: Path, name: str) -> Path:
    path = folder / name
    if path.is_file():
        if _sha(path) != HASHES[name]:
            raise ValueError(f"ImgEdit cache checksum mismatch: {path}")
        return path
    import requests

    base, revision = ((BASE, REVISION) if name in ("basic_edit.json", "prompts.json")
                      else (MASK_BASE, MASK_REVISION))
    routes = [base.format(ref) + name for ref in (revision, "main")]
    if base == BASE:
        routes.insert(1, "https://api.github.com/repos/PKU-YuanGroup/ImgEdit/contents/"
                         f"Benchmark/Basic/{name}?ref={REVISION}")
    errors = []
    for attempt, url in enumerate(routes + [routes[0]]):
        # Both routes must match the pinned bytes. Never import downloaded code.
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            part = Path(tmp) / name
            try:
                headers = {"Accept": "application/vnd.github.raw+json"} if "api.github.com" in url else {}
                if attempt:
                    time.sleep(attempt)
                with requests.get(url, stream=True, timeout=(15, 120), headers=headers) as r:
                    r.raise_for_status()
                    with part.open("wb") as f:
                        for chunk in r.iter_content(256 * 1024):
                            f.write(chunk)
                if _sha(part) != HASHES[name]:
                    raise ValueError(f"Unexpected ImgEdit download: {name}")
                part.replace(path)
                return path
            except (requests.RequestException, ValueError) as exc:
                errors.append(type(exc).__name__)
    raise RuntimeError(f"Could not download verified ImgEdit data: {name} ({', '.join(errors)})")


def _unpack(archive: ZipFile, name: str, folder: Path, area: str) -> tuple[str, str]:
    # Names come from the hash-pinned index, never from an arbitrary ZIP listing.
    relative = Path(name).relative_to("singleturn")
    if ".." in relative.parts:
        raise ValueError(f"Invalid ImgEdit member {name}")
    dest = folder / area / relative
    data = archive.read(name)
    if not dest.exists() or dest.read_bytes() != data:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return dest.relative_to(folder.parent.parent).as_posix(), hashlib.sha256(data).hexdigest()


def prepare(root: Path, per_category: int = 1) -> list[dict]:
    """Use the first k published rows per class. Zero selects all 737 rows."""
    if type(per_category) is not int or not 0 <= per_category <= 23:
        raise ValueError("ImgEdit per_category must be 0 (full set) or 1..23")
    folder = root / "data" / "imgedit"
    folder.mkdir(parents=True, exist_ok=True)
    edits = json.loads(_asset(folder, "basic_edit.json").read_bytes())
    masks = json.loads(_asset(folder, "metafile_imgeditbench.json").read_bytes())
    prompts = json.loads(_asset(folder, "prompts.json").read_bytes())
    groups = {cat: [] for cat in CATEGORIES}
    if edits.keys() != masks.keys() or set(groups) != set(prompts):
        raise ValueError("Mismatched ImgEdit metadata")
    for key, edit in edits.items():
        entry = masks[key]
        if (entry["edit_type"] != edit["edit_type"] or entry["caption"] != edit["prompt"]
                or entry["ref_image_path"] != "singleturn/" + edit["id"]):
            raise ValueError(f"Inconsistent CoCoEdit annotation for {key}")
        groups[edit["edit_type"]].append(key)

    cases = []
    with ZipFile(_asset(folder, "singleturn.zip")) as archive:
        for i in range(per_category or max(map(len, groups.values()))):
            for cat, keys in groups.items():
                if i >= len(keys):
                    continue
                key = keys[i]
                entry = masks[key]
                src, src_hash = _unpack(archive, entry["ref_image_path"], folder, "source")
                mask, mask_hash = _unpack(archive, entry["mask_image_path"], folder, "mask")
                cases.append({
                    "id": f"ie-{key}", "bench": "imgedit", "category": cat,
                    "prompt": edits[key]["prompt"], "source": src,
                    "meta": {"key": key, "revision": REVISION, "mask_revision": MASK_REVISION,
                             "mask": mask, "source_sha256": src_hash, "mask_sha256": mask_hash},
                })
    return cases


def _source(root: Path, case: dict) -> Path:
    meta = case["meta"]
    item = json.loads(_asset(root / "data" / "imgedit", "basic_edit.json").read_bytes())[meta["key"]]
    expected = "data/imgedit/source/" + item["id"]
    if (case["id"] != "ie-" + meta["key"] or meta["revision"] != REVISION
            or case["prompt"] != item["prompt"] or case["category"] != item["edit_type"]
            or case["source"] != expected or _sha(root / expected) != meta["source_sha256"]):
        raise ValueError("ImgEdit requires the original instruction and original image")
    return (root / expected).resolve()


def _ratings(raw: str) -> dict:
    # Match the upstream ': <integer>' format, but don't score partial/malformed answers.
    items = []
    for line in raw.splitlines():
        parts = line.strip().split(": ")
        if len(parts) == 2 and parts[1].isdigit():
            items.append((parts[0], int(parts[1])))
    if len(items) != 3 or len(dict(items)) != 3 or any(not 1 <= v <= 5 for _, v in items):
        raise ValueError("ImgEdit judge must return three distinct ': <1..5>' ratings")
    return dict(items)


def score(root: Path, case: dict, output: Path, judge) -> dict:
    """ImgEdit Basic VLM score. The caller chooses and logs the judge model."""
    original = _source(root, case)
    with Image.open(output) as img:
        img.verify()
    prompts = json.loads(_asset(root / "data" / "imgedit", "prompts.json").read_bytes())
    text = prompts[case["category"]].replace("<edit_prompt>", case["prompt"])
    raw = judge([{"role": "user", "content": [
        {"type": "text", "text": text},
        {"type": "local_image", "path": str(original)},
        {"type": "local_image", "path": str(output.resolve())},
    ]}])
    ratings = _ratings(raw)
    return {"score": round(sum(ratings.values()) / 3, 2), "ratings": ratings, "raw": raw}


def preservation(root: Path, case: dict, output: Path) -> dict:
    """Follow the public CoCoEdit script. Its skimage scalar SSIM is global.

    Also report SSIM over windows entirely inside the preservation mask.
    Neither metric measures compliance with the edit request.
    """
    if case["category"] in SKIP:
        return {"psnr": None, "ssim": None, "ssim_masked": None,
                "reason": "CoCoEdit skips add, extract and style"}
    import numpy as np
    from scipy.ndimage import minimum_filter
    from skimage.metrics import structural_similarity

    original = _source(root, case)
    meta = case["meta"]
    mask_file = root / meta["mask"]
    if meta["mask_revision"] != MASK_REVISION or _sha(mask_file) != meta["mask_sha256"]:
        raise ValueError("ImgEdit mask checksum mismatch")
    with Image.open(original) as src, Image.open(output) as dst, Image.open(mask_file) as mask:
        ref = np.asarray(src.convert("RGB"), dtype=np.float32) / 255.0
        rgb = dst.convert("RGB")
        # Preserve upstream precision, including float64 on the resized branch.
        if rgb.size != src.size:
            edited = np.asarray(rgb.resize(src.size, Image.Resampling.BILINEAR)) / 255.0
        else:
            edited = np.asarray(rgb, dtype=np.float32) / 255.0
        keep = (np.asarray(mask.convert("L")) > 128).astype(np.float32)
        if mask.size != src.size:
            binary = Image.fromarray((keep * 255).astype(np.uint8))
            keep = np.asarray(binary.resize(src.size, Image.Resampling.NEAREST)) / 255.0
    if case["category"] == "background":
        keep = 1 - keep
    count = keep.sum()
    psnr = None
    if count:
        mse = (((edited - ref) ** 2) * keep[..., None]).sum() / (count * 3)
        psnr = 100.0 if mse == 0 else float(10 * np.log10(1.0 / mse))
    valid = minimum_filter(keep.astype(bool), size=11, mode="constant", cval=0)
    scores, masked = [], []
    for ch in range(3):
        value, field = structural_similarity(
            edited[..., ch], ref[..., ch], data_range=1.0, win_size=11,
            gaussian_weights=True, use_sample_covariance=False, full=True,
        )
        scores.append(value)
        if valid.any():
            masked.append(field[valid].mean(dtype=np.float64))
    return {"psnr": psnr, "ssim": float(np.mean(scores)),
            "ssim_masked": float(np.mean(masked)) if masked else None,
            "preserved_fraction": float(keep.mean()), "valid_windows": int(valid.sum())}
