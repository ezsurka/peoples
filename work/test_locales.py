"""Verify the historic map, regional controls and source notes after language changes."""
import json
import re
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).parent
target=sys.argv[1] if len(sys.argv)>1 else str(root.parent/'index.html')
url=target if target.startswith('http') else Path(target).resolve().as_uri()
catalogues={p.stem:json.loads(p.read_text()) for p in (root/'site/locales').glob('*.json')}
for code,entries in catalogues.items():
    for key,value in entries.items():
        assert sorted(re.findall(r'{\w+}',key))==sorted(re.findall(r'{\w+}',value)),(code,key,value)
        if code=='hu':
            assert not re.search(r'\btörténeti (?:terület|határ|község|Erdély)',value,re.I),(key,value)
hu=catalogues['hu']
for key,expected in [('Historic area','Történelmi terület'),('Historic Tiles','Történelmi területek'),
                     ('Historical territory','Történelmi terület'),('Historical territories','Történelmi területek'),
                     ('Nationality','Nemzetiség'),('Romanes','Romani'),('Counties','Megyék')]:
    assert hu[key]==expected,(key,hu[key])

with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for w,h in [(1460,950),(390,844)]:
        mobile=w<500
        p=browser.new_page(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#santandrei-1910-historic',timeout=120000)
        p.wait_for_selector('#loading',state='hidden',timeout=120000)
        p.context.set_offline(True)
        p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding')
        assert set(p.locator('#nameLanguage option').evaluate_all('opts=>opts.map(o=>o.value)'))==set(catalogues)|{'en'}
        for code in (['de','hu','en','hu'] if mobile else [*catalogues,'en','hu']):
            p.select_option('#nameLanguage',code)
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding')
            def tr(key):
                return key if code=='en' else catalogues[code][key]
            assert p.text_content('#detail .meta .eyebrow').strip()==tr('Historic area'),code
            assert p.get_attribute('#historic','aria-label')==tr('Historic Tiles'),code
            assert p.text_content('#historic span')==tr('Historic Tiles'),code
            assert p.text_content('#regionOptions [data-layout=historical]')==tr('Historical territories'),code
            assert p.text_content('#reference [value=historic]')==tr('Historical reference'),code
            assert tr('Historic Tiles join local boundaries.') in p.text_content('#areaExplain'),code
            assert tr('Use finer historic outlines') in p.text_content('#finerRow'),code
            assert p.evaluate("historicTiles&&selectedTile.r[0]===1910&&selectedTile.r[3]===2524"),code
            note=p.text_content('#members p')
            for key in ('Percentages measure overlap with the reference boundary.',
                        'The reporting area can differ from the displayed outline.'):
                assert tr(key) in note,(code,note)
            overlap=tr('{share} of tile inside reference area').replace('{share}',p.evaluate("fmt(38.13)")+'%')
            assert overlap in p.text_content('#members .componentList'),(code,p.text_content('#members .componentList'))
            assert not errors,errors
        p.locator('#members summary').click()
        assert '38,13%' in p.inner_text('#members')
        assert 'Történelmi népszámlálási atlasz' in p.title()
        assert p.evaluate('document.body.scrollWidth<=innerWidth+1')
        print(w,'historic area and regional labels, source notes and census verified',flush=True)
        p.close()
    browser.close()
