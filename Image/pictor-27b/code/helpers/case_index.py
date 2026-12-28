"""Cross-arm audit of prompt, seed, original program, PNG and judge provenance."""
import json,hashlib,csv,collections
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from grpo.rendering import strip_fence
from concurrent.futures import ThreadPoolExecutor
R=Path('runs')
O=R/'evidence'
def read(p):return json.loads(p.read_text())
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
seen={}
out=[]
for arm in ('Base','Official-SFT','Official-GRPO','Reproduced-SFT'):
    main=R/'eval'/arm
    extra=R/'eval-bench'/arm
    assert all((p/'checked').exists() for p in (main,extra))
    flags=read(R/'bench'/f'{arm}-flagged.json')
    dpg={r['row_id']:r for r in map(json.loads,open(R/'bench/dpg'/arm/'dpg-mplug-large/answers-0of1.jsonl'))}
    assert len(dpg)==1065
    def one(p):
        x=read(p)
        ds=x['benchmark']
        i=x['case_id']
        assert p.stem==i and x['rollout']==0
        d=main if ds in ('geneval2','prism') else R/'bench'/ds/arm
        row=read(d/'rows'/p.name)
        js=d/'programs'/f'{i}.js'
        img=d/'images'/f'{i}.png'
        assert (row.get('case_id') or row.get('id'))==i
        assert row['finish_reason']==x['finish_reason'] and row['completion_tokens']==x['completion_tokens']
        rendered=row['status'] in ('ok','blank')
        assert img.is_file()==rendered
        if rendered:assert sha(img)==row['image_sha256']
        prog=sha(js)
        if d==main:assert row['program_sha256']==prog
        assert prog==hashlib.sha256(strip_fence(x['text']).encode()).hexdigest()
        r=dict(model=arm,benchmark=ds,case=i,seed=x['seed'],prompt_sha256=hashlib.sha256(x['prompt'].encode()).hexdigest(),
               status=row['status'],finish=x['finish_reason'],tokens=x['completion_tokens'],flagged=i in flags.get(ds,[]),
               judged='pending' if rendered else 'no_image',gm=None,am=None,alignment=None,aesthetic=None,
               dpg=None,consistency=None,realism=None,aesthetic_quality=None,program_sha256=prog,image_sha256=row.get('image_sha256'),
               raw=str(p),program=str(js),image=str(img) if rendered else '')
        if ds=='dpg':
            q=dpg[i];r['judged']=q['status']
            r['dpg']=0 if r['flagged'] else q['score']
        elif ds=='wise':
            path=d/'wise-gpt-4o-2024-08-06/judgements'/(x['prompt_id']+'.json')
            if path.exists():
                q=read(path);r['judged']=q['status']
                if rendered:assert q['image_sha256']==row['image_sha256']
                for k in ('consistency','realism','aesthetic_quality'):r[k]=0 if r['flagged'] else q[k]
        elif rendered:
            path=d/('geneval' if ds=='geneval2' else 'prism')/'scores'/p.name
            if ds=='geneval2' or path.exists():
                q=read(path);assert q['image_sha256']==row['image_sha256']
                r['judged']='scored'
                for k in (('gm','am') if ds=='geneval2' else ('alignment','aesthetic')):r[k]=q[k]
        return r
    files=sorted((main/'raw').glob('*.json'))+sorted((extra/'raw').glob('*.json'))
    with ThreadPoolExecutor(12) as pool:rows=list(pool.map(one,files))
    assert collections.Counter(x['benchmark'] for x in rows)==dict(geneval2=800,prism=700,dpg=1065,wise=1000)
    key={x['case']:(x['seed'],x['prompt_sha256']) for x in rows}
    assert len(key)==3565 and (not seen or key==seen)
    seen=key
    out.extend(rows)
    print(arm,collections.Counter((x['benchmark'],x['judged']) for x in rows),flush=True)
with open(O/'cases.csv','w') as f:
    w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
print('verified',len(out),'rows;',sum(bool(x['image']) for x in out),'images')
