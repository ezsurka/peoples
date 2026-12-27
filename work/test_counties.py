"""Verify the Hungarian regional series, both measures and the 1970 exceptions."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width,height in [(1420,900),(390,844)]:
        mobile = width<500
        p = browser.new_page(viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors = []
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+'#hungary-1960-areas',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        p.context.set_offline(True)
        ev = p.evaluate

        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding')

        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()

        def verify(t,m,total):
            results=ev("""()=>{
                const a=mapped.filter(x=>x.r[2].startsWith('ksh'));
                return [a.length,new Set(a.map(x=>x.outline)).size,
                    a.reduce((n,x)=>n+x.r[3],0),
                    a.filter(x=>x.outline.year===2010).length,
                    a.filter(x=>x.outline.unit==='UHU21_13578').length,
                    new Set(a.map(x=>x.r[1])).size,
                    a.every(x=>x.outline.source==='GISCO'&&!x.parts),
                    selectedTile?.p[0],selectedTile?.r[0],selectedTile?.r[1],mapStyle];
            }""")
            print(width, t, m, results, flush=True)
            assert results==[20,20,total,19,1,1,True,'Békés County',t,m,'area']
            assert '2010 GISCO outline' in p.inner_text('#detail')
            assert ev("source(selectedTile.r)[1].endsWith('06/04/data/tabhun/1/prnt01_9_0.html')")

        sync()
        verify(1960,'N',9961044)
        click('#other')
        verify(1960,'L',9961044)
        click('#plot [aria-label^="1970 "]')
        verify(1970,'L',10300996)
        assert not p.locator('#other').count()
        assert 'Croatian and Serbian' in p.inner_text('#detail')
        click('#record')
        assert '7,989' in p.inner_text('#modalContent') and '11,177' in p.inner_text('#modalContent')
        click('#dismiss')
        click('#layers')
        p.select_option('#basis','auto')
        click('#layers')
        for t,n in [(1980,10709463),(1990,10374823)]:
            click(f'#plot [aria-label^="{t} "]')
            verify(t,'N',n)
            click('#other')
            verify(t,'L',n)
            if t==1980:
                click("#other")
        click('#pies')
        assert ev("all.filter(a=>a.r[2].startsWith('ksh')).length===20")
        click('#areas')
        verify(1990,'L',10374823)
        if not mobile:
            click('#archive')
            for selector,index,value in [('12',5,'9,204,799'),('13',0,'9,316,074')]:
                p.select_option('#series',selector)
                click(f'[data-ri="{index}"]')
                assert value in p.inner_text('#modalContent')
                assert 'Hungarian Central Statistical Office' in p.inner_text('#modalContent')
                assert 'Hungarian' in p.inner_text('#rowStats')
            click('#dismiss')
        click('#period')
        click('#five')
        click('#period')
        p.select_option('#jump','hungary-1941')
        sync()
        click('#areas')
        for m,hu,page,n in [('N',135605,20,12),('L',135048,18,11)]:
            check = ev("""()=>{
                const r=choose(byID.get('M2400002'),year);
                const cities=mapped.filter(x=>x.r[2]==='h41');
                return [cities.length,new Set(cities.map(x=>x.outline)).size,
                    cities.every(a=>a.outline.year===1910 && a.outline.source==='GISta' && !a.parts),
                    visibleTile.p[0],r.slice(0,4),r[4][1],source(r)[1].split('#page=')[1]]
            }""")
            print(width,check,flush=True)
            assert check==[n,n,True,'Szeged',[1941,m,'h41',136752],hu,str(page)]
            if m=='N':
                assert ev("!selectedTile.parts && selectedTile.r[3]===136752")
                click('#historic')
                assert ev("selectedTile.parts.length===1 && selectedTile.partial===4")
                click('#members summary')
                click('[data-notes=\"M2400002\"]')
                assert 'provisional' in p.inner_text('#modalContent')
                click('#dismiss')
                click('#areas')
                click('#other')
        assert not errors, errors
        print(width,'county series, national totals, questions and published gaps verified',flush=True)
        p.close()
    browser.close()
