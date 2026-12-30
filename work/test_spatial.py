"""Check geographic pooling against the displayed paths and the source rows."""
from pathlib import Path
import csv, sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    for width,height in [(1360,905),(390,844)]:
        mobile=width<500
        p=atlas_page(pw, url, viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        if url.startswith('file:'):p.context.set_offline(True)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(url+'#apuseni-1966-areas',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        ev=p.evaluate
        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding&&!timeTween')
        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()
        def table(s):
            click('#download')
            with p.expect_download() as downloaded:click(s)
            with open(downloaded.value.path(),encoding='utf-8-sig') as file:return list(csv.DictReader(file))
        sync()
        click('#layers');p.select_option('#reference','historic');click('#layers')
        assert ev('!officialFirst')
        assert ev("year===1966&&mapStyle==='area'&&selectedTile.p[6]==='M6204004'")
        ev("""()=>{window.piesDrawn=0;const disk=drawDisk;drawDisk=(...args)=>{piesDrawn++;disk(...args)}}""")
        inside="""()=>{
            if(hit.some(a=>a.radius||!a.area)||!mapped.every(hasArea)||document.querySelector('.donut'))return false;
            for(const [id,n,total] of [['M6204004',15,3049],['M6204007',25,5719],['M6204010',12,4996]]){
                const tile=tileByID.get(id),v=tile?.r;
                if(!v||tile.parts.length!==n||v[3]!==total)return false;
                const actual=all.filter(a=>tile.outline.paths.some(f=>queryPath.isPointInPath(f.p,a.p.x,a.p.y,'evenodd')));
                // A cached layout retains the same places and returns, while
                // updateRecords creates fresh wrappers when revisiting a year.
                if(actual.length!==n||!actual.every(x=>tile.parts.some(q=>q.p===x.p&&q.r===x.r)))return false;
                const sums=new Map();
                for(const a of actual)for(const [k,v] of pairs(a.r[4]))sums.set(k,(sums.get(k)||0)+v);
                if(v[4].length!==2*sums.size||!pairs(v[4]).every(([k,c])=>sums.get(k)===c))return false;
            }
            return true
        }"""
        assert ev(inside)
        assert '3,049' in p.inner_text('#detail')
        click('#other')
        assert ev("selectedTile.r[1]==='L'") and ev(inside)
        click('#other')
        assert ev("selectedTile.r[1]==='N'&&selectedTile.r[4].join(',')==='ro,3032,hu,17'")
        click('#members summary')
        assert all(label in p.inner_text('#members') for label in ('Dealu Frumos','După Pleșe','Borlești'))
        assert p.locator('[data-village]').count()==15
        click('[data-notes="RO679640"]')
        assert 'Dealu Frumos' in p.inner_text('#dialog') and '329' in p.inner_text('#dialog')
        click('#dismiss')
        click('#members summary')
        if not mobile:
            entries=table('#saveEntries')
            assert sum(int(r['count']) for r in entries)==3049
            assert len({r['atlas_id'] for r in entries})==15
            assert all(r['outline_id']=='M6204004' and r['link'].startswith('https://') for r in entries)
            for s in ('#saveView','#saveHistory'):
                records=[r for r in table(s) if r['atlas_id']=='M6204004' and r['year']=='1966' and 'Ethnicity' in r['measure']]
                assert {r['category']:int(r['count']) for r in records}=={'Romanian':3032,'Hungarian':17}
                assert all(r['population']=='3049' and len(r['entry_ids'].split())==15 for r in records)
            click('#legToggle');click('#allKeys [data-key=hu]')
            assert ev('Math.abs(selectedTile.value-17/3049)<1e-10')
            click('#legToggle');click('#clearKey')
        click('#plot [aria-label^="1910"]')
        assert ev("grouped&&year===1910&&selectedTile.r[2]==='h10'&&!selectedTile.parts")
        click('#plot [aria-label^="1966"]')
        assert ev(inside)
        p.locator('#symbols').scroll_into_view_if_needed()
        box=p.locator('#symbols').bounding_box()
        for code,area,total in [('RO8305755','Albac','5,719'),('RO678612','Vadu Moților','3,049'),('RO679640','Vadu Moților','3,049')]:
            x,y=ev("id=>{const p=byID.get(id);return screen(p.x,p.y)}",code)
            x+=box['x'];y+=box['y']
            if not mobile:
                p.mouse.move(x,y)
                assert total in p.inner_text('#hint'),p.inner_text('#hint')
            (p.touchscreen.tap if mobile else p.mouse.click)(x,y)
            sync()
            assert p.inner_text('#detail h2')==area,(code,p.inner_text('#detail')[:110])
            assert total in p.inner_text('#detail')
            if mobile:p.locator('#symbols').scroll_into_view_if_needed()
        assert ev('piesDrawn===0')
        click('#members summary');click('[data-village="RO679640"]')
        assert ev("mapStyle==='pie'&&selected[6]==='RO679640'&&choose(selected,year)[3]===329&&piesDrawn>0")
        click('#areas')
        assert ev("selectedTile.p[6]==='M6204004'&&selectedTile.r[3]===3049")
        assert ev('document.body.scrollWidth<=innerWidth+1')
        print(width,'Census counts, map picking, question switch, time series, entries and pie switch OK',flush=True)
        if not mobile:
            # Gerlinci and Cankova have separate returns in 1941. By 1953
            # one mapped return remains in the same outer reference area.
            ev("()=>{window.piesDrawn=0;basis='eth';selectDate(1941)}");sync()
            assert ev("""['M0905031','M0905100'].every(k=>tileByID.has(k))&&!tileByID.has('A104022')""")
            ev('selectDate(1953)');sync()
            assert ev("""tileByID.get('A104022')?.large&&tileByID.get('A104022').r[3]===3198&&
                !tileByID.has('M0905100')&&!tileByID.has('M0905031')""")
            ev("()=>{basis='auto';selectDate(1907)}");sync()
            assert ev("mapStyle==='area'&&!mapped.length&&!hit.length&&!areaHits.length&&!$('noData').hidden&&!$('display').hidden&&piesDrawn===0")
            click('#pies')
            assert ev("mapStyle==='pie'&&mapped.length===68")
            print('Fine and large boundaries, empty coverage and explicit view switching OK',flush=True)
            result=ev("""()=>{
              let supported=0;
              for(const y of years){
                const rows=byYear[y].map(p=>{const r=p[5].find(r=>r[0]===y);return {p,r,outline:boundaryFor(p,r)}}).filter(a=>eligible(a.p,a.r));
                const tiles=areaPlan(rows),seen=new Set(),zones=new Set();
                if(tiles.length)supported++;
                for(const tile of tiles){
                  if(!tile.outline||zones.has(geometryID(tile)))throw Error('Missing or duplicate polygon '+y);
                  zones.add(geometryID(tile));
                  const list=tile.parts||[tile];let count=0;
                  for(const part of list){
                    if(seen.has(part.p)||part.r[0]!==y||areaQuestion(part.r)!==areaQuestion(tile.r))throw Error('Repeated or incompatible row '+y);
                    seen.add(part.p);count+=part.r[3]
                  }
                  if(count!==tile.r[3])throw Error('Mismatched population '+y);
                }
              }
              return [years.length,supported]
            }""")
            assert result==[80,41],result
            print('Unique entries, compatible questions and totals for all dates',result,flush=True)
        assert not errors,errors
        p.context.close()
