"""Exercise the crosswalk, map, hit testing, charts, timeline and downloads."""
from pathlib import Path
import csv
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    for width,height in [(1460,950),(390,844)]:
        mobile=width<500
        p=atlas_page(pw, url, viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+'#oradea-1977-historic',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        ev=p.evaluate

        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding',timeout=15000)
            assert not errors,errors

        def click(s):
            (p.tap if mobile else p.click)(s,timeout=6500)
            sync()

        def bar(year):
            click(f'#plot [aria-label^="{year} "]')

        def check(key,t,count):
            sync()
            data=ev("""()=>[comparison.id,selectedTile?.r[0],selectedTile?.r[3],
                  selectedTile===visibleTile,tileByID.get(comparison.id)===selectedTile,
                  fullHistory(comparison.profile).find(r=>r[0]===selectedTile.r[0])?.[3]]""")
            assert data==[key,t,count,True,True,count],data
            assert f'{count:,}' in p.inner_text('#detail')
            print(width,key,t,count,flush=True)

        def contains(x,y):
            return ev("""([x,y])=>selectedTile.outline.paths.some(
                f=>queryPath.isPointInPath(f.p,x,merc(y),'evenodd'))""",[x,y])

        def history():
            click('#download')
            with p.expect_download() as save:
                click('#saveHistory')
            with open(save.value.path(),encoding='utf-8-sig') as file:
                return list(csv.DictReader(file))

        city='URO21_26564'
        giris='RO56_M3709021'
        check(city,1977,170531)
        assert ev("historicTiles&&areaCount(selectedTile)===1&&!selectedTile.partial&&selectedTile.outline.components.join()==='URO21_26564'")
        assert 'Episcopia Bihorului' in p.inner_text('#detail')
        assert ev("""()=>{
            const a=tileByID.get('URO21_54109'),point=labelPoint(a);
            return point!==a.p&&a.outline.paths.some(f=>queryPath.isPointInPath(f.p,point.x,point.y,'evenodd'))
        }""")  # Socol's historical point is across the frontier.
        for x,y in [(21.89547,47.10355),(21.95349,47.0393)]:
            assert contains(x,y)
            if not mobile:
                xy=ev("""([x,y])=>{const b=$('symbols').getBoundingClientRect(),[i,j]=screen(x,merc(y));
                                  return [i+b.left,j+b.top]}""",[x,y])
                p.mouse.click(*xy)
                check(city,1977,170531)
        if not mobile:
            rows=history()
            for t,n in [(1900,54109),(1910,68960),(1920,73025),(1930,88830),(1941,98621),(1977,170531)]:
                subset=[r for r in rows if int(r['year'])==t]
                measures={r['measure'] for r in subset}
                assert len(measures)==(2 if t in (1930,1941) else 1),(t,measures)
                for measure in measures:
                    assert sum(int(r['count']) for r in subset if r['measure']==measure)==n,(t,measure)
                assert all(r['outline_tiles']==city and r['fixed_area_id']==city and int(r['entry_count'])==(1 if t==1977 else 3) for r in subset)
        bar(1920)
        check(city,1920,73025)
        bar(1956)
        check(city,1956,98950)
        bar(1977)
        click('#areas')
        check('M3700001',1977,170531)
        assert contains(21.89547,47.10355) and contains(21.95349,47.0393)
        click('#historic')
        click('#layers')
        p.select_option('#finer','fixed')
        click('#layers')
        p.select_option('#jump','giris-1977')
        check(giris,1977,6453)
        assert ev('selectedTile.outline.trimmed&&selectedTile.outline.components.length===2')
        assert ev("""()=>{const q=tileByPlace.get(byID.get('RO674673'));
          return q===tileByID.get('URO21_30149')&&q.r[3]===5298&&!membersOf(selectedTile).includes('RO674673') &&
            q.parts.some(x=>x.p[0]==='Livada de Bihor'&&x.r[3]===1171)}""")
        assert ev('selectedTile.outline===fixedOutlines.get(comparison.id)')
        outside=[(21.643,47.0327),(21.7288,47.0999)]
        for x,y in outside:
            assert not contains(x,y)
        # Keep the original survey and its modern frontier repair available
        # independently from the reference union used for comparison.
        for point in [(21.69377,47.027),(21.72579,47.06113),(21.76739,47.03698),(21.79553,47.06018)]:
            assert ev('''([x,y])=>surveyEdition(selectedTile.outline,1977).paths.some(
                f=>queryPath.isPointInPath(f.p,x,merc(y),'evenodd'))''',point),point
        assert ev('''()=>{const g=surveyEdition(selectedTile.outline,1977);
          const inside=f=>queryPath.isPointInPath(f.p,21.7159,merc(47.0132),'evenodd');
          return !g.fineTiles.some(id=>surveyShape(id,[1977]).paths.some(inside))&&
            g.fineTiles.filter(id=>areaShape(id,[1977]).paths.some(inside)).join()==='M3705009'}''')
        assert ev('''()=>surveyEdition(selectedTile.outline,1977).paths.some(
            f=>queryPath.isPointInPath(f.p,21.7159,merc(47.0132),'evenodd'))''')
        if not mobile:
            rows=history()
            assert all(r['border_year']=='2025' and r['fixed_area_id']==giris for r in rows if r['year']=='1977')
            assert len({r['outline_tiles'] for r in rows})==1 and all(r['border_year']=='2025' for r in rows if int(r['year'])<1920)
            click('#layers')
            p.select_option('#borders','off')
            click('#layers')
            assert not contains(*outside[0])
            assert ev("""()=>{const x=21.643,y=merc(47.0327),before=visibleYears;
                const ys=censusCoverage({l:x-.0001,r:x+.0001,t:y-.0001,b:y+.0001});
                visibleYears=before;return !ys.includes(1977)}""")
        bar(1910)
        check(giris,1910,6728)
        assert not any(contains(*point) for point in outside)
        assert ev('selectedTile.outline===fixedOutlines.get(comparison.id)')
        click('#areas')
        assert ev("""()=>tileByID.get('M3705009').outline.paths.some(
            f=>queryPath.isPointInPath(f.p,21.643,merc(47.0327),'evenodd'))""")
        click('#historic')
        for t,n in [(1920,6720),(1956,6570),(1977,6453),(2021,5822)]:
            bar(t)
            check(giris,t,n)
            assert not any(contains(x,y) for x,y in outside)
        bar(1977)
        click('#areas')
        assert ev("""()=>['M3705009','M3709024','M3704007','M4404009'].every(k=>
             tileByID.get(k)?.outline.trimmed)""")
        assert not errors,errors
        p.context.close()
