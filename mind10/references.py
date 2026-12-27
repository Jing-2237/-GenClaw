from pathlib import Path
import requests,json,hashlib,os,urllib.parse as url,concurrent.futures as cf
from bs4 import BeautifulSoup
from PIL import Image
import io
here=Path(__file__).resolve().parent
root=here.parents[1]/'mind10'
out=here.parents[2]/'outputs'/'MindBench-10'
root.mkdir(exist_ok=True,parents=True)
(out/'refs').mkdir(exist_ok=True,parents=True)
(out/'generated').mkdir(exist_ok=True,parents=True)
loc=json.loads((out/'location.json').read_text('utf-8-sig'))
hdr={'User-Agent':'GenClawResearch/0.1 (https://github.com/Jing-2237/-GenClaw; architecture study)'}
def fetch(uri):
    f=root/hashlib.sha256(uri.encode()).hexdigest()
    if f.exists():return f.read_bytes()
    r=requests.get(uri,timeout=20,headers=hdr)
    r.raise_for_status()
    f.write_bytes(r.content)
    return r.content
names=dict(zip(loc,['Stonehenge','Louvre_Pyramid','Brandenburg_Gate','Florø','Statue_of_Liberty','Canton_Tower','Great_Pyramid_of_Giza','Empire_State_Building','Tower_of_David','Old_Town_Square']))
def find(k):
    name=names[k]; uri='https://en.wikipedia.org/wiki/'+url.quote(name)
    soup=BeautifulSoup(fetch(uri),'html.parser')
    imgs=[]
    for tag in soup.select('img'):
        src=tag.get('src','')
        if '/commons/' not in src or not any(s in src.lower()for s in ['.jpg','.jpeg']):continue
        src='https:'+src if src.startswith('//') else src
        src=src.split('?')[0].replace('thumb.wikimedia.org','upload.wikimedia.org')
        if not src.startswith('https://upload.wikimedia.org/'):continue
        file=url.unquote(src.split('/')[-2 if '/thumb/' in src else -1])
        if not file.lower().endswith(('.jpg','.jpeg')) or file in [x['file']for x in imgs]:continue
        imgs.append(dict(file=file,src=src,origin=uri))
    (root/(k+'-candidates.json')).write_text(json.dumps(imgs,indent=2,ensure_ascii=False),encoding='utf8')
    return k,len(imgs)
if __name__=='__main__':
    with cf.ThreadPoolExecutor(5) as ex:
        for job in cf.as_completed([ex.submit(find,k) for k in loc]):
            try:print(job.result())
            except Exception as e:print(str(e)[:175])
