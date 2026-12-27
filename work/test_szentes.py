"""Exercise every historic and modern component of the Szentes chart."""
import csv
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width,height in [(1460,910),(390,844)]:
        mobile = width<500
        p = browser.new_page(viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors = []
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+'#szentes-1910-historic',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        p.context.set_offline(True)
        ev = p.evaluate

        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding')

        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()

        def bar(t):
            click(f'#plot [aria-label^="{t} "]')

        expected = [[1880,29154],[1890,31204],[1900,31764],[1910,32023],
                    [1920,32831],[1930,33276],[2001,32159],[2011,28921],[2022,25434]]
        unit='ZHU21_14456'
        def check(t):
            data=ev("""()=>[comparison?.id,selectedTile?.r[0],selectedTile?.r[3],
                selectedTile?.parts?.length,selectedTile.outline.unit,
                fullHistory(comparison.profile).map(r=>[r[0],r[3]])]""")
            assert data==[unit,t,dict(expected)[t],2,unit,expected],data
            assert p.inner_text('#detail .eyebrow').lower()=='historic area'
            assert p.inner_text('#areas').strip().lower()=='tiles'
            assert p.locator('#plot button').count()==len(expected)
            assert f'{dict(expected)[t]:,}' in p.inner_text('#detail')
            assert ev("visibleTile===selectedTile&&!document.querySelector('.donut')")

        def historic_label(page):
            return page.inner_text('#detail .eyebrow').lower()=='historic area'

        def original(k,n,t):
            click('#areas')
            xy=ev("""k=>{
              const box=$('symbols').getBoundingClientRect(),v=tileByPlace.get(byID.get(k));
              for(const f of v.outline.paths){
                const [l,h]=screen(f.a,f.b),[r,b]=screen(f.c,f.d);
                for(let y=Math.max(42,h);y<Math.min(H-55,b);y+=4)
                  for(let x=Math.max(4,l);x<Math.min(W-4,r);x+=4){
                    if(at(x,y)?.p?.[6]===k && at(x+1,y+1)?.p?.[6]===k &&
                       document.elementFromPoint(x+box.left,y+box.top)===$('symbols'))return [box.left+x,box.top+y]
                  }
              }
              throw Error('Map tile missing '+k)
            }""",k)
            p.mouse.click(*xy)
            sync()
            data=ev("[selected[6],visibleTile.r[3]]")
            assert data==[k,n],data
            assert not historic_label(p)
            click('#historic')
            check(t)
            print(width,'clicked',k,n,'shared area',dict(expected)[t],flush=True)

        sync()
        check(1910)
        assert ev('visibleTile.r[3]===32023')
        click('#members summary')
        assert all(x in p.inner_text('#members') for x in ('Magyartés','430','31,593','86.28%'))
        click('#members summary')
        if not mobile:
            original('M2403003',430,1910)
            original('M2404000',31593,1910)
        bar(1920)
        check(1920)
        bar(1930)
        check(1930)
        click('#members summary')
        click('[data-notes="M2404000"]')
        assert '1930' in p.inner_text('#modalContent') and 'Szentes' in p.inner_text('#modalContent')
        click('#dismiss')
        click('#members summary')
        bar(2011)
        check(2011)
        click('#other')
        check(2011)
        assert ev("selectedTile.r[1]==='L'")
        click('#other')
        assert ev("selectedTile.r[1]==='X'")
        if not mobile:
            original('HU717077',412,2011)
            original('M2404000',28509,2011)
            click('#download')
            with p.expect_download() as save:
                click('#saveHistory')
            with open(save.value.path(),encoding='utf-8-sig') as file:
                rows=list(csv.DictReader(file))
            assert all(r['comparison_id']==unit and r['entry_count']=='2' and
                       len(r['source_tiles'].split())==2 and not r['partial_tile_coverage'] for r in rows)
            assert {int(r['year']):int(r['population']) for r in rows}==dict(expected)
        bar(2022)
        check(2022)
        click('#pies')
        assert ev("!comparison&&choose(selected,year)[3]===25079")
        click('#historic')
        check(2022)
        p.select_option('#jump','debrecen-1910')
        sync()
        assert ev("comparison.id==='ZHU21_15130' && selectedTile.r[3]===95932 && visibleTile.r[3]===95932")
        p.select_option('#jump','salonta-1910')
        sync()
        assert ev("""!comparison.profile[5].some(r=>r[2].startsWith('HU')) &&
            fullHistory(comparison.profile).at(-1)[3]===15792""")
        p.select_option('#jump','szentes-2011')
        sync()
        check(2011)
        if not mobile:
            # Follow an undivided historic Swiss municipality through a
            # four-way split. Selecting a child must retain the parent.
            p.select_option('#jump','switzerland-1880')
            sync()
            ev("select(byID.get('CH6240'),true)")
            sync()
            assert ev("comparison.id==='ZCH00_5442' && selectedTile.r[3]===2185")
            bar(1900)
            assert ev("selectedTile.r[3]===2504")
            bar(1910)
            assert ev("selectedTile.r[3]===2749 && selectedTile.parts.length===4")
            ev("select(byID.get('CH6239'),true)")
            sync()
            assert ev("comparison.id==='ZCH00_5442' && visibleTile.r[3]===2749 && selectedTile.r[3]===2749")
            bar(1900)
            assert ev("selectedTile.r[3]===2504")
            # A fragment on one GISCO edition also stays outside the graph.
            ev("selectDate(1992)")
            sync()
            ev("select(byID.get('RO663146'),true)")
            sync()
            assert ev("selectedTile.fragment && selectedTile.r[3]===24 && comparison")
            assert 'Partial coverage' in p.inner_text('#detail')
            assert not p.locator('#plot [aria-label^="1992 "]').count()
            bar(2002)
            assert ev("selectedTile.r[3]===2867")
            click('.incomplete summary')
            click('.incomplete [data-y="1992"]')
            assert ev("selectedTile.fragment && selectedTile.r[3]===24")
            print('Lens, Icogne and Părteștii de Jos verified',flush=True)
        assert not errors,errors
        print(width,'Szentes, Debrecen and Salonta verified',flush=True)
        p.close()
    browser.close()
