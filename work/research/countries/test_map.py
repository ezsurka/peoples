"""Verify the hosted coverage index, the country selector and the actual map.

Run from work with python3 research/countries/test_map.py http://localhost:8000/
"""
from collections import Counter, defaultdict
import csv
import io
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def rows(response):
    assert response.ok, (response.status, response.url)
    return list(csv.DictReader(io.StringIO(response.body().decode('utf-8-sig'))))


def check(browser, base):
    context = browser.new_context(viewport={'width': 1440, 'height': 940}, reduced_motion='reduce')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda e: (errors.append(str(e)), print(e, flush=True)))
    page.set_default_timeout(120000)
    assert page.goto(base + 'country-coverage.html').ok
    index = rows(context.request.get(base + 'country-windows.csv'))
    tables = rows(context.request.get(base + 'country-returns.csv'))
    by_window = defaultdict(dict)
    counts, dates = Counter(), defaultdict(set)
    links = {}
    for r in tables:
        code, year, basis = r['series'], int(r['year']), r['basis']
        start = year // 20 * 20
        counts[code, start] += 1
        dates[code, start].add(year)
        key = f'country-{code}-{year}-{basis}'
        assert urlsplit(r['map']).fragment == key and key not in links
        links[key] = [r['reporting_unit'], r['question'], int(r['denominator']), r['source_url']]
        option = (year, {'N': 2, 'L': 1, 'U': 0}[basis], f'CT{code}{year}{basis}')
        by_window[start][code] = max(option, by_window[start].get(code, ()))
    windows = list(range(1880, 2021, 20))
    assert sorted(by_window) == windows
    assert len(index) == len({(r['series'], r['start']) for r in index}) == len(set(r['series'] for r in index))*8
    for row in index:
        key = row['series'], int(row['start'])
        assert key[1] in windows and int(row['end_exclusive']) == key[1] + 20
        assert int(row['records']) == counts[key] and list(map(int, row['dates'].split())) == sorted(dates[key])
    assert sorted(page.locator('tbody a').evaluate_all('a=>a.map(x=>x.hash.slice(1))')) == sorted(links)
    assert page.locator('tbody details').count() == len(counts)
    assert list(map(int, page.locator('tfoot td').all_inner_texts())) == [len(by_window[y]) for y in windows]
    page.fill('#search', 'Bulgaria')
    assert page.locator('tbody tr:visible').count() == 1
    page.check('#gaps')
    assert not page.locator('tbody tr:visible').count()
    page.uncheck('#gaps')
    page.locator('tbody tr:visible summary').first.click()
    page.locator('a[href="/#country-BG-1887-L"]').click()
    page.wait_for_function('document.getElementById("loading")?.hidden && !drawId && !dirty')
    ev = page.evaluate
    assert ev("""countryView()&&!grouped&&year===1887&&selected.region==='BG'&&basis==='lang'&&
        choose(selected,year)[3]===3154375&&$('source').textContent.includes('Table 23')""")
    # Exercise the actual URL handler for every question, including two
    # questions for the same country and year. Compare to the published CSV.
    for i in range(0, len(links), 25):
        failures = ev("""batch=>{
          const bad=[];
          for(const [hash,expected] of batch){
            openFeatured(hash);
            const r=choose(selected,year);
            if(!r||!mapped.some(a=>a.r===r&&a.p===selected)||grouped||
                hash!=='country-'+selected.region+'-'+r[0]+'-'+r[1]||
                JSON.stringify([db.ext[r[2]][1],question(r),r[3],source(r)[1]])!==JSON.stringify(expected)||
                responseTotal(r[4])!==r[3]||pairs(r[4]).some(([k,n])=>!labels[k]||n<=0)||
                new Set(pairs(r[4]).map(([k])=>k)).size!==pairs(r[4]).length)
              bad.push([hash,r?.[2],r&&pairs(r[4]).filter(([k,n])=>!labels[k]||n<=0)]);
          }
          return bad
        }""", list(links.items())[i:i+25])
        assert not failures, failures
    print(len(links), 'census and register questions match the public source index and balance')
    assert ev('currentRegions().flatMap(p=>p[5]).length') == len(links)
    # Controls independent of the catalogue. In particular, Czechia's
    # combinations column mentions each respondent twice.
    assert ev("""()=>{
        const count=(code,t,name)=>pairs(countryPoints.get(code)[5].find(r=>r[0]===t)[4])
          .find(([k])=>labels[k]===name)?.[1];
        return count('NO',1930,'Sámi and Kven')===3192&&count('AL',1960,'Yugoslav (1960 census grouping)')===4235&&
          count('CZ',2021,'Two ethnicities')===420101&&count('PL',2021,'Polish')===37499700&&
          count('BA',1910,'Slovak')===482&&count('LI',1980,'German')===22892&&
          count('LU',2011,'Luxembourgish')===265731
    }""")
    for start in windows:
        page.goto(base + '#countries-' + str(start))
        page.wait_for_function('t=>grouped&&windowSize===20&&firstYear(year)===t&&!dirty&&!drawId', arg=start)
        got = ev("""mapped.map(({p,r,outline,parts})=>p.layout==='countries'&&!outline&&!parts?r[2]:'unexpected')""")
        assert sorted(got) == sorted(v[2] for v in by_window[start].values()), (start, got)
        assert ev("!activeTable&&mapStyle==='pie'&&tileByPlace.size===0&&steps.length===8")
        print(start, len(got), 'distinct series')
    # Test all shifted 20-year windows that cross a change in reporting unit.
    assert ev("""()=>{
        for(const start of [1902,1910,1911,1920,1929,1931]){
          offsetYear=start%20;
          for(const focus of [null,1910,1921,1926,1931,1948]){
            preferredYear=focus;
            const used=new Map(currentRegions().map(p=>[p.region,choose(p,start)]));
            if(used.get('YU')&&[...yugoslavUnits].some(k=>used.get(k)))return false;
            if(used.get('RU')?.[0]===1926&&used.get('KZ'))return false;
            if(start===1920&&focus===1926&&used.get('RU')?.[0]!==1926)return false;
          }
        }
        openFeatured('countries-1940');
        return true
    }""")
    page.click('[data-layout=modern]')
    assert ev("regionalView()&&!countryView()&&mapped.length>0&&mapped.every(a=>a.r[2].startsWith('RG'))")
    page.click('[data-layout=countries]')
    assert ev("countryView()&&mapped.length>0&&mapped.every(a=>a.r[2].startsWith('CT'))")
    page.click('#pies')
    assert ev("!regionalView()&&mapped.length>0&&mapped.every(a=>!a.r[2].startsWith('CT'))")
    page.click('#regional')
    ev("openFeatured('country-AT-1880-U')")
    page.click('#download')
    with page.expect_download() as save:
        page.click('#saveHistory')
    with open(save.value.path(), encoding='utf-8-sig') as file:
        exported = list(csv.DictReader(file))
    assert all(r['unit'] == 'Country or constituent' and r['atlas_id'] == 'country-AT' for r in exported)
    assert sum(int(r['count']) for r in exported if r['place'].startswith('Cisleithania')) == 21794231
    assert not errors, errors
    print(len(counts), 'filled windows. Checked shifted periods, layout isolation and export.')
    context.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        check(browser, sys.argv[1].rstrip('/') + '/')
        browser.close()
