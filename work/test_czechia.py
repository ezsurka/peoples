"""Follow Coverage into a cold browser and check entire Czech district inventories."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map
from research.czechia import district_rows, unit_id


def check(pw, url, mobile, folder=None):
    page = atlas_page(pw, url, viewport=dict(width=390 if mobile else 1440, height=920),
                      is_mobile=mobile, has_touch=mobile, reduced_motion='reduce')
    page.set_default_timeout(120000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    census = district_rows()
    width, start, style = (10, 1960, 'historic') if mobile else (20, 1980, 'area')

    def settle():
        wait_for_map(page, "ready && $('loading').hidden && !motion && !drawId && !dirty && !timeTween && !sliding")
        assert not errors, errors

    def verify(year, view, finer=False):
        settle()
        result = page.evaluate("""() => mapped.filter(a=>mapTerritory(a)==='CZ').map(a=>[
          a.p[6],a.r[0],a.r[3],a.r[2],historicTiles?'historic':mapStyle,a.outline?.year,
          (a.parts||[a]).length,a.outline?.paths.length])""")
        expected = [r for r in census[year] if r['code'] not in ('30312','50312')]
        assert len(result) == len(expected), (year, view, len(result))
        assert {k:n for k,_,n,*_ in result} == {unit_id(r['code']):r['population'] for r in expected}
        for key, t, n, series, actual, vintage, units, paths in result:
            assert (t, series, actual, units) == (year, f'wCZ{year}N', view, 1)
            if view != 'pie':
                target = 1991 if view == 'historic' and year >= 1961 and not finer else year
                assert paths and vintage == target, (key, year, view, vintage, paths)
        print(year, view, len(result), sum(v[2] for v in result), flush=True)

    page.goto(url+'#coverage')
    page.wait_for_selector('#coverageDetail')
    page.click(f'[data-width="{width}"]')
    page.select_option('#coverageScope', style)
    page.click(f'#coverageScroll [data-code="CZ"] [data-start="{start}"]')
    suffix = 'areas' if style == 'area' else style
    link = f'local-CZ-{start}-{width}-{suffix}'
    page.click(f'#coverageDetail [data-map="{link}"]')
    page.wait_for_function('hash=>ready && location.hash==="#"+hash && selected?.[6]?.startsWith("DCZ")', arg=link)
    verify(1961 if mobile else 1991, style)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    if folder:
        page.screenshot(path=str(folder/f'czechia-{width}.png'))
    if not mobile:
        # The shifted window also contains 2001. All 1991 districts must
        # disappear when the municipality edition wins.
        page.evaluate('shiftWindow(10)')
        settle()
        assert page.evaluate("""() => {
          const cz=mapped.filter(a=>mapTerritory(a)==='CZ');
          return firstYear(year)===1990&&cz.length===localPeriod(db.dataIndex,'CZ',1,2001)[3]&&cz.every(a=>a.r[0]===2001)
        }""")
        for view, suffix in [('area','-areas'),('historic','-historic'),('pie','')]:
            for t in (1930, 1950, 1961, 1980, 1991):
                page.goto(url+f'#local-CZ-{t}-1{suffix}')
                page.wait_for_function('([t,v])=>!grouped && year===t && requestedStyle===v', arg=[t, view])
                verify(t, view)
                if view == 'historic' and t in (1961, 1980):
                    page.select_option('#finer', 'survey', force=True)
                    verify(t, view, finer=True)
                    page.select_option('#finer', 'auto', force=True)
                    verify(t, view)
    page.context.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for mobile in (False, True):
            check(pw, sys.argv[1], mobile, Path(sys.argv[2]) if len(sys.argv)>2 else None)
