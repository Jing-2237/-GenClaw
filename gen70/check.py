"""Validate the offline handoff end-to-end without making model calls."""
from .prepare import OUT, CODE, ARMS, collect, read, digest
from .gallery import build
from pathlib import Path
import csv
from PIL import Image
from collections import Counter
import xml.etree.ElementTree as ET
from .analysis import contrasts

def validate():
    cases=collect()
    prompts=read(CODE/'prompts.json')
    assert read(OUT/'prompts.json')==prompts
    assert read(OUT/'cases.json')==cases
    scores=read(OUT/'scores.json')
    assert len(scores)==70 and all(set(s)==set(ARMS) for s in scores.values())
    audit=read(OUT/'sketch/audit.json')
    inventory=read(OUT/'inventory.json')
    assert len({z['sha256'] for z in inventory.values()})==280
    csvrows=list(csv.DictReader((OUT/'scores.csv').open(encoding='utf-8-sig',newline='')))
    assert len(csvrows)==280
    flat={(row['id'],row['组别']):row for row in csvrows}
    assert len(flat)==280
    counts=Counter()
    for row in build(OUT)['rows']:
        key=row['id']
        for a in ARMS:
            z=row['arms'][a]; k=scores[key][a]; original=OUT/z['full']
            assert z['prompt']==prompts[key][a]
            assert z['score'] in (0,1) and z['score']==int(flat[key,a]['通过 0/1'])
            assert z['realism'] in range(1,6) and z['reason']==flat[key,a]['判定依据']
            assert z['reason'].strip()
            counts[a]+=z['score']
            inv=inventory[k['blind_id']]
            assert (inv['id'],inv['arm'])==(key,a)
            assert inv['sha256']==digest(original)
            receipt=read(original.with_suffix('.png.json'))
            assert (receipt['id'],receipt['arm'],receipt['prompt'])==(key,a,z['prompt'])
            for path in [original,OUT/z['preview']]:
                with Image.open(path) as im:im.verify()
            if a in 'CD':
                draft=row['drafts'][a]
                assert receipt['reference']==draft['full']
                assert digest(OUT/draft['full'])==audit[key]['sha256'][a]==inv['reference_sha256']
                with Image.open(OUT/draft['full']) as im:im.verify()
                assert ET.fromstring(draft['source']).tag.endswith('svg')
        assert audit[key]['changed']==(audit[key]['sha256']['C']!=audit[key]['sha256']['D'])
    for pair in read(OUT/'pairs.json'):
        a,b=pair['compare'].split('−')
        assert pair['n']==70 and pair['wins']-pair['losses']==counts[a]-counts[b]
        assert pair['wins']+pair['ties']+pair['losses']==70
    print('70 cases, 280 unique PNGs, 280 previews, 140 PNG drafts, 140 SVGs, 280 judgments and all receipts verified.',dict(counts))
    return counts

if __name__=='__main__':
    validate()
