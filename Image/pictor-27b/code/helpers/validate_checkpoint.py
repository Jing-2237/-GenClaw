import sys,json,math
from pathlib import Path
from sft_checkpoint import verify_checkpoint
from fetch_sft_data import TRAIN_SHA256
root=Path(sys.argv[1])
n=int(sys.argv[2])
d=root/f'checkpoint-{n}'
r=verify_checkpoint(d,TRAIN_SHA256['geneval-flux'],8)
a=r['recipe']
for k,v in dict(max_steps=2400,gradient_accumulation_steps=4,per_device_train_batch_size=1,learning_rate=.00014,seed=42,max_len=8192,stop_step=n,sampling='length-matched',precision='bf16',lora_r=64,lora_alpha=32).items():
    assert a[k]==v,(k,a[k])
state=json.loads((d/'trainer_state.json').read_text())
assert state['global_step']==n and state['max_steps']==2400
logs=[i for i in state['log_history'] if 'loss' in i]
if n>=5:
    assert logs and logs[-1]['step']==n
    for item in logs:
        for k in ['loss','grad_norm','learning_rate']:
            assert math.isfinite(item[k]) and (item[k]>0 or (k=='learning_rate' and item[k]==0))
if n==5:
    prev=json.loads((root/'checkpoint-2/CHECKPOINT_COMPLETE.json').read_text())
    assert prev['files']['adapter_model.safetensors']['sha256']!=r['files']['adapter_model.safetensors']['sha256']
print('CHECKPOINT_VERIFIED',n,logs[-1:] or 'before first log')
