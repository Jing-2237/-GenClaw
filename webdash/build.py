"""Add generation dashboards to an existing ImgEdit Pages checkout."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from shutil import copyfile

import markdown

from .encode import encode

HERE = Path(__file__).parent
TABS = {
    "": ("照片编辑", 60),
    "geneval": ("四组文生图", 70),
    "mindbench": ("地图生图", 10),
}
DISCLOSURE = "网页成片为原尺寸 WebP（质量 90）。评分依据为转换前的 PNG。"


def read(path):
    return path.read_text(encoding="utf-8-sig")


def save(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def with_tabs(page, section):
    """Replace only our own markers, including on subsequent publishes."""
    base = "../" if section else "./"
    links = []
    for key, (label, count) in TABS.items():
        url = base + (key + "/" if key else "") + "index.html"
        active = ' aria-current="page"' if key == section else ""
        links.append(f'<a href="{url}"{active}>{label}<span>{count}</span></a>')
    nav = read(HERE / "suite.html").replace("__TABS__", "".join(links)).replace("__BASE__", base)
    style = "<style>\n" + read(HERE / "suite.css") + "</style>"
    page = re.sub(r"<!--gc-start-->.*?<!--gc-end-->", "", page, flags=re.S)
    if page.count("</head>") != 1 or len(re.findall(r"<body\b[^>]*>", page)) != 1:
        raise ValueError("Missing page head or body")
    page = page.replace("</head>", f"<!--gc-start-->{style}<!--gc-end--></head>")
    return re.sub(r"<body\b[^>]*>", lambda m: m[0] + f"<!--gc-start-->{nav}<!--gc-end-->", page)


def doc_page(path, section):
    text = read(path)
    if section == "geneval" and path.name == "protocol.md":
        text = text.replace("images/ 下按组保留原始 PNG 和请求回执，", "完整实验包中的 images/ 按组保留原始 PNG 和请求回执，网页版只展示同尺寸 WebP，")
    html = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    html = re.sub(r'href="([a-z]+)\.md"', r'href="\1.html"', html)
    html = html.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    note = DISCLOSURE if section == "geneval" else "点开题目可核对地图、实景照片来源、成片和三项判定。"
    return with_tabs(f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{text.splitlines()[0].lstrip('# ')} · GenClaw</title>
<style>
*{{box-sizing:border-box}}body{{background:#f2f5f4;color:#172e31;margin:0;font:16px/1.8 "Segoe UI","Microsoft YaHei",sans-serif}}
main{{width:min(960px,94vw);padding:clamp(16px,4vw,52px);margin:24px auto;background:#fff;border:1px solid #dce4e2;border-radius:14px;overflow-wrap:anywhere}}
h1{{font-size:clamp(24px,4vw,34px);line-height:1.3}}h2{{margin:36px 0 10px;font-size:22px}}
a{{color:#00695d;text-underline-offset:3px}}.scroll,pre{{overflow-x:auto}}table{{font-size:14px;width:100%;border-collapse:collapse;white-space:nowrap}}
th,td{{padding:8px 12px;border-bottom:1px solid #d6e4e1;text-align:left}}th,pre,aside{{background:#eff6f4}}
pre,aside{{padding:14px}}aside{{font-size:14px;color:#43605e}}code{{font-size:.91em}}
</style></head><body><main><a href="index.html">← 返回{TABS[section][0]}看板</a>
{html}<aside>{note}</aside></main></body></html>
""", section)


def web_csv(src, dst):
    with src.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert len(rows) == 281
    result = rows[0].index("结果")
    original = rows[0].index("输出 SHA-256")
    rows[0][original] = "原始 PNG SHA-256"
    rows[0].append("网页 WebP SHA-256")
    for row in rows[1:]:
        png = row[result]
        if sha256((src.parent / png).read_bytes()).hexdigest() != row[original]:
            raise ValueError(f"Original score digest mismatch for {png}")
        row[result] = str(Path(png).with_suffix(".webp").as_posix())
        row.append(sha256((dst.parent / row[result]).read_bytes()).hexdigest())
    with dst.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)


def publish(src, dest):
    name = dest.name
    gen = name == "geneval"
    page = read(src / "index.html")
    match = re.search(r'<script\b[^>]*\bid="payload"[^>]*>(.*?)</script>', page, re.S)
    data = json.loads(match[1])
    assert len(data["rows"]) == TABS[name][1]
    files = ["scores.json", "prompts.json", "repeat.json", "inventory.json"]
    if gen:
        files += ["sketch/audit.json", "cases.json", "pairs.json", "zh.json"]
        web_csv(src / "scores.csv", dest / "scores.csv")
        for row in data["rows"]:
            assert set(row["arms"]) == set("ABCD")
            for result in row["arms"].values():
                result["full"] = Path(result["full"]).with_suffix(".webp").as_posix()
                if not (dest / result["full"]).is_file():
                    raise FileNotFoundError(result["full"])
                files.append(result["preview"])
            for draft in row["drafts"].values():
                files.extend((draft["full"], draft["svg"]))
    else:
        files += ["scores.csv", "repeat.csv", "refs.json", "location.json", "maps/inputs.json"]
        for row in data["rows"]:
            files.extend(row["photos"])
    for filename in set(files):
        if (not (src / filename).resolve().is_relative_to(src.resolve())
                or filename.endswith(".png.json") or Path(filename).is_absolute()):
            raise ValueError(filename)
        target = dest / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(src / filename, target)
    for link in data["links"]:
        if link[1].endswith(".md"):
            path = src / link[1]
            link[1] = path.stem + ".html"
            save(dest / link[1], doc_page(path, name))
        if not (dest / link[1]).is_file():
            raise FileNotFoundError(link[1])
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    page = page[:match.start(1)] + payload + page[match.end(1):]
    if gen:
        page = page.replace("打开原图 ↗", "打开大图 ↗")
        marker = "逐题比较对象、数量与空间关系。"
        assert page.count(marker) == 1
        page = page.replace(marker, marker + "<br>" + DISCLOSURE)
    save(dest / "index.html", with_tabs(page, name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("site", type=Path)
    parser.add_argument("--reuse-webp", action="store_true", help="Only for the same source PNGs")
    args = parser.parse_args()
    site = args.site
    root = read(site / "index.html")
    assert "IMGEDIT BASIC" in root and (site / ".nojekyll").is_file()
    gen = args.outputs / "GenClaw-70"
    if not args.reuse_webp:
        encode(gen, site / "geneval")
    publish(gen, site / "geneval")
    publish(args.outputs / "MindBench-10", site / "mindbench")
    save(site / "index.html", with_tabs(root, ""))
    for folder in [site / "geneval", site / "mindbench", site]:
        size = sum(p.stat().st_size for p in folder.rglob("*")
                   if p.is_file() and ".git" not in p.relative_to(site).parts)
        print(folder, f"{size/1e6:.1f} MB")


if __name__ == "__main__":
    main()
