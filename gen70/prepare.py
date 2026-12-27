"""Freeze inputs, export blind JPEGs following Echo-4o and validate outputs."""
from __future__ import annotations
from pathlib import Path
from PIL import Image
from datetime import datetime
from collections import Counter
import hashlib, json, random, argparse, io
from benches import genevalpp as ge
from .sample import sample

CODE=Path(__file__).resolve().parent
BASE=CODE.parent
OUT=BASE.parent.parent/'outputs'/'GenClaw-70'
BLIND=BASE/'runs'/'gen70blind'
ARMS='ABCD'
GUIDANCE='Use the supplied SVG-rendered sketch as a spatial guide for the objects, their attributes, relative scale and positions. Render a single coherent, natural photograph with realistic materials, lighting, depth and shadows. Replace flat diagram shapes with real objects. Do not reproduce outlines, labels, panels or illustration styling.'

def read(p,default=None):
    if not p.exists() and default is not None:return default
    return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def collect():
    cases=read(CODE/'cases.json')
    if sample()!=cases:raise ValueError('Sampling does not match pinned manifest')
    return cases

def freeze():
    data=collect();B=read(CODE/'rewrite.json');zh=read(CODE/'zh.json')
    assert set(B)==set(zh)=={c['id'] for c in data}
    prompts={}
    for c in data:
        key=c['id']
        a=c['prompt']
        cd=a+'\n'+GUIDANCE
        prompts[key]=dict(A=a,B=B[key],C=cd,D=cd)
    write(CODE/'prompts.json',prompts)
    write(OUT/'prompts.json',prompts)
    write(OUT/'cases.json',data)
    write(OUT/'zh.json',zh)
    print('Frozen',len(prompts),'prompts by 4 arms',digest(CODE/'prompts.json'))

def blind():
    data=collect(); prompts=read(CODE/'prompts.json')
    check=ge._system_message(ge._read(BASE/'data/genevalpp',ge.EVALUATOR))
    BLIND.mkdir(parents=True,exist_ok=True)
    (BLIND/'system.txt').write_text(check,encoding='utf8')
    private={}; inventory={}; counts=Counter(); hashes={}
    for j,c in enumerate(data):
        key=c['id'];arms=list(ARMS)
        random.Random(30248+c['meta']['line']*71).shuffle(arms)
        q=c['prompt']+'\n'+ge._checklist(c['meta'])
        for slot,a in enumerate(arms):
            label=f'x{j+1:02d}{slot+1}'
            private[label]=[key,a]
            im=OUT/'images'/a/(key+'.png')
            receipt=im.with_suffix('.png.json')
            if not receipt.is_file():continue
            record=read(receipt)
            assert record['arm']==a and record['id']==key and record['prompt']==prompts[key][a]
            assert record['reference']==('sketch/'+a+'/'+key+'.png' if a in 'CD' else None)
            h=digest(im)
            if h in hashes:print('WARNING duplicate output',hashes[h],key,a)
            hashes[h]=[key,a]
            full=BLIND/(label+'.jpg')
            thumb=OUT/'thumbs'/a/(key+'.jpg')
            if not full.is_file() or not thumb.is_file():
                with Image.open(im) as img:
                    img.load()
                    img=img.convert('RGB')
                    img.save(full,format='JPEG')
                    img.thumbnail((780,780),Image.Resampling.LANCZOS)
                    thumb.parent.mkdir(exist_ok=True,parents=True)
                    img.save(thumb,quality=89,optimize=True,subsampling=0)
            small=BLIND/'preview'/full.name
            if not small.is_file():
                small.parent.mkdir(parents=True,exist_ok=True)
                with Image.open(full) as img:
                    img.thumbnail((680,680),Image.Resampling.LANCZOS)
                    img.save(small,quality=94,subsampling=0)
            counts[a]+=1
            inventory[label]={'id':key,'arm':a,'sha256':h,'jpeg_sha256':digest(full),'ms':record['call_ms'],
                              'reference_sha256':digest(OUT/record['reference']) if record['reference'] else None}
        if all(f'x{j+1:02d}{s}' in inventory for s in range(1,5)):
            (BLIND/f'x{j+1:02d}.txt').write_text(q,encoding='utf8')
    write(BASE/'runs'/'gen70private.json',private)
    write(OUT/'inventory.json',inventory)
    print('Primary PNGs',dict(counts),'unique',len(hashes))
    print('Complete blind sets:',','.join(p.stem for p in sorted(BLIND.glob('x*.txt'))))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--freeze',action='store_true')
    args=parser.parse_args()
    if args.freeze:freeze()
    blind()
