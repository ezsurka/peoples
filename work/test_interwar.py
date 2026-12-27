"""Check the interwar Hungarian source, map fills and Makó history on desktop and touch."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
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
        p.goto(url + '#hungary-1920-areas', timeout=90000)
        p.wait_for_selector('#loading', state='hidden', timeout=90000)
        p.context.set_offline(True)
        ev = p.evaluate

        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding')

        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()

        def verify(t, decade=False):
            out = ev("""t=>{
                const code=t===1920?'h20':'h30';
                const local=mapped.filter(a=>a.r[2]===code);
                const r=choose(byID.get('M4505000'),year);
                return [local.length,new Set(local.map(a=>a.outline)).size,
                    local.reduce((n,a)=>n+a.r[3],0),
                    local.every(a=>a.r[0]===t&&a.r[1]==='L'&&a.outline.year===1910&&
                        a.outline.source==='GISta'&&!a.parts),
                    selectedTile?.p[0],selectedTile?.r[3],r[3],source(r)[1].split('#page=')[1],
                    hit.every(a=>a.area),tileByID.get('M0200001')?.r[3],
                    tileByID.get('M2400002')?.r[3],mapStyle];
            }""", t)
            print(width, p.inner_text('#yearLabel'), out, flush=True)
            assert p.inner_text('#yearLabel') == (f'{t}–{t+10}' if decade else str(t))
            if t == 1920:
                assert out == [2955,2955,5989841,True,'Makó',37141,37141,'90',True,39109,119109,'area']
            else:
                assert out == [2941,2941,6403012,True,'Makó',35824,35824,'110',True,40714,135071,'area']
            assert 'Mother tongue' in p.inner_text('#detail')
            assert '2021 GISCO comparison outline' in p.inner_text('#detail')
            if not mobile:
                click('#record')
                assert 'Royal Hungarian Central Statistical Office' in p.inner_text('#modalContent')
                assert 'population present' in p.inner_text('#modalContent')
                click('#dismiss')

        sync()
        verify(1920, decade=True)
        click('#plot [aria-label^="1930 "]')
        verify(1930)
        click('#pies')
        assert ev("selected[6]==='M4505000' && choose(selected,year)[3]===35824")
        click('#plot [aria-label^="1920 "]')
        click('#areas')
        verify(1920)
        assert not errors, errors
        print(width, 'Makó, Szeged, Székesfehérvár, source pages and both map modes verified', flush=True)
        p.close()
    browser.close()
