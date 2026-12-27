"""Build an offline side-by-side viewer and CSV. No image processing or API calls."""
import argparse
import base64
import csv
from html import escape
from pathlib import Path

from evaluate import ARCHIVE, ROOT, digest, manifest, read

LABELS = {
    "ge-001": "三种颜色", "ge-041": "时钟与猫", "ge-081": "蓝勺与红沙发",
    "ge-121": "三条船与热狗", "ge-161": "球拍、蔬菜与球", "ge-201": "长椅与勺子",
    "ge-241": "六只钟", "ie-97": "添加吊灯", "ie-628": "靴子换咖啡杯", "ie-510": "移除电车",
    "ie-1082": "龟壳纹理", "ie-281": "海滩换雪山", "ie-1009": "人物抬头",
    "ie-1149": "移除礼物并提亮", "ie-450": "提取上衣", "ie-673": "浮世绘风格",
}


def picture(src, label, use_line=False):
    guide = "mid" if use_line else ""
    return (f'<figure><figcaption>{label}</figcaption><button class="photo {guide}" '
            f'aria-label="放大 {label}"><img loading="lazy" src="{src}" alt="{label}"></button></figure>')


def inline(path):
    mime = "image/jpeg" if path.suffix.lower() == ".jpg" else "image/png"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def badge(r):
    a, b = (r["judgments"][j]["score"] for j in ("primary", "second"))
    if r["id"].startswith("ge"):
        return "通过" if a else "未通过"
    return f"{a:.2f} · 复核 {b:.2f}"


def panel(a, b, ref, extra):
    k = a["id"]
    ge = k.startswith("ge-")
    intro = f'<span>{k}　{escape(a["category"])}</span><h2>{LABELS[k]}</h2>'
    intro += f'<p lang="en">{escape(a["original_prompt"])}</p>'
    images = ""
    if ge:
        images += picture("guided/"+b["generation"]["sketch"], "引导组输入草图", k == "ge-041")
    elif ref:
        images += picture(inline(ROOT / ref["source"]), "编辑原图")
    for r, name in [(a, "原指令"), (b, "引导")]:
        images += picture(r["arm"]+"/"+k+".png", name+"　"+badge(r), k == "ge-041")
    width = "three" if ge or ref else "two"
    body = f'<div class="images {width}">{images}</div>'
    if a["pixels"].get("psnr") is not None:
        metrics = ""
        for key, label in [("psnr", "保留区 PSNR / dB"), ("ssim", "脚本 SSIM"),
                           ("ssim_masked", "保留区 SSIM")]:
            x, y = a["pixels"][key], b["pixels"][key]
            metrics += f'<div>{label}<b>{x:.4f} → {y:.4f}</b></div>'
        coverage = a["pixels"]["preserved_fraction"]
        body += f'<div class="metrics">{metrics}<div>保留面积<b>{coverage:.1%}</b></div></div>'
        if ref:
            note = "黑色为保留区（背景题反转）" if k == "ie-281" else "白色为保留区"
            mask = inline(ROOT / ref["meta"]["mask"])
            body += f'<details><summary>查看 CoCoEdit 掩码 · {note}</summary><img class="mask" src="{mask}" alt="{note}"></details>'
    if k == "ge-041":
        body += '<p class="note">虚线为画面中线，供定位。红钟中心在草图解析后越线。基准由视觉裁判判定左右位置。</p>'
        if extra:
            body += '<details><summary>额外诊断 · 修改坐标和边距后再生成一次，单列于主成绩之外</summary><div class="images three">'
            body += picture("geometry/input.png", "解析前 · x = 480", True)
            body += picture("geometry/margin.png", "修正草图 · x ≈ 393", True)
            body += picture("geometry/extra.png", "诊断成片 · 同一提示词", True) + '</div></details>'
    body += '<details><summary>引导组实际提示词与两轮评分理由</summary>'
    body += f'<pre>{escape(b["generation"]["prompt"])}</pre><div class="images two">'
    for r, name in [(a, "原指令"), (b, "引导")]:
        body += f'<div><b>{name}</b>'
        for j, label in (("primary", "主评"), ("second", "复核")):
            v = r["judgments"][j]
            why = v["reason"] if ge else v["raw"]
            body += f'<pre>{label}　{v["score"]:g}\n{escape(why)}</pre>'
        body += "</div>"
    body += "</div></details>"
    return f'<article id="{k}" class="{k[:2]}">{intro}{body}</article>'


def generate(base, references=False):
    data = read(ARCHIVE)
    rows, s = data["rows"], data["summary"]
    cases = manifest() if references else {}
    cards, stats = "", ""
    for label, score, decimals in [
        ("构图通过率 · 7 题", s["primary"]["genevalpp"], 3),
        ("编辑主评 · 9 题", s["primary"]["imgedit9"], 2),
        ("PSNR · 6 题", s["pixels"]["psnr"], 2),
        ("脚本 SSIM · 6 题", s["pixels"]["ssim"], 4),
    ]:
        stats += (f'<div>{label}<b>{score["direct"]:.{decimals}f} → '
                  f'{score["guided"]:.{decimals}f}</b></div>')
    pairs = {(r["id"], r["arm"]): r for r in rows}
    with (base/"scores.csv").open("w", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        out.writerow(["id", "category", "arm", "original_prompt", "primary", "second", "psnr",
                      "ssim", "ssim_masked", "preserved_fraction", "sha256"])
        for k in LABELS:
            a, b = pairs[k, "direct"], pairs[k, "guided"]
            for r in (a, b):
                file = base / r["arm"] / (k+".png")
                if digest(file.read_bytes()) != r["sha256"]:
                    raise ValueError(file)
                out.writerow([k, r["category"], r["arm"], r["original_prompt"],
                              *(r["judgments"][j]["score"] for j in ("primary", "second")),
                              *(r["pixels"].get(m) for m in ("psnr","ssim","ssim_masked","preserved_fraction")),
                              r["sha256"]])
            cards += panel(a, b, cases.get(k), (base/"geometry/extra.png").exists())
    page = Path(__file__).with_name("viewer.html").read_text(encoding="utf8")
    (base/"index.html").write_text(page.replace("<!--summary-->", stats).replace("<!--cards-->", cards),
                                    encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--references", action="store_true",
                        help="Embed benchmark photos and masks for local inspection only")
    args = parser.parse_args()
    generate(args.base, args.references)
