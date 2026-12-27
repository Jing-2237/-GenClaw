"""Regenerate the 42 held-out tasks from the original frozen pool."""
import json
import hashlib
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def select():
    d=json.loads((ROOT/'data/imgedit/basic_edit.json').read_bytes())
    r={};old=set()
    for fn in ('photos/results.json','layers/results.json','study/results.json'):
     for x in json.loads((ROOT/fn).read_bytes())['rows']:
      if x['id'].startswith('ie-'): old.add(x['id'][3:])
    for k,v in d.items():
     f=(ROOT/'data/imgedit/source')/v['id']
     h=hashlib.sha256(f.read_bytes()).hexdigest()
     r.setdefault(h,[]).append(k)
    R=[]
    for h,ks in sorted(r.items(),key=lambda x:min(map(int,x[1]))):
     if set(ks)&old: continue
     jobs=[dict(id='ie-'+k,category=d[k]['edit_type'],source='data/imgedit/source/'+d[k]['id'],prompt=d[k]['prompt']) for k in ks if d[k]['edit_type'] in ['adjust','remove','replace']]
     if jobs:R.append(dict(sha=h,jobs=jobs))
    assert len(R)==68
    pool=[f for i,f in enumerate(R,1) if i not in [29,52]]
    rng=random.Random(20261227);rng.shuffle(pool)
    chosen=[]
    for cat in ['remove','adjust','replace']*14:
     for f in pool:
      options=[a for a in f["jobs"] if a['category']==cat]
      if options:
       chosen.append(options[0]);pool.remove(f);break
    assert len(chosen)==42
    return chosen

if __name__=='__main__':
    chosen=select()
    path=ROOT/'runs/extend/jobs.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and chosen!=json.loads(path.read_bytes()):
        raise ValueError("Existing sample differs")
    path.write_text(json.dumps(chosen,indent=2,ensure_ascii=False),encoding='utf8')
    print('42 unique images selected')
