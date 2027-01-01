"""Open Historic Tiles from Coverage and verify the actual census behind each edge."""
import csv
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map


def check(pw, url, mobile):
    page = atlas_page(pw, url, viewport=dict(width=390 if mobile else 1440, height=920),
                      is_mobile=mobile, has_touch=mobile, reduced_motion='reduce')
    page.set_default_timeout(120000)
    if url.startswith('file:'):
        page.context.set_offline(True)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    ev = page.evaluate

    def settle():
        wait_for_map(page, "ready && $('loading').hidden && !motion && !drawId && !dirty && !timeTween && !sliding")
        assert not errors, errors

    def change(control):
        page.click(control)
        settle()

    def borders(value):
        change('#layers')
        page.select_option('#finer', value)
        settle()
        change('#layers')

    def visit(hash_id):
        page.goto(url+'#'+hash_id)
        page.wait_for_function('key=>location.hash==="#"+key && selectedTile && historicTiles && '
                               'windowSize===+key.split("-")[3] && firstYear(year)===+key.split("-")[2]', arg=hash_id)
        settle()

    width, start = (20, 1900) if mobile else (10, 1910)
    if url.startswith('file:') and mobile:
        page.goto(url)
        settle()
        page.click('#data')
        page.click('#coverageTab')
    else:
        page.goto(url+'#coverage')
    page.wait_for_selector('#coverageDetail')
    page.click(f'[data-width="{width}"]')
    page.select_option('#coverageScope', 'historic')
    page.click(f'#coverageScroll [data-code="SK"] [data-start="{start}"]')
    page.click(f'#coverageDetail [data-map="local-SK-{start}-{width}-historic"]')
    page.wait_for_function("ready && comparison?.id==='USK21_bratislava'")
    settle()
    assert ev("""()=>{
      const sk=mapped.filter(a=>mapTerritory(a)==='SK'),a=selectedTile;
      return historicBorders==='auto'&&$('finer').value==='auto'&&
        sk.length===2780&&sk.every(t=>t.edition===1910&&t.outline.source==='GISta')&&
        sk.filter(t=>t.outline.fineTiles?.length>1).length===462&&
        sk.flatMap(t=>t.drawnFrom).length===3528&&
        a.r[3]===104896&&a.edition===1910&&a.outline.fineTiles.length===16&&
        a.outline.fineTiles.every(k=>a.parts.some(q=>q.p[6]===k))&&
        a.outline===comparison.outline&&areaHits.some(h=>h.a===a)
    }""")
    assert '16 local tiles' in page.inner_text('#detail')
    assert ev("document.documentElement.scrollWidth<=innerWidth+1")
    if not mobile:
        change('#download')
        with page.expect_download() as save:
            change('#saveHistory')
        with save.value.path().open(encoding='utf-8-sig') as file:
            rows = list(csv.DictReader(file))
        assert {r['fixed_area_id'] for r in rows} == {'USK21_bratislava'}
        assert {r['boundary_edition'] for r in rows if r['year']=='1910'} == {'1910'}
        assert {len(r['boundary_tiles'].split()) for r in rows if r['year']=='1910'} == {16}
        assert {r['boundary_edition'] for r in rows if r['year']=='1970'} == {'1970'}
        assert {len(r['boundary_tiles'].split()) for r in rows if r['year']=='1970'} == {16}
    borders('fixed')
    assert ev("selectedTile.outline===fixedOutlines.get(comparison.id)&&selectedTile.r[3]===104896")
    borders('auto')
    assert ev("selectedTile.edition===1910&&comparison.outline.fineTiles.length===16")
    change('#plot [aria-label^="1970 "]')
    assert ev("""comparison.id==='USK21_bratislava'&&selectedTile.r[3]===305932&&
        selectedTile.edition===1970&&selectedTile.outline.fineTiles.length===16&&
        tileByID.get('USK21_508438').outline.fineTiles.length===16""")
    change('#plot [aria-label^="1910 "]')
    assert ev("selectedTile.edition===1910&&comparison.outline.fineTiles.length===16")
    visit('local-SK-1980-20-historic')
    assert ev("""()=>{
      const sk=mapped.filter(a=>mapTerritory(a)==='SK');
      const older=sk.filter(a=>a.r[0]===1980);
      const series=sk.filter(a=>a.r[2].startsWith('tksk'));
      return older.length===11&&series.some(a=>a.r[0]===1991)&&series.every(a=>
        a.outline.pointOnly||a.edition===1980&&a.outline.source==='GISta'&&a.outline.year===1910)
    }""")
    visit('local-SK-2000-10-historic')
    change('#layers')
    page.select_option('#basis', 'lang')
    settle()
    change('#layers')
    assert ev("""()=>{
      const sk=mapped.filter(a=>a.r[0]===2001&&a.r[2].startsWith('tksk'));
      return sk.length>2700&&sk.every(a=>a.outline.pointOnly||
        a.outline.source==='GISta'&&a.outline.year===1910)&&
        tileByID.get('USK21_bratislava').outline.fineTiles.join()==='M1900001'
    }""")
    change('#areas')
    assert ev("""tileByID.has('M1900001')&&!gapTiles.some(t=>t.comparisonID==='USK21_bratislava')""")
    change('#historic')
    change('#layers')
    page.select_option('#basis', 'auto')
    settle()
    change('#layers')
    page.goto(url+'#gepiu-1910-historic')
    page.wait_for_function("comparison?.id==='RO56_M3705003'&&selectedTile?.r[0]===1910")
    settle()
    # A village using a borrowed polygon in a later census used to put
    # Nojorid and Girișu de Criș on the modern grid even in 1910.
    assert ev("""()=>{
      const ro=mapped.filter(a=>mapTerritory(a)==='RO'&&a.r[0]===1910);
      const c=selectedTile,n=tileByID.get('URO21_30149'),g=tileByID.get('RO56_M3709021');
      function edges(shape){
        const keys=new Set();
        for(const p of shape.paths)for(const r of p.rings){
          let a=r.at(-2)+','+r.at(-1);
          for(let i=0;i<r.length;i+=2){
            const b=r[i]+','+r[i+1];
            if(a!==b)keys.add(a<b?a+'|'+b:b+'|'+a);
            a=b
          }
        }
        return keys
      }
      const next=edges(n.outline);
      return ro.length===1119&&ro.every(a=>a.edition===1910&&
        a.outline.source==='GISta'&&a.outline.year===1910)&&
        c.r[3]===9952&&n.r[3]===5042&&g.r[3]===6728&&
        c.drawnFrom.length===8&&n.drawnFrom.length===6&&
        [c,n,g].map(a=>a.outline.fineTiles.length).join()==='8,6,4'&&
        landIntersection(c.outline,[n.outline,g.outline])<1e-10&&
        [...edges(c.outline)].filter(edge=>next.has(edge)).length>=5
    }""")
    borders('fixed')
    assert ev("selectedTile.outline===fixedOutlines.get(comparison.id)&&selectedTile.r[3]===9952")
    borders('auto')
    assert ev("""selectedTile.outline.fineTiles.length===8&&
        tileByID.get('URO21_30149').outline.fineTiles.length===6""")
    visit('local-RO-1940-10-historic')
    assert ev("tileByID.get('URO21_27560').edition===1941")
    # Blaj has eight parcels in the reference union. One of them is
    # absent in this window. Check the actual land across a view switch.
    assert ev("""()=>{
      const a=tileByID.get('URO21_1348');
      window.blaj={outline:a.outline,ids:a.drawnFrom.map(geometryID)};
      return a.r[3]===6641&&blaj.ids.length===7&&!blaj.ids.includes('M4902008')
    }""")
    change('#areas')
    assert ev("""()=>{
      const parts=blaj.ids.map(k=>tileByID.get(k).outline);
      return !tileByID.has('M4902008')&&!gapTiles.some(t=>t.context.includes('M4902008'))&&
        landIntersection(blaj.outline,parts,y=>y)>.99999999&&
        parts.every(g=>landIntersection(g,[blaj.outline],y=>y)>.99999999)
    }""")
    change('#historic')
    # Reproduce the chart click that used to put 48 towns on a 2021 grid.
    page.goto(url+'#oradea-1977-historic')
    page.wait_for_function("comparison?.id==='URO21_26564'&&selectedTile?.r[0]===1977")
    settle()
    change('#plot [aria-label^="1948 "]')
    assert ev("""()=>{
      const ro=mapped.filter(a=>mapTerritory(a)==='RO'&&!a.outline.pointOnly);
      const city=selectedTile,neighbors=ro.filter(a=>a!==city&&a.outline.paths.some(f=>
        city.outline.paths.some(q=>q.a<f.c&&q.c>f.a&&q.b<f.d&&q.d>f.b)));
      const cells=ro.flatMap(a=>a.outline.localCells);
      window.oradea=city.outline;
      return city.r[0]===1948&&city.r[3]===82282&&
        city.drawnFrom.length===2&&city.drawnFrom.some(t=>t.context?.length===2)&&
        city.outline.fineTiles.join()==='M3700001,M3709005,M3709043'&&
        ro.filter(a=>a.r[0]===1948).length===48&&ro.filter(a=>a.r[0]===1941).length===1060&&
        ro.every(a=>a.edition===1941&&a.outline.source==='GISta'&&a.outline.year===1910)&&
        cells.length===new Set(cells).size&&neighbors.length>=7&&
        neighbors.every(a=>landIntersection(city.outline,[a.outline],y=>y)<1e-10)
    }""")
    change('#areas')
    assert ev("""()=>{
      const solid=tileByID.get('M3700001'),stripe=gapTiles.find(t=>t.comparisonID==='URO21_26564');
      const parts=[solid.outline,stripe.outline];
      return stripe.context.slice().sort().join()==='M3709005,M3709043'&&
        landIntersection(oradea,parts,y=>y)>.99999999&&
        parts.every(g=>landIntersection(g,[oradea],y=>y)>.99999999)&&
        mapped.filter(a=>mapTerritory(a)==='RO').every(a=>a.outline.source==='GISta'&&a.outline.year===1910)
    }""")
    change('#historic')
    # The sparse town list on its own cannot support the village grid.
    # Activating a single year must leave Oradea's statistics untouched.
    change('#period')
    change('#single')
    assert ev("""()=>!grouped&&year===1948&&selectedTile.r[3]===82282&&
      mapped.filter(a=>mapTerritory(a)==='RO').length===48&&
      mapped.every(a=>mapTerritory(a)!=='RO'||a.outline.source==='GISCO'&&a.outline.year===2021)""")
    for country, start, series in [('RO', 1940, 'v'), ('RS', 1920, 'tkva'), ('SK', 1980, 'tksk')]:
        visit(f'local-{country}-{start}-20-historic')
        for control in (None, '#areas'):
            if control:
                change(control)
            assert ev("""([country,prefix])=>{
              const rows=mapped.filter(a=>mapTerritory(a)===country&&a.r[2].startsWith(prefix));
              return new Set(rows.map(a=>a.r[0])).size>=2&&rows.every(a=>
                a.outline.pointOnly||a.outline.source==='GISta'&&a.outline.year===1910)
            }""", [country, series]), (country, control)
            if country=='RO':
                assert ev("""()=>{
                  const a=tileByID.get('URO21_40303');
                  return a?.outline.pointOnly&&geometryDetails(a.outline,a.r).includes('marker')
                }""")
        change('#historic')
    # A coarser choice can make additional, already imported returns
    # drawable. Reconcile identities and totals against the full roster.
    page.goto(url+'#local-HR-1953-1-areas')
    page.wait_for_function("!grouped&&year===1953&&requestedStyle==='area'")
    settle()
    assert ev("""()=>{
      const tiles=mapped.filter(a=>a.r[2]==='+HR1953N');
      const rows=tiles.flatMap(a=>a.parts||[a]);
      return tiles.length===444&&tiles.every(a=>a.outline.source==='GISCO')&&
        rows.length===654&&new Set(rows.map(a=>a.p[6])).size===654&&
        rows.reduce((n,a)=>n+a.r[3],0)===3616904
    }""")
    visit('local-RO-2010-10-historic')
    assert ev("""()=>{
      const valea=tileByID.get('URO21_65099'),agas=tileByID.get('URO21_21007');
      return valea.r[0]===2011&&valea.outline.fineTiles.join()==='M5404018'&&
        agas.r[0]===2011&&agas.outline===fixedOutlines.get('URO21_21007')&&
        tileByID.get('URO21_83375').outline.fineTiles.includes('M5201002')
    }""")
    visit('local-BG-2010-10-historic')
    assert ev("""()=>{
      const districts=mapped.filter(a=>mapTerritory(a)==='BG');
      const ids=districts.flatMap(a=>a.outline.fineTiles);
      window.bulgarianTiles=ids.sort().join();
      return districts.length===16&&districts.every(a=>a.edition===2011&&a.outline.common)&&
        ids.length===4594&&new Set(ids).size===ids.length
    }""")
    change('#areas')
    assert ev("""mapped.filter(a=>mapTerritory(a)==='BG').map(geometryID).sort().join()===bulgarianTiles""")
    # The automatic 1926 local layer only shows city returns. Switching
    # to language exposes the matching district polygons for the same
    # historic returns. A marker must never take a whole city by default.
    page.goto(url+'#local-BG-1926-1-historic')
    page.wait_for_function("!grouped&&year===1926&&historicTiles")
    settle()
    assert ev("""()=>{
      const districts=mapped.filter(a=>mapTerritory(a)==='BG');
      return districts.length===16&&districts.every(a=>a.outline.pointOnly&&!a.drawnFrom.length)&&
        districts.reduce((n,a)=>n+a.r[3],0)===5478741
    }""")
    change('#layers')
    page.select_option('#basis', 'lang')
    settle()
    change('#layers')
    assert ev("""()=>{
      const districts=mapped.filter(a=>mapTerritory(a)==='BG');
      return districts.length===16&&districts.every(a=>a.drawnFrom.length===1&&
        a.outline.paths===a.drawnFrom[0].outline.paths)&&districts.reduce((n,a)=>n+a.r[3],0)===5478741
    }""")
    assert not errors, errors
    print('Mobile' if mobile else 'Desktop', 'Coverage, Slovakia, Cefa, survey edges, mixed windows and Bulgaria passed')
    page.context.close()


if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
    url = target if target.startswith('http') else Path(target).resolve().as_uri()
    with sync_playwright() as pw:
        for mobile in (False, True):
            check(pw, url, mobile)
