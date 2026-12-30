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
        # Exercise the optional survey layer explicitly.
        ev("$('finer').click()")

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
                assert ev("areaName(selectedTile)")==p.inner_text('#detail h2')=='Sântandrei'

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
        check(unit,1910,2524,2)
        assert ev("""()=>selectedTile.outline.fineTiles.join()==='M3709006,M3709037'&&
            !tileByID.get('URO21_26564').outline.fineTiles.includes('M3709006')&&
            areaName(tileByID.get('URO21_26564'))==='Oradea'&&
            labelPoint(selectedTile)===byID.get('M3709006')""")
        p.select_option('#nameLanguage','hu')
        sync()
        assert ev("areaName(selectedTile)")==p.inner_text('#detail h2')=='Biharszentandrás'
        assert 'Sântandrei' in p.inner_text('#placeAliases')
        assert '20 km-en belül' in p.text_content('#detail .edgeSource')
        assert 'Névegyezés' in p.text_content('#members')
        p.select_option('#nameLanguage','ro')
        sync()
        assert 'Pe o rază de 20 km' in p.text_content('#detail .edgeSource')
        assert 'Potrivire de nume' in p.text_content('#members')
        assert ev("[comparison.id,selectedTile.r[0],selectedTile.r[3]]")==[unit,1910,2524]
        p.select_option('#nameLanguage','en')
        sync()
        for fine in (False,True):
            click('#layers');click('#finer');click('#layers')
            assert ev("finerBorders")==fine
            check(unit,1910,2524,2)
        bar(1956)
        assert p.inner_text('#detail h2')=='Sântandrei' and ev("selectedTile.r[3]")==2901
        bar(1966)
        check(unit,1966,3764,2)
        assert ev('''()=>{
            const a=tileByID.get('URO21_26653');
            return a.outline.fineTiles.join()==='M3709006,M3709037'&&
              ['M3709006','M3709037'].every(k=>{
                const v=byID.get(k);return at(...screen(v.x,v.y))===a&&tileByPlace.get(v)===a
              })&&!membersOf(tileByID.get('URO21_26564')).includes('M3709006')
        }''')
        bar(2021)
        assert p.inner_text('#detail h2')=='Sântandrei' and ev("selectedTile.r[3]")==9025
        bar(1910)
        check(unit,1910,2524,2)
        assert ev("visibleTile.r[3]===2524 && selectedTile.parts.find(a=>a.p[6]==='M3709037').r[3]===643")
        assert ev("Object.fromEntries(pairs(selectedTile.r[4]))")=={'hu':758,'ro':1268,'de':466,'sr':30,'sk':2}
        assert ev("""()=>!tileHistory('URO21_26564',null,true).profile.areas.values().toArray()
            .some(a=>a.parts?.some(q=>q.p[6]==='M3709006'))""")
        assert ev("fullHistory(comparison.profile).slice(0,12).map(r=>r[3])")==[1498,1871,2273,2524,1329,4882,2557,2901,3764,3982,3614,3980]
        click('#members summary')
        assert all(s in p.inner_text('#members') for s in ('Name match','38.13%','Varga p. 135','Palota','Sântandrei'))
        click('[data-notes="M3709006"]')
        assert 'Ioșia' in p.inner_text('#modalContent') and 'GISta' in p.inner_text('#modalContent')
        click('#dismiss')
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
                    assert {(r['place'],r['population']) for r in rows}=={('Sântandrei','1881'),('Palota','643')}
                else:
                    assert all(r['place']=='Sântandrei' and r['other_name']=='Biharszentandrás' and
                               r['atlas_id']=='M3709006' and r['population']=='2524' and
                               set(r['entry_ids'].split())=={'M3709006','M3709037'} for r in rows)
            click('#areas')
            assert p.inner_text('#detail h2')=='Sântandrei'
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
            check(unit,1910,2524,2)
            p.mouse.move(*xy)
            assert p.inner_text('#hint strong')=='Sântandrei'
            p.mouse.click(*xy)
            sync()
            check(unit,1910,2524,2)
        bar(1920)
        check(unit,1920,1329,2)
        assert 'Ioșia' in p.inner_text('#detail')
        stack()
        bar(1930)
        check(unit,1930,4882,2)
        assert ev("tileByID.get('URO21_26564').r[3]===88830")
        assert ev("selectedTile.parts.map(a=>a.r[3]).sort((a,b)=>a-b)")==[620,4262]
        if not mobile:
            click('#download')
            with p.expect_download() as save:
                click('#saveEntries')
            with open(save.value.path(),encoding='utf-8-sig') as f:
                rows=[r for r in csv.DictReader(f) if r['atlas_id']=='M3709006']
            assert {r['fixed_area_id'] for r in rows}=={unit}
            assert sum(int(r['count']) for r in rows)==4262
        assert ev("new Map(pairs(selectedTile.r[4])).get('jw')===27")
        click('#percent')
        stack()
        click('#other')
        assert ev("selectedTile.r[1]==='L'&&new Map(pairs(selectedTile.r[4])).get('yi')===11")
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
