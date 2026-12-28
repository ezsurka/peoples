"""Verify the administrative reference, pooling and switch to historic boundaries."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for width,height in [(1360,905),(390,844)]:
        mobile=width<500
        p=browser.new_page(viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#romania-2021-areas',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        p.context.set_offline(True)
        ev=p.evaluate
        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding')
        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()
        def choose(s,k):
            p.select_option(s,k)
            sync()
        def layer(s,k):
            click('#layers');choose(s,k);click('#layers')
        sync()
        assert ev("officialFirst&&mapStyle==='area'&&selectedTile.outline.unit==='URO21_179132'")
        assert ev("areaHits.length>1500&&hit.every(a=>a.area)&&!document.querySelector('.donut')")
        for country,label,n,total,m in [('RO','romania',3181,19053815,'N'),('PL','poland',2477,38036118,'X')]:
            if country=='PL':choose('#jump','poland-2021')
            click('#period');click('#single')
            if p.is_visible('#periodPopup'):click('#period')
            for measure in (m,'L'):
                if measure=='L':layer('#basis','lang')
                res=ev("""co=>{
                  const units=mapped.filter(a=>a.outline.co===co);
                  return [year,units.length,new Set(units.map(a=>a.outline.unit)).size,
                    units.reduce((s,a)=>s+a.r[3],0),[...new Set(units.map(a=>a.r[1]))],
                    units.every(a=>a.outline.year===2021&&a.outline.source==='GISCO'&&areaCount(a)===1)]
                }""",country)
                if not res[-1]:
                    print(ev("""co=>mapped.filter(a=>a.outline.co===co&&(a.outline.year!==2021||a.outline.source!=='GISCO'||areaCount(a)!==1)).slice(0,5).map(a=>[a.outline.unit,a.outline.year,a.outline.source,areaCount(a)])""",country))
                assert res==[2021,n,n,total,[measure],True],res
            print(width,label,'official units, both questions, population verified',flush=True)
        choose('#jump','gurani-2011')
        assert ev("selectedTile.p[6]==='M3717018' && selectedTile.r[3]===618")
        click('#historic')
        assert ev("""selectedTile?.outline.unit==='URO21_30336'&&selectedTile.parts.length===8&&
          selectedTile.r[3]===3511&&tileByPlace.get(byID.get('M3717015'))===selectedTile&&
          new Map(pairs(selectedTile.r[4])).get('ro')===3210""")
        assert 'Pietroasa' in p.inner_text('#detail h2') and '6 local tiles · 1910 GISta' in p.inner_text('#detail')
        click('#members summary')
        assert 'Gurani' in p.inner_text('#members') and 'Cociuba Mică' in p.inner_text('#members')
        click('#areas')
        layer('#reference','historic')
        assert ev("""!officialFirst&&selectedTile?.p[6]==='M3717018'&&selectedTile.r[3]===618&&
          selectedTile.outline.source==='GISta'&&tileByID.get('M3717015').r[3]===518""")
        layer('#reference','official')
        assert ev("selectedTile?.r[3]===618")
        click('#pies')
        assert ev("selected[6]==='M3717018'&&choose(selected,year)[3]===618")
        click('#areas')
        choose('#jump','apuseni-1966')
        assert ev("""['RO679640','RO678612'].every(k=>{
          const a=tileByPlace.get(byID.get(k));return a.p[6]==='M6204004'&&a.parts.length===15&&a.r[3]===3049
        })""")
        assert ev("document.body.scrollWidth<=innerWidth+1")
        print(width,'Pietroasa, Gurani, Cociuba Mică, Apuseni and reference switch verified',flush=True)
        if not mobile:
            result=ev("""()=>{
              let dates=0,allAreas=0,assigned=0;
              const regions=new Set();
              for(const t of years){
                const observations=byYear[t].map(p=>{const r=choose(p,t,false,'area');
                  return r?{p,r,outline:boundaryFor(p,r)}:null}).filter(Boolean);
                const a=areaPlan(observations),rows=a.flatMap(q=>q.parts||[q]);
                if(new Set(a.map(q=>geometryID(q))).size!==a.length||new Set(a.map(q=>q.outline)).size!==a.length||
                   new Set(rows.map(q=>q.p)).size!==rows.length)throw Error('Repeated area or entry in '+t);
                if(t===1900){
                  // The 1900 volume covers land outside modern Hungary.
                  // All settlements have local tiles. The land and border
                  // filters exclude some in the historic comparison.
                  if(rows.filter(q=>q.r[2]==='h00').length!==3907)throw Error('Missing local returns');
                  const h=poolHistoric(areaPlan(observations,true)).flatMap(q=>q.parts||[q]).filter(q=>q.r[2]==='h00');
                  if(h.length!==3881||!h.some(q=>q.p[0]==='Grabovac'))throw Error('Missing 1900 locations '+h.length)
                }
                if(t===1941){
                  // Budinci has its own local return and belongs to
                  // Šalovci only in the historic comparison.
                  const village=a.find(q=>geometryID(q)==='M0908007');
                  const historic=poolHistoric(areaPlan(observations,true));
                  const unit=historic.find(q=>geometryID(q)==='USI21_033');
                  if(village?.r[3]!==265||a.some(q=>geometryID(q)==='USI21_033')||
                     unit?.r[3]!==3109||unit.parts.filter(q=>q.p[0]==='Budinci').length!==1||
                     historic.some(q=>geometryID(q)==='M0908007'))throw Error('Mixed layers in Šalovci')
                }
                if(a.length)dates++;
                for(const tile of a)if(tile.outline.unit)regions.add(tile.outline.co);
                allAreas+=a.length;assigned+=rows.length
              }
              return [dates,allAreas,assigned,regions.size]
            }""")
            assert result==[71,305069,456708,29],result
            print('Distinct areas and contributors across all dates',result,flush=True)
        assert not errors,errors
        p.close()
    browser.close()
