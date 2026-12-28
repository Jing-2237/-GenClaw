import sys,json,collections
from pathlib import Path
from grpo.t2i.eval.cases import load,file_sha256
from PIL import Image

out=Path(sys.argv[1])
cfg=json.loads((out/'config.json').read_text())
sets,every,count={'smoke':('bench',100,15),'full':('bench',1,1500),'extra':('dpg,wise',1,2065)}[sys.argv[2]]
assert cfg['sets']==sets and cfg['every']==every and cfg['dtype']=='bfloat16'
protocol,rows=load(tuple(sets.split(',')))
cases=rows[::every]
assert count==len(cases)==cfg['cases']==len(list((out/'raw').glob('*.json')))
stats=collections.Counter()
for c in cases:
    i=c['case_id']
    r=json.loads((out/'raw'/f'{i}.json').read_text())
    assert all(r[k]==v for k,v in c.items()) and 0<=r['completion_tokens']<=12000
    if sets!='bench':continue
    item=json.loads((out/'rows'/f'{i}.json').read_text())
    assert file_sha256(out/'programs'/f'{i}.js')==item['program_sha256']
    stats[item['status']]+=1
    if item['status'] in ('ok','blank'):
        image=out/'images'/f'{i}.png'
        assert file_sha256(image)==item['image_sha256']
        with Image.open(image) as im:
            assert im.size==(512,512)
            im.verify()
print(out,count,stats)
if sets=='bench':
    assert stats['ok']>0 and (out/'render-complete.json').exists()
