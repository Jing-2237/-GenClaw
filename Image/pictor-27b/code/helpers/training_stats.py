"""Reconstruct the exact sampler prefix at a verified checkpoint. Read-only for trainer output."""
import collections,csv,json,math,statistics,sys,time
from pathlib import Path
sys.path.insert(0,'train')
from sft_sampler import LengthMatchedSampler
from sft_checkpoint import verify_checkpoint
from fetch_sft_data import TRAIN_SHA256

d=Path('runs/sft-qwen3.8-27b')
out=Path('runs/evidence')
audit=out/'checkpoints'
audit.mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text())
def number(p):return int(p.parent.name.split('-')[1])
def verify(p):
    if (audit/p.parent.name).is_file():return
    receipt=verify_checkpoint(p.parent,TRAIN_SHA256['geneval-flux'],8)
    exp=dict(max_steps=2400,stop_step=2200,per_device_train_batch_size=1,gradient_accumulation_steps=4,
             learning_rate=.00014,max_len=8192,sampling='length-matched',seed=42,ranks=8,
             precision='bf16',lora_r=64,lora_alpha=32)
    assert all(receipt['recipe'][k]==v for k,v in exp.items())
    state=read(p.parent/'trainer_state.json')
    assert state['global_step']==number(p) and state['max_steps']==2400
    for log in state['log_history']:
        if 'loss' in log:
            assert all(math.isfinite(log[k]) and log[k]>0 for k in ('loss','grad_norm','learning_rate'))
    (audit/p.parent.name).write_text(p.read_text())
    print('verified',p.parent.name,flush=True)
def stats(n):
    state=read(d/f'checkpoint-{n}/trainer_state.json')
    examples=list(csv.DictReader(open(out/'train-tokens.csv')))
    assert len(examples)==35000
    lengths=[int(x['total']) for x in examples]
    supervised=[int(x['supervised_with_eos']) for x in examples]
    sm=LengthMatchedSampler(lengths,8,4,42)
    updates=[]
    for e in range(3):
        order=sm.order(e)
        assert len(set(order))==len(examples)
        updates.extend(order[i:i+32] for i in range(0,len(order),32))
    assert len(updates)==sm.updates_per_epoch()*3
    hist=[r for r in state['log_history'] if 'loss' in r]
    prev=0
    seen=collections.Counter()
    rows=[]
    for item in hist:
        i=item['step']
        ix=[k for u in updates[prev:i] for k in u]
        seen.update(ix)
        t=item.get('s_per_update')
        seconds=(i-prev)*t if t else None
        tokens=sum(lengths[k] for k in ix)
        labels=sum(supervised[k] for k in ix)
        rows.append(dict(step=i,examples=len(ix),tokens=tokens,supervised=labels,seconds=seconds,
                         tokens_per_s=tokens/seconds if seconds else None,
                         samples_per_s=len(ix)/seconds if seconds else None))
        prev=i
    assert prev==n
    timed=[x for x in rows if x['seconds']]
    seconds=sum(x['seconds'] for x in timed)
    total=dict(step=n,examples=sum(seen.values()),distinct=len(seen),tokens=sum(r['tokens'] for r in rows),
               supervised=sum(r['supervised'] for r in rows),timed_steps=n-rows[0]['step'],
               timed_seconds=seconds,samples_per_s=sum(x['examples'] for x in timed)/seconds,
               tokens_per_s=sum(x['tokens'] for x in timed)/seconds,loss=hist[-1]['loss'],
               loss_mean_last_50_steps=statistics.mean(h['loss'] for h in hist[-10:]))
    if n==2200:assert (total['examples'],total['distinct'],total['tokens'])==(70384,35000,345553100)
    (out/'throughput.json').write_text(json.dumps(total,indent=2))
    with (out/'throughput.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    print(total,flush=True)
last=None
while True:
    paths=sorted(d.glob('checkpoint-*/CHECKPOINT_COMPLETE.json'),key=number)
    for p in paths:verify(p)
    if paths and last!=number(paths[-1]):
        last=number(paths[-1]);stats(last)
    if '--watch' not in sys.argv or last==2200:break
    time.sleep(150)
