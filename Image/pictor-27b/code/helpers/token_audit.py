"""Verify all message masks, EOS, lengths and official ordering before occupying GPUs."""
from pathlib import Path
import numpy as np
from transformers import AutoTokenizer
import json, csv
from system_prompt import SYSTEM_PROMPT
from sft_sampler import LengthMatchedSampler

tokenizer=AutoTokenizer.from_pretrained('models/qwen3.8-27b')
assert SYSTEM_PROMPT==json.load(open('data/eval/protocol.json'))['system_prompt']
def stats(v):
    return dict(zip(['min','p25','p50','p90','p95','p99','max'],map(float,np.percentile(v,[0,25,50,90,95,99,100]))))
def verify(data):
    rows=[]
    for i,line in enumerate(open('data/sft/geneval-flux/'+data+'.jsonl')):
        x=json.loads(line)
        m=x['messages']
        assert [a['role'] for a in m]==['system','user','assistant']
        assert m[0]['content']==SYSTEM_PROMPT and float(x.get('weight',1))==1
        p=tokenizer.apply_chat_template(m[:2],tokenize=False,add_generation_prompt=True,enable_thinking=False)
        a=tokenizer(p,add_special_tokens=False)['input_ids']
        b=tokenizer(m[2]['content'],add_special_tokens=False)['input_ids']+[tokenizer.eos_token_id]
        assert b[-1]==tokenizer.eos_token_id and len(b)>1 and len(a)>0
        rows.append((i,len(a),len(b),len(a)+len(b)))
        if (i+1)%5000==0:print(data,i+1)
    with open(f'runs/evidence/{data}-tokens.csv','w') as f:
        w=csv.writer(f);w.writerow(['index','masked','supervised_with_eos','total']);w.writerows(rows)
    lens=np.asarray(rows)[:,1:]
    info=dict(rows=len(rows),masked=stats(lens[:,0]),supervised=stats(lens[:,1]),length=stats(lens[:,2]),over=int((lens[:,2]>8192).sum()),kept=int((lens[:,2]<=8192).sum()))
    if data=='train':
        sm=LengthMatchedSampler(lens[:,2],8,4,42)
        order=[i for e in range(3) for i in sm.order(e)[:max(0,(2200-e*sm.updates_per_epoch())*32)]]
        info.update(updates_per_epoch=sm.updates_per_epoch(),scheduled_examples=len(order),unique=len(set(order)),scheduled_tokens=int(lens[order,2].sum()))
    print(data,info)
    return info
report={d:verify(d) for d in ['train','validation']}
Path('runs/evidence/data-report.json').write_text(json.dumps(report,indent=2))
assert report['train']['kept']==report['train']['rows']==35000 and report['validation']['rows']==191
