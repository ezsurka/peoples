"""Follow Coverage into the 1927 national district roster and reconcile every language."""
from collections import Counter, defaultdict
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

from atlas_browser import atlas_page, wait_for_map
from research.countries import group_id
from research.thrace import COLUMNS, SERIES, district_rows


def check(pw, url, mobile, folder=None):
    page = atlas_page(pw, url, viewport=dict(width=390 if mobile else 1440, height=920),
                      is_mobile=mobile, has_touch=mobile, reduced_motion='reduce')
    page.set_default_timeout(120000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    width, view = (10,'historic') if mobile else (20,'area')
    keys = [group_id(name, {}) for name in COLUMNS]
    pies, parents, totals = {}, {}, defaultdict(Counter)
    for code, name, line, counts, _ in district_rows()[1]:
        detail = {k:n for k,n in zip(keys,counts) if n}
        pid = 'TR27_'+str(line)
        pies[pid] = detail
        parents[name] = pid,'D'+code
        totals['D'+code].update(detail)

    def verify(style):
        wait_for_map(page, "ready && $('loading').hidden && !motion && !drawId && !dirty && !timeTween && !sliding")
        assert not errors, errors
        assert page.evaluate('requestedStyle') == style
        rows = page.evaluate("""() => mapped.filter(a=>mapTerritory(a)==='TR').map(a=>[
            mapStyle==='pie'?a.p[6]:geometryID(a),a.r[2],a.r[3],Object.fromEntries(pairs(a.r[4])),
            a.r[0],(a.parts||[a]).map(q=>q.p[6]),a.outline?.paths.length])""")
        expected = pies if style == 'pie' else totals
        assert len(rows) == len(expected) and sum(r[2] for r in rows) == 13648270
        assert all(r[1]==SERIES and r[4]==1927 and (style=='pie' or r[6]) for r in rows)
        assert sorted(k for r in rows for k in r[5]) == sorted(pies)
        assert {r[0]:r[3] for r in rows} == expected
        print(width, style, len(rows), sum(r[2] for r in rows), flush=True)

    page.goto(url+'#coverage')
    page.wait_for_selector('#coverageDetail')
    page.click(f'[data-width="{width}"]')
    page.select_option('#coverageScope', view)
    page.click('#coverageScroll [data-code="TR"] [data-start="1920"]')
    suffix = 'areas' if view == 'area' else view
    link = f'local-TR-1920-{width}-{suffix}'
    page.click(f'#coverageDetail [data-map="{link}"]')
    page.wait_for_function('hash=>ready && location.hash==="#"+hash && selected?.[6]?.startsWith("DTR")', arg=link)
    verify(view)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    if folder:
        page.screenshot(path=str(folder/f'thrace-{width}.png'))
    if mobile:
        page.click('#unpick')
        page.evaluate('window.scrollTo(0,0)')
        page.wait_for_function('window.scrollY===0')
        verify(view)
        assert page.evaluate("new Set(areaHits.filter(({a})=>mapTerritory(a)==='TR').map(({a})=>geometryID(a))).size")==len(totals)
        if folder:
            page.screenshot(path=str(folder/'thrace-mobile.png'))
    else:
        page.goto(url+'#local-TR-1927-1')
        page.wait_for_function("!grouped && year===1927 && requestedStyle==='pie'")
        verify('pie')
        for name in ['Beyoğlu', 'Gelibolu']:
            pid, unit = parents[name]
            page.evaluate("id=>select(byID.get(id),false)", pid)
            page.wait_for_function("id=>selected?.[6]===id", arg=pid)
            for style in ('area','historic','pie'):
                page.click(f'#display [data-view="{style}"]')
                verify(style)
                if style != 'pie':
                    assert page.evaluate('selectedTile&&geometryID(selectedTile)') == unit
    page.context.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for mobile in (False, True):
            check(pw, sys.argv[1], mobile, Path(sys.argv[2]) if len(sys.argv)>2 else None)
