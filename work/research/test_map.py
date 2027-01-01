"""Exercise the full research build, including the out-of-focus comparison tables."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from atlas_browser import wait_for_map
from playwright.sync_api import sync_playwright
from integrate import catalogue, series

url = sys.argv[1]
if not url.startswith('http'):
    url = Path(url).resolve().as_uri()
expected = {series(s): [int(s['rows']), int(s['population'])] for s in catalogue()}
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    context = browser.new_context(viewport={'width': 1440, 'height': 940}, reduced_motion='reduce')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda e: (errors.append(str(e)), print(e, flush=True)))
    page.set_default_timeout(120000)

    def settle():
        wait_for_map(page, "ready && $('loading').hidden && !drawId && !dirty && !motion && !timeTween")

    page.goto(url + '#table-xBY2019L', timeout=120000)
    page.wait_for_function('window.document.querySelector("#loading").hidden', timeout=120000)
    settle()
    assert page.evaluate('activeTable') == 'xBY2019L'
    assert page.locator('#censusTable option').count() == len(expected)+2  # automatic and Datatowel
    for code, (rows, control) in expected.items():
        page.evaluate('document.getElementById("layers").click()')
        page.select_option('#censusTable', code)
        page.wait_for_function('s=>activeTable===s', arg=code)
        settle()
        tiles = page.evaluate('db.additions[activeTable].tiles')
        assert tiles > 0, code
        for button in ('pies', 'areas', 'historic'):
            page.evaluate('(button) => document.getElementById(button).click()', button)
            settle()
            result = page.evaluate('''() => {
              const parts=mapped.flatMap(a=>a.parts||[a]);
              const ids=mapped.map(a=>mapStyle==='pie'?a.p[6]:geometryID(a));
              return [mapped.length,new Set(ids).size,parts.length,new Set(parts.map(a=>a.r[5])).size,
                parts.every(a=>a.r[2]===activeTable),mapped.reduce((n,a)=>n+a.r[3],0)]
            }''')
            count = rows if button == 'pies' else tiles
            if button == 'historic':
                count = 113 if code.startswith('xBY') else 8 if code.startswith('xFI') else {
                    'xBG2021L': 16, 'xHR2001L': 506, 'xHR2021L': 506,
                    'xRS1900N': 16, 'xRS1910L': 16, 'xMK2021L': 71,
                    'xGR1947L': 1, 'xAL1989N': 12}.get(code, tiles)
            print(code, button, result, flush=True)
            assert result == [count, count, rows, rows, True, control], (code, button, result, count, rows, control)
    page.click('#clearTable')
    settle()
    assert page.evaluate('!activeTable && all.every(a=>a.r[2]!=="xGB2011L")')
    # The normal map must replace the census grid when the question
    # changes and keep the rest of the map available.
    page.click('#layers')
    page.select_option('#basis', 'lang')
    assert page.evaluate('''() => {
        const gb=mapped.filter(a=>a.outline.co==='GB');
        return !activeTable && gb.length===8570 && gb.every(a=>a.r[2]==='xGB2011L') &&
          gb.reduce((sum,a)=>sum+a.r[3],0)===53961451 && mapped.length>gb.length
    }''')
    page.select_option('#basis', 'auto')
    assert page.evaluate('''() => {
        const gb=mapped.filter(a=>a.outline.co==='GB');
        return gb.length===7142 && gb.every(a=>a.r[2]==='wGB2011N') &&
          gb.reduce((sum,a)=>sum+a.r[3],0)===56075912
    }''')
    assert page.evaluate('''() => {
        for(const [t,filter,source,count] of [[1991,'auto','xSI1991N',192],
            [2019,'auto','xBY2019N',137],[2019,'lang','xBY2019L',137],
            [2021,'lang','xMK2021L',80],[2021,'lang','xHR2021L',556],
            [2021,'lang','xBG2021L',265],[1926,'lang','xBG1926L',91]]){
          basis=filter;
          const rows=byYear[t].map(p=>choose(p,t,false,'pie')).filter(Boolean);
          if(rows.filter(r=>r[2]===source).length!==count)return false;
          const co=source.slice(1,3);
          if(rows.some(r=>inventory(r[2])===co&&r[2]!==source))return false
        }
        basis='auto';
        for(const t of [1948,1953,1961,1971,1980,1981]){
          const rows=byYear[t].map(p=>choose(p,t,false,'pie')).filter(Boolean);
          if(rows.some(r=>r[2].startsWith('xYU')||r[2]==='xSK1980N'))return false
        }
        return true
    }''')
    assert not errors, errors
    browser.close()
