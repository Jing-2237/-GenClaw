"""Generate a side copy of the author's stub for transformers 5.17.0."""
from pathlib import Path
import difflib
src=Path('bench/dpg_stub/sitecustomize.py')
s=src.read_text()
assert s.count("property(lambda self: [])")==1
new=s.replace("property(lambda self: [])","{}  # default mapping, assignable by transformers v5")
d=Path('runs/dpg/compat')
d.mkdir(parents=True,exist_ok=True)
new+="""
# This evaluator does not mask attention heads. Do not accept any other case.
if not hasattr(transformers.PreTrainedModel, "get_head_mask"):
    def get_head_mask(self, head_mask, num_hidden_layers, is_attention_chunked=False):
        if head_mask is not None:
            raise ValueError("DPG compatibility covers only unmasked attention")
        return [None] * num_hidden_layers
    transformers.PreTrainedModel.get_head_mask = get_head_mask

if not hasattr(transformers.PreTrainedModel, "invert_attention_mask"):
    import torch
    def invert_attention_mask(self, encoder_attention_mask):
        mask = encoder_attention_mask
        if mask.ndim == 2:
            mask = mask[:, None, None, :]
        elif mask.ndim == 3:
            mask = mask[:, None, :, :]
        else:
            raise ValueError(mask.shape)
        return (1.0 - mask.to(dtype=self.dtype)) * torch.finfo(self.dtype).min
    transformers.PreTrainedModel.invert_attention_mask = invert_attention_mask
"""
(d/src.name).write_text(new)
Path('runs/evidence/dpg-compat.diff').write_text(''.join(difflib.unified_diff(s.splitlines(True),new.splitlines(True),str(src),str(d/src.name))))
