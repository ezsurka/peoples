"""Verify the Albania commune-to-county comparison in desktop and touch layouts."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page

target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()

with sync_playwright() as pw:
    for width,height in [(1360,920),(390,844)]:
        mobile = width<500
        p = atlas_page(pw, url, viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors = []
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#albania-2011-areas',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        ev = p.evaluate

        def sync():
            p.wait_for_function('ready&&!motion&&!drawId&&!dirty&&!sliding',timeout=45000)
            assert not errors,errors[:1]

        def click(s):
            (p.tap if mobile else p.click)(s,timeout=14000)
            sync()

        def verify(view,t,measure,total):
            sync()
            stats=ev("""()=>{
                const items=(mapStyle==='pie'?all:mapped).filter(a=>/^[+w]AL/.test(a.r[2]));
                const r=mapStyle==='pie'?choose(selected,year):selectedTile?.r;
                return [requestedStyle,items.length,items.reduce((a,x)=>a+x.r[3],0),
                        [...new Set(items.map(a=>a.r[1]))],r?.[3],r?.[0],
                        items.every(a=>a.outline?.source==='INSTAT'),document.body.scrollWidth<=innerWidth+1]
            }""")
            n=373 if t==2011 and view!='historic' else 12
            assert stats==[view,n,2800138 if t==2011 else 2402113,[measure],total,t,True,True],stats
            label={'N':'Ethnicity / nationality','L':'Mother tongue','U':'Language usually spoken at home'}[measure]
            detail=p.inner_text('#detail')
            assert f'{total:,}' in detail and label in detail,detail[:240]
            if view=='historic':
                assert ('local tiles · 2011 INSTAT' if t==2011 else 'Fixed 2023 INSTAT outline') in detail,detail[:280]
                assert ev("""comparison.outline===selectedTile.outline&&
                    comparison.profile[5].filter(r=>r[0]===2011||r[0]===2023).length===4""")
            if view=='area':
                assert ev('comparison.profile[5].length===2')
            if view!='pie':
                assert 'INSTAT' in p.inner_text('#lauCredit')
            print(width,view,t,measure,total,n,flush=True)

        verify('area',2011,'N',418495)
        assert ev("comparison.id==='UAL11_347'&&tileByID.get('UAL11_133').r[4][1]===245&&tileByID.get('UAL11_138').r[4][1]===317")
        click('#other')
        verify('area',2011,'L',418495)
        click('#pies')
        verify('pie',2011,'L',418495)
        click('#historic')
        verify('historic',2011,'L',749365)
        assert ev("comparison.id==='UAL23_11'")
        click('#plot [aria-label^="2023 "]')
        verify('historic',2023,'U',758513)
        assert ev("comparison.id==='UAL23_11'&&Object.fromEntries(pairs(selectedTile.r[4])).al===708392")
        click('#other')
        verify('historic',2023,'N',758513)
        click('#areas')
        verify('area',2023,'N',758513)
        click('#pies')
        verify('pie',2023,'N',758513)
        click('#plot [aria-label^="2011 "]')
        verify('historic',2011,'N',749365)
        click('#areas')
        verify('area',2011,'N',418495)
        p.select_option('#jump','himare-2011')
        verify('area',2011,'N',2822)
        click('#historic')
        verify('historic',2011,'N',175640)
        click('#plot [aria-label^="2023 "]')
        verify('historic',2023,'N',146681)
        assert ev("comparison.id==='UAL23_12'")
        p.context.close()
    print('Albania totals, sources, measures and fixed outlines verified')
