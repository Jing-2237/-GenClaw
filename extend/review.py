"""Fixed-size blind review, balanced assignment and validated merge."""
import argparse
import hashlib
import os
from pathlib import Path
import secrets

from playwright.sync_api import sync_playwright
from extend.run import BASE, score, plans, validate
from study import evaluate
from layers.prepare import datauri

NAMES = ("a", "b", "c")


def readers(k):
    # The registered program order, 14 unique sources/block.
    block = [p["id"] for p in plans()].index(k)//14
    return NAMES[block], NAMES[(block+1)%3]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assignment(folder):
    validate()
    packets=folder/"raw"
    score.blind(packets)
    mapping=score.read(BASE/"blind.json")
    schedule=BASE/"assign.json"
    if schedule.exists():
        order=score.read(schedule)
    else:
        order={}
        for who in NAMES:
            labels=[s for s,v in mapping.items() if who in readers(v["id"])]
            secrets.SystemRandom().shuffle(labels)
            order[who]={f"q{n:02d}":s for n,s in enumerate(labels,1)}
        evaluate.write(schedule,order)
    if any(len(x)!=56 for x in order.values()):
        raise ValueError("Each judge must receive exactly 56 pairs")
    with sync_playwright() as p:
        b=p.chromium.launch(channel=os.getenv("GC_CHANNEL") or None, args=["--disable-gpu"])
        page=b.new_page(viewport={"width":1544,"height":768})
        page.set_content('<body style="margin:0;display:flex;gap:8px;background:#ccc">'
                         '<img width="768" height="768"><img width="768" height="768"></body>')
        for label,m in mapping.items():
            src=packets/label
            dest=folder/"images"/(label+".png")
            dest.parent.mkdir(exist_ok=True,parents=True)
            page.evaluate("""async urls=>{await Promise.all(urls.map((url,i)=>{
                const im = document.images[i]; im.src=url; return im.decode()
            }))}""",[datauri(src/file) for file in ("before.jpg","after.png")])
            page.screenshot(path=dest)
        b.close()
    checks={}
    for who,queue in order.items():
        for q,s in queue.items():
            dest=folder/who/q
            dest.mkdir(exist_ok=True,parents=True)
            (dest/"pair.png").write_bytes((folder/"images"/(s+".png")).read_bytes())
            (dest/"rubric.txt").write_bytes((packets/s/"rubric.txt").read_bytes())
            checks[s]=digest(dest/"pair.png")
    evaluate.write(BASE/"display_sha.json",checks)
    print("84 anonymized original/output pairs, 56 per reviewer.")


def merge(folder):
    validate()
    mapping=score.read(BASE/"blind.json")
    schedule=score.read(BASE/"assign.json")
    checks=score.read(BASE/"display_sha.json")
    answers=[{},{}]
    for who in NAMES:
        raw=score.read(folder/who/"ratings.json")
        if set(raw)!=set(schedule[who]):
            raise ValueError("Missing or extra grades for "+who)
        for q,s in schedule[who].items():
            packet=folder/who/q
            if (digest(packet/"pair.png")!=checks[s] or
                    digest(packet/"rubric.txt")!=mapping[s]["inputs"]["rubric.txt"]):
                raise ValueError("Changed display packet")
            rubric=(packet/"rubric.txt").read_text(encoding="utf8")
            expected=[line.split(":")[0].strip() for line in rubric.splitlines() if ": A number from 1 to 5" in line]
            values=score.imgedit._ratings(raw[q])
            a,b,c=values.values()
            if list(values)!=expected or max(b,c)>a:
                raise ValueError(f"Invalid ratings for {who}/{q}")
            slot=readers(mapping[s]["id"]).index(who)
            if s in answers[slot]:
                raise ValueError("Duplicate rating")
            answers[slot][s]=raw[q]
    for n,grades in enumerate(answers,1):
        if set(grades)!=set(mapping):
            raise ValueError("Incomplete reviews")
        evaluate.write(folder/"raw"/f"ratings{n}.json",grades)
    print("168 ratings verified. Collect using layers/score.py --extend collect <folder>/raw")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("prepare","merge"))
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    (assignment if args.action=="prepare" else merge)(args.folder)
