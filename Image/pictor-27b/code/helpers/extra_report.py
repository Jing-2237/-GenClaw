"""Collect only complete official cells. Bootstrap paired per-prompt contributions separately."""
import csv,json,sys,zlib
from pathlib import Path
from statistics import mean
from grpo.t2i.eval.summarize import paired_bootstrap
sys.path.insert(0,'bench')
import cells
R=Path('runs/bench')
S=Path('runs/eval')/('interim' if '--interim' in sys.argv else 'summary')
def read(p):return json.loads(p.read_text())
def export(name,items):
    if not items:return
    (S/f'{name}.json').write_text(json.dumps(items,allow_nan=False,indent=2))
    with open(S/f'{name}.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=list(items[0]))
        w.writeheader()
        w.writerows(items)
def collect(arm,ds):
    d=R/ds/arm
    flags=set(read(R/f'{arm}-flagged.json').get(ds,[]))
    rows={p.stem:read(p) for p in (d/'rows').glob(f'{ds}-*-00.json')}
    assert len(rows)==(1065 if ds=='dpg' else 1000)
    info=dict(model=arm,benchmark=ds,score=None,valid_pct=None,valid_n=None,rendered_mean=None,rendered_n=None,
              flagged_n=len(flags),excluded_n=None,consistency=None,realism=None,aesthetic=None)
    if ds=='dpg':
        f=d/'dpg-mplug-large/answers-0of1.jsonl'
        info['score'],info['valid_pct']=cells.dpg_cells(d,f,flags)
        a=list(map(json.loads,open(f)))
        values={x['id']:0. if x['row_id'] in flags else 100.*x['score'] for x in a if x['status']!='official_unscorable'}
        assert len(values)==1064 and abs(mean(values.values())-info['score'])<1e-8
    else:
        d2=d/'wise-gpt-4o-2024-08-06'
        if not (d2/'summary.json').exists():return None
        status=read(d2/'summary.json')
        assert status['n_prompts']==1000 and status['judge']=='gpt-4o-2024-08-06'
        j=d2/'judgements'
        info['consistency'],info['realism'],info['aesthetic'],info['score'],info['valid_pct']=cells.wise_cells(d,j,flags)
        import wise_score as ws
        values={}
        for p in j.glob('wise-*.json'):
            x=read(p)
            if p.stem+'-00' in flags:values[p.stem]=0.
            elif x['status']!='extract_fail':
                values[p.stem]=ws.official_calc.calculate_wiscore(x['consistency'],x['realism'],x['aesthetic_quality'])
        assert len(values)<=1000
        if len(values)==1000:assert abs(mean(values.values())-info['score'])<1e-8
    info['excluded_n']=len(rows)-len(values)
    info['valid_n']=sum(r['status']=='ok' and i not in flags for i,r in rows.items())
    assert abs(info['valid_pct']-info['valid_n']*100/len(rows))<1e-7
    rendered={k:v for k,v in values.items() if (d/'images'/(k+'-00.png')).is_file()}
    info.update(rendered_mean=mean(rendered.values()),rendered_n=len(rendered))
    return info,values,rendered
def main():
    d=read(S/'summary.json')
    metrics=[];table={};paired=[]
    for arm in d['outcomes']:
        if not Path('runs/eval-bench',arm,'checked').exists():continue
        for ds in ('dpg','wise'):
            r=collect(arm,ds)
            if r is None:continue
            metrics.append(r[0]);table[arm,ds]=r[1:]
    if not metrics:return
    lines=['# DPG-Bench 与 WISE','',
           '主分和有效率取自作者的 bench/cells.py。DPG 以 100 为满分，剔除官方无法计分的 1 题。WISE 以 1 为满分，按六个类别固定权重汇总，按作者做法剔除三次解析失败的回复。缺图及违规程序记零。有效率要求有图、非低方差且程序未被标记。','',
           '|模型|基准|主分|有效率 %|仅有图均值|有图计分数|被标记|剔除数|','|---|---|---:|---:|---:|---:|---:|---:|']
    for m in metrics:
        lines.append('|{model}|{benchmark}|{score:.4f}|{valid_pct:.2f}|{rendered_mean:.4f}|{rendered_n}|{flagged_n}|{excluded_n}|'.format(**m))
    lines+=['','## 逐题配对比较','','沿用官方配对 bootstrap 函数和 10,000 次重采样。仅有图与差值按题等权，双方都纳入计分的题目才参与配对。WISE 在排除拒答或仅看有图项时类别比例会改变，配对差值可能与主分之差不同。','']
    for pair in d['comparisons']:
        a,b=pair['a'],pair['b']
        for ds in ('dpg','wise'):
            if (a,ds) not in table or (b,ds) not in table:continue
            seed=zlib.crc32(f'{a}:{b}:{ds}:score'.encode())
            for index,mode in enumerate(('all','joint')):
                def vals(name):return {k:(v,1.) for k,v in table[name,ds][index].items()}
                ci=paired_bootstrap(vals(a),vals(b),seed)
                paired.append(dict(before=a,after=b,benchmark=ds,mode=mode,**ci))
                lines.append(f"- {a} → {b} · {ds} · {mode} {ci['diff']:+.4f} [{ci['lo']:+.4f}, {ci['hi']:+.4f}]（n={ci['prompts']}）")
    lines+=['','DPG 使用对 Transformers 5.17 适配的官方 mPLUG 加载层。WISE 使用 Pictor 仓库指定的 gpt-4o-2024-08-06，适合本批模型间比较。']
    export('extra',metrics);export('extra-paired',paired)
    (S/'extra.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main()
