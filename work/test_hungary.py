"""Exercise the 1900 Hungarian returns through the public decade link and timeline."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

target = sys.argv[1] if len(sys.argv) > 1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width, height in [(1420, 900), (390, 844)]:
        mobile = width < 500
        p = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=mobile, has_touch=mobile)
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url + '#hungary-1900-areas', timeout=90000)
        p.wait_for_selector('#loading', state='hidden', timeout=90000)
        p.context.set_offline(True)
        ev = p.evaluate

        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding')

        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()

        def interval(s):
            click('#period')
            click(s)
            if p.is_visible('#periodPopup'):
                click('#period')

        def verify_areas():
            result = ev("""()=>{
                const local=mapped.filter(a=>a.r[2]==='h00');
                return [local.length,new Set(local.map(a=>a.outline)).size,
                    local.reduce((n,a)=>n+a.r[3],0),local.every(a=>a.r[0]===1900&&a.r[1]==='L'&&
                        a.outline.year===1910&&a.outline.source==='GISta'&&!a.parts),
                    selectedTile?.p[0],selectedTile?.r[3],visibleTile?.r[3],tileByID.get('M2700001')?.r[2],
                    tileByID.get('M0300001')?.r[3],tileByID.get('M3800001')?.r[3],
                    hit.every(a=>a.area),areaHits.length]
            }""")
            print(width, p.inner_text('#yearLabel'), result, flush=True)
            assert result[:-1] == [3907, 3907, 6434151, True, 'Szeged', 102991, 102991, 'bk', 37543, 75006, True]
            assert result[-1] > 500

        sync()
        assert p.inner_text('#yearLabel') == '1900–1910'
        assert p.inner_text('#ticks .interval.current') == '1900'
        verify_areas()
        assert '102,991' in p.inner_text('#detail')
        click('#historic')
        assert '109,900' in p.inner_text('#detail')
        assert ev("source(choose(selected,year))[1].endsWith('#page=122')")
        if not mobile:
            click('#members summary')
            click('[data-notes="M2400002"]')
            details = p.inner_text('#modalContent')
            assert '100,291' in details and '102,991' in details and 'MO_NEP_1900' in details
            assert 'KSH Library' in details
            click('#dismiss')
        click('#areas')
        for s, expected in [('#prev','h90'), ('#next','h00'), ('#next','h10'), ('#prev','h00')]:
            click(s)
            assert ev("visibleTile?.r[2]") == expected, ev('[year,steps,visibleTile?.r[2]]')
        interval('#five')
        assert p.inner_text('#yearLabel') == '1900–1905'
        verify_areas()
        interval('#single')
        verify_areas()
        click('#pies')
        assert ev("selected[6]==='M2400002'&&choose(selected,year)[3]===102991&&all.filter(a=>a.r[2]==='h00').length===3907")
        click('#areas')
        interval('#ten')
        verify_areas()
        assert not errors, errors
        print(width, '1890, 1900 and 1910, language, outlines, citations and map modes verified', flush=True)
        p.close()
    browser.close()
