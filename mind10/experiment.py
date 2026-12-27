"""Replay Map-to-View sampling and judge packaging. No answer is sent to image model."""
from pathlib import Path
import io, json, random, hashlib, shutil, csv, argparse
from PIL import Image
from urllib.parse import quote
from urllib.request import urlopen, Request

CODE=Path(__file__).resolve().parent
WORK=CODE.parents[1]
RAW=WORK/'mind10'
OUT=WORK.parent/'outputs'/'MindBench-10'
JUDGE=WORK/'mind10rating'
REV='233808bf7ee79cf9024c8448a5a34a5e68139608'
EVAL='b62980b8b599a901824445c36e02e4e2e6f0d880'
DIGEST='f2c4f146111272d8924b3020e6ff330b0dae0505fcf6a7542dddadb5cab9d752'
def read(p):
    return json.loads(p.read_text('utf-8-sig'))
def write(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def get(name):
    p=RAW/name
    if not p.exists():
        p.parent.mkdir(parents=True,exist_ok=True)
        u='https://huggingface.co/datasets/PicoTrex/Mind-Brush/resolve/'+REV+'/'+quote(name)+'?download=true'
        p.write_bytes(urlopen(Request(u,headers={'User-Agent':'GenClaw-eval/1.0'}),timeout=40).read())
    return p
def cases():
    raw=get('Mind-Brush.jsonl')
    assert sha(raw)==DIGEST
    pool=[x for x in map(json.loads,raw.read_text('utf-8-sig').splitlines()) if x['Type']=='7_Map-to-View']
    assert len(pool)==50
    return {'m%02d'%x['ID']:x for x in sorted(random.Random(20261227).sample(pool,10),key=lambda r:r['ID'])}
def maps():
    inputs=[]
    for k,x in cases().items():
        p=get(x['Image_Name']);dst=OUT/'maps'/(k+'.png')
        dst.parent.mkdir(exist_ok=True,parents=True)
        if dst.exists():assert sha(dst)==sha(p)
        else:shutil.copyfile(p,dst)
        with Image.open(p) as im:inputs.append({'key':k,'prompt':x['Prompt'],'size':im.size})
    write(OUT/'maps/inputs.json',inputs)
def check_outputs():
    selected=cases();refs=read(OUT/'refs.json');prompts=read(OUT/'prompts.json')
    inv={}
    for k,x in selected.items():
        p=OUT/'generated'/(k+'.png')
        rec=read(p.with_suffix('.png.json'))
        assert rec['prompt']==prompts[k] and rec['reference']==f'refs/{k}.jpg'
        assert rec['id']==k and rec['prompt'].startswith(x['Prompt'].strip())
        assert sha(OUT/rec['reference'])==refs[k]['sha256']
        assert sha(get(x['Image_Name']))==sha(OUT/f'maps/{k}.png')
        for path in [p,OUT/rec['reference'],OUT/f'maps/{k}.png']:
            with Image.open(path) as im:im.verify()
        inv[k]={'map':sha(OUT/f'maps/{k}.png'),'reference':refs[k]['sha256'],'generation':sha(p),'elapsed_ms':rec['call_ms']}
    assert len({r['generation']for r in inv.values()})==10
    write(OUT/'inventory.json',inv)
def ref_used(x):
    ref=x['World_Knowledge']['image']
    if isinstance(ref,list):ref=ref[0] if ref else ''
    if not ref:return False
    if ref==x['Image_Name']:return True
    if (RAW/ref).is_file():raise ValueError('Resolve new official reference before proceeding')
    return False
def judge():
    check_outputs()
    JUDGE.mkdir(exist_ok=True)
    import ast
    path=WORK/'mind-protocol/eval.py'
    if not path.exists():
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(urlopen('https://raw.githubusercontent.com/PicoTrex/Mind-Brush/'+EVAL+'/eval.py',timeout=40).read())
    for node in ast.parse(path.read_text('utf-8-sig')).body:
        if isinstance(node,ast.Assign) and any(getattr(t,'id',None)=='SYSTEM_PROMPT' for t in node.targets):
            (JUDGE/'system.txt').write_text(ast.literal_eval(node.value),encoding='utf8')
    assert (JUDGE/'system.txt').exists()
    tasks={}
    for k,x in cases().items():
        target=OUT/'generated'/(k+'.png')
        shutil.copyfile(target,JUDGE/(k+'.png'))
        if ref_used(x):shutil.copyfile(OUT/'maps'/(k+'.png'),JUDGE/(k+'_reference.png'))
        tasks[k]={'checklist':x['Checklist'],'reference':k+'_reference.png' if ref_used(x) else None}
    write(JUDGE/'tasks.json',tasks)
    print('Ten outputs verified. Judge packet ready.',len(tasks),sum(len(x['checklist'])for x in tasks.values()))
def collect():
    check_outputs()
    tasks=cases()
    a=read(JUDGE/'primary.json'); b=read(JUDGE/'second.json')
    assert set(a)==set(b)==set(tasks)
    for name,ratings in [('scores',a),('repeat',b)]:
        result={}; rows=[]
        for k,x in tasks.items():
            n=len(x['Checklist']); decisions=ratings[k]['results']; reasons=ratings[k]['reasons']
            assert n==len(decisions)==len(reasons) and n>0
            assert all(type(v)==bool for v in decisions) and all(isinstance(v,str) and v.strip()for v in reasons)
            checks=[{'text':q,'correct':v,'reason':r}for q,v,r in zip(x['Checklist'],decisions,reasons)]
            result[k]={'checks':checks,'correct':int(all(decisions)),'ref_used':ref_used(x)}
            for j,c in enumerate(checks,1):rows.append([k,x['ID'],x['Prompt'],j,c['text'],int(c['correct']),c['reason'],int(all(decisions)),ref_used(x)])
        write(OUT/(name+'.json'),result)
        with (OUT/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['key','id','prompt','编号','官方检查项','单项','评审依据','整题','判官参考为地图']);w.writerows(rows)
        print(name,'CSA',sum(r['correct'] for r in result.values()),'/10',sum(r[5] for r in rows),'/',len(rows))
    s=read(OUT/'scores.json');t=read(OUT/'repeat.json')
    print('disagreements', [k for k in tasks if s[k]['correct']!=t[k]['correct']])
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('step',choices=['maps','judge','collect']);cfg=ap.parse_args()
    globals()[cfg.step]()
