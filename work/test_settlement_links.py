"""Verify census-specific settlement recovery, coverage and the original source counts."""
import csv
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    for w,h in [(1460,950),(390,844)]:
        mobile=w<500
        p=atlas_page(pw, url, viewport=dict(width=w,height=h),is_mobile=mobile,has_touch=mobile,reduced_motion='reduce')
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        else:p.add_init_script("localStorage.setItem('peoples.showGuide','off')")
        p.goto(url,timeout=140000)
        p.wait_for_selector('#loading',state='hidden',timeout=160000)
        ev=p.evaluate
        def sync():
            wait_for_map(p, '!dirty&&!motion&&!sliding&&!drawId')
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
          return si.length===161&&si.filter(q=>q.laterLinks).length===140&&
            si.reduce((n,q)=>n+(q.laterLinks?.size||0),0)===2279&&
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
        assert ev("""selectedTile.r[3]===33922&&selectedTile.parts.length===19&&
          selectedTile.parts.some(q=>q.p[6]==='SI3195506'&&q.r[3]===27994)&&
          selectedTile.parts.some(q=>q.p[6]==='SI3200749'&&q.r[3]===401&&
            localSource(q.p,q.r,boundaryFor(q.p,q.r))==='A104012_SI_0')""")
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
                if year==1910:
                    # The extra reporting cells bring three more areas above
                    # 20%. These are their previously excluded contributions.
                    expected.update(UHR21_03689=[1648,2,2], UAT11_20802=[636,1,1],
                                    UAT11_20909=[381,1,1])
                    # Modern country portions of the old districts. For
                    # example, Koper no longer counts 44 Croatian and
                    # three Italian places on the far side of the border.
                    expected.update(
                        UCZ21_584975=[3402,1,1], UHR21_00426=[7934,9,9],
                        UHR21_00434=[8149,29,29], UHR21_00477=[2791,10,10],
                        UHR21_02232=[3492,11,11], UHR21_02461=[671,2,2],
                        UHR21_04685=[5475,4,4], USI21_007=[5548,25,25],
                        USI21_009=[13790,69,69], USI21_050=[25999,62,4],
                        USI21_055=[2549,8,8], USI21_070=[33922,19,15],
                        USI21_118=[1251,5,5], USI21_181=[1052,4,4],
                        USI21_195=[1508,5,5])
                    # Check the earlier component totals against the published
                    # crosswalk. Trebnje's six returns now clear the minimum
                    # together with its successors. Novo Mesto falls below it.
                    with (Path(__file__).parent/'research/map/comparison-links.csv').open() as links:
                        owners={r['unit_id']:r['historic_id'] for r in csv.DictReader(links)}
                    expected['USI21_130']=[593,6,6]
                    assert expected.pop('USI21_206')==[729,5,5]
                    combined={}
                    for unit,counts in expected.items():
                        key=owners.get(unit,unit)
                        combined[key]=[x+y for x,y in zip(combined.get(key,[0]*3),counts)]
                    expected=combined
                # Check the earlier census links against the original report,
                # independently of the additional containment-only matches.
                actual,extra=ev("""()=>{
                  const earlier={},extra=[];
                  for(const a of mapped.filter(a=>a.laterLinks)){
                    if(!a.fragment||a.landShare<.2||a.r[0]!==year)throw Error(geometryID(a));
                    for(const [p,link] of a.laterLinks){
                        if(link.year<=year||!a.parts.some(q=>q.p===p&&!isDistrict(q.r)))throw Error(p[6]);
                    }
                    const added=a.parts.filter(q=>a.laterLinks.get(q.p)?.byLocation);
                    for(const q of added){
                      const [cell,unit]=db.districtPlaces[q.p[6]][q.r[2]];
                      const local=localSource(q.p,q.r,boundaryFor(q.p,q.r));
                      if(cell!==(db.frontiers.divided[local]?.[0]||local)||commonID(unit)!==geometryID(a))throw Error(q.p[6]);
                      extra.push(q.p[6])
                    }
                    if(a.laterLinks.size>added.length)earlier[geometryID(a)]=[
                        a.r[3]-added.reduce((n,q)=>n+q.r[3],0),a.parts.length-added.length,a.laterLinks.size-added.length]
                  }
                  return [earlier,extra]
                }""")
                assert actual==expected,(year,len(actual),len(expected))
                assert len(extra)==len(set(extra))=={1900:7,1910:1728}[year]
                print(year,len(actual),'partial historic tiles match the report',flush=True)
            click('data')
            click('updates')
            p.click('[data-map="slovenia-1910-historic"]')
            p.wait_for_function('historicTiles&&year===1910&&selectedTile?.comparisonID==="USI21_061"')
            sync()
            assert ev("selectedTile.r[3]===49484&&selectedTile.fragment")
        print(w,'Slovenia, local and district sources, combined coverage and retained city totals passed',flush=True)
        p.context.close()
