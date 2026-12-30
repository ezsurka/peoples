"""Check the feed, notification identity, web layout, provider link and permalinks."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from urllib.parse import parse_qs,urlsplit
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page
import updates
from datetime import datetime
import subprocess, tempfile

NS='{http://www.w3.org/2005/Atom}'
def entries(data):
    doc=ET.fromstring(data)
    assert doc.findtext(NS+'id')==updates.FEED
    assert doc.find(f"{NS}link[@rel='self']").get('href')==updates.FEED
    email='eduard.zsurka@gmail.com'
    assert doc.findtext(NS+'author/'+NS+'email')==email
    rows=doc.findall(NS+'entry')
    assert doc.findtext(NS+'updated')==rows[0].findtext(NS+'published')
    for row in rows:
        content=row.findtext(NS+'content')
        if '?digest=' in row.findtext(NS+'id'):
            assert row.findtext(NS+'author/'+NS+'email')==email
            assert content.count('mailto:')==1
            assert f'<a href="mailto:{email}">{email}</a>' in content
        else:
            assert email not in content
    return {entry.findtext(NS+'id'):entry.findtext(NS+'title') for entry in rows}

def check_feed():
    log=updates.load()
    data=updates.feed(log)
    assert data==updates.feed(updates.load())
    items=entries(data)
    legacy=[item for item in log if item['at']<=updates.LAST_INDIVIDUAL]
    assert all(items[updates.url(row['at'])]==row['title'] for row in legacy)
    patched=[{**log[0],'note':'New wording & a literal </script>'},*log[1:]]
    assert list(entries(updates.feed(patched)))==list(items)
    assert '</script>' not in updates.embedded(patched)
    # Budapest summer time. Two changes, then one immediately after midnight.
    newer={'at':'2099-07-01T04:05:06Z','title':'Example & <test>','note':'Test changes'}
    second={**newer,'title':'Second','at':'2099-07-01T21:59:59Z'}
    third={**newer,'title':'Third','at':'2099-07-01T22:00:00Z'}
    future=[third,second,newer,*legacy]
    def at(date):
        return updates.feed(future,datetime.fromisoformat(date+'+00:00'))
    dates=['2099-07-01T21:59:59','2099-07-01T22:00:00','2099-07-02T21:59:59',
           '2099-07-02T22:00:00','2099-07-10T00:00:00']
    feeds=[at(d) for d in dates]
    assert feeds[0]==updates.feed(legacy)
    assert feeds[1]==feeds[2] and feeds[3]==feeds[4]
    first=entries(feeds[1])
    assert first.pop(updates.SITE+'?digest=2099-07-01') and first==entries(feeds[0])
    content=ET.fromstring(feeds[1]).findtext(NS+'entry/'+NS+'content')
    assert all(x in content for x in ('Example &amp; &lt;test&gt;', 'Second',updates.url(second['at'])))
    assert 'Third' not in content and len(entries(feeds[3]))==len(first)+2
    # Compare real Node handler bytes on both sides of the time gate.
    with tempfile.TemporaryDirectory() as tmp:
        fn=Path(tmp)/'digest.mjs'
        fn.write_text(updates.function(future))
        for date,xml in zip(dates,feeds):
            code=f"""import digest from '{fn.as_uri()}';
Date.now=()=>Date.parse('{date}Z');
digest({{method:'GET'}},{{setHeader(){{}},end(xml){{process.stdout.write(xml)}}}});"""
            assert subprocess.check_output(['node','--input-type=module','-e',code])==xml
    for bad in [[],[log[0],*log],log[::-1],[{**newer,'title':'\0'}],[{**newer,'map':'missing'}]]:
        try:updates.feed(bad)
        except ValueError:pass
        else:raise AssertionError(bad)
    print('Stable feed, safe text, corrections, validation and one complete digest per active day OK',flush=True)

def check_page(url,screens=None):
    releases=updates.load()
    key=updates.url(releases[1]['at']).split('=')[-1]
    requests=[]
    with sync_playwright() as pw:
        for w,h in [(1440,940),(390,844)]:
            p=atlas_page(pw, url, viewport={'width':w,'height':h},is_mobile=w<500,has_touch=w<500)
            p.set_default_timeout(12000)
            errors=[]
            p.on('pageerror',lambda e: errors.append(str(e)))
            offline=url.startswith('file:')
            if offline:p.context.set_offline(True)
            p.on('request',lambda r:requests.append(r.url) if 'feedrabbit' in r.url else None)
            p.goto(url+('?update='+key if w>500 else '#subscribe'),timeout=80000)
            ev=p.evaluate
            assert p.is_visible('#dialog'),errors
            if offline:
                p.wait_for_selector('#loading',state='hidden',timeout=80000)
            else:
                assert ev("!atlasLoaded&&bytesLoaded===0")
            def click(s):
                (p.tap if w<500 else p.click)(s)
            def shot(stage):
                if screens:p.screenshot(path=f'{screens}/{stage}{w}.png')
            if w>500:
                assert ev("document.querySelector('.linked')?.dataset.release") == key
                click('#emailLog')
            assert p.inner_text('#modalHead h2')=='Email updates'
            assert 'daily digest' in p.inner_text('#modalContent') and 'midnight in Budapest' in p.inner_text('#modalContent')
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
            counter=p.locator('#emailLog + .releaseRunTime')
            assert counter.is_visible()
            snapshot=updates.runtime()
            hours=sum(snapshot['daily_ms'].values())/3600000
            assert counter.inner_text().strip()==f'Total run time: {hours:.1f}h (Astra 6.3 Max)'
            click('.releaseRunTime')
            assert p.is_visible('#runtimeBreakdown')
            assert p.get_attribute('#runtimeBreakdown time','datetime')==snapshot['through']
            assert p.locator('#runtimeBreakdown dd').all_inner_texts()==[
                f'{ms/3600000:.1f}h' for ms in reversed(snapshot['daily_ms'].values())]
            click('.releaseRunTime')
            assert not p.is_visible('#runtimeBreakdown')
            assert ev("$('dialog').scrollWidth<=$('dialog').clientWidth+1")
            shot('updates')
            target=next(item['map'] for item in releases if 'map' in item and not item['map'].startswith(('districts-', 'trentino-')))
            click('.releaseMap[data-map="'+target+'"]')
            p.wait_for_selector('#loading',state='hidden',timeout=160000)
            p.wait_for_function("""target=>location.hash==='#'+target&&
                activeArea===featured[target.replace(/-(areas|historic)$/,'')][1]&&
                mapStyle===(target.startsWith('regions-')||/-(areas|historic)$/.test(target)?'area':'pie')&&!drawId&&!dirty&&!$('dialog').open""",arg=target)
            assert not errors,errors
            click('#subscribe');click('#dismiss')
            assert ev("[...document.querySelectorAll('header nav button')].map(button=>button.id)")==[
                'archive','data','contact','download','subscribe']
            assert ev("getComputedStyle($('download')).borderTopWidth==='1px'&&getComputedStyle($('subscribe')).borderRadius==='7px'")
            click('#contact')
            assert p.is_visible('#contactPanel') and not p.is_visible('#dialog')
            assert p.get_attribute('#contact','aria-expanded')=='true'
            assert p.inner_text('#contactEmail')==updates.REPLY_EMAIL
            assert p.get_attribute('#contactEmail','href')=='mailto:'+updates.REPLY_EMAIL
            p.keyboard.press('Escape')
            assert not p.is_visible('#contactPanel') and ev("document.activeElement===$('contact')")
            click('#data')
            assert p.inner_text('#modalHead h2')=='Sources & methods'
            assert p.locator('#dataTabs button').all_inner_texts()==['Sources','Update log','Coverage']
            assert p.get_attribute('#sources','aria-selected')=='true'
            click('#updates')
            assert p.inner_text('#modalHead h2')=='Update log'
            click('#dismiss')
            click('#data')
            assert p.get_attribute('#sources','aria-selected')=='true'
            click('#updates');click('#emailLog');p.press('#provider','Escape')
            assert not p.is_visible('#dialog')
            shot('atlas')
            if w>500:
                day=updates.digest_day(releases[0]['at']).isoformat()
                ev("day=>updateLog(null,day)",day)
                assert p.locator('.release.linked').count()==sum(updates.digest_day(r['at']).isoformat()==day for r in releases)
                click('#dismiss')
            if w>500:
                if ev("mapStyle==='area'"):click('#pies')
                for width in [320,360,375,390,440,680,681,768,930,931,1024,1100,1190,1191,1280,1311,1440,1680]:
                    p.set_viewport_size({'width':width,'height':890})
                    assert ev("""()=>{
                        const rects=[...document.querySelectorAll('header .brand, #searchBox, nav button, #namePicker')].map(e=>e.getBoundingClientRect());
                        const lang=$('namePicker').getBoundingClientRect(),sub=$('subscribe').getBoundingClientRect();
                        return lang.left>=sub.right&&Math.abs(lang.top-sub.top)<2&&rects.every((r,i)=>r.width>24&&r.left>=0&&r.right<=innerWidth+1&&rects.slice(i+1).every(q=>q.left>=r.right||q.right<=r.left||q.bottom<=r.top||q.top>=r.bottom))&&
                               document.querySelector('h1').getBoundingClientRect().right<=$('archive').getBoundingClientRect().left&&$('query').clientWidth>=135
                    }"""),(width,ev("[$('query').clientWidth,document.querySelector('h1').getBoundingClientRect().right,$('archive').getBoundingClientRect().left]"))
            ev("location.hash='update-log'")
            p.wait_for_selector('#emailLog')
            click('#dismiss')
            assert not errors,errors
            print('Header, subscription, changelog, deep link and map link verified',w,flush=True)
            p.context.close()
        assert not requests,requests

if __name__=='__main__':
    check_feed()
    dest=sys.argv[1] if len(sys.argv)>1 else '../index.html'
    check_page(dest if dest.startswith(('http://','https://')) else Path(dest).resolve().as_uri(),
               sys.argv[2] if len(sys.argv)>2 else None)
