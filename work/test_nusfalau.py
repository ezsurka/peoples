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
                  groupTotal(selectedTile.r),selectedTile.outline.unit]""")
            print(width,v,flush=True)
            assert v==[id,t,n,total,id]
            assert f'{n:,}' in p.inner_text('#detail')

        unit='URO21_142239'
        larger='RO56_M4203032'
        sync()
        check(unit,1920,3043,3044)
        assert not p.locator('#plot [aria-label^="1956 "]').count()
        assert '3,943' in p.inner_text('#detail') and '3,044' in p.inner_text('#detail')
        assert ev("Object.fromEntries(pairs(selectedTile.r[4]))")=={'hu':2431,'ro':290,'jw':211,'ot':112}
        click('#members summary')
        assert p.locator('[data-village]').count()==2
        click('[data-notes="M4203032"]')
        assert all(t in p.inner_text('#modalContent') for t in ('2,487','2,488','82'))
        click('#dismiss')
        click('#members summary')
        bar(1910)
        check(unit,1910,3059,3059)
        bar(1930)
        check(unit,1930,3399,3399)
        bar(1920)
        check(unit,1920,3043,3044)
        if not mobile:
            click('#download')
            with p.expect_download() as save:
                click('#saveHistory')
            with open(save.value.path(),encoding='utf-8-sig') as f:
                rows=[r for r in csv.DictReader(f) if r['year']=='1920']
            assert len(rows)==4 and all(r['population']=='3043' and '3,044' in r['notes'] for r in rows)
            assert abs(sum(float(r['share_percent']) for r in rows)-100)<0.001
        click('[data-commune]')
        check(larger,1956,6250,6250)
        assert '4 villages' in p.inner_text('#detail')
        assert ev("""()=>{
            const list=mapped.filter(a=>a.outline.group);
            const ids=new Set(list.flatMap(a=>a.outline.group.units));
            return list.length===49&&ids.size===102&&!mapped.some(a=>ids.has(a.outline.unit))&&list.every(a=>{
                const hist=widerHistory(a.outline);
                const r=hist.profile[5].find(r=>r[0]===1956);
                return r===a.r&&hist.profile[5].length>2&&
                Object.values(a.outline.group.villages).reduce((n,[k,v])=>n+v,0)===a.r[3]
            })
        }""")
        bar(1920)
        check(larger,1920,4870,4871)
        assert ev("selectedTile.parts.length===4 && visibleTile.r[3]===3043")
        bar(1910)
        check(larger,1910,4933,4933)
        bar(2021)
        check(larger,2021,5681,5681)
        bar(1920)
        click('#smaller')
        check(unit,1920,3043,3044)
        click('#pies')
        assert ev("choose(selected,year)[3]===2487")
        assert '2,488' in p.inner_text('#detail')
        assert not p.locator('#plot [aria-label^="1956 "]').count()
        assert '3,190' in p.inner_text('#detail')
        assert ev("""()=>{const v=all.filter(a=>reportedTotals(a.r));
           return v.length===27&&v.every(a=>a.r[7]===groupTotal(a.r)&&a.outline?.unit)
        }""")
        click('#areas')
        check(unit,1920,3043,3044)
        assert not errors,errors
        print(width,'two village and four village histories verified',flush=True)
        p.close()
    browser.close()
