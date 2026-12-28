"""Trace village history, area counts, sources and column order through the map."""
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
        p.goto(url+'#santandrei-1910-historic',timeout=90000)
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

        def check(id,t,n,parts):
            v=ev("""()=>[comparison?.id,selectedTile?.r[0],selectedTile?.r[3],
                  groupTotal(selectedTile.r),selectedTile.outline.unit,selectedTile.parts?.length]""")
            print(width,v,flush=True)
            assert v==[id,t,n,n,id,parts]
            assert f'{n:,}' in p.inner_text('#detail')
            if id=='URO21_26653':
                assert ev("areaName(selectedTile)")==p.inner_text('#detail h2')=='Palota'

        def stack():
            # DOM starts at the top. Published counts must not be merged.
            assert ev("""()=>{
              const list=[...document.querySelectorAll('#plot button')];
              const both=list.filter(b=>b.querySelector('[data-group="hu"]')&&b.querySelector('[data-group="jw"]'));
              return both.length>=2&&both.every(b=>{
                 const h=b.querySelector('[data-group="hu"]'),j=b.querySelector('[data-group="jw"]');
                 return h.previousElementSibling===j&&Math.abs(h.getBoundingClientRect().top-j.getBoundingClientRect().bottom)<.2
              })
            }""")

        unit='URO21_26653'
        sync()
        check(unit,1910,643,1)
        assert ev("""()=>selectedTile.outline.fineTiles.join()==='M3709037'&&
            tileByID.get('URO21_26564').outline.fineTiles.includes('M3709006')&&
            areaName(tileByID.get('URO21_26564'))==='Oradea'&&
            labelPoint(selectedTile)===byID.get('M3709037')""")
        p.select_option('#nameLanguage','hu')
        sync()
        assert ev("areaName(selectedTile)")==p.inner_text('#detail h2')=='Újpalota'
        assert 'Palota' in p.inner_text('#placeAliases')
        p.select_option('#nameLanguage','en')
        sync()
        for fine in (False,True):
            click('#layers');click('#finer');click('#layers')
            assert ev("finerBorders")==fine
            check(unit,1910,643,1)
        bar(2021)
        assert p.inner_text('#detail h2')=='Palota' and ev("selectedTile.r[3]")==9025
        bar(1910)
        check(unit,1910,643,1)
        assert ev("visibleTile.r[3]===643 && selectedTile.parts[0].p[6]==='M3709037'")
        assert ev("Object.fromEntries(pairs(selectedTile.r[4]))")=={'hu':147,'ro':48,'de':446,'sk':2}
        assert ev("fullHistory(comparison.profile).slice(0,12).map(r=>r[3])")==[512,612,649,643,607,620,620,2901,799,881,983,566]
        assert ev('''()=>{
            const history=tileHistory('URO21_26564',null,true);
            return [...history.profile.areas.values()].filter(a=>[1910,1930].includes(a.r[0]))
              .map(a=>a.parts.filter(q=>q.p[6]==='M3709006').map(q=>q.r[3]))
        }''')==[[1881],[4262],[4262]]
        click('#members summary')
        assert 'Palota' in p.inner_text('#members') and 'Sântandrei' not in p.inner_text('#members')
        click('#members summary')
        if not mobile:
            for button in ('saveHistory','saveView','saveEntries'):
                click('#download')
                with p.expect_download() as save:
                    click('#'+button)
                with open(save.value.path(),encoding='utf-8-sig') as f:
                    rows=[r for r in csv.DictReader(f) if r['fixed_area_id']==unit and r['year']=='1910']
                assert rows
                if button=='saveEntries':
                    assert {(r['place'],r['population']) for r in rows}=={('Palota','643')}
                else:
                    assert all(r['place']=='Palota' and r['other_name']=='Újpalota' and
                               r['atlas_id']=='M3709037' and r['population']=='643' and
                               r['entry_ids']=='M3709037' for r in rows)
            click('#areas')
            assert p.inner_text('#detail h2')=='Palota'
            xy=ev("""()=>{const b=$('symbols').getBoundingClientRect();
              const v=byID.get('M3709037'),[x,y]=screen(v.x,v.y);
              for(let d=0;d<120;d+=4)for(let [x0,y0] of [[x+d,y],[x-d,y],[x,y+d],[x,y-d]]){
                if(at(x0,y0)?.p[6]==='M3709037')return [b.left+x0,b.top+y0]
              }
              throw Error('Palota missing from the map')}""")
            p.mouse.click(*xy)
            sync()
            assert ev("selected[6]==='M3709037' && visibleTile.r[3]===643")
            click('#historic')
            check(unit,1910,643,1)
            p.mouse.move(*xy)
            assert p.inner_text('#hint strong')=='Palota'
            p.mouse.click(*xy)
            sync()
            check(unit,1910,643,1)
        bar(1920)
        check(unit,1920,607,1)
        assert 'Ioșia' not in p.inner_text('#detail')
        bar(1930)
        check(unit,1930,620,1)
        assert ev("Object.fromEntries(pairs(selectedTile.r[4]))")=={'de':479,'ro':82,'hu':42,'ot':16,'sk':1}
        click('#other')
        check(unit,1930,620,1)
        assert ev("selectedTile.r[1]==='L'&&new Map(pairs(selectedTile.r[4])).get('de')===478")
        click('#other')
        # Click inside Sântandrei's local tile, which belongs to the Oradea outline.
        p.locator('#symbols').scroll_into_view_if_needed()
        xy=ev('''()=>{
            const v=byID.get('M3709006'),[x,y]=screen(v.x,v.y),b=$('symbols').getBoundingClientRect();
            if(at(x,y)===tileByID.get('URO21_26564'))return [b.left+x,b.top+y]
        }''')
        assert xy,xy
        (p.touchscreen.tap if mobile else p.mouse.click)(*xy)
        sync()
        check('URO21_26564',1930,93092,4)
        assert ev("selectedTile.parts.filter(a=>a.p[6]==='M3709006').map(a=>a.r[3])")==[4262]
        assert ev("new Map(pairs(selectedTile.r[4])).get('jw')===14843")
        if not mobile:
            click('#download')
            with p.expect_download() as save:
                click('#saveEntries')
            with open(save.value.path(),encoding='utf-8-sig') as f:
                rows=[r for r in csv.DictReader(f) if r['atlas_id']=='M3709006']
            assert {r['fixed_area_id'] for r in rows}=={'URO21_26564'}
            assert sum(int(r['count']) for r in rows)==4262
        click('#members summary')
        assert '61.04%' in p.inner_text('#members') and 'Varga p. 135' in p.inner_text('#members')
        click('[data-notes="M3709006"]')
        assert 'Ioșia' in p.inner_text('#modalContent') and 'GISta' in p.inner_text('#modalContent')
        click('#dismiss')
        click('#members summary')
        click('#percent')
        stack()
        click('#other')
        check('URO21_26564',1930,93092,4)
        click('#other')
        click('#number')
        stack()
        p.select_option('#jump','tamaseu-2002')
        sync()
        unit='RO56_M3709004'
        check(unit,2002,5870,6)
        assert ev("""()=>{
            const parts=selectedTile.parts.filter(a=>['Niuved','Parhida','Satu Nou','Tămășeu'].includes(a.p[0]));
            const r=mergeArea(parts);
            return r[3]===2010&&Object.fromEntries(pairs(r[4])).hu===1637
        }""")
        click('#members summary')
        click('[data-notes="M3714021"]')
        assert all(t in p.inner_text('#modalContent') for t in ('1,020','Biharia','Varga','25'))
        click('#dismiss')
        click('#members summary')
        click('#other')
        check(unit,2002,5870,6)
        assert ev("""()=>{
           const parts=selectedTile.parts.filter(a=>['Niuved','Parhida','Satu Nou','Tămășeu'].includes(a.p[0]));
           return Object.fromEntries(pairs(mergeArea(parts)[4]))
        }""")=={'hu':1681,'ro':313,'rm':14,'su':2}
        click('#other')
        for t,n in [(1992,1993),(2011,2019),(2002,2010)]:
            bar(t)
            assert ev("""()=>selectedTile.parts.filter(a=>['Niuved','Parhida','Satu Nou','Tămășeu'].includes(a.p[0]))
                      .reduce((n,a)=>n+a.r[3],0)""")==n
        if not mobile:
            click('#download')
            with p.expect_download() as save:
                click('#saveHistory')
            with open(save.value.path(),encoding='utf-8-sig') as f:
                rows=[r for r in csv.DictReader(f) if r['year']=='2002']
            assert rows and all(r['population']=='5870' and r['entry_count']=='6' for r in rows)
            measures={r['measure'] for r in rows}
            assert len(measures)==2 and all(sum(int(r['count']) for r in rows if r['measure']==m)==5870 for m in measures)
        click('#pies')
        assert ev("choose(selected,year)[3]===1020")
        click('#historic')
        check(unit,2002,5870,6)
        assert not errors,errors
        print(width,'Sântandrei, Palota, Tămășeu and history column order verified',flush=True)
        p.close()
    browser.close()
