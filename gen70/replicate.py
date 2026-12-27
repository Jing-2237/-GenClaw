"""Independent 14-prompt repeat to estimate judge sensitivity, never modifies primary labels."""
from .prepare import *
import shutil
from collections import Counter
from .analysis import line
def selection():
    rng=random.Random(7014)
    return sorted(k for b in range(0,70,10) for k in rng.sample(range(b+1,b+11),2))
def main():
    chosen=selection()
    labels=[f'x{n:02d}{s}' for n in chosen for s in range(1,5)]
    random.Random(714).shuffle(labels)
    sec=BASE/'runs'/'gen70repeat'
    sec.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(BLIND/'system.txt',sec/'system.txt')
    mapping={f't{i+1:02d}':l for i,l in enumerate(labels)}
    write(BASE/'runs'/'repeatkey.json',mapping)
    for t,l in mapping.items():
        if (BLIND/'preview'/(l+'.jpg')).exists():
            for d,s in [('', '.txt'),('preview','.jpg'),('','.jpg')]:
                (sec/d).mkdir(exist_ok=True)
                src=(BLIND/d/((l[:3] if s=='.txt' else l)+s))
                if src.is_file():shutil.copyfile(src,sec/d/(t+s))
    print('Chosen indexes',chosen, 'ready',len(list((sec/'preview').glob('*.jpg'))))
    scores=read(OUT/'scores.json',{})
    second=read(sec/'review.json',{})
    if len(second)!=56 or sum(len(v) for v in scores.values())<280:return
    inv=read(OUT/'inventory.json')
    other={}
    for t,l in mapping.items():
        uid=inv[l]['id']; arm=inv[l]['arm']
        y=second[t]
        assert y['correct'] in [0,1] and y['reason'].strip()
        other.setdefault(uid,{})[arm]=dict(**y,repeat_id=t)
    write(OUT/'repeat.json',other)
    report_repeat(scores,other)

def report_repeat(scores,other):
    """Recompute the repeat section from the portable, unblinded labels."""
    agree=0; conflicts=[]
    cases=collect()
    assert set(other)=={cases[i-1]['id'] for i in selection()}
    for uid,judgments in other.items():
        assert set(judgments)==set(ARMS)
        for arm,y in judgments.items():
            assert y['correct'] in [0,1] and y['reason'].strip()
            if scores[uid][arm]['correct']==y['correct']:agree+=1
            else:conflicts.append(uid+'/'+arm)
    rows=[c for c in cases if c['id'] in other]
    assert len(rows)==14
    s=['## 独立复评 · 14 题 56 张','','在首批结果出现后，额外按每类固定随机抽 2 题（Python Random 7014），每题四张均纳入。将匿名顺序再随机打散，交由另一场相同模型家族的会话，使用同一份检查清单独立复判。复评只估计对判官的敏感性，未改动主评分。', '',
       f'两次二元判断一致 {agree}/56（{agree/56:.1%}）。相同模型家族仍可能有共同偏差。','','| 14 题子集 | A | B | C | D |','|---|---:|---:|---:|---:|',
       '| 主评 | '+line(rows,scores)+' |','| 复评 | '+line(rows,other)+' |','',
       '分歧图片为 '+'、'.join(sorted(conflicts))+'。逐张见 [复评记录](repeat.json)。']
    path=OUT/'analysis.md'
    path.write_text(path.read_text(encoding='utf8').split('## 独立复评')[0].rstrip()+'\n\n'+'\n'.join(s)+'\n',encoding='utf8')
    print('\n'.join(s))
if __name__=='__main__':main()
