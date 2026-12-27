from .references import *
import re
picks={'m05':[0,18],'m08':[0,1],'m15':[4,23,0],'m17':[1,0],'m18':[0,25],'m24':[0,6,8],'m27':[0,28],'m38':[0,1,2],'m46':[0,8,12],'m49':[1,3,0]}
def candidate(k,n):
    orig=json.loads((root/(k+'-candidates.json')).read_text('utf8'))[n]
    file=orig['file']
    webpage='https://commons.wikimedia.org/wiki/File:'+url.quote(file,safe="(),'!_-:.")
    soup=BeautifulSoup(fetch(webpage),'html.parser')
    aut=soup.select_one('#fileinfotpl_aut + td') or soup.select_one('.fileinfotpl-type-information .creator')
    licenses=soup.select('.licensetpl')
    credit=aut.get_text(' ',strip=True) if aut else ''
    for noise in ['\n','\t','\xa0']:credit=credit.replace(noise,' ')
    ls=[]
    for l in licenses:
        abbr=l.select_one('.licensetpl_short')
        link=l.select_one('.licensetpl_link')
        if abbr:
            ls.append((abbr.get_text(' ',strip=True),link.get_text(' ',strip=True) if link else 'https://commons.wikimedia.org/wiki/Commons:Licensing'))
    if not ls:
        for link in soup.select('a[href*="creativecommons.org/"]'):
            u=link['href']
            if 'licenses/' in u or 'publicdomain/' in u:
                ls.append((u.split('org/')[-1],u))
    available=sorted(ls,key=lambda a:'cc' not in a[0].lower())
    license,link=available[0] if available else ('unknown','')
    tag=soup.select_one('#file a')
    src=orig['src']
    targets=[re.sub(r'/[0-9]+px-',f'/{size}px-',src) for size in [960,1280,800,640,500]]
    if tag:targets.append(url.urljoin(webpage,tag['href']))
    targets.append(src)
    for uri in dict.fromkeys(targets):
        try:
            data=fetch(uri)
            img=Image.open(io.BytesIO(data))
            if img.format!='JPEG' or img.width<270 or img.width*img.height>24000000:continue
            img.verify()
        except Exception:continue
        key=k+'-'+str(n)
        record={'title':file.replace('_',' '),'url':webpage,'credit':credit,'license':license,'license_url':link,'source_url':uri,'size':img.size,'origin':orig['origin'],'alternatives':ls}
        (root/(key+'.jpg')).write_bytes(data)
        (root/(key+'.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
        return key,credit[:32],license,img.size
    return k,n,'no photo'
if __name__=='__main__':
    with cf.ThreadPoolExecutor(6) as ex:
        for f in cf.as_completed([ex.submit(candidate,k,n)for k in picks for n in picks[k]]):
            try:print(f.result(),flush=True)
            except Exception as e:print('err',str(e)[:142],flush=True)
