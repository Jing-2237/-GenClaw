"""Frozen stratified sample, excluding the seven previously inspected cases."""
import json, random
from pathlib import Path
from benches.genevalpp import prepare,TAGS
def sample():
    rows=prepare(Path.cwd(),0)
    rng=random.Random(20261226)
    return sorted((x for t in TAGS for x in rng.sample([c for c in rows if c["category"]==t][1:],10)),key=lambda c:c["id"])

if __name__=='__main__':
    Path("gen70/cases.json").write_text(json.dumps(sample(),indent=2,ensure_ascii=False)+"\n",encoding="utf8")
