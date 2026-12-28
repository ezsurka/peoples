"""Nușfalău, Varga's 1920 footnotes and Romanian commune splits in 1956."""
from pathlib import Path
import csv
import sys
from playwright.sync_api import sync_playwright


target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width,height in [(1440,898),(390,844)]:
        mobile = width<500
        p = browser.new_page(viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors = []
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+'#nusfalau-1920-areas',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        p.context.set_offline(True)
        ev = p.evaluate

        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding')

        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()

        def bar(t):
            click(f'#plot [aria-label^="{t} "]')

        def check(id,t,n,total):
            v=ev("""()=>[comparison?.id,selectedTile?.r[0],selectedTile?.r[3],
                  groupTotal(selectedTile.r),geometryID(selectedTile)]""")
            print(width,v,flush=True)
            assert v==[id,t,n,total,id]
            assert f'{n:,}' in p.inner_text('#detail')

        unit='M4203032'
        larger='RO56_M4203032'
        sync()
        check(unit,1920,2487,2488)
        assert not p.locator('#plot [aria-label^="1956 "]').count()
        assert '2,488' in p.inner_text('#detail')
        click('#historic')
        check(larger,1920,4870,4871)
        click('#members summary')
        assert p.locator('[data-village]').count()==4
        click('[data-notes="M4203032"]')
        assert all(t in p.inner_text('#modalContent') for t in ('2,487','2,488','82'))
        click('#dismiss')
        click('#members summary')
        bar(1910)
        check(larger,1910,4933,4933)
        bar(1930)
        check(larger,1930,5319,5319)
        bar(1920)
        check(larger,1920,4870,4871)
        if not mobile:
            click('#download')
            with p.expect_download() as save:
                click('#saveHistory')
            with open(save.value.path(),encoding='utf-8-sig') as f:
                rows=[r for r in csv.DictReader(f) if r['year']=='1920']
            assert len(rows)==4 and all(r['population']=='4870' and '4,871' in r['notes'] for r in rows)
            assert abs(sum(float(r['share_percent']) for r in rows)-100)<0.001
        bar(1956)
        check(larger,1956,6250,6250)
        assert '4 villages' in p.inner_text('#detail')
        assert ev("""()=>{
            const list=mapped.filter(a=>a.outline.group);
            const ids=new Set(list.flatMap(a=>a.outline.components));
            const joined={'RO56_M5201003':2667,'RO56_M4401004':2244};
            return list.length===49&&ids.size===104&&!mapped.some(a=>ids.has(a.outline.unit))&&list.every(a=>{
                const hist=tileHistory(geometryID(a),a,true);
                const r=hist.profile[5].find(r=>r[0]===1956);
                const base=Object.values(a.outline.group.villages).reduce((n,[k,v])=>n+v,0);
                const other=joined[a.comparisonID]||0;
                return hist.profile[5].length>2&&r[3]===a.r[3]&&a.r[3]===base+other&&
                    (other?a.parts.length===2&&a.parts.some(v=>v.r[3]===other):r===a.r)
            })
        }""")
        bar(1920)
        check(larger,1920,4870,4871)
        assert ev("selectedTile.parts.length===4 && visibleTile.r[3]===4870")
        bar(1910)
        check(larger,1910,4933,4933)
        bar(2021)
        check(larger,2021,5681,5681)
        bar(1920)
        click('#areas')
        check(unit,1920,2487,2488)
        click('#pies')
        assert ev("choose(selected,year)[3]===2487")
        assert '2,488' in p.inner_text('#detail')
        assert not p.locator('#plot [aria-label^="1956 "]').count()
        assert not p.locator('#plot [aria-label^="2021 "]').count()
        assert ev("""()=>{const v=all.filter(a=>reportedTotals(a.r));
           return v.length===27&&v.every(a=>a.r[7]===groupTotal(a.r)&&a.outline?.unit)
        }""")
        click('#areas')
        check(unit,1920,2487,2488)
        assert not errors,errors
        print(width,'two village and four village histories verified',flush=True)
        p.close()
    browser.close()
