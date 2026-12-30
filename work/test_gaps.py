"""Reproduce the two Arad screenshots and check the 1970–1980 map."""
import csv
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    p = atlas_page(pw, url, viewport={'width':1490,'height':930}, reduced_motion='reduce')
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    if url.startswith('file:'):
        p.context.set_offline(True)
    p.goto(url+'#arad-1977-areas',timeout=120000)
    p.wait_for_selector('#loading',state='hidden',timeout=120000)
    ev = p.evaluate

    def sync():
        wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding',timeout=30000)
        assert not errors,errors

    def click(selector):
        p.click(selector,timeout=10000)
        sync()

    def bar(year):
        click(f'#plot [aria-label^="{year} "]')

    sync()
    assert ev("""()=>{
        const seat=tileByID.get('M4400001'),village=tileByID.get('M4406006');
        const cells=['M4400001','M4401007','M4401015','M4709004','M4709015'];
        const parent=surveyEdition(fixedOutlines.get('URO21_9262'),1977);
        return periodTitle()==='1970–1980'&&seat===selectedTile&&seat.r[0]===1977&&seat.r[3]===171193&&
          seat.outline.joined.length===5&&cells.every(k=>localTile(byID.get(k))===seat)&&
          cells.slice(1).every(k=>!tileByID.has(k))&&village.r[3]===52&&
          landIntersection(seat.outline,[village.outline],y=>y)<1e-9&&
          landIntersection(parent,[seat.outline,village.outline],y=>y)>1-1e-9&&
          !gapTiles.some(a=>a.comparisonID==='URO21_9262')&&
          tileByID.get('M4406007').r[3]===12102&&!tileByID.has('M4406002')
    }""")
    assert 'Micălaca' in p.inner_text('#detail')
    click('#download')
    with p.expect_download() as save:
        click('#saveView')
    with open(save.value.path(),encoding='utf-8-sig') as file:
        rows=list(csv.DictReader(file))
    arad=[r for r in rows if r['outline_id']=='M4400001']
    assert sum(int(r['count']) for r in arad)==171193
    assert all(r['entry_count']=='1' and len(r['boundary_tiles'].split())==5 for r in arad)
    assert not any(r['outline_id']=='URO21_12876' for r in rows)
    assert {(r['outline_id'],r['population']) for r in rows if r['outline_id'] in
            ('M4401013','M4401014')}=={('M4401013','1299'),('M4401014','3628')}

    # Zimandu Nou has three observations in two tiles. Its unreported
    # third cell should inherit only the historic colour and source link.
    assert ev("""()=>{
        const a=gapTiles.find(a=>a.comparisonID==='URO21_12876');
        const parts=['M4401013','M4401014'].map(k=>tileByID.get(k));
        const land=parts.map(a=>a.outline);
        return a.context.join()==='X12'&&Math.abs(a.landShare-.212524607)<1e-8&&
          a.r[3]===4927&&parts[0].r[3]===1299&&parts[1].r[3]===3628&&
          !mapped.includes(a)&&!tileByID.has(a.comparisonID)&&
          landIntersection(a.outline,land,y=>y)<1e-9&&
          landIntersection(surveyEdition(fixedOutlines.get(a.comparisonID),1977),[...land,a.outline],y=>y)>1-1e-9
    }""")
    x,y=ev("""()=>{
        const lon=21.334,my=merc(46.293),[x,y]=screen(lon,my);
        const frame=$('map').getBoundingClientRect();
        const dates=censusCoverage({l:lon-.0002,r:lon+.0002,t:my-.0002,b:my+.0002});
        if(!dates.includes(1977)||!at(x,y)?.context?.includes('X12'))throw Error('Missing context');
        coverageKey='';refreshCoverage();
        return [x+frame.left,y+frame.top]
    }""")
    p.mouse.move(x,y)
    hint=p.inner_text('#hint')
    assert 'Historic area mix' in hint and 'No separate local return' in hint and '4,927' not in hint,hint
    p.mouse.click(x,y)
    sync()
    assert ev("historicTiles&&comparison.id==='URO21_12876'&&selectedTile.r[3]===4927&&!gapTiles.length")
    assert '21.3%' in p.inner_text('#detail') and '20%' in p.inner_text('#detail')
    # Exercise the actual timeline, including the 1940s window whose
    # most recent Arad census differs from the first chart bar in it.
    p.select_option('#jump','arad-1900')
    sync()
    click('#areas')
    click('#historic')
    for start,t,total,share in [(1900,1900,69307,.7944352),(1920,1920,76008,.7944352),
                                (1930,1930,87662,.7944352),(1940,1948,87291,.5965882)]:
        p.locator('#year').evaluate("""(el,start)=>{
          const j=steps.findIndex(t=>firstYear(t)===start);
          if(j<0)throw Error('Missing decade '+start);
          el.value=j;el.dispatchEvent(new Event('input',{bubbles:true}))
        }""",start)
        sync()
        assert ev("""([start,t,total,share])=>{
          const id='URO21_9262',city=tileByID.get(id);
          return historicTiles&&firstYear(year)===start&&city&&city===selectedTile&&
            city.r[0]===t&&city.r[3]===total&&Math.abs(city.landShare-share)<1e-6&&
            !rejectedAreas.has(id)&&
            ['M4400001','M4401007','M4401015','M4709004','M4709015'].every(k=>{
              const p=byID.get(k);return at(...screen(p.x,p.y))===city
            })
        }""",[start,t,total,share]),start
    detail=p.inner_text('#detail')
    assert '87,291' in detail and '59.7%' in detail and 'The minimum is 20%.' in detail,detail
    assert 'At least 50% is required' not in detail
    bar(1941)
    assert ev("selectedTile.r[0]===1941&&selectedTile.r[3]===97407&&periodTitle()==='1940–1950'")
    bar(1977)
    assert ev("tileByID.get('URO21_12876')?.r[3]===4927&&tileByID.get('URO21_12876').landShare<.22")
    p.select_option('#jump','arad-1977')
    sync()
    assert ev("selectedTile.r[3]===171193&&Math.abs(selectedTile.landShare-.794435214)<1e-8")
    click('#areas')
    for year,n in [(1890,5),(1900,5),(1920,5),(1930,4),(1941,4),(1977,1)]:
        bar(year)
        totals=ev("""()=>['M4400001','M4401007','M4401015','M4709004','M4709015']
          .map(k=>tileByID.get(k)).filter(Boolean).map(a=>a.r[3])""")
        assert len(totals)==n,(year,totals)
        if year==1900:
            assert sorted(totals)==[981,2684,3243,6139,56260]
            assert ev("tileByID.get('M4406006').r[3]===370&&tileByID.has('M4406002')")
        assert ev("comparison.outline===selectedTile.outline")
    click('#pies')
    assert ev("displayBoundary(selected,choose(selected,year)).joined.length===5")
    click('#areas')
    click('#period');click('#twenty');click('#period')
    assert ev("windowSize===20&&tileByID.get('M4406007').r[0]===1977&&!tileByID.has('M4406002')")
    click('#layers');p.select_option('#reference','historic');click('#layers')
    assert ev("!officialFirst&&!gapTiles.length&&!tileByID.get('M4400001').outline.joined")
    # A parallel transcription under a former settlement name cannot
    # create a second population or a striped extension for a municipality.
    click('#layers');p.select_option('#reference','official');click('#layers')
    assert ev("""()=>{
        grouped=false;selected=null;comparison=null;
        const id='USK21_500810';
        for(const [t,n] of [[2001,1639],[2011,1683]]){
          for(const style of ['area','historic']){
            requestedStyle=style;changeYear(t);
            const a=tileByID.get(id);
            if(a?.r[3]!==n||areaCount(a)!==1||tileByID.has('M1301006')||
               gapTiles.some(g=>g.comparisonID===id))return false;
            if(style==='area'&&localTile(byID.get('M1301006'))!==a)return false
          }
        }
        return true
    }""")
    sync()
    print('Arad, Pecica, Zimandu Nou, coverage, selection, exports and reference switch passed')
    p.context.close()
