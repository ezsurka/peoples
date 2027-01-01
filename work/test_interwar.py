"""Check the interwar Hungarian source, map fills and Makó history on desktop and touch."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    for width, height in [(1420, 900), (390, 844)]:
        mobile = width < 500
        p = atlas_page(pw, url, viewport={'width': width, 'height': height}, is_mobile=mobile, has_touch=mobile)
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url + '#hungary-1920-areas', timeout=90000)
        p.wait_for_selector('#loading', state='hidden', timeout=90000)
        ev = p.evaluate

        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding')

        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()

        def verify(t, decade=False):
            out = ev("""t=>{
                const code=t===1920?'h20':'h30';
                const local=mapped.filter(a=>a.r[2]===code);
                const r=choose(byID.get('M4505000'),year);
                const correctSurvey=a=>{
                    const dated=outlines.get(geometryID(a))?.get(t);
                    return dated?a.outline.year===t&&a.outline.source===dated.source:
                        a.outline.year===1910&&a.outline.source==='GISta'
                };
                return [local.length,new Set(local.map(a=>a.outline)).size,
                    local.reduce((n,a)=>n+a.r[3],0),
                    local.every(a=>a.r[0]===t&&a.r[1]==='L'&&correctSurvey(a)&&!a.parts),
                    selectedTile?.p[0],selectedTile?.r[3],r[3],source(r)[1].split('#page=')[1],
                    hit.every(a=>a.area),tileByID.get('M0200001')?.r[3],
                    tileByID.get('M2400002')?.r[3],mapStyle];
            }""", t)
            print(width, p.inner_text('#yearLabel'), out, flush=True)
            assert p.inner_text('#yearLabel') == (f'{t}–{t+10}' if decade else str(t))
            if t == 1920:
                assert out == [2999,2999,6203664,True,'Makó',37141,37141,'90',True,39109,119109,'area']
            else:
                assert out == [2965,2965,6615242,True,'Makó',35824,35824,'110',True,40714,135071,'area']
            assert 'Mother tongue' in p.inner_text('#detail')
            assert ('1910 GISta outline' in p.inner_text('#detail')) == ev("selectedTile.outline.year===1910")
            if not mobile:
                click('#record')
                assert 'Royal Hungarian Central Statistical Office' in p.inner_text('#modalContent')
                assert 'population present' in p.inner_text('#modalContent')
                click('#dismiss')

        sync()
        verify(1920, decade=True)
        if not mobile:
            # Simulate receiving a later survey under an existing settlement
            # ID. Its polygon must survive both the old mesh repair and the
            # border pass. This fixture never changes a census observation.
            assert ev("""()=>{
                const id='M1702037',dates=outlines.get(id),saved=dates.get(1920);
                if(!db.frontiers.edits[id]||!(db.seamless[id]>=0))return false;
                const later={year:1920,source:'Test survey',paths:dates.get(1910).paths.slice()};
                dates.set(1920,later);
                try {
                    const r=[1920,'L','test'];
                    const tile={r,outline:areaShape(id,r)};
                    resolveFrontiers([tile]);
                    const early={year:1910,size:12,total:10,matched:10};
                    const dated={year:1920,size:10,total:10,matched:8};
                    return tile.outline===later&&borderShape(id,later)===later&&
                        chooseLayer([early,dated],1920)===dated&&
                        chooseLayer([early,{...dated,matched:5}],1920)===early
                } finally {
                    if(saved)dates.set(1920,saved);
                    else dates.delete(1920)
                }
            }""")
        click('#plot [aria-label^="1930 "]')
        verify(1930, decade=True)
        click('#pies')
        assert ev("selected[6]==='M4505000' && choose(selected,year)[3]===35824")
        click('#plot [aria-label^="1920 "]')
        click('#areas')
        verify(1920, decade=True)
        assert not errors, errors
        print(width, 'Makó, Szeged, Székesfehérvár, source pages and both map modes verified', flush=True)
        p.context.close()
