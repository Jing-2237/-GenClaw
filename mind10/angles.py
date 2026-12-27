from .gather import *
def add(k,title,query):
    md=hashlib.md5(title.encode()).hexdigest()
    img='https://upload.wikimedia.org/wikipedia/commons/thumb/'+md[0]+'/'+md[:2]+'/'+url.quote(title)+'/960px-'+url.quote(title)
    file=root/(k+'-candidates.json')
    x=json.loads(file.read_text('utf8'))
    if title in [s['file']for s in x]:idx=next(i for i,s in enumerate(x) if s['file']==title)
    else:
        idx=len(x)
        x.append(dict(file=title,src=img,origin='https://commons.wikimedia.org/wiki/Special:MediaSearch?type=image&search='+url.quote(query)))
        file.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
    print(candidate(k,idx))
if __name__=='__main__':
    with cf.ThreadPoolExecutor(3) as ex:
        for f in cf.as_completed([ex.submit(add,k,t,q)for k,t,q in [
            ('m17','Kinn_med_skoddehatt.jpg','Florø coast islands Norway'),
            ('m18','Liberty-from-behind-2024.jpg','"Statue of Liberty" "from behind"'),
            ('m15','Berlin_Brandenburger_Tor_BW_1.jpg','"Brandenburger Tor" "Westseite"')]]):
            try:f.result()
            except Exception as e:print(str(e)[:120])
