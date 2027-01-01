"""Follow Coverage into Bulgaria, including the first load and changes of grid."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map
from research.bulgaria import CITY, SERIES, district_rows


def check(pw, url, mobile, folder=None):
    page = atlas_page(pw, url, viewport=dict(width=390 if mobile else 1440, height=920),
                      is_mobile=mobile, has_touch=mobile, reduced_motion='reduce')
    page.set_default_timeout(120000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    width, start, view = (10,1950,'historic') if mobile else (20,1940,'area')
    expected = {f'D56BG{fid:02}': [population, {k:n for k,n in groups.items() if n}]
                for fid,_,_,population,groups,_ in district_rows()}

    def settled():
        wait_for_map(page, "ready && $('loading').hidden && !motion && !drawId && !dirty && !timeTween && !sliding")
        assert not errors, errors

    def verify(style):
        settled()
        assert page.evaluate('requestedStyle') == style
        rows = page.evaluate("""() => mapped.filter(a=>mapTerritory(a)==='BG').map(a=>[
            a.p[6],a.r[2],a.r[3],Object.fromEntries(pairs(a.r[4])),a.r[0],(a.parts||[a]).length,
            mapStyle==='pie'?null:geometryID(a),a.outline?.paths.length])""")
        assert all(t == 1956 and size == 1 for *_, t, size, key, paths in rows)
        if style == 'pie':
            assert len(rows) == 44 and sum(r[2] for r in rows) == 1108186 and all(r[1] == CITY for r in rows)
            ids = {r[0] for r in rows}
            assert {'BG731670','BG732720'} <= ids and not {'BG731669','BG732721'} & ids
        else:
            assert len(rows) == 13 and all(r[1] == SERIES and r[7] for r in rows)
            assert {r[6]:r[2:4] for r in rows} == expected
        print(width, style, len(rows), sum(r[2] for r in rows), flush=True)

    page.goto(url+'#coverage')
    page.wait_for_selector('#coverageDetail')
    page.click(f'[data-width="{width}"]')
    page.select_option('#coverageScope', view)
    page.click(f'#coverageScroll [data-code="BG"] [data-start="{start}"]')
    suffix = 'areas' if view == 'area' else view
    link = f'local-BG-{start}-{width}-{suffix}'
    page.click(f'#coverageDetail [data-map="{link}"]')
    page.wait_for_function('hash=>ready && location.hash==="#"+hash && selected?.[6]?.startsWith("D56BG")', arg=link)
    verify(view)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    if folder:
        page.screenshot(path=str(folder/f'bulgaria-{width}.png'))
    if mobile:
        page.click('#unpick')
        page.evaluate('window.scrollTo(0,0)')
        page.wait_for_function('window.scrollY===0')
        settled()
        assert page.evaluate("new Set(areaHits.filter(({a})=>mapTerritory(a)==='BG').map(({a})=>geometryID(a))).size") == 13
        if folder:
            page.screenshot(path=str(folder/'bulgaria-mobile.png'))
    else:
        page.goto(url+'#local-BG-1956-1')
        page.wait_for_function("!grouped && year===1956 && requestedStyle==='pie'")
        verify('pie')
        for town, district in [('BG731670','D56BG06'), ('BG732720','D56BG12')]:
            page.evaluate("id=>select(byID.get(id),false)", town)
            page.wait_for_function("id=>selected?.[6]===id", arg=town)
            for style in ('area','historic','pie'):
                page.click(f'#display [data-view="{style}"]')
                verify(style)
                if style != 'pie':
                    assert page.evaluate('selectedTile&&geometryID(selectedTile)') == district
    page.context.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for mobile in (False, True):
            check(pw, sys.argv[1], mobile, Path(sys.argv[2]) if len(sys.argv)>2 else None)
