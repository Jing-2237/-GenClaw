"""Check actual delta on every LoRA target and bitwise MTP preservation."""
from contextlib import ExitStack
from pathlib import Path
import sys,json,torch
from safetensors import safe_open
from safetensors.torch import load_file
from grpo.t2i.rekey_merged import rename
from grpo.t2i.eval.merge_policy import MAX_RELATIVE_ERROR, bitwise_equal
ad,base,out=map(Path,sys.argv[1:])
read=lambda d,k:json.loads((d/k).read_text())
source=read(out,'SOURCE.json')
cfg=read(out,'config.json')
assert source['dtype']=='float16' and Path(source['checkpoint']).resolve()==ad.resolve()
assert cfg['architectures']==['Qwen3_5ForCausalLM'] and cfg['mtp_num_hidden_layers']
adapter=read(ad,'adapter_config.json')
assert (adapter['r'],adapter['lora_alpha'],adapter['lora_dropout'])==(64,32,0.05)
lora=load_file(ad/'adapter_model.safetensors')
def index(root):
    return {rename(k):(root/v,k) for k,v in read(root,'model.safetensors.index.json')['weight_map'].items()}
b,m=index(base),index(out)
assert set(f.name for f,_ in m.values())=={l.split()[1] for l in (out/'SHA256SUMS').read_text().splitlines()}
stats=dict(source=source,mtp=0,targets=0,changed=0,worst_relative_error=0.)
with ExitStack() as stack:
    handles={}
    def tensor(d,k):
        path,name=d[k]
        if path not in handles:
            handles[path]=stack.enter_context(safe_open(path,'pt'))
        return handles[path].get_tensor(name)
    for k in b:
        if k.startswith('mtp.'):
            assert bitwise_equal(tensor(b,k),tensor(m,k)),k
            stats['mtp']+=1
    for key,a in lora.items():
        if '.lora_A.' not in key:continue
        k=rename(key.removeprefix('base_model.model.').replace('.lora_A.','.'))
        w=tensor(b,k).half()
        got=tensor(m,k)
        assert got.dtype==torch.float16
        delta=(lora[key.replace('.lora_A.','.lora_B.')].float()@a.float())*.5
        rel=float((got.float()-(w.float()+delta).half().float()).norm()/delta.norm().clamp_min(1e-30))
        assert rel<=MAX_RELATIVE_ERROR,(k,rel)
        stats['targets']+=1
        stats['changed']+=int(not bitwise_equal(w,got))
        stats['worst_relative_error']=max(rel,stats['worst_relative_error'])
assert stats['mtp'] and stats['targets']==stats['changed']>0
print(stats)
Path('runs/evidence/my-sft.json').write_text(json.dumps(stats,indent=2))
