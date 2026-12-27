"""Aggregate anonymized primary labels, enforce complete pairs and test differences."""
import csv,json,random,math,statistics as st,shutil
from .prepare import *
from .gallery import export,CATEGORIES

def mcnemar(w,l):
    n=w+l
    return min(1.,2*sum(math.comb(n,i) for i in range(min(w,l)+1))/2**n)

def contrasts(data,scores,arm,control,draws=20000):
    groups=[[scores[c['id']][arm]['correct']-scores[c['id']][control]['correct']
             for c in data if c['category']==g] for g in ge.TAGS]
    n=len(data); d=[v for g in groups for v in g];w=d.count(1);l=d.count(-1)
    rng=random.Random(77318)
    dist=sorted(sum(sum(rng.choices(g,k=len(g))) for g in groups if g) for _ in range(draws))
    return {'compare':arm+'−'+control,'n':n,'wins':w,'ties':n-w-l,'losses':l,'pp':100*(w-l)/n,
            'lo':100*dist[int(draws*.025)]/n,'hi':100*dist[int(draws*.975)-1]/n,'p':mcnemar(w,l)}

def holm(items):
    prev=0
    for i,row in enumerate(sorted(items,key=lambda r:r['p'])):
        prev=max(prev,min(1,(len(items)-i)*row['p']))
        row['p_holm']=prev

def ratings(data):
    inv=read(OUT/'inventory.json')
    private=read(BASE/'runs'/'gen70private.json')
    r={c['id']:{} for c in data}
    for k in range(1,5):
        for lbl,v in read(BLIND/f'ratings{k}.json',{}).items():
            assert lbl.endswith(str(k)) and lbl in private
            key,arm=private[lbl]
            assert type(v['correct']) is int and v['correct'] in (0,1) and type(v['realism']) is int and v['realism'] in range(1,6) and v['reason'].strip()
            z=inv[lbl]
            assert z['arm']==arm and z['id']==key
            assert arm not in r[key]
            r[key][arm]={**v,'blind_id':lbl}
    return r

def write_csv(data,r):
    prompts=read(CODE/'prompts.json');zh=read(CODE/'zh.json')
    audit=read(OUT/'sketch/audit.json')
    inv=read(OUT/'inventory.json')
    with (OUT/'scores.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['id','category','指令','原始提示词','组别','通过 0/1','辅助写实度 1-5','判定依据','盲评编号','实际提交提示词','参考草图','代码','结果','D 组改动','D 组检查','实际调用等待秒数','输出 SHA-256'])
        for c in data:
            k=c['id']
            for a in ARMS:
                s=r[k].get(a,{})
                ref=f'sketch/{a}/{k}' if a in 'CD' else ''
                z=inv.get(s.get('blind_id'),{})
                writer.writerow([k,CATEGORIES[c['category']],zh[k],c['prompt'],a,s.get('correct'),s.get('realism'),s.get('reason'),s.get('blind_id'),prompts[k][a],ref+'.png' if ref else '',ref+'.svg' if ref else '',f'images/{a}/{k}.png',audit[k]['changed'] if a=='D' else '',audit[k]['note'] if a=='D' else '',z['ms']/1000 if z else '',z.get('sha256')])

def line(cases,scores):
    return ' | '.join(f"{sum(scores[c['id']][a]['correct'] for c in cases)}/{len(cases)}" for a in ARMS)
def report(data,r):
    audit=read(OUT/'sketch/audit.json')
    inv=read(OUT/'inventory.json')
    if len(inv)!=280 or len({v['sha256'] for v in inv.values()})!=280: raise ValueError('Missing/duplicate outputs')
    for lbl,z in inv.items():
        key,a=z['id'],z['arm']
        if z['sha256']!=digest(OUT/f'images/{a}/{key}.png'):raise ValueError('stale inventory')
        if a in 'CD' and z['reference_sha256']!=audit[key]['sha256'][a]:raise ValueError('draft changed')
        if not (OUT/f'thumbs/{a}/{key}.jpg').is_file():raise FileNotFoundError(key)
    pts=[contrasts(data,r,*pair) for pair in ['BA','CA','DA','CB','DB','DC']]
    holm(pts)
    write(OUT/'pairs.json',pts)
    s=['# 四种生成方法的配对结果','',
       '70 道新题，280 张原始成片，每题每组计入一张有回执的图片。主分由 Codex 按 GenEval++ 清单匿名判定，官方评审使用 GPT-4.1。详见 [实验协议](protocol.md) 和 [逐图记录](scores.csv)。','',
       '| 方法 | 通过 | 七类宏平均 | 辅助写实度均值 / 5 | 单次请求等待中位数（秒） |',
       '|---|---:|---:|---:|---:|']
    for a,name in zip(ARMS,['原始指令','文字改写','初始草图','检查后草图']):
        values=[v[a] for v in r.values()]
        p=sum(v['correct'] for v in values)
        t=st.median(v['ms'] for v in inv.values() if v['arm']==a)/1000
        s.append(f"| {a} {name} | {p}/70 | {p/70:.1%} | {st.mean(v['realism'] for v in values):.2f} | {t:.1f} |")
    s+=['','等待时间包含并发排队，不能据此估算模型推理速度。辅助写实度单独报告。','',
        '## 各类通过题数','','| 类别 | A | B | C | D |','|---|---:|---:|---:|---:|']
    for g in ge.TAGS:
        s.append(f'| {CATEGORIES[g]} | '+line([c for c in data if c['category']==g],r)+' |')
    s+=['','## 同题配对差异','','正值表示前组通过率更高。置信区间将同一道题的四组结果一起重抽，按类别分层，20,000 次，固定种子 77318。p 为双侧精确 McNemar 检验，另列六次比较的 Holm 校正。','','| 比较 | 胜 / 平 / 负 | 差值（百分点） | 95% 区间 | p | 校正后 p |','|---|---:|---:|---:|---:|---:|']
    for x in pts:
        s.append("| {compare} | {wins} / {ties} / {losses} | {pp:+.1f} | [{lo:+.1f}, {hi:+.1f}] | {p:.5g} | {p_holm:.5g} |".format(**x))
    s+=['','## 检查草图的影响及歧义题敏感性','','| 子集 | A | B | C | D |','|---|---:|---:|---:|---:|']
    for title,sub in [('D 实际调整了布局',[c for c in data if audit[c['id']]['changed']]),('C、D 输入相同，独立出图',[c for c in data if not audit[c['id']]['changed']]),('另排除 5 道雪板单复数歧义题',[c for c in data if 'skis' not in c['prompt']])]:
        s.append('| '+title+' | '+line(sub,r)+' |')
    s+=['','原题 skises 的单复数不规范，主评分把一块雪板作为一个对象。上表最后一行是描述性复核，仍以 70 题为主。','',
        '## 可直接复核的差异题','','以下列出每次对比所有不一致的题号，未从结果中挑选样例。']
    daily=[c for c in data if c['category']=='counting' or c['id'] in {'ge-009','ge-044','ge-068','ge-189'}]
    assert len(daily)==14
    j=next(i for i,x in enumerate(s) if x.startswith('## 可直接复核'))
    s[j:j]=['## 日常题浏览分组','','这个额外分组依据题目内容选择，以单类计数题为主，不代表真实世界照片分布。它也不同于随机复评的 14 题。','','| 浏览分组 | A | B | C | D |','|---|---:|---:|---:|---:|','| 日常题 | '+line(daily,r)+' |','']
    for a,b in ['BA','CA','DA','CB','DB','DC']:
        for u,v in [(a,b),(b,a)]:
            ids=[k for k,z in r.items() if z[u]['correct'] and not z[v]['correct']]
            s+=['',f'- {u} 通过、{v} 未通过（{len(ids)}）'+('　'+'、'.join(ids) if ids else '')]
    (OUT/'analysis.md').write_text('\n'.join(s)+'\n',encoding='utf8')
    print('\n'.join(s[:38]))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--replay',action='store_true',help='read scores.json from delivered results')
    args=ap.parse_args()
    data=collect(); r=read(OUT/'scores.json') if args.replay else ratings(data)
    assert set(r)=={c['id'] for c in data}
    print('Rated',sum(len(row) for row in r.values()))
    if not args.replay:write(OUT/'scores.json',r)
    shutil.copyfile(CODE/'protocol.md',OUT/'protocol.md')
    write_csv(data,r)
    if all(set(row)==set(ARMS) for row in r.values()):
        report(data,r)
        if args.replay and (OUT/'repeat.json').is_file():
            from .replicate import report_repeat
            report_repeat(r,read(OUT/'repeat.json'))
    export(OUT)
if __name__=='__main__':main()
