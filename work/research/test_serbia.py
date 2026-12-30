"""Exercise Serbia in the normal ten-year window, with the other censuses enabled."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright


def check(page, historic):
    page.wait_for_function('!dirty&&!motion&&!sliding&&!drawId',timeout=90000)
    result = page.evaluate("""() => {
      const tiles=mapped.filter(a=>a.r[2]==='xRS1910L');
      const parts=tiles.flatMap(a=>a.parts||[a]);
      const belgrade=tiles.find(a=>geometryID(a)==='DRS00_6');
      return [activeTable,year,windowSize,grouped,requestedStyle,tiles.length,
        new Set(tiles.map(geometryID)).size,parts.length,new Set(parts.map(q=>q.r[5])).size,
        tiles.reduce((n,a)=>n+a.r[3],0),belgrade?.parts.length,belgrade?.r[3],
        parts.every(q=>q.r[0]===1910&&q.r[1]==='L')]
    }""")
    print(page.viewport_size['width'],result,flush=True)
    count = 17 if historic else 82
    assert result == ['',1910,10,True,'historic' if historic else 'area',count,count,
                      105,105,2911701,8,89876,True]
    # The 1910 state line used to cut through the local surveys. Check
    # the actual painted polygons on both sides, including the modern
    # border south of Serbia. The 20% reporting minimum still applies.
    page.evaluate("""historic=>{
      function expect(lon,lat,id){
        const y=merc(lat),hits=areaPaintOrder.filter(a=>a.outline.paths.some(f=>
          lon>=f.a&&lon<=f.c&&y>=f.b&&y<=f.d&&queryPath.isPointInPath(f.p,lon,y,'evenodd')));
        const ids=hits.map(geometryID);
        if(ids.join()!==id)throw Error(lon+' '+lat+' expected '+id+' found '+ids);
      }
      expect(20.732567,44.905993,historic?'URS21_80314':'M4800001');
      expect(19.838573,44.740375,historic?'URS21_80357':'H6904004');
      expect(20.51,43.14,historic?'DRS00_41':'DRS10_130');
      expect(20.82,42.65,'');
      expect(20.314964,44.855434,historic?'':'H6900001');
      if(historic){
        const id='URS21_belgrade',g=historicOutline(id,1910);
        const share=rejectedAreas.get(id)?.share;
        if(!(share>.19&&share<.2)||!g.paths.some(f=>
          queryPath.isPointInPath(f.p,20.314964,merc(44.855434),'evenodd')))
          throw Error('Check Zemun and the Belgrade coverage minimum '+share)
      }
    }""",historic)


url = sys.argv[1]
if not url.startswith('http'):
    url = Path(url).resolve().as_uri()
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width,height in ((1460,950),(390,844)):
        mobile = width<500
        p = browser.new_page(viewport=dict(width=width,height=height),is_mobile=mobile,
                             has_touch=mobile,reduced_motion='reduce')
        errors = []
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+('#serbia-1910-historic' if mobile else ''),timeout=140000)
        p.wait_for_selector('#loading',state='hidden',timeout=160000)
        click = p.tap if mobile else p.click
        if p.is_visible('#dialog[open]'):
            click('#dismiss')
        if mobile:
            check(p,True)
            assert p.evaluate("selectedTile.r[3]===89876")
        else:
            p.select_option('#jump','serbia')
        for button in ('areas','historic'):
            click('#'+button)
            check(p,button=='historic')
        if not mobile:
            click('#layers')
            p.select_option('#borders','off')
            click('#layers')
            check(p,True)
            click('#layers')
            p.select_option('#censusTable','xBG1926L')
            p.wait_for_function('activeTable==="xBG1926L"')
            for button in ('areas','historic'):
                p.evaluate("button=>document.getElementById(button).click()",button)
                assert p.evaluate("""()=>{
                  const at=(x,lat)=>areaPaintOrder.filter(a=>a.outline.paths.some(f=>
                    queryPath.isPointInPath(f.p,x,merc(lat),'evenodd'))).map(geometryID);
                  return at(27.83,43.57).join()==='DBG26_2'&&!at(27.9,44.07).length
                }""")
        assert not errors,errors
        p.close()
    browser.close()
