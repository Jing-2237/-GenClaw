"""Check a complete offline bundle and generate an attributed three-panel preview."""
from .experiment import CODE,OUT,sha,read
from .gallery import export
from playwright.sync_api import sync_playwright
import zipfile
def main():
    src=read(OUT/'inventory.json')
    a=read(OUT/'scores.json');b=read(OUT/'repeat.json')
    assert len(src)==10 and set(src)==set(a)==set(b)
    for k,r in src.items():
        for d,ext,l in [('maps','png','map'),('refs','jpg','reference'),('generated','png','generation')]:
            assert sha(OUT/d/(k+'.'+ext))==r[l]
        for q in [a,b]:
            assert len(q[k]['checks'])==3
            assert q[k]['correct']==int(all(c['correct'] for c in q[k]['checks']))
            assert all(c['reason'] for c in q[k]['checks'])
        assert [c['correct']for c in a[k]['checks']]==[c['correct']for c in b[k]['checks']]
    for i in range(3):print('check',i+1,sum(r['checks'][i]['correct'] for r in a.values()))
    pageurl=export().as_uri()
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(viewport={'width':1420,'height':970})
        errs=[]
        page.on('pageerror',lambda e:errs.append(str(e)))
        page.goto(pageurl)
        for k in src:
            page.evaluate('k=>location.hash=k',k)
            page.wait_for_function("k=>document.querySelector('#item .id').textContent.toLowerCase()===k",arg=k,timeout=4000)
            page.wait_for_function("()=>Array.from(document.querySelectorAll('#item img')).every(x=>x.naturalWidth>0)",timeout=4000)
            assert page.locator('#item img').count()==3
            assert page.locator('#item .check').count()==3
            if k in ('m05','m24','m08'):
                page.locator('#item').screenshot(path=str(OUT/(k+'-review.png')))
        for width in [345,390,1440]:
            page.set_viewport_size({'width':width,'height':950})
            assert page.evaluate('()=>document.documentElement.scrollWidth<=window.innerWidth+1')
        assert not errs,errs
        browser.close()
    target=OUT.with_suffix('.zip')
    with zipfile.ZipFile(target,'w') as archive:
        for p in OUT.rglob('*'):
            if p.is_file():archive.write(p,p.relative_to(OUT.parent),compress_type=zipfile.ZIP_STORED if p.suffix in ['.jpg','.png'] else zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        print(len(archive.namelist()),'files in verified zip.',target.stat().st_size,'bytes')
if __name__=='__main__':main()
