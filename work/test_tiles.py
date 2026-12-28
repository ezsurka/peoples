"""Verify the tile policy and the two different geographies at normal UI entry points."""
from pathlib import Path
import csv
import sys
from playwright.sync_api import sync_playwright

target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width,height in [(1460,950),(390,844)]:
        mobile = width<500
        p = browser.new_page(viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors = []
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+'#borod-1900-areas',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        p.context.set_offline(True)
        ev = p.evaluate

        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding',timeout=10000)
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
        assert not p.locator('#plot [aria-label^="1956 "]').count()
        assert ev("""()=>{
          const r=[...resolutionPlans].find(([k])=>k.startsWith('vbh|1900|'))[1];
          const best=used=>chooseLayer([{name:'large',size:10,used:10},{name:'fine',size:100,used}]).name;
          return r.choice.name==='early'&&r.choice.used>=.75*r.choice.size&&best(75)==='fine'&&best(74)==='large'&&
            [...resolutionPlans.values()].every(({layers,choice})=>layers.every(
              a=>a.size<=choice.size||a.used/a.size<.75))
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
        bar(1941)
        check('URO21_32195',1941,3042,2)
        assert ev("selectedTile.r[1]==='L'")
        bar(2021)
        click('#historic')
        bar(1910)
        check('RO56_M3705003',1910,9952,8,True)
        dotted()
        if not mobile:
            for width_check in (320,360,375,390,680,850,881,960,1100,1190,1300,1450,1670):
                p.set_viewport_size({'width':width_check,'height':930})
                assert ev("""()=>{
                  const list=[...document.querySelectorAll('#display button,#mode,#location,#layers,#tools')].map(e=>e.getBoundingClientRect());
                  return list.every((r,i)=>r.width>20&&r.left>=0&&r.right<=innerWidth+1&&list.slice(i+1).every(q=>q.left>=r.right||q.right<=r.left||q.bottom<=r.top||q.top>=r.bottom))
                }"""),width_check
        assert not errors,errors
        print(width,'verified local polygons, dotted edges, combined footprints, stable series and controls',flush=True)
        p.close()
    browser.close()
