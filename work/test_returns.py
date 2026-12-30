"""Regression checks for cross-border corrections and census resolution."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width,height in [(1360,920),(390,844)]:
        mobile = width<500
        p = browser.new_page(viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors = []
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#osijek-1900-historic',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        ev = p.evaluate

        def sync():
            p.wait_for_function('ready&&!motion&&!drawId&&!dirty&&!sliding',timeout=45000)
            assert not errors,errors[:1]

        def click(s):
            (p.tap if mobile else p.click)(s,timeout=14000)
            sync()

        sync()
        assert ev("comparison.id==='UHR21_03123'&&selectedTile.r[3]===34070")
        assert '34,070' in p.inner_text('#detail')
        for region,t,pie,tile,historic in [
            ('osijek',1900,24930,24930,34070),('levice',1900,8488,8488,10130),
            ('esztergom',1920,17963,17963,18328),('campulung',1992,43552,44125,44125),
            ('senj',1921,3036,3036,13885),('bulgaria',2011,10500,10500,297271),
            ('bulgaria',2021,12937,12937,246038)]:
            if region!='osijek':
                p.select_option('#jump',f'{region}-{t}')
                sync()
            totals = []
            for view,want in [('pies',pie),('areas',tile),('historic',historic)]:
                click('#'+view)
                value = ev("mapStyle==='pie'?choose(selected,year)?.[3]:selectedTile?.r[3]")
                assert value==want,(width,region,view,value,want)
                assert f'{want:,}' in p.inner_text('#detail'),(width,region,view)
                totals.append(value)
                assert ev("document.body.scrollWidth<=innerWidth+1&&$('yearLabel').textContent===periodTitle()")
                if view!='pies':
                    assert ev("mapped.every(a=>a.outline)&&!hit.some(a=>!a.area)")
                if region=='senj' and view=='pies':
                    assert ev("boundaryFor(selected,choose(selected,1910,false))===comparisonOutline('H6610000')&&boundaryFor(selected,choose(selected,1910,false)).year===1910")
                if region=='senj' and view=='areas':
                    assert ev("geometryID(selectedTile)==='H6610000'")
                if region=='senj' and view=='historic':
                    assert ev("selectedTile.parts.length===4&&comparison.id==='UHR21_03875'")
                if region=='osijek' and view=='areas':
                    assert ev("source(selectedTile.r)[1].endsWith('#page=268')&&selectedTile.outline.year===1910")
                    assert ev("tileByID.has('C00H6804001')&&!tileByID.has('H6804001')&&!tileByID.has('H6804010')")
                    assert ev("Object.fromEntries(pairs(selectedTile.r[4])).sc===9511")
                if region=='osijek' and view=='historic':
                    assert ev("tileByID.has('UHR21_02313')&&!db.fixed.owners.C00H7003003")
                    assert ev("comparison.profile[5].find(r=>r[0]===1910)[3]===40382")
                if region=='bulgaria':
                    entries = ev("""()=>{
                        const rows=(mapStyle==='pie'?all:mapped).filter(a=>/^(?:[+]BG|wBG)/.test(a.r[2]));
                        return [rows.length,rows.reduce((n,a)=>n+a.r[3],0)]
                    }""")
                    expected = ([5114,7364475] if view=='pies' else [4594,7364475] if view=='areas' else [16,7364570]) if t==2011 else [16 if view=='historic' else 265,6519789]
                    assert entries==expected,(view,t,entries,expected)
            print(width,region,t,totals,flush=True)
        assert ev("comparison.id==='DBG26_4'")
        def municipality(uid):
            return ev("""id=>{
              const tile=tileByID.get(commonID(fixedID(id)));
              return tile.parts.filter(q=>tile.origins.get(q.p)===id).reduce((n,q)=>n+q.r[3],0)
            }""",uid)
        assert municipality('UBG21_PVN39')==12937
        click('#plot [aria-label^="2011 "]')
        assert ev("comparison.id==='DBG26_4'&&comparison.outline===selectedTile.outline&&selectedTile.r[3]===297271")
        assert municipality('UBG21_PVN39')==13803
        assert municipality('UBG21_SFO25')==12793
        click('#plot [aria-label^="2021 "]')
        assert municipality('UBG21_SFO25')==11062
        assert ev("!tileByID.has('UBG21_PAZ39')&&commonID(fixedID('UBG21_PAZ39'))==='DBG26_9'")
        click('#plot [aria-label^="1926 "]')
        assert ev("selectedTile.r[2]==='xBG1926L'&&comparison.id==='DBG26_4'")
        assert not errors,errors
        p.close()
    browser.close()
    print('Restored returns and fixed census comparisons verified')
