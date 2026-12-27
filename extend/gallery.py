"""Build a local 60-pair gallery with a 42-pair independent sample selected by default."""
import argparse
import csv
import json
import os
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright
from extend.run import BASE, ROOT, HERE, score, audit, plans, validate, prepare, render
from extend.stats import build_stats


def pair_rows():
    jobs=validate()
    audit(plans(),jobs,BASE,HERE)
    old=score.read(ROOT/"photos/results.json")["rows"]
    new=score.read(HERE/"results.json")["rows"]
    stats=build_stats(old,new)
    if stats!=score.read(HERE/"stats.json"):
        raise ValueError("Inconsistent summary")
    cases={c["id"]:c for c in score.imgedit.prepare(ROOT,0)}
    pairs=[]
    for cohort,folder,rows in [("new",HERE,new),("old",ROOT/"photos",old)]:
        idx={(r["id"], r["arm"]):r for r in rows}
        notes=score.read(folder/"notes.json") if (folder/"notes.json").exists() else {}
        for line in (folder/"edits.jsonl").read_text(encoding="utf8").splitlines():
            item=json.loads(line)
            k=item["id"]
            job=cases[k]
            pair=dict(plan=item,cohort=cohort,source=prepare.datauri(ROOT/job["source"]),
                      keep=prepare.datauri(ROOT/job["meta"]["mask"]),note=notes.get(k,""))
            for arm in ("direct","code"):
                pair[arm]=idx[k,arm]
                if pair[arm]["inputs"]["before.jpg"]!=job["meta"]["source_sha256"]:
                    raise ValueError(f"{k} changed source")
            pairs.append(pair)
    return pairs,stats


def export(out):
    out.mkdir(parents=True,exist_ok=True)
    pairs,stats=pair_rows()
    for pair in pairs:
        k=pair["plan"]["id"]
        base=BASE if pair["cohort"]=="new" else ROOT/"runs/photos"
        for folder in ("direct","code","plates","matte"):
            f=Path(folder)/(k+".png")
            if folder in ("direct","code") and render.sha(base/f)!=pair[folder]["sha256"]:
                raise ValueError(str(f))
            (out/folder).mkdir(exist_ok=True)
            shutil.copyfile(base/f,out/f)
    shared=(ROOT/"photos/viewer.html").read_text(encoding="utf8").split("<style>")[1].split("</style>")[0]
    page=(HERE/"viewer.html").read_text(encoding="utf8").replace("/*SHARED*/",shared)
    payload=json.dumps(dict(pairs=pairs,stats=stats),ensure_ascii=False).replace("</","<\\/")
    (out/"index.html").write_text(page.replace("/*DATA*/",payload),encoding="utf8")
    with (out/"scores.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        keys=["主评","复评","主评指令","主评自然","主评细节","复评指令","复评自然","复评细节","PSNR_dB","全图SSIM","保留区SSIM","保留区占比","主评依据","复评依据","输出SHA256"]
        w.writerow(["批次","序号","题号","类型","编辑要求","原始指令"]+
                   [a+"_"+k for a in ("直接","代码") for k in keys]+["主评差","复评差","PSNR差","原图SHA256"])
        for i,x in enumerate(pairs,1):
            d,c=x["direct"],x["code"]
            row=["新增" if x["cohort"]=="new" else "首轮",i,d["id"],d["category"],x["plan"]["cn"],d["original_prompt"]]
            for r in (d,c):
                a,b=(r["judgments"][j] for j in score.JUDGES)
                p=r["pixels"]
                row.extend([a["score"],b["score"],*a["ratings"].values(),*b["ratings"].values(),
                            p["psnr"],p["ssim"],p["ssim_masked"],p["preserved_fraction"],a["raw"],b["raw"],r["sha256"]])
            row.extend([round(c["judgments"][j]["score"]-d["judgments"][j]["score"],2) for j in score.JUDGES])
            w.writerow(row+[c["pixels"]["psnr"]-d["pixels"]["psnr"],d["inputs"]["before.jpg"]])
    shutil.copyfile(HERE/"stats.json",out/"stats.json")
    print(out/"index.html",flush=True)


def booklet(out):
    origin="https://gallery.invalid/"
    def route(r):
        path=(out/r.request.url.removeprefix(origin)).resolve()
        if r.request.url.startswith(origin) and path.is_relative_to(out.resolve()) and path.is_file():
            r.fulfill(path=path)
        else:
            r.abort()
    with sync_playwright() as p:
        browser=p.chromium.launch(channel=os.getenv("GC_CHANNEL") or None,args=["--disable-gpu"])
        page=browser.new_page(viewport={"width":1390,"height":960})
        page.set_default_timeout(150000)
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.route("**/*",route)
        page.goto(origin+"index.html")
        assert page.locator("article:visible").count()==42
        page.click('#bar [value="combined"]')
        assert page.locator("article:visible").count()==60
        page.evaluate("""async()=>{
          const imgs=document.querySelectorAll("main img");
          if (imgs.length!==180) throw Error("Missing gallery pictures");
          await Promise.all([...imgs].map(i=>i.decode()));
          await document.fonts.ready;
          document.body.classList.add("sheet");
        }""")
        for i in range(42):
            page.locator("article").nth(i).screenshot(path=out/f"case-{i+1:02}.png")
        # Only the print edition uses compressed copies. Ratings use the original files.
        page.evaluate("""async()=>{
          const canvas=document.createElement('canvas');
          for(const img of document.querySelectorAll('main img')){
            if(img.src.startsWith('data:image/jpeg')) continue;
            canvas.width=img.naturalWidth;canvas.height=img.naturalHeight;
            canvas.getContext('2d').drawImage(img,0,0);
            img.src=canvas.toDataURL('image/jpeg',0.93);
            await img.decode();
          }
        }""")
        page.pdf(path=out/"GenClaw-60.pdf",prefer_css_page_size=True,print_background=True)
        browser.close()
        if errors:
            raise ValueError(errors)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--print",action="store_true")
    args=p.parse_args()
    export(args.out)
    if args.print:
        booklet(args.out)
