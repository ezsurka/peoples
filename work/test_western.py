"""Verify the six UK and Irish tables via the map, including a split and dates in one window."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from western import SERIES,year

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for width,height in [(1460,950),(390,844)]:
        mobile=width<500
        p=browser.new_page(viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+'#ireland-2011-historic',timeout=120000)
        p.wait_for_selector('#loading',state='hidden',timeout=120000)
        p.context.set_offline(True)
        ev=p.evaluate
        # Exercise the optional survey layer explicitly.
        ev("$('finer').click()")

        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding',timeout=30000)
            assert not errors,errors

        def click(s):
            (p.tap if mobile else p.click)(s,timeout=10000)
            sync()

        def jump(k):
            p.select_option('#jump',k)
            sync()

        def bar(t):
            click(f'#plot [aria-label^="{t} "]')

        def check(k,count,span=10):
            sync()
            t=year(k)
            co='IE' if k.startswith('ed') else 'GB'
            _,_,n,total=SERIES[k]
            regions=3395 if co=='IE' else 7142
            data=ev("""co=>{
              const a=mapped.filter(x=>x.outline?.co===co);
              return [grouped,windowSize,selectedTile?.r[0],selectedTile?.r[3],
                a.length,a.reduce((s,x)=>s+x.r[3],0),
                [...new Set(a.map(x=>x.r[0]))],[...new Set(a.map(x=>x.outline.year))]]
            }""",co)
            print(width,k,data,flush=True)
            assert data==[True,span,t,count,regions if ev('historicTiles') else n,total,[t],[t]],data
            first=t//span*span
            assert ev("periodTitle()")==f'{first}–{first+span}'
            assert f'{count:,}' in p.inner_text('#detail')

        check('ed11',4070)
        id1=ev('comparison.id')
        bar(2016);check('ed16',4463)
        bar(2011);check('ed11',4070)
        bar(2022);check('ed22',4864)
        assert id1==ev('comparison.id')
        if not mobile:
            click('#areas');check('ed22',4864)
            bar(2016);check('ed16',4463)
            bar(2011);check('ed11',4070)
            click('#pies')
            assert ev("mapStyle==='pie'&&choose(selected,year)[0]===2011")
            bar(2016)
            assert ev("windowSize===10&&grouped&&choose(selected,year)[3]===4463")
            click('#historic')
        jump('blarney-2022')
        check('ed22',5857)
        assert ev("selectedTile.outline.fineTiles.length===2&&selectedTile.parts.map(x=>x.r[3]).sort((a,b)=>a-b).join()==='673,5184'")
        bar(2016);check('ed16',5486)
        bar(2011);check('ed11',5233)
        jump('england-2021')
        check('ew21',8584)
        bar(2011);check('ew11',7375)
        bar(2001);check('ew01',7185)
        click('#period');click('#twenty');click('#period')
        check('ew01',7185,20)
        bar(2011);check('ew11',7375,20)
        click('#areas');check('ew11',7375,20)
        bar(2001);check('ew01',7185,20)
        click('#pies')
        for tag in ('ew11','ew01'):
            t=year(tag)
            bar(t)
            assert ev("()=>{let x=mapped.filter(a=>a.p.western==='GB');return [x.length,x.reduce((s,a)=>s+a.r[3],0),[...new Set(x.map(a=>a.r[0]))]]}")==[*SERIES[tag][2:],[t]]
        click('#period');click('#ten');click('#period')
        click('#areas');check('ew01',7185)
        bar(2011);check('ew11',7375)
        bar(2021);check('ew21',8584)
        jump('cardiff-2011')
        check('ew11',6068)
        assert 'Cardiff 001' in p.inner_text('#detail h2')
        assert ev("document.body.scrollWidth<=innerWidth+1")
        assert not errors,errors
        p.close()
    browser.close()
