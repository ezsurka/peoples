"""Verify the tile policy and the two different geographies at normal UI entry points."""
from pathlib import Path
import csv
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    for width,height in [(1460,950),(390,844)]:
        mobile = width<500
        p = atlas_page(pw, url, viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors = []
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+'#borod-1900-areas',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        ev = p.evaluate
        assert ev("historicBorders==='auto'")

        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding',timeout=10000)
            assert not errors,errors

        def click(s):
            (p.tap if mobile else p.click)(s,timeout=6000)
            sync()

        def bar(year):
            click(f'#plot [aria-label^="{year} "]')

        def check(tile,year,count,n,historic=False):
            sync()
            data=ev("""()=>[comparison.id,selectedTile?.r[0],selectedTile?.r[3],areaCount(selectedTile),
                historicTiles,selectedTile===visibleTile,tileByID.get(comparison.id)===selectedTile,
                fullHistory(comparison.profile).find(r=>r[0]===selectedTile.r[0])?.[3],
                [...comparison.profile.areas.values()].every(t=>geometryID(t)===comparison.id),
                $('display').querySelector('[aria-pressed=true]').dataset.view]""")
            assert data==[tile,year,count,n,historic,True,True,count,True,'historic' if historic else 'area'],data
            assert p.inner_text('#detail .eyebrow').lower()==('historic area' if historic else 'tile')
            assert f'{count:,}' in p.inner_text('#detail')
            assert not p.locator('#detail .donut').count()
            print(width,tile,year,count,n,flush=True)

        def dotted():
            assert ev("""()=>{
              const tmp=document.createElement('canvas').getContext('2d'),dashes=[];
              tmp.stroke=()=>dashes.push(tmp.getLineDash().length);
              markBoundaries(tmp);
              return dashes.length>0&&dashes.every(n=>n===2)
            }""")

        def feature(k):
            p.select_option('#jump',k)
            sync()

        check('M3707035',1900,2558,1)
        assert ev("""()=>{
          const local={size:10,year:2021,total:10,matched:10};
          const old={size:10,year:1910,total:10,matched:8};
          const fine={size:20,year:2022,total:20,matched:15};
          const sparse={...fine,matched:14};
          const covered={...old,stamp:1930,assigned:9},partial={...old,stamp:1920,assigned:7};
          return chooseLayer([partial,covered])===covered&&
            chooseLayer([local,old])===old&&chooseLayer([old,local])===old&&
            chooseLayer([old,fine])===fine&&chooseLayer([sparse,local])===local
        }""")
        # A closed ring around one town supplies the entire missing tile.
        # Unenclosed, shared and already owned locations stay unassigned.
        assert ev("""()=>{
          const rect=(x,y,w,h)=>polygon([[x,y,w,y,w,h,x,h].map(n=>n*1e4)],'demo');
          const around=[rect(0,0,1,3),rect(1,0,2,1),rect(2,0,3,3),rect(1,2,2,3)];
          const box={l:-1,r:4,t:-1,b:4},p={x:1.5,y:1.5};
          const hole=(land,other=[])=>enclosedGap('town',p,box,land,other);
          const f=hole(around);
          const ring=polygon([rect(0,0,3,3).rings[0],rect(1,1,2,2).rings[0]],'ring');
          const island=hole([ring]);
          return f&&f.a===1&&f.b===1&&f.c===2&&f.d===2&&
            island&&island.a===1&&island.b===1&&island.c===2&&island.d===2&&
            !hole(around.slice(1))&&!hole(around,[{x:1.7,y:1.2}])&&
            !hole([...around,rect(1,1,2,2)])
        }""")
        assert not p.locator('#plot [aria-label^="1956 "]').count()
        assert ev("""()=>{
          const r=resolutionPlans.get('vbh|1900');
          const best=matched=>chooseLayer([{name:'large',size:10,matched:100,total:100},
            {name:'fine',size:413,matched,total:100}]).name;
          return r.choice.name==='early'&&r.choice.matched>=.75*r.choice.total&&best(75)==='fine'&&best(74)==='large'&&
            [...resolutionPlans.values()].every(({layers,choice})=>layers.every(
              a=>a.size<=choice.size||a.matched/a.total<.75))
        }""")
        dotted()
        bar(1910)
        check('M3707035',1910,3183,1)
        dotted()
        click('#historic')
        check('URO21_27560',1910,5690,5,True)
        bar(1900)
        check('URO21_27560',1900,4715,5,True)
        assert ev("""()=>{
            const ids=['M3707004','M3707007','M3707017','M3707023','M3707035'];
            return selectedTile.outline.base===fixedOutlines.get('URO21_27560')&&ids.every(id=>selectedTile.outline.fineTiles.includes(id))&&selectedTile.outline.components.join()==='URO21_27560'&&
              ids.every(k=>tileByPlace.get(byID.get(k))===selectedTile)&&
              new Set(selectedTile.parts.map(a=>a.p)).size===5&&
              selectedTile.parts.reduce((n,a)=>n+a.r[3],0)===4715&&
              selectedTile.r[4][1]===3200
        }""")
        click('#members summary')
        assert all(k in p.inner_text('#members') for k in ('Borod','Borozel','Cetea','Valea Mare de Criș','Cornițel'))
        if not mobile:
            click('#download')
            with p.expect_download() as save:
                click('#saveHistory')
            with open(save.value.path(),encoding='utf-8-sig') as file:
                rows=list(csv.DictReader(file))
            assert all(row['comparison_id']=='URO21_27560' for row in rows)
            assert sum(int(row['count']) for row in rows if row['year']=='1900')==4715
        bar(1956)
        check('URO21_27560',1956,5262,1,True)
        assert ev("selectedTile.outline===fixedOutlines.get('URO21_27560')&&selectedTile.r[2]==='RC1956'")
        click('#areas')
        check('URO21_27560',1956,5262,1)
        assert not p.locator('#plot [aria-label^="1900 "]').count()
        assert ev('!selectedTile.outline.fixedID')
        feature('gepiu-1910')
        check('M3705006',1910,1621,1)
        assert not p.locator('#plot [aria-label^="2021 "]').count()
        assert not p.locator('#plot [aria-label^="1956 "]').count()
        ev('changeYear(2021)')
        sync()
        assert ev("!selectedTile&&comparison.id==='M3705006'")
        assert '2,216' not in p.inner_text('#detail')
        bar(1910)
        click('#pies')
        assert ev("choose(selected,year)[3]===1621&&!comparison")
        assert not p.locator('#plot [aria-label^="2021 "]').count()
        click('#historic')
        check('RO56_M3705003',1910,9952,8,True)
        assert 'Tiszaradványpuszta' in p.inner_text('#detail')
        bar(1956)
        check('RO56_M3705003',1956,10773,1,True)
        bar(2021)
        check('RO56_M3705003',2021,7066,3,True)
        click('#areas')
        check('URO21_32195',2021,2216,1)
        assert not p.locator('#plot [aria-label^="1910 "]').count()
        # 1941 now uses the same village grid across both questions.
        assert not p.locator('#plot [aria-label^="1941 "]').count()
        assert ev("resolutionPlans.get('vbh|1941').choice.name==='early'")
        click('#historic')
        bar(1910)
        check('RO56_M3705003',1910,9952,8,True)
        dotted()
        # Bihor has only seven recorded places in 1850. All seven match,
        # regardless of how many other polygons exist in the inventory.
        feature('sinteu-1850')
        assert ev("""historicTiles&&comparison.id==='URO21_31379'&&selectedTile.fragment&&
          Math.abs(selectedTile.landShare-.2387537)<1e-6&&
          fullHistory(comparison.profile).some(r=>r[0]===1850)""")
        assert p.locator('#plot [aria-label^="1850 "][data-partial]').count()==1
        click('#areas')
        check('M4203008',1850,240,1)
        assert ev("""()=>{
          const {choice}=resolutionPlans.get('vbh|1850');
          const entries=all.filter(a=>a.r[2]==='vbh');
          return choice.name==='early'&&choice.size===413&&choice.total===7&&choice.matched===7&&
            entries.length===7&&entries.every(a=>tileByPlace.get(a.p)?.outline.source==='GISta')&&
            !tileByID.has('URO21_31379')&&
            [...resolutionPlans].filter(([k])=>k.startsWith('v')&&k.endsWith('|1850')).every(([,v])=>v.choice.name==='early')
        }""")
        def compare_pies():
            # Compare actual displayed geometry, including reused polygons,
            # and ensure the background is the same complete collection.
            ev("""()=>{window.expectedTile=selectedTile.outline;
              window.expectedSet=new Map(mapped.map(a=>[geometryID(a),a.outline]))}""")
            click('#pies')
            assert ev("""()=>selectedBoundary()===expectedTile&&tileByID.size===expectedSet.size&&
              [...expectedSet].every(([k,g])=>tileByID.get(k)?.outline===g)""")
            click('#areas')
            assert ev('selectedTile.outline===expectedTile')
        compare_pies()
        feature('sinteu-1900')
        check('M3711003',1900,579,1)
        compare_pies()
        click('#historic')
        assert ev("comparison.id==='URO21_31379'&&selectedTile.r[3]===1822&&selectedTile.partial===4&&Math.abs(selectedTile.landShare-.3897149)<1e-6")
        assert ev("""()=>{
          const {paths,fineTiles}=surveyEdition(comparison.outline,1900);
          return fineTiles.length===3&&paths.length===1&&paths[0].rings.length===1&&
            paths[0].a>=22.44369&&paths[0].a<22.45
        }""")
        feature('borod-1956')
        click('#areas')
        check('URO21_27560',1956,5262,1)
        compare_pies()
        print(width,'Shared Pie/Tiles outlines, point coverage and continuous Șinteu boundary passed',flush=True)
        if not mobile:
            for width_check in (320,360,375,390,680,850,881,960,1100,1190,1300,1450,1670):
                p.set_viewport_size({'width':width_check,'height':930})
                assert ev("""()=>{
                  const list=[...document.querySelectorAll('#display button,#location,#layers,#tools')].map(e=>e.getBoundingClientRect());
                  return list.every((r,i)=>r.width>20&&r.left>=0&&r.right<=innerWidth+1&&list.slice(i+1).every(q=>q.left>=r.right||q.right<=r.left||q.bottom<=r.top||q.top>=r.bottom))
                }"""),width_check
        assert not errors,errors
        print(width,'verified local polygons, dotted edges, combined footprints, stable series and controls',flush=True)
        p.context.close()
