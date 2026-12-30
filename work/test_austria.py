"""Reproduce the Austria gap via the timeline and reconcile the visible polygons."""
from collections import Counter
import csv
import io
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

TOTALS = {1971: 7279630, 1981: 7263890, 1991: 7278096}
STATES = {1920: 1, 1923: 2, 1934: 5, 1939: 1, 1949: 0, 1951: 2, 1961: 2,
          1971: 9, 1981: 9, 1991: 9}


def verify_export(response):
    assert response.ok
    reader = csv.DictReader(io.StringIO(response.body().decode('utf-8-sig')))
    rows = list(reader)
    assert len({(r['state'], r['year']) for r in rows}) == len(rows) == 40
    assert Counter(int(r['year']) for r in rows) == Counter(STATES)
    for r in rows:
        assert sum(int(r[k] or 0) for k in reader.fieldnames[10:]) == int(r['total'])
        assert r['source_url'].startswith('https://') and r['scope'] and r['location']
    for t, total in TOTALS.items():
        assert sum(int(r['total']) for r in rows if int(r['year']) == t) == total


def check(pw, url, mobile=False, screenshots=None):
    page = atlas_page(pw, url, viewport={'width': 390, 'height': 844} if mobile else
                      {'width': 1470, 'height': 891}, has_touch=mobile, is_mobile=mobile, reduced_motion='reduce')
    page.set_default_timeout(120000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    ev = page.evaluate

    def settle():
        wait_for_map(page, "ready && $('loading').hidden && !drawId && !dirty && !motion && !timeTween")
        assert not errors, errors

    def visible(n, t=None):
        rows = ev("""()=>mapped.filter(a=>a.r[2].startsWith('wAT')).map(a=>
          [a.p[6],a.r[0],a.r[3],a.r[4],a.outline?.co])""")
        assert len(rows) == len({row[0] for row in rows}) == n, (t, n, len(rows), errors)
        groups = Counter()
        for code, date, total, counts, country in rows:
            assert code.startswith('DAT') and country in (None, 'AT') and (t is None or t == date)
            assert sum(counts[1::2]) == total
            groups.update(dict(zip(counts[::2], counts[1::2])))
        if t in TOTALS:
            counts = ev("t=>countryPoints.get('AT')[5].find(r=>r[0]===t)[4]", t)
            assert groups == dict(zip(counts[::2], counts[1::2])) and sum(groups.values()) == TOTALS[t]

    if mobile:
        # Start with only regional assets and follow the link to the local geometry.
        page.goto(url + '#country-AT-1971-U')
        settle()
        if url.startswith('http'):
            assert ev('!db.census')
        link = page.locator('#detail [data-map="austria-1971-areas"]')
        assert link.count() == 1, page.inner_text('#detail')[:430]
        if not link.is_visible():
            page.tap('#expand')
        link.tap(timeout=8000)
        page.wait_for_function("location.hash==='#austria-1971-areas' && mapStyle==='area' && !regionalView()")
        settle()
        visible(9, 1971)
        assert not ev("document.documentElement.scrollWidth>innerWidth")
        print('Mobile country-to-state link and 1971 totals passed')
        page.context.close()
        return

    page.goto(url + '#austria-2001-areas')
    settle()
    if url.startswith('http'):
        verify_export(page.request.get(url + 'austria-states.csv'))
    assert ev("grouped && windowSize===10 && selected[0]==='Eisenstadt'")
    for t in (1991, 1981, 1971):
        page.press('#year', 'ArrowLeft')
        settle()
        visible(9, t)
    if screenshots:
        page.screenshot(path=str(screenshots/'timeline.png'))
    assert 'Burgenland state total' in page.inner_text('#detail'), page.inner_text('#detail')[:300]
    page.click('#detail [data-state="DAT11"]', timeout=5000)
    settle()
    assert ev("selected[6]==='DAT11' && selectedTile.r[3]===270539")
    assert 'Citizens enumerated' in page.inner_text('#detail')
    if screenshots:
        page.screenshot(path=str(screenshots/'states.png'))
    for view in ('areas', 'historic', 'pies'):
        page.click('#' + view)
        settle()
        for t, n in STATES.items():
            ev("t=>{grouped=false;changeYear(t)}", t)
            settle()
            visible(n, t)
            if t == 1949:
                assert 'pupils only' in page.inner_text('#detail')
            if t == 1934 and view == 'areas' and screenshots:
                page.screenshot(path=str(screenshots/'five.png'))
        for width, start, n in ((10, 1920, 2), (10, 1930, 5), (10, 1940, 0), (10, 1950, 2),
                                (10, 1960, 2), (20, 1920, 5), (20, 1940, 2), (20, 1960, 9), (20, 1980, 9)):
            ev("""([width,t])=>{grouped=true;windowSize=width;offsetYear=0;changeYear(t)}""", [width, start])
            settle()
            visible(n)
        print(view, 'all state years, 10 and 20 year windows passed')
    # A shifted period must use one inventory for the same people. Burgenland
    # changes first. Villages on the Slovenian side remain available throughout.
    for t, pin, expected in [
        (1901, None, [0, 1675, 30, 1, 0]), (1910, None, [0, 0, 30, 2, 0]),
        (1910, 1910, [326, 1675, 30, 0, 0]), (1990, None, [0, 0, 0, 0, 405]),
        (1990, 1991, [0, 0, 0, 9, 0])
    ]:
        counts = ev("""([t,pin])=>{
          offsetYear=t%20;preferredYear=pin;
          const n=[0,0,0,0,0];
          for(const p of places){
            const r=choose(p,t);if(!r)continue;
            if(r[2]==='h10'&&/^[UZ]AT11_1/.test(fixedID(p[6])))n[0]++;
            if(r[2].startsWith('+cari10')&&p[6].startsWith('AT'))n[1]++;
            if(t<=1910&&!p[6].startsWith('AT')&&p[5].some(q=>q[2].startsWith('+cari10')))n[2]++;
            if(stateReturn(r[2]))n[3]++;
            if(r[2].startsWith('wAT01'))n[4]++
          }
          return n
        }""", [t, pin])
        assert counts == expected, (t, pin, counts)
    assert not errors, errors
    # Return through the Data dialog. A dated link from a broader period should
    # not mix in other states that have a different census in the same decade.
    page.click('#data')
    page.click('#coverageTab')
    page.click('[data-code="AT"] [data-start="1920"]')
    page.click('#coverageDetail [data-map="austria-1939-areas"]')
    page.wait_for_function("!grouped && year===1939 && mapStyle==='area'")
    settle()
    visible(1, 1939)
    assert 'Carinthia' in page.inner_text('#detail')
    print('Shifted periods, including pinned 1910 and 1991, passed')
    page.context.close()


if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
    url = target.rstrip('/')+'/' if target.startswith('http') else Path(target).resolve().as_uri()
    with sync_playwright() as pw:
        check(pw, url, screenshots=Path(sys.argv[2]) if len(sys.argv)>2 else None)
        check(pw, url, mobile=True)
