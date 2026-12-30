"""Exercise reused outlines, provenance, fixed controls and dated municipal maps."""
from pathlib import Path
import csv,sys
from playwright.sync_api import sync_playwright

url=Path(sys.argv[1] if len(sys.argv)>1 else '../index.html').resolve().as_uri()
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for width,height in [(1420,930),(390,844),(320,780),(1024,760)]:
        mobile=width<500
        p=browser.new_page(viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        p.context.set_offline(True)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(url+'#transylvania-1920-areas')
        p.wait_for_selector('#loading',state='hidden',timeout=60000)
        ev=p.evaluate
        def sync():
            p.wait_for_function('!drawId && !dirty')
        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()
        def plot(t):
            click(f'#plot [aria-label^="{t}"]')
        def pos():
            return ev("""()=>{
                const r=s=>document.querySelector(s)?.getBoundingClientRect();
                const y=s=>r(s).top-r('#detail').top;
                if(r('#other')&&r('#more')&&(y('#other')!==y('#more')||
                    r('#other').left<r('#more').right))throw Error('Control overlap');
                if(document.body.scrollWidth>innerWidth+1)throw Error('Overflow');
                return [y('.measureActions'),y('#plot')]
            }""")
        sync()
        click('#layers');p.select_option('#reference','historic');click('#layers')
        assert ev('!officialFirst')
        assert ev("""()=>{
            const linked=(a,p)=>(a.parts||[a]).some(q=>q.p===p);
            return [['RO665362','M3908009',1086,5399,299],['RO674396','M3909005',1008,1297,1961],
              ['RO684496','M3909006',965,5576,0]].every(([south,north,a,b,earlier])=>{
                const q=byID.get(south),p=byID.get(north),x=tileByPlace.get(q),y=tileByPlace.get(p);
                const contains=(g,t)=>g.paths.some(f=>queryPath.isPointInPath(f.p,t.x,t.y,'evenodd'));
                const series=tileHistory(geometryID(x),x,false).profile;
                return x.r[3]===a&&y.r[3]===b&&x.outline.divided&&x.outline.trimmed&&y.outline.trimmed&&
                  contains(x.outline,q)&&!contains(y.outline,q)&&contains(y.outline,p)&&!contains(x.outline,p)&&
                  linked(x,q)&&linked(y,p)&&!series[5].some(r=>r[0]===1910||r[0]===1921)&&
                  (series[5].find(r=>r[0]===1900)?.[3]||0)===earlier&&
                  series[5].some(r=>r[0]===1920&&r[3]===a)
              })
        }""")
        assert ev("mapStyle==='area'&&grouped&&areaHits.length>3000&&selected[6]==='M5700001'")
        assert '1910 outlines' in p.inner_text('#carto')
        assert '1910 GISta outline for 1920 data' in p.inner_text('#detail')
        assert ev("""()=>{
            const rows=all.filter(a=>a.r[2].startsWith('v')&&a.r[0]===1920);
            const parts=mapped.flatMap(a=>a.parts||[a]).filter(a=>a.r[2].startsWith('v')&&a.r[0]===1920);
            const recovered=rows.find(a=>a.p[6]==='M5507012');
            return parts.length===3948&&new Set(parts.map(a=>a.p)).size===3948&&
              recovered?.r[3]===657&&recovered.outline.year===1910&&rows.length===3948 && rows.filter(borrowed).length===3943 &&
              !rows.find(a=>a.p[6]==='RO662134').outline
        }""")
        assert ev("""()=>{
            const test={6:'_test'};
            attachBoundary('_test',1930,'later',[{}]);
            attachBoundary('_test',1910,'earlier',[{}]);
            const years=[1910,1920,1921,1930].map(t=>boundaryFor(test,[t]).year);
            outlines.delete('_test');
            return years.join(',')==='1910,1910,1930,1930'
        }""")
        for view in ['area','pie']:
            if view=='pie':click('#pies')
            heights=[]
            for t in (1910,1920,1930,1948,1977,1992):
                plot(t)
                heights.append(pos())
                if t==1910:
                    assert '60,808' in p.inner_text('#detail') and not p.is_visible('#other')
                    assert '1910 outlines' not in p.inner_text('#carto')
                    ev("window.cluj1910=all.find(a=>a.p===selected).outline")
                    ev("window.col1910=mixColor(choose(selected,year))")
                if t==1920:
                    assert '83,542' in p.inner_text('#detail') and not p.is_visible('#other')
                    assert ev("grouped && all.find(a=>a.p===selected).outline===window.cluj1910 && window.col1910!==mixColor(choose(selected,year))")
            assert 'View mother tongue' in p.inner_text('#other')
            assert '74,871' in p.inner_text('#detail')
            click('#other')
            heights.append(pos())
            assert '74,591' in p.inner_text('#detail') and 'View ethnicity' in p.inner_text('#other')
            click('#other')
            heights.append(pos())
            assert all(y==heights[0] for y in heights),(width,view,heights)
            click('#more')
            assert p.locator('#detail .share').count()>4
            click('#more')
            assert pos()==heights[0]
            print(width,view,'fixed button row and chart',heights[0],flush=True)
        if width==1420:
            click('#download')
            with p.expect_download() as downloaded:click('#saveHistory')
            with open(downloaded.value.path(),encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
            assert all(r['outline_year']=='1910' and r['outline_source']=='GISta' and
                       r['outline_reused']==('no' if r['year']=='1910' else 'yes') for r in rows)
            p.select_option('#jump','switzerland-1880')
            click('#areas')
            assert ev("all.filter(a=>a.p.swiss&&a.outline.year===1880).length===3190&&areaHits.length>2900")
            assert 'Swiss FSO' in p.inner_text('#detail')
            click('#period');click('#ten');click('#period')
            assert ev("preferredYear===1880&&grouped&&windowSize===10")
            click('#plot [aria-label^="1888 "]')
            assert ev("all.filter(a=>a.p.swiss&&a.outline.year===1888).length===3188&&all.filter(a=>a.p.swiss).length===3188")
            p.select_option('#jump','switzerland-2000');sync()
            assert ev("all.filter(a=>a.p.swiss&&a.outline.year===2000).length===2896")
            print('Area links, year selection, CSV provenance and Swiss boundaries OK',flush=True)
        assert not errors,errors
        p.close()
    browser.close()
