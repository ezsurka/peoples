"""Check the territorial minimum, exclusions and the historic namesake exception."""
from pathlib import Path
import csv
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()

with sync_playwright() as pw:
    for w,h in [(1460,950),(390,844)]:
        mobile=w<500
        p=atlas_page(pw, url, viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#belgrade-1880-historic',timeout=120000)
        p.wait_for_selector('#loading',state='hidden',timeout=120000)
        ev=p.evaluate
        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding',timeout=30000)
            assert not errors,errors

        def click(selector):
            (p.tap if mobile else p.click)(selector,timeout=10000)
            sync()

        sync()
        assert ev("""()=>{
          const rect=(l,r,b=0,t=10)=>[l,b,r,b,r,t,l,t,l,b];
          const shape=(...rings)=>({paths:[polygon(rings,'test')]});
          const ref=shape(rect(0,10));
          const ratio=(...cells)=>landIntersection(ref,cells);
          const almost=ratio(shape(rect(-10,1.99999)));
          const fifth=ratio(shape(rect(-10,1.5)),shape(rect(1,2)));
          return minimumLandShare===.2&&!meetsLandMinimum(almost)&&meetsLandMinimum(fifth)&&
            Math.abs(fifth-.2)<1e-10&&
            !meetsLandMinimum(ratio(shape(rect(0,1.5)),shape(rect(0,1.5))))&&
            meetsLandMinimum(ratio(shape(rect(0,2)),shape(rect(7,10))))&&
            !meetsLandMinimum(ratio(shape(rect(0,10),rect(.4,9.6,.4,9.6))))&&
            Math.abs(ratio(shape([0,0,10,10,0,10,0,0]),shape([10,0,0,10,10,10,10,0]))-.75)<1e-10
        }""")
        assert ev("""()=>{
          const id='URS21_belgrade',r=rejectedAreas.get(id);
          return year===1880&&historicTiles&&comparison.id===id&&!selectedTile&&
            !tileByID.has(id)&&Math.abs(r.share-.05440292)<1e-6&&
            tileByID.get('URS21_80292')?.parts.some(q=>q.p[6]==='M4802008')&&
            !r.parts.some(a=>a.p[6]==='M4802008')&&
            comparison.profile[5][0][0]===1900&&comparison.profile[5].every(r=>r[0]>=1900)&&
            [...comparison.profile.areas.values()].every(a=>meetsLandMinimum(a.landShare))&&
            mapped.every(a=>meetsLandMinimum(a.landShare)||a.namesakeCoverage&&a.landShare>0)
        }""")
        # Lietava's own survey cell lies outside the reference. Only
        # Lietavská Závadka overlaps, so even the exact name cannot pass.
        assert ev("""()=>{
          const id='USK21_517739',excluded=rejectedAreas.get(id);
          const town=excluded.parts.find(q=>q.p[0]==='Lietava');
          return town&&landShare(id,[town])===0&&excluded.share>0&&!tileByID.has(id)
        }""")
        assert '5.4%' in p.inner_text('#detail') and '20%' in p.inner_text('#detail')
        assert not p.locator('#plot [aria-label^="1880 "]').count()
        local=ev("""()=>{
          const p=byID.get('M4809003');
          censusCoverage({l:p.x-.001,r:p.x+.001,t:p.y-.001,b:p.y+.001});
          const result=visibleYears.slice();
          coverageKey='';refreshCoverage();
          return result
        }""")
        assert 1880 not in local and 1961 in local,local
        if not mobile:
            click('#download')
            with p.expect_download() as save:
                click('#saveHistory')
            with open(save.value.path(),encoding='utf-8-sig') as file:
                rows=list(csv.DictReader(file))
            assert min(int(r['year']) for r in rows)==1900
            assert all(float(r['historic_coverage_percent'])>=20 for r in rows)
            assert {r['fixed_area_id'] for r in rows}=={'URS21_belgrade'}
        click('#layers');p.select_option('#finer','survey');click('#layers')
        assert ev("historicBorders==='survey'&&!selectedTile&&Math.abs(rejectedAreas.get(comparison.id).share-.05440292)<1e-6")
        click('#layers');p.select_option('#finer','auto');click('#layers')
        click('#areas')
        assert ev("tileByID.get('M4809003').r[3]===1044&&tileByID.get('M4809001').r[3]===1440")
        click('#pies')
        assert ev("mapped.filter(a=>['M4809003','M4809001'].includes(a.p[6])).reduce((s,a)=>s+a.r[3],0)===2484")
        click('#historic')
        assert ev("!selectedTile&&comparison.id==='URS21_belgrade'")
        for year,total in [(1900,195886),(1910,245691),(1921,183217),(1961,908879),(2022,1640529)]:
            click(f'#plot [aria-label^="{year} "]')
            assert ev("[selectedTile.r[0],selectedTile.r[3],meetsLandMinimum(selectedTile.landShare),grouped,windowSize]")==[year,total,True,True,10]
            assert ev("""()=>{
              const a=selectedTile;
              return comparison.id==='URS21_belgrade'&&a.outline===comparison.outline&&
                a.drawnFrom.length>0&&a.drawnFrom.every(q=>q.outline.source===a.outline.source)&&
                (a.r[0]>1910||a.outline.source==='Serbia · reconstructed districts'&&
                  a.outline.year===(a.r[0]===1910?1902:1900))
            }""")
        print(w,'Belgrade coverage, original settlements and comparable years verified')
        p.select_option('#jump','banska-bystrica-1980')
        sync()
        def bystrica():
            assert ev("""()=>{
              const a=selectedTile,id='USK21_508438';
              const rows=[...comparison.profile.areas.values()].filter(q=>q.r[0]===1980);
              return historicTiles&&comparison.id===id&&tileByID.get(id)===a&&!rejectedAreas.has(id)&&
                a.namesakeCoverage&&Math.abs(a.landShare-.121768063)<1e-8&&
                a.r[0]===1980&&a.r[3]===66412&&new Map(pairs(a.r[4])).get('sk')===64111&&
                a.parts.length===1&&a.parts[0].p[6]==='M2205000'&&
                rows.length===1&&rows[0].namesakeCoverage&&rows[0].r[3]===66412
            }""")
            text=p.inner_text('#detail')
            assert '12.2%' in text and 'whole historic area' in text and 'No matching record' not in text,text
        bystrica()
        # The namesake qualifies the census total. No striped context is
        # shown in Tiles, so only the one reporting polygon supplies land.
        assert ev("""grouped&&windowSize===10&&selectedTile.drawnFrom.length===1&&
          selectedTile.outline.fineTiles.join()==='M2205000'&&
          selectedTile.outline.paths===selectedTile.drawnFrom[0].outline.paths""")
        assert 'Name match' in p.get_attribute('#plot [aria-label^="1980 "]','title')
        click('#plot [aria-label^="1970 "]')
        click('#plot [aria-label^="1980 "]')
        bystrica()
        if not mobile:
            click('#download')
            with p.expect_download() as save:
                click('#saveHistory')
            with open(save.value.path(),encoding='utf-8-sig') as file:
                rows=[r for r in csv.DictReader(file) if r['year']=='1980']
            assert sum(int(r['count']) for r in rows)==66412
            assert all(r['historic_coverage_percent']=='12.1768' and 'whole historic area' in r['notes'] for r in rows)
            click('#period');click('#twenty');click('#period')
            click('#plot [aria-label^="1980 "]')
            assert ev("grouped&&windowSize===20&&preferredYear===1980")
            bystrica()
            click('#period');click('#single');click('#period')
            click('#plot [aria-label^="1980 "]')
            assert ev("!grouped&&year===1980")
            bystrica()
        click('#layers');p.select_option('#finer','fixed');click('#layers')
        bystrica()
        assert ev("selectedTile.outline===fixedOutlines.get(comparison.id)")
        click('#areas')
        assert ev("""geometryID(selectedTile)==='M2205000'&&selectedTile.r[3]===66412&&
          !selectedTile.namesakeCoverage&&!gapTiles.some(a=>a.comparisonID==='USK21_508438')""")
        click('#pies')
        assert ev("choose(selected,year)[3]===66412&&!selectedTile")
        click('#historic')
        bystrica()
        print(w,'Banská Bystrica namesake, recorded counts and local view separation verified')
        p.context.close()
