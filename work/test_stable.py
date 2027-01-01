"""Exercise the shipped historic area index, map, picker, charts and downloads."""
import csv
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target = sys.argv[1] if len(sys.argv) > 1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()

with sync_playwright() as pw:
    page = atlas_page(pw, url, viewport={'width': 1512, 'height': 904}, reduced_motion='reduce')
    if url.startswith('file:'):
        page.context.set_offline(True)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(url + '#agas-1930-historic', timeout=150000)
    page.wait_for_selector('#loading', state='hidden', timeout=150000)
    ev = page.evaluate

    def sync():
        wait_for_map(page, '!drawId&&!dirty&&!motion&&!sliding', timeout=40000)
        assert not errors, errors

    def click(selector):
        page.click(selector, timeout=15000)
        sync()

    def jump(key):
        page.select_option('#jump', key)
        sync()

    def download():
        click('#download')
        with page.expect_download() as save:
            click('#saveHistory')
        with open(save.value.path(), encoding='utf-8-sig') as file:
            return list(csv.DictReader(file))

    sync()
    assert ev("""historicTiles&&historicBorders==='auto'&&$('finer').value==='auto'&&comparison.id==='URO21_21007'&&
      selectedTile.r[3]===3573&&selectedTile.r[4][1]===3248&&selectedTile.r[4][0]==='ro'""")
    assert ev("""()=>{
      const agas=selectedTile,west=tileByID.get('URO21_83375');
      const owners=['M5201002','M5205002','M5205003'];
      return agas.outline===fixedOutlines.get('URO21_21007')&&
        at(...screen(26.21667,merc(46.48333)))===agas&&
        west.r[3]===1917&&west.r[4][0]==='hu'&&west.r[4][1]===1912&&
        owners.every(k=>membersOf(west).includes(k)&&tileByPlace.get(byID.get(k))===west)&&
        !comparison.profile[5].some(r=>r[0]<1930||r[0]===1941)
    }""")
    for year, total in [(1992, 6530), (2002, 6668), (2011, 5884), (1930, 3573)]:
        click(f'#plot [aria-label^="{year} "]')
        assert ev("[comparison.id,selectedTile.r[0],selectedTile.r[3]]") == ['URO21_21007', year, total]
        if year >= 1992:
            assert ev("membersOf(selectedTile).includes('RO680614')&&membersOf(selectedTile).length===8")
    click('#layers')
    page.select_option('#finer', 'survey')
    sync()
    assert ev("historicBorders==='survey'&&selectedTile.outline===fixedOutlines.get(comparison.id)")
    page.select_option('#finer', 'auto')
    sync()
    click('#layers')
    click('#areas')
    assert ev("tileByID.get('M5205002').r[3]===622&&tileByID.get('M5205002').r[4][1]===621")
    click('#historic')
    print('Agăș, Coșnea, Delnița and Păuleni-Ciuc map and chart verified', flush=True)

    jump('tulghes-1966')
    assert ev("""selectedTile.r[3]===4659&&selectedTile.r[4][1]===2530&&selectedTile.r[4][3]===2104&&
      selectedTile.roster.length===4&&selectedTile.landShare===1&&selectedTile.r[5]===87&&
      comparison.profile[5].filter(r=>r[0]===1992).length===2""")
    assert 'Varga' in page.inner_text('#source')
    rows = download()
    historic = [r for r in rows if r['year'] == '1966' and r['measure'] == 'Ethnicity / nationality']
    assert sum(int(r['count']) for r in historic) == 4659
    assert {r['fixed_area_id'] for r in rows} == {'URO21_86133'}
    assert all('#page=87' in r['link'] for r in historic)
    assert len({r['year'] for r in rows}) == 15
    assert ev("""()=>Object.entries(db.communeReturns).every(([id,rows])=>{
      const profile=tileHistory(id,null,true).profile;
      return Object.values(rows).every(r=>profile.areas.has(r)&&!profile.areas.get(r).parts)
    })""")
    print('Published municipality totals, both questions, page links and CSV verified', flush=True)

    jump('warsaw-1897')
    assert ev("""()=>{const a=selectedTile;
      return comparison.id==='UPL21_1007141286501'&&a.r[3]===826780&&a.outline.common&&
        a.outline.components.length===17&&commonID('DRU97_241')===comparison.id&&
        areaName(a)==='Warszawa'&&commonID('DRU97_253')==='DRU97_253'&&
        Object.keys(db.common.districts).length===148
    }""")
    ev("window.warsawOutline=selectedTile.outline;void 0")
    for year in (1921, 2002, 2021, 1897):
        click(f'#plot [aria-label^="{year} "]')
        assert ev("selectedTile.outline===warsawOutline&&selectedTile.r[0]") == year
        if year == 2021:
            assert ev("selectedTile.parts.length===17&&selectedTile.r[3]===2313274")
    assert ev("""()=>Object.entries(db.common.districts).every(([id,[district,a,b]])=>{
        const area=fixedOutlines.get(id);
        return a>=80&&b>=80&&commonID(district)===id&&area.components.every(k=>
          commonID(k)===id&&fixedOutlines.get(k).co===area.co)&&
          [...tileHistory(id,null,true).profile.areas.values()].every(row=>
            (row.outline===area||(row.outline.base===area&&row.edition===row.r[0]&&
              area.groupSurveys?.get(row.edition)?.shape===row.outline))&&row.landShare>=.2&&(!row.parts||
            row.parts.every(q=>q.r[0]===row.r[0]&&areaQuestion(q.r)===areaQuestion(row.r))))
    })""")
    assert not errors, errors
    print('Warsaw and all accepted district comparisons verified', flush=True)
    page.context.close()
