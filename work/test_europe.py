"""Verify the additional layers through the map controls in both area modes."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()

with sync_playwright() as pw:
    for w,h in [(1400,950),(390,844)]:
        mobile=w<500
        p=atlas_page(pw, url, viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        if url.startswith('file:'):p.context.set_offline(True)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        p.goto(url+'#greece-1928',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        ev=p.evaluate
        def sync():
            wait_for_map(p, '!motion&&!drawId&&!dirty&&!sliding',timeout=30000)
        def click(s):
            (p.tap if mobile else p.click)(s,timeout=10000)
            sync()
        def visit(k):
            p.select_option('#jump',k)
            sync()
        def totals(co):
            return ev("""co=>{
              const a=mapped.filter(x=>x.outline?.co===co);
              const parts=a.flatMap(q=>q.parts||[q]);
              if(a.some(x=>x.r[3]!==responseTotal(x.r[4]))||new Set(a.map(geometryID)).size!==a.length||
                 new Set(parts.map(x=>x.p)).size!==parts.length)throw Error('Invalid map totals for '+co);
              return [a.length,a.reduce((n,x)=>n+x.r[3],0)]
            }""",co)
        sync()
        assert ev("choose(selected,year)[3]===244680&&all.filter(a=>a.r[2]==='+GR1928L').length===49")
        assert ev("all.filter(a=>a.r[2]==='+GR1928L').every(a=>displayBoundary(a.p,a.r)?.co==='EL')")
        ev("window.pieShape=selectedBoundary()")
        click('#areas')
        assert ev("selectedTile.outline===pieShape")
        assert totals('EL')==[34,6204684],totals('EL')
        assert ev("selectedTile.r[3]===539986")
        click('#historic')
        assert ev("selectedTile.r[3]===539986")
        click('#plot [aria-label^="1951 "]')
        assert totals('EL')==[35,7632801]
        assert ev("document.body.scrollWidth<=innerWidth+1")
        print(w,'Greek municipalities, prefectures and mother tongue checked',flush=True)
        visit('slovakia-1930')
        click('#areas')
        assert ev("selectedTile.r[3]===123844&&selectedTile.outline.source==='GISta'")
        click('#historic')
        assert ev("comparison.id==='USK21_bratislava'&&!selectedTile&&Math.abs(rejectedAreas.get(comparison.id).share-.1921)<.001")
        click('#plot [aria-label^="2021 "]')
        assert ev("selectedTile.r[3]===475503&&comparison.id==='USK21_bratislava'")
        for mode in ('historic','areas'):
            click('#'+mode)
            assert ev("tileByID.get('USK21_kosice')?.r[3]===229040 && selectedTile.r[3]===475503")
        click('#historic')
        assert totals('MK')==[71,1836713]
        assert ev("tileByID.get('UMK11_skopje')?.r[3]===526502")
        visit('yugoslavia-1961')
        assert ev("comparison.id==='URS21_belgrade'&&selectedTile.r[3]===908879")
        print(w,'Bratislava, Košice, Skopje and Belgrade return and outline checks passed',flush=True)
        for key,co,count,fixed,n in [
            ('finland-2025','FI',308,8,5652881),
            ('moldova-2024','MD',35,35,2409207),
            ('bosnia-2013','BA',142,138,3531159),
            ('kosovo-2024','XK',38,38,1585566),
            ('montenegro-2023','ME',23,21,623633)
        ]:
            visit(key)
            click('#pies')
            assert ev("mapStyle==='pie'&&!!choose(selected,year)&&all.every(a=>!a.p[6].startsWith('TOTU')||a.p[6].startsWith('TOTUAL23_'))")
            if co=='BA':
                assert ev("all.filter(a=>a.r[2]==='BA2013'&&displayBoundary(a.p,a.r)?.co==='BA').length>=2458")
            for mode,size in [('areas',count),('historic',fixed)]:
                click('#'+mode)
                v=totals(co)
                print(w,key,mode,v,ev('[selectedTile?.p[0],selectedTile?.r[3]]'),flush=True)
                assert v==[size,n],(key,v)
                assert ev("!!selectedTile&&hit.every(s=>s.area)&&!document.querySelector('.donut')&&document.body.scrollWidth<=innerWidth+1")
                if co=='FI':
                    expected=[694392,40] if mode=='areas' else [1821533,47]
                    current=ev("[selectedTile.r[3],comparison.profile[5].length]")
                    assert current==expected,current
                else:
                    assert ev("selectedTile.r[1]==='N'")
                    click('#other')
                    assert totals(co)==[size,n]
                    assert ev("selectedTile.r[1]==='L'")
                    click('#other')
            if co=='MD':
                assert ev('selectedTile.r[3]===720128')
                click('#plot [aria-label^="2014 "]')
                assert totals('MD')==[35,2804801] and ev("selectedTile.r[3]===469402")
                assert 'undercounted' in p.inner_text('#detail')
                click('#pies')
                assert ev("choose(byID.get('MD618426'),year)[3]===339079")
            if co=='BA':
                assert ev("selectedTile.p[0]==='Sarajevo'&&selectedTile.r[3]===342254")
                click('#plot [aria-label^="1991 "]')
                assert ev("selectedTile.outline===fixedOutlines.get('UBA13_sarajevo')")
        if not mobile:
            visit('ukraine-2001')
            for mode in ('pies','areas','historic'):
                click('#'+mode)
                a=ev("""()=>{
                  const q=mapped.flatMap(a=>a.parts||[a]).filter(a=>a.r[2]==='wUA01');
                  return [q.length,new Set(q.map(a=>a.p)).size,q.reduce((n,a)=>n+a.r[3],0)]
                }""")
                assert a==[29186,29186,46988482],(mode,a)
                print('Ukrainian settlement observations',mode,a,flush=True)
        assert not errors,errors
        p.context.close()
