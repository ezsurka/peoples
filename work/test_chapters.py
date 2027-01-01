"""Exercise the same map modes, year changes and sources in both regional editions."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page

root=sys.argv[1] if len(sys.argv)>1 else '../'
web=root.startswith(('http://','https://'))
expected={
    'Poland-1921-1931':{
        1921:([264,25384474],[204,25384474],183706),
        1931:([260,31915779],[213,31915779],219286)},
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
            assert ev("$('railways').checked && railwayBlocks.length && grouped && windowSize===10")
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
            # The comparison retains its reference even when the displayed
            # local polygons change through the two-to-one merger.
            ev("""window.pinned=selectedTile.comparisonID;
                window.refs=new Map(mapped.map(a=>[geometryID(a),a.outline.base||a.outline]));
                window.shown=new Map()""")
            for t in reversed(rows):
                if ev('year')!=t:click('#prev')
                page.wait_for_function(ready)
                end = t // 10 * 10 + 9
                assert ev("[railwayCutoff(),$('railYear').textContent]") == [end,'≤ '+str(end)]
                assert ev('[year,selectedTile?.r[3],pinned===selectedTile?.comparisonID]')==[t,rows[t][2],True]
                if not pl and t<2021:
                    assert ev('selectedTile.parts.length')==2
                    assert ev('new Set(selectedTile.parts.map(a=>a.p[6])).size')==2
            # Check every displayed group, total and unique member.
            for s in ('areas','historic','pies'):
                click('#'+s)
                page.wait_for_function(ready)
                for t,(local,historic,selected) in rows.items():
                    ev('t=>changeYear(t)',t)
                    page.wait_for_function(ready)
                    check=ev("""()=>{
                      const ids=new Set(),used=new Set();
                      if(requestedStyle==='area')shown.set(year,new Map(mapped.map(a=>[geometryID(a),a.outline.paths])));
                      for(const a of mapped){
                        if(responseTotal(a.r[4])!==a.r[3])throw Error('breakdown');
                        if(historicTiles){
                          if(refs.get(geometryID(a))!==(a.outline.base||a.outline))throw Error('changed reference');
                          for(const part of a.drawnFrom){
                            const id=geometryID(part);
                            if(used.has(id)||shown.get(year).get(id)!==part.outline.paths)
                              throw Error('unmatched local shape '+id);
                            used.add(id)
                          }
                        }
                        for(const part of a.parts||[a]){
                          if(ids.has(part.p[6]))throw Error('duplicate place');
                          ids.add(part.p[6])
                        }
                      }
                      if(historicTiles&&used.size!==shown.get(year).size)throw Error('unused local shape');
                      return [mapped.length,mapped.reduce((n,a)=>n+a.r[3],0)]
                    }""")
                    assert check==(historic if s=='historic'else local),(name,s,t,check)
                    if pl and s=='historic' and t==1921:
                        assert ev("""()=>{
                          const a=tileByID.get('DHF_7328');
                          const b=tileByID.get('DHF_8607');
                          return a.parts.length===10&&a.drawnFrom.length===10&&a.r[3]===695475&&
                            b.parts.length===11&&b.drawnFrom.length===11&&b.r[3]===1298270
                        }""")
                    assert not errors,errors[:1]
            click('#historic')
            page.wait_for_function(ready)
            if pl:
                assert ev("fixedOutlines.size===213 && !!db.fixed.units['DHF_8401']")
                assert ev("tileByID.get('DHF_7312').r[3]===219286")
                assert ev("tileByID.get('DHF_7328').parts.length===6")
            click('#data');click('#sources')
            assert page.locator('#modalContent a[download]').count()==1
            click('#dismiss')
            click('#download')
            assert page.locator('#saveSheet').count()==0
            click('#dismiss')
            assert page.locator('#nameLanguage option').first.text_content()=='English'
            language='pl' if pl else 'it'
            page.select_option('#nameLanguage',language)
            page.wait_for_function('lang=>nameLanguage===lang',arg=language)
            page.wait_for_function(ready)
            assert ev('document.documentElement.lang')==language
            assert page.get_attribute('#cens','data-href').endswith('#galicia-1900-areas' if pl else '#tyrol-2024-areas')
            click('#data');click('#sources')
            assert page.inner_text('#modalHead h2')==('Źródła i metody' if pl else 'Fonti e metodi')
            click('#dismiss')
            assert not errors,errors[:1]
            print(w,name,'all dates, totals, three views, stable references and local polygons verified')
            page.context.close()
