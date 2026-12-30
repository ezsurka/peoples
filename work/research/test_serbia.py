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
        assert not errors,errors
        p.close()
    browser.close()
