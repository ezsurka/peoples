"""Verify non-additive linked returns, underlying records and calendar windows."""
from pathlib import Path
import csv, sys
from playwright.sync_api import sync_playwright

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for w,h in [(1420,930),(390,844)]:
        mobile=w<500
        p=browser.new_page(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#valea-ierii-1920-historic',timeout=120000)
        p.wait_for_function("()=>$('loading').hidden||!$('loading').querySelector('.spinner')",timeout=120000)
        assert p.is_hidden('#loading'),(p.inner_text('#loading'),errors)
        p.context.set_offline(True)
        ev=p.evaluate
        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding',timeout=30000)
            assert not errors,errors
        def click(s):
            (p.tap if mobile else p.click)(s,timeout=9000)
            sync()
        def window(s):
            click('#period');click('#'+s);click('#period')
        def verify():
            sync()
            assert ev("""()=>{const a=selectedTile;
              return comparison?.id==='URO21_60026'&&a===linkedTiles.get(comparison.id)&&
                areaName(a)==='Valea Ierii'&&a.r[0]===1920&&a.r[3]===2196&&
                a.parts.map(s=>s.r[3]).join()==='1155,1041'&&a.linked.has('URO21_59327')&&
                tileByID.get('URO21_59327').r[3]===7055&&!tileByID.has(comparison.id)&&
                !mapped.some(q=>geometryID(q)===comparison.id)&&
                a.parts.every(q=>mapped.filter(c=>membersOf(c).includes(q.p[6])).length===1)&&
                fullHistory(comparison.profile).every(r=>r[0]>=1930)&&
                !$('plot').querySelector('.this')&&areaHits.some(h=>h.a===a)
            }"""),ev("[comparison?.id,selectedTile?.r[0],selectedTile?.r[3],linkedTiles.size]")
            assert all(s in p.inner_text('.linkedNote')for s in ('Hășdate','Finișel','Săvădisla'))
        verify()
        assert ev("windowSize===10&&grouped")
        spot=ev("""()=>{
          const b=$('symbols').getBoundingClientRect();
          const [u,v]=screen(23.24609,merc(46.58551));
          if(at(u,v)!==selectedTile)return null;
          return [u+b.x,v+b.y]
        }""")
        assert spot,spot
        if not mobile:
            click('[data-owner="URO21_59327"]')
            assert ev("comparison.id==='URO21_59327'&&selectedTile.r[3]===7055")
            p.mouse.click(*spot)
            verify()
            click('#download')
            with p.expect_download() as downloaded:click('#saveHistory')
            with open(downloaded.value.path(),encoding='utf-8-sig')as f:
                rows=list(csv.DictReader(f))
            assert min(int(r['year'])for r in rows)==1930
            click('#download')
            with p.expect_download()as downloaded:click('#saveEntries')
            with open(downloaded.value.path(),encoding='utf-8-sig')as f:
                rows=list(csv.DictReader(f))
            assert {r['fixed_area_id']for r in rows}=={'URO21_59327'}
            assert {r['atlas_id']for r in rows}=={'M6201009','M6201015'}
            click('#download')
            with p.expect_download()as downloaded:click('#saveView')
            with open(downloaded.value.path(),encoding='utf-8-sig')as f:
                rows=list(csv.DictReader(f))
            assert 'URO21_60026' not in {r['fixed_area_id']for r in rows} and 'URO21_59327' in {r['fixed_area_id']for r in rows}
        window('twenty')
        verify()
        assert ev("grouped&&windowSize===20&&periodTitle()==='1920–1940'")
        for year,total in [(1930,912),(1941,1078),(1956,1602),(1966,1789),(2002,1026),(2011,888),(2021,871)]:
            click(f'#plot [aria-label^="{year} "]')
            result=ev("[grouped,windowSize,selectedTile?.r[0],selectedTile?.r[3],comparison?.id,!!selectedTile?.linked,periodTitle()]")
            start=year//20*20
            assert result==[True,20,year,total,'URO21_60026',False,f'{start}–{start+20}'],result
            if year==1930:assert ev("!rejectedAreas.has('URO21_59238')&&tileByID.get('URO21_59238').landShare>.47&&tileByID.get('URO21_59238').landShare<.5")
        click('.linkedHistory summary')
        click('.linkedHistory [data-y="1920"]')
        verify()
        window('single')
        verify()
        assert ev("""()=>{
          const t=merc(46.58551);
          return censusCoverage({l:23.244,r:23.248,t:t-.002,b:t+.002}).includes(1920)
        }""")
        click('#layers');click('#finer');click('#layers')
        assert ev("!finerBorders&&selectedTile===linkedTiles.get('URO21_60026')&&selectedTile.r[3]===2196&&!tileByID.has('URO21_60026')")
        click('#layers');click('#finer');click('#layers')
        verify()
        click('#areas')
        assert ev("tileByID.get('M6201009').r[3]===1155&&tileByID.get('M6201015').r[3]===1041&&!linkedTiles.size")
        click('#pies')
        assert ev("mapped.filter(a=>['M6201009','M6201015'].includes(a.p[6])).length===2&&!mapped.some(a=>a.p[6]==='RO663730')")
        assert ev("document.body.scrollWidth<=innerWidth+1")
        click('#historic')
        ev('changeYear(1900)')
        sync()
        # One of two cells qualifies. Keep different questions separate and
        # never fill the opposite side of a national boundary.
        assert ev("""()=>{
          const a=linkedTiles.get('USK21_512541'),other=tileByID.get('UPL21_1001121691103');
          return a?.partial&&a.r[3]===68&&Math.abs(a.landShare-.43174766)<1e-7&&
            !linkedTiles.has('UHU21_10454')&&other?.r[3]===11957&&other.parts.length===10&&
            other.parts.every(q=>q.r[1]==='U')&&other.landShare>.72
        }""")
        # A local record may also occur in another owner's historic total.
        # Only the latter should have an owner in the component download.
        ev("""()=>{const a=linkedTiles.get('URO21_59238');select(a.p,true,a)}""")
        sync()
        assert ev("""()=>selectedTile.linked.size===1&&selectedTile.r[3]===2030&&
          !tileByID.has(comparison.id)&&!comparison.profile[5].some(r=>r[0]===1900)&&
          Math.abs(selectedTile.landShare-.67220237)<1e-7""")
        assert '67.2%' in p.inner_text('#detail')
        if not mobile:
            click('#download')
            with p.expect_download() as downloaded: click('#saveEntries')
            with open(downloaded.value.path(),encoding='utf-8-sig')as f:
                ids={(r['atlas_id'],r['fixed_area_id'])for r in csv.DictReader(f)}
            assert ids=={('M5701011','URO21_58393'),('M5701018','URO21_58393'),('M5702003','')},ids
        ev("""()=>{const a=linkedTiles.get('USK21_504637');select(a.p,true,a)}""")
        sync()
        assert 'Local records only' in p.inner_text('.linkedNote')
        assert ev("!selectedTile.linked.size&&!tileByID.has(comparison.id)")
        print(w,'1920 linked tiles, 1930–2021 chart, 20-year focus, layers and local sources passed',flush=True)
        p.close()
    browser.close()
