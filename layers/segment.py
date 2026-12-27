"""Box-prompted CPU SlimSAM. Input is the source or new plate, never a scoring mask."""
from __future__ import annotations

import argparse
from functools import lru_cache
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen

import numpy as np
from PIL import Image

# The 'boxes' branch has an actual input_boxes tensor. The main branch
# decoder accepts only points. Hashes are LFS SHA-256 values for this revision.
MODEL = "Xenova/slimsam-77-uniform"
REVISION = "9e3d7e880b079ad052bde5672938fc012177b380"
CACHE = Path(__file__).resolve().parents[1] / "runs" / "sam-cache"
WEIGHTS = {
    "vision_encoder.onnx": "9f8433273a6750b587779baa0cf5508111001bf7e7acfcf585d370139fd366d0",
    "prompt_encoder_mask_decoder.onnx": "b8830426d85bc4b4e49795203be8915c291bd78edfdb9c34285d7c1f7d3d0487",
}


def _weights(name: str) -> bytes:
    path = CACHE / name
    if path.is_file():
        data = path.read_bytes()
    else:
        url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/onnx/{name}"
        with urlopen(url, timeout=90) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != WEIGHTS[name]:
        raise ValueError(f"SlimSAM SHA-256 mismatch for {name}. Check {path} and retry.")
    if not path.exists():
        CACHE.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=CACHE) as temp:
            part = Path(temp) / name
            part.write_bytes(data)
            part.replace(path)
    return data


@lru_cache(maxsize=2)
def _session(name: str):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = min(4, os.cpu_count() or 1)
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return ort.InferenceSession(_weights(name), opts, providers=["CPUExecutionProvider"])


@lru_cache(maxsize=1)
def _encode(data: bytes):
    # Match preprocessor_config.json. Resize preserving aspect ratio, normalize
    # RGB channels, then pad the bottom and right in normalized space.
    with Image.open(BytesIO(data)) as src:
        original = src.size
        w, h = (max(1, int(n * 1024 / max(original) + 0.5)) for n in original)
        rgb = src.convert("RGB").resize((w, h), Image.Resampling.BILINEAR)
    pixels = np.asarray(rgb, dtype=np.float32) / 255.0
    pixels -= (0.485, 0.456, 0.406)
    pixels /= (0.229, 0.224, 0.225)
    padded = np.zeros((1, 3, 1024, 1024), dtype=np.float32)
    padded[0, :, :h, :w] = pixels.transpose(2, 0, 1)
    outputs = ["image_embeddings", "image_positional_embeddings"]
    tensors = _session("vision_encoder.onnx").run(outputs, {"pixel_values": padded})
    return original, (w, h), dict(zip(outputs, tensors))


def segment(image: Path, box: list, output: Path) -> dict:
    """Write a single-channel PNG, 255 for foreground. Box is xyxy in 0..1000."""
    image, output = Path(image), Path(output)
    if image.resolve() == output.resolve() or (output.exists() and image.samefile(output)):
        raise ValueError("The mask output must be separate from the input image")
    coords = np.asarray(box, dtype=np.float32)
    if coords.shape != (4,) or not (
        0 <= coords[0] < coords[2] <= 1000 and 0 <= coords[1] < coords[3] <= 1000
    ):
        raise ValueError("Expected [x1, y1, x2, y2] with positive area, in 0..1000")

    original, (w, h), embeddings = _encode(image.read_bytes())
    boxes = (coords / 1000 * np.array([w, h, w, h], np.float32)).reshape(1, 1, 4)
    decoder = _session("prompt_encoder_mask_decoder.onnx")
    scores, logits = decoder.run(
        ["iou_scores", "pred_masks"], {**embeddings, "input_boxes": boxes}
    )
    # Select by the model's own predicted IoU. Undo padding before restoring
    # source resolution. Threshold only after both bilinear interpolations.
    best = int(np.argmax(scores[0, 0]))
    mask = Image.fromarray(logits[0, 0, best]).resize((1024, 1024), Image.Resampling.BILINEAR)
    mask = mask.crop((0, 0, w, h)).resize(original, Image.Resampling.BILINEAR)
    foreground = np.asarray(mask) > 0
    if not foreground.any():
        raise ValueError("SlimSAM returned an empty mask. Check the object box.")
    result = Image.fromarray(foreground.astype(np.uint8) * 255)
    output.parent.mkdir(parents=True, exist_ok=True)
    result.save(output, format="PNG")
    return {
        "model": MODEL,
        "revision": REVISION,
        "predicted_iou": float(scores[0, 0, best]),
        "pixels": int(foreground.sum()),
        "bbox_xyxy": list(result.getbbox()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--box", nargs=4, type=float, required=True, metavar=("X1", "Y1", "X2", "Y2"))
    args = parser.parse_args()
    print(json.dumps(segment(args.image, args.box, args.output)))
