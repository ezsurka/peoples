"""Exercise the same map modes, year changes and sources in both regional editions."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page

root=sys.argv[1] if len(sys.argv)>1 else '../'
web=root.startswith(('http://','https://'))
expected={
    'Poland-1921-1931':{
        1921:([264,25384474],[204,25384474],936713),
        1931:([260,31915779],[213,31915779],1171898)},
    'Trentino-2001-2021':{
        2001:([11,10415],[10,10415],2860),
        2011:([11,11159],[10,11159],3345),
        2021:([10,11278],[10,11278],3576)}
}

with sync_playwright() as pw:
    for w,h in [(1350,920),(390,850)]:
        for name,rows in expected.items():
            pl=name.startswith('Poland')
            page=atlas_page(pw, root, viewport={'width':w,'height':h},is_mobile=w<500,has_touch=w<500)
            page.set_default_timeout(14500)
            errors=[]
            page.on('pageerror',lambda e: errors.append(e.stack))
            url=root.rstrip('/')+'/'+name.lower()+'.html' if web else (Path(root)/(name+'.html')).resolve().as_uri()
            ready='!drawId&&!dirty&&!motion'
            if not web:page.context.set_offline(True)
            page.goto(url+('#districts-1931-historic' if pl else '#trentino-2021-historic'),timeout=80000)
            page.wait_for_selector('#loading',state='hidden',timeout=80000)
            ev=page.evaluate
            click=page.tap if w<500 else page.click
            page.wait_for_function(ready)
            assert not page.is_visible('#dialog')
            assert ev("!$('relief') && $('rivers').checked && hydroPaths.length && modernPaths.length && cPaths.length")
            click('#guide')
            assert ev("""[...document.querySelectorAll('#atlasGuide .guideSample')]
                .map(sample=>sample.parentElement.dataset.tool)""")==['pies','areas','historic']
            assert not page.is_visible('#guideAuto')
            click('#openMap')
            assert ev('[years,steps]')==[list(rows),list(rows)]
            assert ev("historicTiles&&!!selectedTile")
            assert ev("document.body.scrollWidth<=innerWidth+1")
            if len(sys.argv)>2:
                page.screenshot(path=sys.argv[2]+'/'+name+str(w)+'.png')
            assert ev("$('plot').children.length")==len(rows)
            # Use the visible timeline. An unchanged fixed outline must be
            # shared across all years, even through the two-to-one merger.
            ev("window.pinned=selectedTile.outline;window.refs=new Map(mapped.map(a=>[geometryID(a),a.outline]))")
            for t in reversed(rows):
                if ev('year')!=t:click('#prev')
                page.wait_for_function(ready)
                assert ev('[year,selectedTile?.r[3],pinned===selectedTile?.outline]')==[t,rows[t][2],True]
                if not pl and t<2021:
                    assert ev('selectedTile.parts.length')==2
                    assert ev('new Set(selectedTile.parts.map(a=>a.p[6])).size')==2
            # Check every displayed group, total and unique member.
            for s in ('historic','pies','areas'):
                click('#'+s)
                page.wait_for_function(ready)
                for t,(local,historic,selected) in rows.items():
                    ev('t=>changeYear(t)',t)
                    page.wait_for_function(ready)
                    check=ev("""()=>{
                      const ids=new Set();
                      for(const a of mapped){
                        if(responseTotal(a.r[4])!==a.r[3])throw Error('breakdown');
                        if(historicTiles&&refs.get(geometryID(a))!==a.outline)throw Error('changed shape');
                        for(const part of a.parts||[a]){
                          if(ids.has(part.p[6]))throw Error('duplicate place');
                          ids.add(part.p[6])
                        }
                      }
                      return [mapped.length,mapped.reduce((n,a)=>n+a.r[3],0)]
                    }""")
                    assert check==(historic if s=='historic'else local),(name,s,t,check)
                    if pl and s=='historic' and t==1921:
                        assert ev("""()=>{
                          const a=tileByID.get('DHF_8607');
                          return a?.partial&&a.parts.length===11&&a.r[3]===1298270&&
                            Math.abs(a.landShare-.742280167)<1e-8&&
                            Object.keys(db.incomplete).filter(id=>!tileByID.has(id)).length===9
                        }""")
                    assert not errors,errors[:1]
            click('#historic')
            page.wait_for_function(ready)
            if pl:
                assert ev("fixedOutlines.size===213&&db.fixed.units['DHF_8401'].length===1")
                assert ev("tileByID.get('DHF_8401').r[3]===1171898")
                assert ev("tileByID.get(fixedID('D31_7104')).parts.length===2")
                assert ev("tileByID.get(fixedID('D21_7215')).r[3]===228349")
            click('#data');click('#sources')
            assert page.locator('#modalContent a[download]').count()==1
            click('#dismiss')
            click('#download')
            assert page.locator('#saveSheet').count()==0
            click('#dismiss')
            assert page.locator('#nameLanguage option').first.text_content()=='English'
            language='pl' if pl else 'it'
            page.select_option('#nameLanguage',language)
            page.wait_for_function(ready)
            assert ev('document.documentElement.lang')==language
            assert page.inner_text('#cens')==('Cała Europa' if pl else 'Tutta l’Europa')
            click('#data');click('#sources')
            assert page.inner_text('#modalHead h2')==('Źródła i metody' if pl else 'Fonti e metodi')
            click('#dismiss')
            assert not errors,errors[:1]
            print(w,name,'all dates, totals, three views, fixed outlines and sources verified')
            page.context.close()
