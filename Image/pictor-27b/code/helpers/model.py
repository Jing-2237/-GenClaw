import sys,json,hashlib,shutil,os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from huggingface_hub import model_info,snapshot_download

repo,rev,folder,cache=sys.argv[1:]
root=Path(folder)
root.mkdir(parents=True,exist_ok=True)
info=model_info(repo,revision=rev,files_metadata=True)
assert info.sha==rev
files={s.rfilename:s for s in info.siblings if s.rfilename.endswith(('.json','.jinja','.safetensors','.txt','.model','SHA256SUMS')) and '/' not in s.rfilename}
print(repo,rev,len(files),flush=True)
if cache:
    for name,entry in files.items():
        orig=Path(cache)/name
        meta=Path('.cache/huggingface/download')/(name+'.metadata')
        src=Path(cache)/meta
        if not (src.exists() and src.read_text().split()[0]==rev and orig.is_file() and orig.stat().st_size==entry.size):
            continue
        if not (root/name).exists():
            if name.endswith('.safetensors'):
                (root/name).symlink_to(orig.resolve())
            else:
                shutil.copyfile(orig,root/name)
        (root/meta).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,root/meta)
missing=[n for n in files if not (root/n).is_file()]
if missing:
    print('download',missing)
    snapshot_download(repo,revision=rev,local_dir=root,allow_patterns=missing,max_workers=4)
def check(name):
    p=root/name
    e=files[name]
    assert p.stat().st_size==e.size,name
    h=hashlib.sha256()
    if e.lfs:
        ref=e.lfs.sha256
    else:
        ref=e.blob_id
        h=hashlib.sha1(f'blob {e.size}\0'.encode())
    with p.open('rb') as r:
        for b in iter(lambda:r.read(4<<20),b''):
            h.update(b)
    assert h.hexdigest()==ref,name
    print('verified',name)
    return name,ref
with ThreadPoolExecutor(4) as pool:
    verified=dict(pool.map(check,sorted(files)))
weights={n:d for n,d in verified.items() if n.endswith('.safetensors')}
assert weights and set(json.loads((root/'model.safetensors.index.json').read_text())['weight_map'].values())==set(weights)
if 'SHA256SUMS' in files:
    assert {s.split()[1].removeprefix('./'):s.split()[0] for s in (root/'SHA256SUMS').read_text().splitlines() if s.strip()}==weights
else:
    (root/'SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n,h in weights.items()))
Path('runs/evidence',root.name+'.json').write_text(json.dumps(dict(repo=repo,revision=rev,files=verified,shared=cache),indent=2))
print('READY',repo)
