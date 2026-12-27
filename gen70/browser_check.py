"""Exercise all detail-page links in the local HTML, without a server."""
from .prepare import OUT, read, ARMS
from playwright.sync_api import sync_playwright

def check():
    url=(OUT/'index.html').as_uri()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(args=['--disable-gpu'])
        page=browser.new_page(viewport={'width':1420,'height':1100})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('requestfailed',lambda req:errors.append(req.url))
        page.goto(url,wait_until='load')
        for i,c in enumerate(read(OUT/'cases.json')):
            key=c['id']
            page.evaluate('(key)=>{window.location.hash=key}',key)
            page.wait_for_selector('article#'+key,timeout=4800)
            card=page.locator('article#'+key)
            assert card.locator('img').count()==6,key
            card.evaluate('e=>e.querySelectorAll("img").forEach(i=>i.loading="eager")')
            page.wait_for_function("k=>Array.from(document.getElementById(k).querySelectorAll('img')).every(i=>i.naturalWidth>0)",arg=key,timeout=9000)
            assert c['prompt'] in card.inner_text(), key
            if key in {'ge-044','ge-179','ge-277'}:
                card.scroll_into_view_if_needed()
                card.screenshot(path=str(OUT/(key+'.png')))
        page.goto(url+'#daily')
        page.wait_for_function("()=>document.getElementById('hit').innerText.includes('14')")
        for w in [390,1420]:
            page.set_viewport_size({'width':w,'height':920})
            assert page.evaluate('()=>document.documentElement.scrollWidth<=innerWidth+2')
        print('70 cases, daily filter, desktop and mobile. Page errors:',errors[:4])
        assert not [e for e in errors if not e.startswith('file:') or not (OUT/e.split('/GenClaw-70/')[-1]).is_file()]
        browser.close()
if __name__=='__main__':check()
