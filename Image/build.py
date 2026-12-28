"""Build just the Image catalogue and registered paper pages. No network or model calls."""
import argparse
import csv
import hashlib
import json
import re
import shutil
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parent
PAPER=ROOT/"pictor-27b"
REPO="https://github.com/Jing-2237/-GenClaw"
MODELS=["Base","Reproduced-SFT","Official-SFT","Official-GRPO"]


def text(p):
    return p.read_text(encoding="utf-8-sig")


def write(p, s):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(s.replace("\r\n","\n").encode("utf-8"))


def filecopy(src, dst):
    if not src.is_file() or src.is_symlink():
        raise ValueError(src)
    dst.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(src,dst)


def read_csv(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def pictor(dst):
    data=PAPER/"data"
    results=PAPER/"results"
    bundle={"models":MODELS}
    for filename in ("gallery","geneval2","config"):
        bundle[filename]=json.loads(text(data/(filename+".json")))
    bundle["training"]=read_csv(data/"training.csv")
    for filename in ("paired_ci","decomposition","metrics","skills","count_by_target","render"):
        bundle[filename]=read_csv(results/(filename+".csv"))
    if [len(bundle[k]) for k in ("gallery","geneval2","training","paired_ci")]!=[30,800,440,128]:
        raise ValueError("Unexpected snapshot counts")
    evidence={(x["model"],x["case"]):x for x in read_csv(data/"attempts.csv")}
    if len(evidence)!=14260:
        raise ValueError("Missing attempts")
    count=0
    for case in bundle["gallery"]:
        for m in MODELS:
            k=case["case"]
            if not re.fullmatch("[a-z0-9_-]+",k):
                raise ValueError(k)
            item=case["models"][m]
            attempt=evidence[m,k]
            filename=f"{m}-{k}"
            for key in ("program_sha256","image_sha256"):
                if (item[key] or "")!=attempt[key]:
                    raise ValueError((filename,key))
            if item["image_sha256"]:
                image=PAPER/"images"/(filename+".png")
                if hashlib.sha256(image.read_bytes()).hexdigest()!=item["image_sha256"]:
                    raise ValueError(image)
                filecopy(image,dst/"images"/image.name)
                count+=1
            code=PAPER/"code/programs"/(filename+".js.txt")
            if code.exists():
                if hashlib.sha256(code.read_bytes()).hexdigest()!=item["program_sha256"]:
                    raise ValueError(code)
                filecopy(code,dst/"programs"/code.name)
                item["program"]="programs/"+code.name
    if count!=112:
        raise ValueError("Missing comparison images")
    # Publish only these reviewed files. A local training workspace is never mirrored.
    for filename in ("training.csv","config.json","geneval2.json","gallery.json","attempts.csv"):
        filecopy(data/filename,dst/"data"/filename)
    for filename in ("metrics.csv","paired_ci.csv","decomposition.csv","skills.csv","count_by_target.csv",
                     "render.csv","audit.json","case_review.csv"):
        filecopy(results/filename,dst/"results"/filename)
    payload=json.dumps(bundle,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<",r"\u003c")
    write(dst/"app-data.js","window.PICTOR="+payload+";\n")
    print(f"Verified {count} images, {len(evidence)} attempts, {len(bundle['geneval2'])} prompts")


def safe_url(url):
    if urlsplit(url).scheme not in ("","https") or url.startswith("//"):
        raise ValueError(url)
    return escape(url, quote=True)


def item(p):
    slug=p["slug"]
    source=REPO+("/tree/main/Image/"+slug if slug!="genclaw" else "/tree/main")
    dest=safe_url(p["links"][0]["href"] if p["links"] else source)
    thumbs={
        "genclaw":["assets/ge-005.jpg","assets/ge-006.jpg","assets/ge-009.jpg"],
        "pictor-27b":["pictor-27b/images/"+x+".png" for x in
          ["Official-SFT-geneval2-0450-00","Official-GRPO-prism-long_text-0050-00","Reproduced-SFT-geneval2-0350-00"]]
    }.get(slug,[])
    cover=''.join(f'<img alt="" src="{src}">' for src in thumbs)
    if not cover:
        cover='<span>'+escape(p["name"])+'</span>'
    links=''.join('<a class="entry" href="'+safe_url(l["href"])+'">'+escape(l["label"])+' <span>↗</span></a>' for l in p["links"])
    if slug=="pictor-27b":
        links+='<a class="entry" href="pictor-27b/#cases">逐题分析 ↗</a><a class="entry" href="pictor-27b/#training">训练记录 ↗</a>'
    paper='<a href="'+safe_url(p['paper'])+'">论文 ↗</a>' if p.get('paper') else ''
    return f'''<article data-tags="{escape('|'.join(p['tags']))}">
<a class="mosaic" aria-label="查看 {escape(p['name'])}" href="{dest}">{cover}</a>
<div class="article-content"><div class="row"><h2><a href="{dest}">{escape(p['name'])}</a></h2>
<span class="status">{escape(p['status'])}</span></div>
<p class="paper-title">{escape(p['title'])}</p><p>{escape(p['summary'])}</p>
<div class="actions">{links}</div>
<div class="row refs"><span>{escape(' · '.join(p['tags']))}</span><div>{paper}<a href="{source}">代码与数据 ↗</a></div></div></div></article>'''


def build(out):
    if out==ROOT or ROOT in out.parents or out in ROOT.parents:
        raise ValueError("Build to a separate directory, outside the Image sources.")
    papers=json.loads(text(ROOT/"catalog.json"))["papers"]
    slugs=set()
    for paper in papers:
        slug=paper["slug"]
        if not re.fullmatch("[a-z0-9][a-z0-9-]*",slug) or slug in slugs or slug in {"site","assets","template"}:
            raise ValueError(slug)
        slugs.add(slug)
        web=ROOT/slug/"web"
        if (web/"index.html").is_file():
            for src in web.rglob("*"):
                if src.is_file() and all(not k.startswith(".") for k in src.relative_to(web).parts):
                    filecopy(src,out/slug/src.relative_to(web))
            if slug=="pictor-27b":
                pictor(out/slug)
    for src in (ROOT/"site/assets").glob("*"):
        filecopy(src,out/"assets"/src.name)
    page=text(ROOT/"site/index.html").replace("<!--papers-->","\n".join(map(item,papers))).replace("__N__",str(len(papers)))
    write(out/"index.html",page)
    print("Built",len(papers),"papers in",out)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True)
    build(ap.parse_args().output.resolve())
