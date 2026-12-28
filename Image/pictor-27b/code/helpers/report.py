"""Keep the paper's complete metrics separate from missing online evaluations."""
import json,csv,html,statistics,sys
from pathlib import Path
base=Path('runs/eval')
root=base/('interim' if '--interim' in sys.argv else 'summary')
d=json.loads((root/'summary.json').read_text())
arms=list(d['outcomes'])

rows=[]
def export(name,data):
    if not data:return
    with open(root/(name+'.csv'),'w') as f:
        w=csv.DictWriter(f,fieldnames=data[0].keys())
        w.writeheader()
        w.writerows(data)
    (root/(name+'.json')).write_text(json.dumps(data,indent=2,allow_nan=False))
md=['# Pictor 复现实测','', '主表以全部尝试为分母。有效率含低方差图片，代码错误和超时按零分计。缺失的在线裁判分数留空。','',
    '|模型|GM|AM|有效率 %|已渲染 GM|已渲染 AM|PRISM 对齐|PRISM 美观|有图对齐|有图美观|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
def fmt(x):return '—' if x is None else f'{x:.2f}'
for arm in arms:
    def metric(ds,k,mode='all'):
        v=next(r for r in d['metrics'] if (r['dataset'],r['metric'])==(ds,k))['values'][arm]
        return v[mode] if v['complete'] else None
    g=d['outcomes'][arm]['GenEval2']
    assert g['cases']==800 and not g['unresolved']
    r=dict(model=arm,GM=metric('GenEval2','GM'),AM=metric('GenEval2','AM'),valid_pct=100*(g['ok']+g['blank'])/800,
           rendered_GM=metric('GenEval2','GM','rendered'),rendered_AM=metric('GenEval2','AM','rendered'),
           align=metric('PRISM','alignment'),aesthetic=metric('PRISM','aesthetic'),
           rendered_align=metric('PRISM','alignment','rendered'),rendered_aesthetic=metric('PRISM','aesthetic','rendered'))
    rows.append(r)
    md.append('|'+arm+'|'+'|'.join(map(fmt,list(r.values())[1:]))+'|')
export('measured',rows)
md+=['','## 生成和渲染','', '|模型|数据集|有效 %|低方差 %|代码错误 %|超时 %|截断 %|平均输出 token|','|---|---|---:|---:|---:|---:|---:|---:|']
rates=[]
for arm in arms:
    for ds,o in d['outcomes'][arm].items():
        if ds not in ['GenEval2','PRISM']:continue
        r=dict(model=arm,dataset=ds,valid=100*(o['ok']+o['blank'])/o['cases'],**{k:100*o[k]/o['cases'] for k in ['blank','code_error','timeout','truncated']},mean_tokens=o['mean_tokens'])
        rates.append(r)
        md.append(f'|{arm}|{ds}|'+'|'.join(map(fmt,list(r.values())[2:]))+'|')
export('rates',rates)
md+=['','## 配对差值与来源','','差值为后者减前者。按相同提示配对，官方 bootstrap 重采样 10,000 次。共同渲染仅使用双方均有图片的样本。为分解 GM，总差值等于共同渲染样本的分差贡献，加上仅一方渲染成功的净贡献。两项均以 800 为分母。']
diff=[]
for pair in d['comparisons']:
    a,b=pair['a'],pair['b']
    md+=['',f'### {a} → {b}','']
    for v in pair['rows']:
        if not v['complete']:continue
        for mode in ['all','joint']:
            diff.append(dict(before=a,after=b,dataset=v['dataset'],metric=v['metric'],mode=mode,**v[mode]))
        if v['metric'] not in ('GM','AM'):continue
        def ci(t):return f"{t['diff']:+.2f} [{t['lo']:+.2f}, {t['hi']:+.2f}]"
        md.append(f"- {v['metric']} 全部尝试 {ci(v['all'])}，共同渲染 {ci(v['joint'])}（n={v['joint']['prompts']}）")
        if v['metric']=='GM':
            common=v['joint']['diff']*v['joint']['prompts']/800
            md.append(f"- 共同渲染贡献 {common:+.2f} 分，单方渲染贡献 {v['all']['diff']-common:+.2f} 分。")
    skills=sorted([v for v in pair['rows'] if v['metric'].startswith('skill ')],key=lambda v:v['all']['diff'],reverse=True)
    md.append('- 各能力按差值排序为 '+'、'.join(v['metric'].split()[1]+' '+ci(v['all']) for v in skills)+'。')
export('paired',diff)
for pair in d['comparisons']:
    vals=[v for v in pair['rows'] if v['dataset']=='PRISM' and v['complete'] and v['metric'] in ('alignment','aesthetic')]
    if vals:
        md+=['',f"### PRISM · {pair['a']} → {pair['b']}",'']
        for v in vals:
            md.append(f"- {v['metric']} 全部尝试 {ci(v['all'])}，共同渲染 {ci(v['joint'])}（n={v['joint']['prompts']}）")
if d['incomplete']:
    md+=['','**未完成的评分**　'+'，'.join(d['incomplete'])+'。']

md+=['','以上区间反映提示间差异。每个提示只采样一次，无法估计多次训练间的波动。对于细分能力，区间未做多重比较校正。']
(root/'measured.md').write_text('\n'.join(md)+'\n')
gallery=root/'comparison'
gallery.mkdir(exist_ok=True)
page=['<!doctype html><meta charset=utf-8><title>Pictor · 同题对比</title><style>body{background:#f4f4f1;margin:3%;font:16px system-ui;color:#172438}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(21%,300px),1fr));gap:12px}img{width:100%}article{background:white;padding:10px}h3{margin-top:36px}p{margin:6px 0}</style><h1>Pictor · 同题对比</h1><p>按清单每 50 题取一题，保留渲染失败。点击图片查看原始尺寸。</p>']
for raw in list(map(json.loads,open('data/eval/endpoint-cases.jsonl')))[::50]:
    i=raw['case_id']
    page.append(f'<h3>{i}　{html.escape(raw["prompt"])}</h3><section>')
    for arm in arms:
        c=json.loads((base/arm/'rows'/(i+'.json')).read_text())
        c.update(tokens=c['completion_tokens'],rendered=c['status'] in ['ok','blank'])
        label=c['status']+' · '+str(c['tokens'])+' tokens'
        page.append(f'<article><strong>{arm}</strong><p>{label}</p>')
        if c['rendered']:
            f=arm+'-'+i+'.png'
            (gallery/f).write_bytes((base/arm/'images'/(i+'.png')).read_bytes())
            page.append(f'<a href="{f}"><img loading=lazy src="{f}"></a>')
        page.append('</article>')
    page.append('</section>')
(gallery/'index.html').write_text(''.join(page))
