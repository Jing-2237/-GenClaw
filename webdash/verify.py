"""Standalone, read-only cross-check for the two dashboards."""
import csv
import filecmp
import json
import re
import argparse
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup
from PIL import Image

unsafe = re.compile(
    r"(?i)file://|[a-z]:[\\/](?:Users|temp|windows|program files)|/mnt/data/|/home/|localhost[:/]|127\.0\.0\.1|session_id|source_id|sk-[a-z0-9_-]{30,}|github_pat_|ghp_[a-zA-Z0-9]{30,}|\.png\.json"
)


def html_payload(folder):
    soup = BeautifulSoup((folder / "index.html").read_text("utf-8"), "html.parser")
    return json.loads(soup.find("script", id="payload").string)


def linked(site, folder, href):
    url = urlsplit(href)
    if not url.path or url.scheme or url.netloc:
        return
    target = (folder / unquote(url.path)).resolve()
    assert target.is_relative_to(site), href
    if target.is_dir():
        target /= "index.html"
    assert target.is_file() and target.stat().st_size > 0, target


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def check(original, dest, gen):
    site = dest.parent
    a, b = html_payload(original), html_payload(dest)
    assert len(a["rows"]) == len(b["rows"]) == (70 if gen else 10)
    assert a.get("categories") == b.get("categories")
    for label, href in b["links"]:
        linked(site, dest, href)
    stats, assets = Counter(), set()

    def asset(src, public=None):
        path = dest / (public or src)
        assert path.resolve().is_relative_to(dest) and path.is_file(), path
        assert path not in assets, path
        assets.add(path)
        if path.suffix == ".webp":
            with Image.open(original / src) as png, Image.open(path) as webp:
                assert png.size == webp.size and webp.format == "WEBP", path
                webp.load()
        else:
            assert filecmp.cmp(original / src, path, shallow=False), path

    for x, y in zip(a["rows"], b["rows"], strict=True):
        if gen:
            assert set(x["arms"]) == set("ABCD")
            for arm, z in x["arms"].items():
                web = y["arms"][arm]["full"]
                assert web in [z["full"], z["full"].replace(".png", ".webp")], web
                asset(z["full"], web)
                z["full"] = web
                asset(z["preview"])
                stats[arm] += z["score"]
            assert set(x["drafts"]) == set("CD")
            for draft in x["drafts"].values():
                asset(draft["full"])
                asset(draft["svg"])
        else:
            assert len(x["photos"]) == 3
            for photo in x["photos"]:
                asset(photo)
            assert len(x["score"]["checks"]) == 3
            stats["pass"] += int(x["score"]["correct"])
            stats["checks"] += sum(int(z["correct"]) for z in x["score"]["checks"])
        assert x == y, (x["id" if gen else "key"], [k for k in x if x[k] != y.get(k)])
    assert len(assets) == (840 if gen else 30)
    for name in ("scores.json", "prompts.json"):
        assert json.loads((original / name).read_text("utf-8-sig")) == json.loads((dest / name).read_text("utf-8-sig")), name
    for name in ("scores.csv",) if gen else ("scores.csv", "repeat.csv"):
        aa, bb = csv_rows(original / name), csv_rows(dest / name)
        assert len(aa) == len(bb)
        for index, (x, y) in enumerate(zip(aa, bb)):
            for k, v in x.items():
                if k == "结果":
                    assert y[k] in [v, v.replace(".png", ".webp")], index
                    linked(site, dest, y[k])
                elif k == "输出 SHA-256":
                    assert v in y.values(), index
                else:
                    assert y.get(k) == v, (index, k)
    for f in dest.rglob("*"):
        assert not f.name.endswith(".png.json"), f
        if f.suffix.lower() in {".json", ".csv", ".md", ".html", ".svg", ".css", ".js", ".txt"}:
            content = f.read_text("utf-8-sig")
            m = unsafe.search(content)
            assert not m, (f, m.start())
            if f.suffix == ".html":
                soup = BeautifulSoup(content, "html.parser")
                for tag in soup.select("[href], [src]"):
                    linked(site, f.parent, tag.get("href") or tag.get("src") or "")
    print("PASS", dest.name, len(a["rows"]), "cases", dict(stats), len(assets), "assets")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("site", type=Path)
    args = parser.parse_args()
    outputs, site = args.outputs.resolve(), args.site.resolve()
    check(outputs / "GenClaw-70", site / "geneval", True)
    check(outputs / "MindBench-10", site / "mindbench", False)
