"""Rebuild the paired C/D inputs with python -m gen70.drafts [--out DIR].

These plans and paths were written by Codex from the 70 prompt strings alone.
We explicitly separate intended constraints (plan) from the actual on-screen
SVG object geometry. No evaluator metadata, scores, or generated photos enter.
"""
from pathlib import Path
import argparse, hashlib, json, math
from itertools import combinations
from playwright.sync_api import sync_playwright
import backend
from .shapes import draw
from .plans import plans

W,H=576,432
HERE=Path(__file__).resolve().parent
DEFAULT=HERE.parents[2]/'outputs'/'GenClaw-70'/'sketch'

# A margin is a draft heuristic, never a GenEval++ pass/fail criterion.
EDGE=0.055
MID=0.045
GAP=0.055

def svg(objects,background):
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         '<rect width="576" height="432" fill="#f5f0e6"/>',background]
    for i,(obj,color,x,y,size,angle) in enumerate(objects):
        out.append(f'<g id="p{i}" data-object="{obj}" transform="translate({x:.4f} {y:.4f}) rotate({angle}) scale({size/100:.6f}) translate(-50 -50)" stroke="#293340" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round" fill="{color}">'+draw(obj,color)+'</g>')
    return '\n'.join(out+['</svg>'])

MEASURE="""() => Array.from(document.querySelectorAll('svg > g[data-object]')).map(g=>{
    const b=g.getBoundingClientRect(), t=g.getScreenCTM();
    const pad=Math.hypot(t.a,t.b)*0.825;
    return [b.left-pad,b.top-pad,b.right+pad,b.bottom+pad].map(v=>+v.toFixed(3));
})"""

def render(page,objects,bg):
    from cc_genclaw.tools._code_scene_draft.generate import _parse_response
    from cc_genclaw.tools._code_scene_draft.render import _wrap_svg_in_html
    code=_parse_response(svg(objects,bg))['svg_code']
    page.set_content(_wrap_svg_in_html(code))
    boxes=page.evaluate(MEASURE)
    if len(boxes)!=len(objects) or any(r<=l or b<=t for l,t,r,b in boxes):
        raise ValueError("Unrendered SVG object")
    return code,boxes

def check(boxes,split,nfirst,size):
    issues=[]
    factors=[1.0]*len(boxes)
    for i,(x,y,r,b) in enumerate(boxes):
        if min(x/W,1-r/W,y/H,1-b/H)<EDGE:
            issues.append('边缘留白不足')
            factors[i]=.90
        if split:
            near=({'lr':(.5-r/W,x/W-.5),'tb':(.5-b/H,y/H-.5)})[split][i>=nfirst]
            if near<MID:
                issues.append('中线留白不足')
                factors[i]=.90
    for i,j in combinations(range(len(boxes)),2):
        x,y,r,b=boxes[i]
        u,v,s,t=boxes[j]
        gap=max(u-r,x-s,v-b,y-t)
        if gap<GAP*min(W,H):
            issues.append('物体间距不足')
            factors[i]=factors[j]=.90
    if size:
        area=[(r-x)*(b-y) for x,y,r,b in boxes]
        if area[0]<2.25*area[1]:
            issues.append('大小对比不足')
            factors[1]=.78
    return list(dict.fromkeys(issues)),factors

def record(page,root,key,plan):
    obj,bg,axis,nfirst,size=plan
    src,boxes=render(page,obj,bg)
    initial=boxes
    issues,factors=check(boxes,axis,nfirst,size)
    found=issues[:]
    steps=0
    def save(which,code):
        (root/which/(key+'.svg')).write_text(code,encoding='utf8')
        page.screenshot(path=root/which/(key+'.png'),animations='disabled')
    save('C',src)
    while issues and steps<64:
        # Resolve overlaps by the smallest separating translation. Prefer
        # shifting to shrinking, which would otherwise erase small subjects
        # when one item sits inside the bounding box of a second one.
        shifts=[[0.,0.] for _ in boxes]
        for i,j in combinations(range(len(boxes)),2):
            x,y,r,b=boxes[i]
            u,v,q,t=boxes[j]
            gaps=(u-r,x-q,v-b,y-t)
            mode=max(range(4),key=gaps.__getitem__)
            delta=GAP*min(W,H)+2-gaps[mode]
            if delta>0:
                move=delta*(1 if mode%2 else -1)*.5
                shifts[i][mode//2]+=move
                shifts[j][mode//2]-=move
        new=[]
        for i,((name,c,x,y,z,a),f) in enumerate(zip(obj,factors)):
            x1,y1,x2,y2=boxes[i]
            l,t,r,b=EDGE*W,EDGE*H,(1-EDGE)*W,(1-EDGE)*H
            if axis=='lr':
                if i<nfirst: r=(.5-MID)*W
                else: l=(.5+MID)*W
            if axis=='tb':
                if i<nfirst: b=(.5-MID)*H
                else: t=(.5+MID)*H
            def fit(d,lo,hi):
                return max(lo,min(hi,d)) if lo<=hi else (lo+hi)*.5
            dx=fit(shifts[i][0],l+1-x1,r-1-x2)
            dy=fit(shifts[i][1],t+1-y1,b-1-y2)
            scale=min(1,(r-l-2)/(x2-x1),(b-t-2)/(y2-y1))
            if f==.78: scale*=f
            elif f<1 and steps%3==2: scale*=.95
            new.append((name,c,x+dx,y+dy,z*scale,a))
        obj=new
        src,boxes=render(page,obj,bg)
        issues,factors=check(boxes,axis,nfirst,size)
        found=list(dict.fromkeys(found+issues))
        steps+=1
    if issues: raise ValueError((key,issues,boxes))
    save('D',src)
    return dict(changed=bool(steps),note=('、'.join(found)+f'，经 {steps} 轮调整后通过。' if steps else '首次检查通过，沿用原草图。'),
                issues=found,steps=steps,axis=axis,first_group=nfirst,check_size=size,
                C=initial,D=boxes,labels=[o[0] for o in obj],
                sha256={v:hashlib.sha256((root/v/(key+'.png')).read_bytes()).hexdigest() for v in 'CD'})

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=DEFAULT)
    p.add_argument('--partial',action='store_true')
    args=p.parse_args()
    backend.check_upstream()
    out=args.out
    for v in 'CD': (out/v).mkdir(exist_ok=True,parents=True)
    rows={r['id']:r['prompt'] for r in json.loads((HERE/'cases.json').read_text('utf8'))}
    bank=plans()
    if not args.partial: assert set(bank)==set(rows)
    audit={}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(args=['--disable-gpu'])
        page=browser.new_page(viewport={'width':W,'height':H})
        page.route('**/*',lambda route:route.abort())
        for key in sorted(bank):
            assert key in rows
            audit[key]=record(page,out,key,bank[key])
            print(key,audit[key]['note'],flush=True)
        browser.close()
    (out/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(len(audit),'plans /',sum(row['changed'] for row in audit.values()),'changed')

if __name__=='__main__': main()
