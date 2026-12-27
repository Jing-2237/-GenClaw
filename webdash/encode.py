"""Create full-resolution web copies of the 280 PNGs. Leave scoring files untouched."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import os

from PIL import Image, features


def encode(src: Path, out: Path, workers: int = 4):
    assert features.check("webp"), "Use a Pillow build with WebP support"
    files = sorted((src / "images").glob("[ABCD]/ge-*.png"))
    if len(files) != 280:
        raise ValueError(f"Expected 280 PNGs, got {len(files)} in {src}")

    def convert(path: Path):
        target = (out / path.relative_to(src)).with_suffix(".webp")
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".webp.part")
        with Image.open(path) as im:
            im.save(tmp, format="WEBP", method=4, quality=90)
            with Image.open(tmp) as saved:
                saved.load()
                if im.size != saved.size:
                    raise ValueError(f"Size changed for {path}")
        os.replace(tmp, target)
        return target.stat().st_size

    size = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, n in enumerate(pool.map(convert, files), 1):
            size += n
            if i % 40 == 0:
                print(f"WebP {i}/{len(files)}: {size/1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("site", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    encode(args.outputs / "GenClaw-70", args.site / "geneval", args.workers)
