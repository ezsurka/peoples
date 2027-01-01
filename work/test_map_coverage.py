"""Check actual coverage cells and cross-layer links on a fresh hosted map."""
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map
from research.map_audit import PUBLIC, VIEWS, read_csv


def check_grid(page):
    # Compare every window, including those with regional sources but no
    # mapped units. The table index must work before loading the large map.
    rows = read_csv(PUBLIC / 'map-coverage.csv')
    for width in (20, 10):
        page.click(f'[data-width="{width}"]')
        for view in VIEWS:
            page.select_option('#coverageScope', view)
            assert page.get_attribute('#coverageDownload', 'href') == '/map-coverage.csv'
            cells = page.eval_on_selector_all('#coverageScroll td button', r"""buttons=>buttons.map(b=>[
                b.closest('tr').dataset.code,b.dataset.start,
                +b.querySelector('span').textContent.replace(/\D/g,'')])""")
            expected = {(r['code'], r['start']): int(r[view]) for r in rows if
                        int(r['width']) == width and len(r['code']) == 2 and int(r['start']) >= 1880}
            assert len(cells) == len(expected)
            assert {(code, start): n for code, start, n in cells} == expected
            print(width, view, len(cells), 'cells,', sum(n > 0 for n in expected.values()), 'with units')
    assert page.evaluate('!atlasLoaded && bytesLoaded<500000')


def check(pw, url, mobile):
    page = atlas_page(pw, url, viewport=dict(width=390 if mobile else 1440, height=930),
                      is_mobile=mobile, has_touch=mobile, reduced_motion='reduce')
    page.set_default_timeout(120000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(url + '#coverage')
    page.wait_for_selector('#coverageDetail')
    if not mobile:
        check_grid(page)
    else:
        page.click('[data-width="10"]')

    def cell(code, start):
        page.click(f'#coverageScroll [data-code="{code}"] [data-start="{start}"]')
        assert page.evaluate("['dialog','modalContent'].every(id=>$(id).scrollWidth<=$(id).clientWidth+1)")
        return page.inner_text('#coverageDetail')

    def follow(link):
        print('Opening',link,flush=True)
        page.click(f'#coverageDetail [data-map="{link}"]')
        page.wait_for_function('''hash=>{
            if(!ready||location.hash!=='#'+hash)return false;
            const [layer,code,t,w]=hash.split('-');
            if(layer==='country')return countryView()&&year===+t;
            const style=hash.endsWith('-historic')?'historic':hash.endsWith('-areas')?'area':'pie';
            if(requestedStyle!==style)return false;
            if(layer==='table')return activeTable===code;
            return !activeTable&&(w==='1'?!grouped&&year===+t:grouped&&windowSize===+w&&firstYear(year)===+t)
        }''',arg=link)
        wait_for_map(page, "$('loading').hidden && !motion && !drawId && !dirty && !timeTween")
        assert not errors, errors

    def coverage():
        page.click('#data')
        page.click('#coverageTab')
        page.wait_for_selector('#coverageDetail')

    page.select_option('#coverageScope', 'area')
    assert 'No local units' in cell('MD', 1980)
    assert 'Tiles 2' in cell('MD', 1970)
    assert page.locator('#coverageDetail [data-map="country-MD-1970-N"]').count() == 1
    assert 'No local units' in cell('AT', 1940)
    assert 'pupils only' in page.inner_text('#coverageDetail')
    assert 'Separate census tables' in cell('ME', 1950)
    # First map load must focus Montenegro even if the table arrives lazily.
    follow('table-xYU1953N-ME')
    assert page.evaluate("""() => {
        const part=mapped.filter(a=>mapTerritory(a)==='ME');
        return activeTable==='xYU1953N' && requestedStyle==='pie' && mapped.length===351 &&
          part.length===11 && part.some(a=>selected===a.p) && part.reduce((n,a)=>n+a.r[3],0)===419873
    }""")
    coverage()
    for width, start, view in [(20,1940,'historic'), (10,1950,'area'), (1,1956,'pie')]:
        page.select_option('#coverageScope', view)
        page.click(f'[data-width="{20 if width==20 else 10}"]')
        cell('BG', 1940 if width==20 else 1950)
        if width == 1:
            page.click('#coverageDetail summary')
        suffix = {'area':'-areas', 'historic':'-historic', 'pie':''}[view]
        follow(f'local-BG-{start}-{width}{suffix}')
        assert page.evaluate("""() => {
            const rows=mapped.filter(a=>mapTerritory(a)==='BG');
            const pie=requestedStyle==='pie';
            return rows.length===(pie?44:13)&&rows.every(a=>a.r[2]===(pie?'+BG1956N':'wBG1956N'))&&
              rows.reduce((n,a)=>n+a.r[3],0)===(pie?1108186:7613709)
        }""")
        coverage()
    page.click('[data-width="20"]')
    page.select_option('#coverageScope', 'area')
    cell('ME', 1940)
    page.click('#coverageDetail summary')
    follow('local-ME-1953-1-areas')
    assert page.evaluate("""!grouped && !activeTable && year===1953 && requestedStyle==='area' &&
        mapped.filter(a=>mapTerritory(a)==='ME').length===1""")
    assert page.locator('#detail [data-map="table-xYU1953N-ME"]').count() == 1
    coverage()
    page.select_option('#coverageScope', 'all')
    cell('ME', 1940)
    follow('table-xYU1953N-ME-historic')
    assert page.evaluate("""activeTable==='xYU1953N' && requestedStyle==='historic' &&
        mapped.length===8 && mapped.every(a=>a.r[2]===activeTable) &&
        mapped.reduce((sum,a)=>sum+a.r[3],0)===16936573""")
    coverage()
    page.select_option('#coverageScope', 'all')
    cell('MD', 1960)
    follow('country-MD-1970-N')
    assert page.locator('#detail [data-map="local-MD-1970-1-areas"]').count()==1
    assert page.evaluate("countryView() && year===1970 && !activeTable")
    assert not errors, errors
    page.context.close()
    print('Local, historic, separate and regional links verified', 'mobile' if mobile else 'desktop')


if __name__ == '__main__':
    with sync_playwright() as pw:
        for mobile in (False, True):
            check(pw, sys.argv[1].rstrip('/')+'/', mobile)
