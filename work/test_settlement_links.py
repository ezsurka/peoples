"""Verify census-specific settlement recovery, coverage and the original source counts."""
import csv
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for w,h in [(1460,950),(390,844)]:
        mobile=w<500
        p=browser.new_page(viewport=dict(width=w,height=h),is_mobile=mobile,has_touch=mobile,reduced_motion='reduce')
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url,timeout=140000)
        p.wait_for_selector('#loading',state='hidden',timeout=160000)
        ev=p.evaluate
        def sync():
            p.wait_for_function('!dirty&&!motion&&!sliding&&!drawId')
            assert not errors,errors
        def click(id):
            (p.tap if mobile else p.click)('#'+id)
            sync()
        def search(name):
            p.fill('#query',name)
            p.wait_for_selector('#result0')
            p.press('#query','Enter')
            sync()
        if p.is_visible('#dialog[open]'):click('dismiss')
        p.select_option('#jump','slovenia')
        sync()
        assert ev("year===1910&&windowSize===10&&grouped")
        search('Ljubljana')
        assert ev("choose(selected,year)[3]===46630")
        click('areas')
        assert ev("geometryID(selectedTile)==='A106006'&&selectedTile.r[3]===49032")
        click('historic')
        assert ev("""()=>{
          const si=mapped.filter(a=>geometryID(a).startsWith('USI21_'));
          const a=selectedTile;
          return si.length===174&&si.filter(q=>q.laterLinks).length===153&&
            si.reduce((n,q)=>n+(q.laterLinks?.size||0),0)===2155&&
            a.comparisonID==='USI21_061'&&a.r[3]===49484&&a.parts.length===9&&
            a.laterLinks.size===4&&a.fragment&&a.landShare>.29&&a.landShare<.30&&
            comparison.profile.areas.get(choose(comparison.profile,year)).r[3]===a.r[3]&&
            !tileByID.has('USI21_140')&&rejectedAreas.get('USI21_140').share<.2
        }""")
        assert 'Partial coverage' in p.inner_text('#detail')
        assert p.locator('#plot [aria-label^="1910 "][data-partial]').count()==1
        if not mobile:
            for kind in ('saveHistory','saveEntries'):
                click('download')
                with p.expect_download() as save:click(kind)
                with open(save.value.path(),encoding='utf-8-sig') as file:
                    rows=[r for r in csv.DictReader(file) if r['year']=='1910']
                assert rows and all(r['partial_tile_coverage']=='yes' for r in rows)
                if kind=='saveHistory':
                    assert all(r['population']=='49484' and r['entry_count']=='9' for r in rows)
                else:
                    parts={r['atlas_id']:int(r['population']) for r in rows}
                    assert len(parts)==9 and sum(parts.values())==49484 and parts['SI3196359']==46630
            click('layers')
            p.select_option('#austria','district')
            sync()
            assert ev("mapped.every(a=>a.r[0]!==1910||!a.laterLinks)")
            p.select_option('#austria','local')
            sync()
            click('layers')
        search('Maribor')
        assert ev("""selectedTile.r[3]===33521&&selectedTile.parts.length===18&&
          selectedTile.parts.some(q=>q.p[6]==='SI3195506'&&q.r[3]===27994)""")
        search('Idrija')
        assert ev("""selectedTile.comparisonID==='USI21_036'&&selectedTile.laterLinks.has(selected)&&
          selectedTile.parts.some(q=>q.p===selected&&q.r[0]===1910&&q.r[3]===6094)""")
        click('areas')
        assert ev("geometryID(selectedTile)==='A106008'")
        click('historic')
        assert ev("selectedTile.comparisonID==='USI21_036'")
        if not mobile:
            with (Path(__file__).resolve().parents[1]/'Historic-settlement-links.csv').open(encoding='utf-8-sig') as file:
                report=list(csv.DictReader(file))
            for year in (1910,1900):
                if year==1900:
                    p.press('#year','ArrowLeft')
                    sync()
                assert ev('year')==year
                expected={row['Historic tile ID']:[int(row[k]) for k in
                    ('Current population','Current entries','Entries linked through a later census')]
                    for row in report if int(row['Census year'])==year}
                actual=ev("""()=>Object.fromEntries(mapped.filter(a=>a.laterLinks).map(a=>{
                    if(!a.fragment||a.landShare<.2||a.r[0]!==year)throw Error(geometryID(a));
                    for(const [p,link] of a.laterLinks){
                        if(link.year<=year||!a.parts.some(q=>q.p===p&&!isDistrict(q.r)))throw Error(p[6]);
                    }
                    return [geometryID(a),[a.r[3],a.parts.length,a.laterLinks.size]]
                }))""")
                assert actual==expected,(year,len(actual),len(expected))
                print(year,len(actual),'partial historic tiles match the report',flush=True)
            click('updates')
            p.click('[data-map="slovenia-1910-historic"]')
            p.wait_for_function('historicTiles&&year===1910&&selectedTile?.comparisonID==="USI21_061"')
            sync()
            assert ev("selectedTile.r[3]===49484&&selectedTile.fragment")
        print(w,'Slovenia, local and district sources, combined coverage and retained city totals passed',flush=True)
        p.close()
    browser.close()
