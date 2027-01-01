"""Verify tile ownership, calendar windows and exports for formerly linked returns."""
from pathlib import Path
import csv, sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    for w,h in [(1420,930),(390,844)]:
        mobile=w<500
        p=atlas_page(pw, url, viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#valea-ierii-1920-historic',timeout=120000)
        p.wait_for_function("()=>$('loading').hidden||!$('loading').querySelector('.spinner')",timeout=120000)
        assert p.is_hidden('#loading'),(p.inner_text('#loading'),errors)
        ev=p.evaluate
        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding',timeout=30000)
            assert not errors,errors
        def click(s):
            (p.tap if mobile else p.click)(s,timeout=9000)
            sync()
        def window(s):
            click('#period');click('#'+s);click('#period')
        def verify():
            sync()
            assert ev("""()=>{const a=selectedTile;
              return comparison?.id==='URO21_59327'&&a===tileByID.get(comparison.id)&&
                areaName(a)==='Săvădisla'&&a.r[0]===1920&&a.r[3]===7055&&
                a.parts.length===8&&a.parts.filter(s=>['M6201009','M6201015'].includes(s.p[6])).map(s=>s.r[3]).sort().join()==='1041,1155'&&
                tileByID.get('URO21_60026')?.r[0]!==1920&&
                mapped.includes(a)&&a.parts.every(q=>mapped.filter(c=>membersOf(c).includes(q.p[6])).length===1)&&
                fullHistory(comparison.profile).some(r=>r[0]===1920&&r[3]===7055)&&
                areaHits.some(h=>h.a===a)
            }"""),ev("[comparison?.id,selectedTile?.r[0],selectedTile?.r[3]]")
        verify()
        assert ev("windowSize===10&&grouped")
        # Both villages were reported with Săvădisla. The empty former
        # owner must draw no duplicate dotted edges on that survey.
        assert ev("""selectedTile.outline.fineTiles.length===8&&
           ['M6201009','M6201015'].every(k=>selectedTile.outline.fineTiles.includes(k))&&
           !unreportedOutline('URO21_60026').paths.length""")
        spot=ev("""()=>{
          const b=$('symbols').getBoundingClientRect();
          const a=byID.get('M6201009'),[u,v]=screen(a.x,a.y);
          if(at(u,v)!==selectedTile)return null;
          return [u+b.x,v+b.y]
        }""")
        assert spot,spot
        if not mobile:
            ev("()=>{const a=tileByID.get('URO21_58393');select(a.p,false,a)}")
            sync()
            assert ev("comparison.id==='URO21_58393'&&selectedTile.r[3]===6227")
            p.mouse.click(*spot)
            verify()
            click('#download')
            with p.expect_download() as downloaded:click('#saveHistory')
            with open(downloaded.value.path(),encoding='utf-8-sig')as f:
                rows=list(csv.DictReader(f))
            assert min(int(r['year'])for r in rows)==1850
            assert {r['population'] for r in rows if r['year']=='1920'}=={'7055'}
            click('#download')
            with p.expect_download()as downloaded:click('#saveEntries')
            with open(downloaded.value.path(),encoding='utf-8-sig')as f:
                rows=list(csv.DictReader(f))
            assert {r['fixed_area_id']for r in rows}=={'URO21_59327'}
            assert {r['atlas_id']for r in rows}=={'M6201009','M6201015','M6201018','M6201016','M6201013','M6201023','M5702014','M5702012'}
            click('#download')
            with p.expect_download()as downloaded:click('#saveView')
            with open(downloaded.value.path(),encoding='utf-8-sig')as f:
                rows=list(csv.DictReader(f))
            assert {(r['fixed_area_id'],r['population']) for r in rows if r['fixed_area_id'] in ('URO21_60026','URO21_59327')}=={('URO21_59327','7055')}
        window('twenty')
        verify()
        assert ev("grouped&&windowSize===20&&periodTitle()==='1920–1940'")
        for year,total in [(1930,6584),(1941,6445),(1956,6412),(1966,5845),(2002,4497),(2011,4392),(2021,4196)]:
            click(f'#plot [aria-label^="{year} "]')
            result=ev("[grouped,windowSize,selectedTile?.r[0],selectedTile?.r[3],comparison?.id,periodTitle()]")
            start=year//20*20
            assert result==[True,20,year,total,'URO21_59327',f'{start}–{start+20}'],result
        click('#plot [aria-label^="1920 "]')
        verify()
        window('single')
        verify()
        assert ev("""()=>{
          const {x,y:t}=byID.get("M6201009");
          return censusCoverage({l:x-.002,r:x+.002,t:t-.002,b:t+.002}).includes(1920)
        }""")
        click('#layers');p.select_option('#finer','fixed');click('#layers')
        assert ev("historicBorders==='fixed'&&selectedTile===tileByID.get('URO21_59327')&&selectedTile.r[3]===7055")
        click('#layers');p.select_option('#finer','auto');click('#layers')
        verify()
        click('#areas')
        assert ev("tileByID.get('M6201009').r[3]===1155&&tileByID.get('M6201015').r[3]===1041")
        click('#pies')
        assert ev("mapped.filter(a=>['M6201009','M6201015'].includes(a.p[6])).length===2&&!mapped.some(a=>a.p[6]==='RO663730')")
        assert ev("document.body.scrollWidth<=innerWidth+1")
        click('#historic')
        ev('changeYear(1900)')
        sync()
        # One of two cells qualifies. Keep different questions separate and
        # never fill the opposite side of a national boundary.
        assert ev("""()=>{
          const a=tileByID.get('USK21_512541'),other=tileByID.get('UPL21_1001121691103');
          return a?.partial&&a.r[3]===68&&Math.abs(a.landShare-.43174766)<1e-7&&
            !tileByID.has('UHU21_10454')&&other?.r[3]===11957&&other.parts.length===10&&
            other.parts.every(q=>q.r[1]==='U')&&other.landShare>.72
        }""")
        # The map, history and component download must all use the same owner.
        ev("""()=>{const a=tileByID.get('URO21_58393');select(a.p,true,a)}""")
        sync()
        assert ev("""()=>selectedTile===tileByID.get(comparison.id)&&selectedTile.r[3]===5547&&
          comparison.profile[5].some(r=>r[0]===1900&&r[3]===5547)&&
          Math.abs(selectedTile.landShare-.91790587)<1e-7""")
        assert '91.8%' in p.inner_text('#detail')
        if not mobile:
            click('#download')
            with p.expect_download() as downloaded: click('#saveEntries')
            with open(downloaded.value.path(),encoding='utf-8-sig')as f:
                ids={(r['atlas_id'],r['fixed_area_id'])for r in csv.DictReader(f)}
            assert ids=={(k,'URO21_58393') for k in ('M5701030','M5701011','M5701018','M5701003','M5701007','M5701008')},ids
        ev("""()=>{const a=tileByID.get('USK21_504637');select(a.p,true,a)}""")
        sync()
        # Loading additional survey polygons must preserve the clicked
        # area even when its label point contributes to its neighbour.
        assert ev("""comparison.id==='USK21_504637'&&selectedTile===tileByID.get(comparison.id)&&
          selectedTile.r[3]===1106&&selectedTile.outline.fineTiles.join()==='M1903005'""")
        click('#layers');p.select_option('#finer','survey');click('#layers')
        # Compare with the names in the TK records, not the transposed
        # modern-name column of the historical geometry index.
        assert ev("""()=>['USK21_504637','USK21_504645'].map(k=>{
          const a=tileByID.get(k);return [areaName(a),a.r[3],a.outline.fineTiles]
        })""")==[['Plavecký Mikuláš',1106,['M1903005']],['Plavecký Peter',631,['M1903006']]]
        print(w,'1920 historic totals, chart, 20-year focus, layers and local sources passed',flush=True)
        p.context.close()
