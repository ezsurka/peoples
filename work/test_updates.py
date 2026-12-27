"""Check the feed, notification identity, web layout, provider link and permalinks."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from urllib.parse import parse_qs,urlsplit
from playwright.sync_api import sync_playwright
import updates

NS='{http://www.w3.org/2005/Atom}'
def entries(data):
    doc=ET.fromstring(data)
    assert doc.findtext(NS+'id')==updates.FEED
    assert doc.find(f"{NS}link[@rel='self']").get('href')==updates.FEED
    rows=doc.findall(NS+'entry')
    assert doc.findtext(NS+'updated')==rows[0].findtext(NS+'published')
    return {entry.findtext(NS+'id'):entry.findtext(NS+'title') for entry in rows}

def check_feed():
    log=updates.load()
    data=updates.feed(log)
    assert data==updates.feed(updates.load())
    items=entries(data)
    assert list(items)==[updates.url(item['at']) for item in log]
    assert all(items[updates.url(row['at'])]==row['title'] for row in log)
    patched=[{**log[0],'note':'New wording & a literal </script>'},*log[1:]]
    assert list(entries(updates.feed(patched)))==list(items)
    assert '</script>' not in updates.embedded(patched)
    newer={'at':'2099-12-01T04:05:06Z','title':'Example & <test>','note':'Test changes'}
    newitems=entries(updates.feed([newer,*log]))
    assert newitems.pop(updates.url(newer['at']))==newer['title'] and newitems==items
    for bad in [[],[log[0],*log],log[::-1],[{**newer,'title':'\0'}],[{**newer,'map':'missing'}]]:
        try:updates.feed(bad)
        except ValueError:pass
        else:raise AssertionError(bad)
    print('Stable feed, safe text, corrections, validation and one new notification OK',flush=True)

def check_page(url,screens=None):
    releases=updates.load()
    key=updates.url(releases[1]['at']).split('=')[-1]
    requests=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for w,h in [(1440,940),(390,844)]:
            p=browser.new_page(viewport={'width':w,'height':h},is_mobile=w<500,has_touch=w<500)
            p.set_default_timeout(12000)
            errors=[]
            p.on('pageerror',lambda e: errors.append(str(e)))
            offline=url.startswith('file:')
            if offline:p.context.set_offline(True)
            p.on('request',lambda r:requests.append(r.url) if 'feedrabbit' in r.url else None)
            p.goto(url+('?update='+key if w>500 else '#subscribe'),timeout=80000)
            ev=p.evaluate
            assert p.is_visible('#dialog'),errors
            p.wait_for_selector('#loading',state='hidden',timeout=80000)
            def click(s):
                (p.tap if w<500 else p.click)(s)
            def shot(stage):
                if screens:p.screenshot(path=f'{screens}/{stage}{w}.png')
            if w>500:
                assert ev("document.querySelector('.linked')?.dataset.release") == key
                click('#emailLog')
            assert p.inner_text('#modalHead h2')=='Email updates'
            provider=urlsplit(p.get_attribute('#provider','href'))
            assert (provider.scheme,provider.netloc,provider.path)==('https','feedrabbit.com','/subscriptions/new')
            assert parse_qs(provider.query)=={'url':[updates.FEED]}
            assert p.get_attribute('.atomLink','href')==updates.FEED
            assert ev("document.querySelector('link[rel=alternate]').href") == updates.FEED
            shot('subscribe')
            click('#openLog')
            assert p.locator('.release').count()==len(releases)
            assert p.locator('.releaseMeta span').count()==1
            assert p.locator('.releaseMeta a').first.get_attribute('href')==updates.url(releases[0]['at'])
            assert p.inner_text('#modalHead h2')=='Update log'
            assert ev("$('dialog').scrollWidth<=$('dialog').clientWidth+1")
            shot('updates')
            target=next(item['map'] for item in releases if 'map' in item)
            click('.releaseMap')
            p.wait_for_function("""target=>location.hash==='#'+target&&
                activeArea===featured[target.replace(/-areas$/,'')][1]&&
                mapStyle===(target.endsWith('-areas')?'area':'pie')&&!drawId&&!dirty&&!$('dialog').open""",arg=target)
            assert not errors,errors
            click('#subscribe');click('#dismiss')
            click('#updates');click('#emailLog');p.press('#provider','Escape')
            assert not p.is_visible('#dialog')
            shot('atlas')
            if w>500:
                if ev("mapStyle==='area'"):click('#pies')
                for width in [320,360,375,390,440,680,681,768,930,931,1024,1100,1190,1191,1280,1440,1680]:
                    p.set_viewport_size({'width':width,'height':890})
                    assert ev("""()=>{
                        const rects=[...document.querySelectorAll('header .brand, #searchBox, nav button')].map(e=>e.getBoundingClientRect());
                        return rects.every((r,i)=>r.width>24&&r.left>=0&&r.right<=innerWidth+1&&rects.slice(i+1).every(q=>q.left>=r.right||q.right<=r.left||q.bottom<=r.top||q.top>=r.bottom))&&
                               document.querySelector('h1').getBoundingClientRect().right<=$('archive').getBoundingClientRect().left&&$('query').clientWidth>=135
                    }"""),(width,ev("[$('query').clientWidth,document.querySelector('h1').getBoundingClientRect().right,$('archive').getBoundingClientRect().left]"))
            ev("location.hash='update-log'")
            p.wait_for_selector('#emailLog')
            click('#dismiss')
            assert not errors,errors
            print('Header, subscription, changelog, deep link and map link verified',w,flush=True)
            p.close()
        browser.close()
        assert not requests,requests

if __name__=='__main__':
    check_feed()
    dest=sys.argv[1] if len(sys.argv)>1 else '../index.html'
    check_page(dest if dest.startswith('https://') else Path(dest).resolve().as_uri(),
               sys.argv[2] if len(sys.argv)>2 else None)
