"""Pair originals with verified PNGs and both reviews. No network needed after setup."""
import argparse
import csv
import json
import shutil
from pathlib import Path
from run import BASE, HERE, ROOT, audit, plans, prepare, requests, score


def build(base, out):
    items = plans()
    jobs = requests(items)
    audit(items, jobs, base)
    archive = score.read(HERE/"results.json")
    if score.report(archive["rows"]) != archive["summary"]:
        raise ValueError("Inconsistent report")
    rows = {(r["id"],r["arm"]):r for r in archive["rows"]}
    cases = score.manifest(offline=True)
    notes = score.read(HERE/"notes.json") if (HERE/"notes.json").exists() else {}
    out.mkdir(exist_ok=True, parents=True)
    pairs = []
    for item, job in zip(items, jobs, strict=True):
        k = item["id"]
        pair = dict(plan=item, source=prepare.datauri(ROOT/job["source"]),
                    keep=prepare.datauri(ROOT/cases[k]["meta"]["mask"]), note=notes.get(k,""))
        for folder in ("direct","code","matte","plates"):
            name = Path(folder)/(k+".png")
            if base.resolve() != out.resolve():
                (out/folder).mkdir(exist_ok=True)
                shutil.copyfile(base/name,out/name)
        for arm in score.ARMS:
            pair[arm] = rows[k,arm]
        pairs.append(pair)
    data = json.dumps(dict(pairs=pairs,summary=archive["summary"]), ensure_ascii=False).replace("</","<\\/")
    template = (HERE/"viewer.html").read_text(encoding="utf8")
    (out/"index.html").write_text(template.replace("/*DATA*/", data), encoding="utf8")
    with (out/"scores.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        metrics = ["主评分","复评分","主评指令","主评自然","主评细节","保留区PSNR_dB","全图SSIM",
                   "保留区SSIM","保留区RGB完全不变比例","保留区面积比例","主评原文","复评原文","SHA256"]
        w.writerow(["题号","任务","中文指令","原指令"] + [arm+"_"+m for arm in ("直接","代码") for m in metrics]
                   + ["代码减直接_主评分","代码减直接_PSNR_dB","观察"])
        for x in pairs:
            a,b = x["direct"],x["code"]
            row = [a["id"],a["category"],x["plan"]["cn"],a["original_prompt"]]
            for r in (a,b):
                u,v = r["judgments"].values()
                p = r["pixels"]
                row.extend([u["score"],v["score"],*u["ratings"].values(),p["psnr"],p["ssim"],
                            p["ssim_masked"],p["unchanged"],p["preserved_fraction"],u["raw"],v["raw"],r["sha256"]])
            row.extend([round(b["judgments"]["primary"]["score"]-a["judgments"]["primary"]["score"],2),
                        b["pixels"]["psnr"]-a["pixels"]["psnr"],x["note"]])
            w.writerow(row)
    print(out/"index.html")


def sheets(out):
    from playwright.sync_api import sync_playwright
    import os
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.getenv("GC_CHANNEL") or None, args=["--disable-gpu"])
        page = browser.new_page(viewport={"width":1380,"height":960})
        page.on("pageerror", lambda e: print(e))
        # Serve local files under one intercepted origin for print conversion.
        origin = "https://gallery.invalid/"
        def local(route):
            url = route.request.url
            target = (out/url.removeprefix(origin)).resolve()
            if url.startswith(origin) and target.is_relative_to(out.resolve()) and target.is_file():
                route.fulfill(path=target)
            else:
                route.abort()
        page.route("**/*", local)
        page.goto(origin+"index.html")
        page.wait_for_selector("article:nth-child(18)",state="attached")
        page.evaluate("""async()=>{
          const imgs = document.querySelectorAll('main img');
          if(imgs.length!==54) throw new Error('Incomplete image set');
          await Promise.all(Array.from(imgs, i=>i.decode()));
          await document.fonts.ready;
        }""")
        page.evaluate("document.body.classList.add('sheet')")
        for i in range(3):
            page.evaluate("n=>document.querySelectorAll('article').forEach((x,i)=>x.hidden=Math.floor(i/6)!==n)", i)
            page.locator("main").screenshot(path=out/f"photos-{i+1}.png")
        page.evaluate("document.querySelectorAll('article').forEach(x=>x.hidden=false)")
        for index in range(18):
            page.locator("article").nth(index).screenshot(path=out/f"case-{index+1:02}.png")
        # Print-only high quality JPEG copies keep the PDF small. Original PNGs
        # remain the exclusive inputs to both the gallery and scoring pipeline.
        page.evaluate("""async()=>{
          const canvas=document.createElement('canvas');
          for(const img of document.querySelectorAll('main img')){
            if(img.src.startsWith('data:image/jpeg')) continue;
            canvas.width=img.naturalWidth; canvas.height=img.naturalHeight;
            canvas.getContext('2d').drawImage(img,0,0);
            img.src=canvas.toDataURL('image/jpeg',0.95);
            await img.decode();
          }
        }""")
        page.pdf(path=out/"GenClaw-18.pdf", prefer_css_page_size=True, print_background=True)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",type=Path,default=BASE)
    parser.add_argument("--out",type=Path,default=BASE)
    parser.add_argument("--sheets",action="store_true")
    args = parser.parse_args()
    build(args.base,args.out)
    if args.sheets:
        sheets(args.out)
