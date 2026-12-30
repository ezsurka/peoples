"""Check both regional subdivisions and exercise their public controls."""
import csv
from pathlib import Path
import json
import sys
import numpy as np
import shapely as geo
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

def check_shapes():
    def unpack(r):
        return np.cumsum(np.array(r).reshape((-1,2)),axis=0)
    def polygons(parts):
        return geo.MultiPolygon([geo.Polygon(unpack(ext),[unpack(hole) for hole in holes])
                                 for ext,*holes in parts])
    data=Path(__file__).with_name('regional-boundaries.json')
    shapes={int(i):polygons(parts) for i,parts in json.loads(data.read_bytes()).items()}
    assert set(shapes)==set(range(13))
    for ids in ((12,1,3,8,6,5,9,10),(0,2,4,7,11)):
        layer=[shapes[i] for i in ids]
        assert all(g.area>0 and g.is_valid for g in layer)
        assert geo.coverage_is_valid(layer)
        assert abs(sum(g.area for g in layer)-geo.union_all(layer).area)<1
    # Hungary meets all seven neighbours. The northern county groups also
    # meet at one edge. Check that each line is actually shared.
    for i,j in [(12,j) for j in (1,3,5,6,8,9,10)]+[(2,4),(1,5),(1,6),(8,6)]:
        assert shapes[i].intersection(shapes[j]).length>500,(i,j)
    print('Two valid subdivisions with shared edges and no overlapping area',flush=True)

check_shapes()
target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()

with sync_playwright() as pw:
    for w,h in [(1460,950),(390,844)]:
        mobile=w<500
        p=atlas_page(pw, url, viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#regions-1910',timeout=120000)
        p.wait_for_selector('#loading',state='hidden',timeout=120000)
        ev=p.evaluate
        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding',timeout=30000)
            assert not errors,errors

        def click(selector):
            (p.tap if mobile else p.click)(selector,timeout=10000)
            sync()

        def tap_region(i):
            p.evaluate('window.scrollTo(0,0)')
            p.wait_for_timeout(480)
            x,y=ev("""i=>{
                const p=regionPoints[i],b=$('symbols').getBoundingClientRect();
                return [b.x+W/2+(p.x-cx)*z,b.y+H/2+(p.y-cy)*z]
            }""",i)
            (p.touchscreen.tap if mobile else p.mouse.click)(x,y)
            p.wait_for_timeout(480)
            sync()
            assert ev('selected?.region')==i,(i,ev('selected?.[0]'))
        def bar(year):
            click('#plot [aria-label^="'+str(year)+' "]')

        sync()
        assert ev("""regionalView()&&requestedStyle==='regional'&&regionLayout==='modern'&&
            mode==='c'&&year===1910&&windowSize===10&&grouped&&mapped.length===8&&
            selectedTile.r[3]===5260181&&regionPoints.length===13&&
            regionPoints.every(p=>regionAt(p.x,p.y,[p])===p&&p[5].every(r=>
              r[0]>=1880&&['N','L','U','M'].includes(r[1])&&r[2].startsWith('RG')&&
              r[3]===responseTotal(r[4])&&pairs(r[4]).every(([k,n])=>labels[k]&&n>0)))&&
            regionPoints.flatMap(p=>p[5]).length===134&&
            regionPoints[3][5].some(r=>r[0]===1941&&r[1]==='M')&&
            regionPoints[6][5].some(r=>r[0]===1941&&r[1]==='L')&&
            !regionPoints[8][5].some(r=>r[0]===1941)&&!regionPoints[5][5].some(r=>r[0]===1946)
        """),ev("""regionPoints.map(p=>[p[0],p[5].map(r=>[r[0],responseTotal(r[4])-r[3],
            pairs(r[4]).filter(([k,n])=>!labels[k]||n<=0)]).filter(r=>r[1]||r[2].length)])""")
        print(w,'Regional catalogue and all group totals verified',flush=True)
        bar(1930)
        assert ev("year===1930&&grouped&&selectedTile.r[1]==='N'")
        click('#other')
        assert ev("selectedTile.r[1]==='L'&&selectedTile.r[0]===1930")
        click('#other')
        bar(1910)
        assert ev("year===1910&&selectedTile.r[1]==='L'")
        tap_region(12)
        assert ev("selectedTile.r[3]===7612114")
        bar(1941)
        assert ev("grouped&&year===1941&&selectedTile.r[1]==='N'")
        click('#period')
        click('#single')
        click('#periodPopup [data-close]')
        assert ev("!grouped&&year===1941&&mapped.every(a=>a.r[0]===1941&&a.p.region!==8)")
        click('#layers')
        for measure in ['lang','eth','auto']:
            p.select_option('#basis',measure)
            sync()
            assert ev("tileByPlace.has(regionPoints[3])")== (measure=='auto')
        click('#settings [data-close]')
        tap_region(8)
        assert ev("!selectedTile&&comparison.profile===regionPoints[8]")
        assert 'No matching record' in p.inner_text('#detail')
        assert p.locator('#plot [aria-label^="1941 "]').count()==0
        bar(1910)
        assert ev("!grouped&&year===1910&&selectedTile.r[3]===3460584")
        click('[data-layout=historical]')
        assert ev("regionLayout==='historical'&&mapped.length===5&&year===1910&&selected.region===7")
        tap_region(2)
        assert ev("selectedTile.r[3]===2904657")
        click('#download')
        with p.expect_download() as save:
            click('#saveHistory')
        with open(save.value.path(),encoding='utf-8-sig') as file:
            rows=list(csv.DictReader(file))
        assert {int(r['year']) for r in rows}=={1880,1890,1900,1910}
        assert all(r['unit']=='Region' and r['atlas_id']=='region-2' and 'tbl_001_SLO' in r['link'] for r in rows)
        assert sum(int(r['count']) for r in rows if r['year']=='1910')==2904657
        print(w,'Timeline, year without data, map hits and CSV verified',flush=True)
        click('#regionTable')
        assert p.input_value('#series')=='2'
        p.select_option('#series','11')
        click('#showRegion')
        assert ev("selected.region===11&&year===1910&&selectedTile.r[3]===1110453")
        click('#layers')
        p.select_option('#regionLayout','modern')
        sync()
        assert ev("regionLayout==='modern'&&selected.region===12")
        p.fill('#query','Upper Hungary')
        p.press('#query','Enter')
        sync()
        assert ev("regionLayout==='historical'&&selected.region===2")
        click('#fit')
        click('#pies')
        assert ev("mode==='c'&&requestedStyle==='pie'&&selected?.region==null&&$('regionOptions').hidden")
        click('#regional')
        assert ev("regionalView()&&regionLayout==='historical'")
        click('#areas')
        assert ev("requestedStyle==='area'&&selected?.region==null")
        click('#regional')
        click('#historic')
        assert ev("historicTiles&&selected?.region==null")
        click('#regional')
        click('#est')
        assert ev("mode==='e'&&$('display').hidden&&$('regionOptions').hidden")
        click('#cens')
        ev("location.hash='regions-1910-historical'")
        p.wait_for_function("regionalView()&&selected?.region===0")
        sync()
        assert ev("selectedTile.r[3]===2678367&&regionLayout==='historical'")
        print(w,'Table, search, layouts, local views, estimates and deep links verified',flush=True)
        p.context.close()
