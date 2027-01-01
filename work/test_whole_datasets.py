"""Verify geographic selection separately from browser aggregation and rendering."""
import csv
from pathlib import Path
import sys

from map_extent import inside, local_selection, overlaps, project, record_selection
from research import rosters


def rectangle(west, south, east, north):
    return [v for x, y in ((west, south), (west, north), (east, north),
                           (east, south), (west, south)) for v in project(x, y)]


def selection():
    # All four corners lie outside. A middle strip crosses Romania and Hungary.
    strip = [rectangle(-1, 46, 38, 46.5)]
    outside = [rectangle(5, 51, 6, 52)]
    assert not inside(-1, 46) and not inside(38, 46.5)
    assert overlaps([strip]) and overlaps([outside, strip])
    assert not overlaps([outside])
    assert not overlaps([[rectangle(-4, 25, 45, 70), rectangle(-1, 30, 42, 66)]])
    assert overlaps([[rectangle(-4, 25, 45, 70)]])
    urls = {
        'a':'/poland-census-1921-ethnic/one.htm',
        'b':'/poland-census-1921-ethnic/two.htm',
        'c':'/independent.htm',
        'd':'/same.htm#language',
        'e':'/same.htm#ethnicity',
    }

    def row(source, year=1921):
        return [year, 'L', source, 17, ['hu', 15, 'ro', 2]]

    # Neither a shared location nor a different year qualifies on its own.
    data = {
        'census': [
            ['West', '', '', 5, 52, [row('a'), row('c'), row('b', 1919)], 'west'],
            ['East', '', '', 39, 51, [row('a'), row('b'), row('e')], 'east'],
            ['Center', '', '', 20, 47, [row('d')], 'center'],
            ['Other', '', '', 49, 45, [row('c')], 'other'],
        ],
        'ext': {k:['', '', '', url] for k, url in urls.items()},
        'official': {'tiles':{'unit':[[outside, strip]]}, 'links':{'west':{'a':['unit']}}},
    }
    audit = []
    local_selection(data, audit)
    assert {p[6]:p[5] for p in data['census']} == {
        'west':[row('a')], 'east':[row('a'),row('b'),row('e')], 'center':[row('d')]}
    assert next(r[3:6] for r in audit if r[1]=='a') == [2, 2, 'reporting boundary']
    try:
        record_selection(None, 'local', {'x':[row('a')]}, {'x':[row('b')]}, {'x':'location'}, {})
    except ValueError:
        pass
    else:
        raise AssertionError('Changing a row without changing its count must fail')


def check_release():
    with Path('research/extent/dataset-audit.csv').open(encoding='utf-8-sig') as file:
        rows = list(csv.DictReader(file))
    assert {r['layer'] for r in rows} == {
        'local', 'commune', 'districts', 'trentino', 'countryReturns', 'countrySurveys', 'countryRates'}
    records = {}
    for r in rows:
        key = r['layer'], r['series'], int(r['year'])
        assert key not in records, key
        assert r['selected'] == ('0' if r['reason']=='outside focus' else r['imported']), key
        assert len(r['rows_sha256']) == 64
        records[key] = int(r['selected'])
    for key, count in [('xRU1897L',764), ('wTR1927L',391), ('wCZ1930N',330),
                       ('wCZ1950N',182), ('wUA01',29781), ('wPL21L',2477), ('wPL21X',2477)]:
        assert sum(n for (layer,source,_),n in records.items() if layer=='local' and source==key)==count
    # All republics in early editions must survive selection as well. In
    # 1926 Kazakhstan and the Moldavian ASSR are nested in larger totals.
    for year,count in [(1926,10),(1939,11)]:
        edition = [r for r in rows if r['layer']=='countryReturns' and
                   r['source_url'].endswith(f'/ussr-ethnic{year}.htm')]
        assert len(edition)==count and all(r['selected']=='1' for r in edition)
    for year,expected in [(1959,166),(1970,184),(1979,181),(1989,175)]:
        link = f'/ussr-ethnic{year}.htm'
        edition = [r for r in rows if r['year']==str(year) and link in r['source_url']]
        local = [int(r['selected']) for r in edition if r['layer']=='local']
        republics = [int(r['selected']) for r in edition if r['layer']=='countryReturns']
        assert len(local)==(15 if year<=1970 else 10) and sum(local)==expected
        assert republics==[1]*15 and records['local',f'wUA{year}N',year]==26
        assert records.get(('local',f'wMD{year}N',year))==(2 if year<=1970 else None)
    assert records['local','wPLwarszawskie',1921] and not records['local','wPLeast',1919]
    assert sorted(n for (layer,_,_),n in records.items() if layer=='districts') == [260,264]
    print(len(records), 'source-years checked across all seven layers')
    rosters.verify()


def check_browser(url):
    from playwright.sync_api import sync_playwright
    from atlas_browser import atlas_page, wait_for_map

    with sync_playwright() as pw:
        for width in (1440,390):
            for key, counts, population in [('xRU1897L',(764,764,764),125640021),
                                             ('wUA01',(29781,10299,3766),48225017)]:
                page = atlas_page(pw, url, viewport=dict(width=width,height=920),
                                  is_mobile=width<500, has_touch=width<500, reduced_motion='reduce')
                page.set_default_timeout(120000)
                errors = []
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(url+'#table-'+key)
                for button, count in zip(('pies','areas','historic'), counts):
                    if button!='pies':
                        page.click('#'+button)
                    wait_for_map(page, "initialPaint&&!dirty&&!drawId&&!motion&&!timeTween&&!sliding&&$('loading').hidden")
                    assert not errors, errors
                    result = page.evaluate("""() => {
                      const parts=mapped.flatMap(a=>a.parts||[a]);
                      return [activeTable, requestedStyle, mapped.length, parts.length,
                        new Set(parts.map(a=>a.r[5])).size, parts.every(a=>a.r[2]===activeTable),
                        mapped.reduce((sum,a)=>sum+a.r[3],0)]
                    }""")
                    style = dict(pies='pie',areas='area',historic='historic')[button]
                    print(width, result, flush=True)
                    assert result == [key,style,count,counts[0],counts[0],True,population]
                    if button=='pies':
                        assert page.evaluate("mapped.every(({p})=>Math.abs(p.x-cx)*z<=W/2+1)")
                page.context.close()


if __name__ == '__main__':
    selection()
    check_release()
    if len(sys.argv)>1:
        check_browser(sys.argv[1])
