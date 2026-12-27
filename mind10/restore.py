"""Restore the exact selected photo references in a fresh checkout, checking hashes."""
from .experiment import CODE, OUT, maps, sha, read
from urllib.request import Request, urlopen
import hashlib,shutil

def main():
    maps()
    for f in ['analysis.md','protocol.md','location.json','refs.json','prompts.json','inventory.json','scores.json','repeat.json','scores.csv','repeat.csv']:
        target=OUT/f
        if target.exists():
            if f.endswith('.json') and read(CODE/f)!=read(target):
                raise ValueError('Existing JSON differs: '+f)
            if f.endswith('.csv') and (CODE/f).read_text('utf-8-sig').rstrip()!=target.read_text('utf-8-sig').rstrip():
                raise ValueError('Existing file differs: '+f)
            continue
        shutil.copyfile(CODE/f,target)
    (OUT/'refs').mkdir(parents=True,exist_ok=True)
    for key,ref in read(CODE/'refs.json').items():
        path=OUT/'refs'/(key+'.jpg')
        if not path.exists():
            req=Request(ref['source_url'],headers={'User-Agent':'GenClawResearch/0.1 (https://github.com/Jing-2237/-GenClaw)'})
            raw=urlopen(req,timeout=45).read()
            if hashlib.sha256(raw).hexdigest()!=ref['sha256']:raise ValueError('Reference changed: '+key)
            path.write_bytes(raw)
        assert sha(path)==ref['sha256']
    print('Restored verified maps, photos, prompts and manifest. Local generated/ outputs are separately distributed.')
if __name__=='__main__':main()
