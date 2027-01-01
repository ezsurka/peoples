"""Check railway dates, painted linework and exports in the actual atlas."""
import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map
from research.geometry.railways import start_year


def check_input():
    rail = {'railway': 'rail', 'start_date': '1900'}
    assert start_year(rail) == 1900
    assert start_year(dict(rail, opening_date='1903-12-31')) == 1903
    assert start_year(dict(rail, end_date='1958')) == 1900
    assert start_year({**rail, 'start_date:edtf': '1898/1902'}) == 1902
    for fields in ({'start_date': ''}, {'start_date': '1900-02-29'}, {'start_date': '1900?'},
                   {'start_date:edtf': '1900/'}, {'fixme': 'check start_date'},
                   {'railway': 'construction'}, {'service': 'siding'}, {'license': 'ODbL'}):
        assert start_year({**rail, **fields}) is None, fields
    paths = json.loads(Path('built/railways.json').read_bytes())
    assert paths == sorted(paths)
    assert all(len(r) >= 6 and len(r) % 2 == 0 and r[1] for r in paths)
    assert max(r[0] for r in paths if r[1] > 0) == 1921
    assert any(r[1] < 0 and r[0] > 2000 for r in paths)
    assert [1920, 16788, 216908, -531673, 83, 8] in paths


def exercise(pw, url, mobile):
    p = atlas_page(pw, url, viewport=dict(width=390, height=844) if mobile else dict(width=1420, height=935),
                   is_mobile=mobile, has_touch=mobile, reduced_motion='reduce')
    p.set_default_timeout(90000)
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    if url.startswith('file:'):
        p.context.set_offline(True)
    p.goto(url + '#gepiu-1910-historic')
    ev = p.evaluate
    press = p.tap if mobile else p.click

    def sync():
        wait_for_map(p, "ready && $('loading').hidden && !drawId && !dirty && !motion && !timeTween && !sliding")
        assert not errors, errors

    def cutoff(year):
        sync()
        assert ev("[railwayCutoff(),$('railYear').textContent,$('railNote').hidden]") == [
            year, '≤ ' + str(year), year <= 1921]
        # RShapes 16788 is a short section just south of Cefa dated 1920.
        # Measure actual stroke inclusion, independently of the layer label.
        assert ev("""()=>{
          const c=document.createElement('canvas').getContext('2d');
          c.lineWidth=.0001;
          return c.isPointInStroke(railwayPath(()=>true,railwayCutoff()),21.69495,-53.1669)
        }""") == (year >= 1920)

    def ink():
        return ev("""()=>{
          const [x,y]=screen(21.69495,-53.1669);
          if(x<3||x>=W-3||y<3||y>=H-3)throw Error('Rail sample outside viewport');
          return [...bg.getImageData(x*dpr-2,y*dpr-2,5,5).data]
        }""")

    cutoff(1919)
    assert ev('year===1910 && borderYear===1910 && historicTiles')
    if not mobile:
        # Inspect the old image at the start of the transition. A railway
        # from 1920 must disappear immediately when rewinding to 1919.
        p.emulate_media(reduced_motion='no-preference')
        ev("""()=>{
          const present=presentTimeMotion;
          window.fadeSamples=[];
          presentTimeMotion=state=>{
            const [x,y]=screen(21.69495,-53.1669);
            const alpha=state.c.getImageData(x*timeInk.width/W,y*timeInk.height/H,1,1).data[3];
            fadeSamples.push([periodEnd(),alpha]);
            present(state)
          }
        }""")
    press('#period')
    press('#later')
    cutoff(1920)
    press('#earlier')
    cutoff(1919)
    if not mobile:
        assert ev('fadeSamples.slice(-2)') == [[1920,255],[1919,0]]
        p.emulate_media(reduced_motion='reduce')
    press('#single')
    cutoff(1910)
    press('#five')
    cutoff(1914)
    press('#twenty')
    cutoff(1919)
    press('#ten')
    press('#period')
    cutoff(1919)
    if not mobile:
        for expected in [1919, 1920]:
            if expected == 1920:
                press('#period')
                press('#later')
                press('#period')
                cutoff(expected)
            before = ink()
            press('#layers')
            press('#railways')
            sync()
            assert ev('railwayCutoff()===null')
            assert (ink() != before) == (expected == 1920)
            press('#railways')
            press('#layers')
            cutoff(expected)
            assert ink() == before
    p.select_option('#jump', 'gepiu-2021')
    cutoff(2029)
    press('#layers')
    assert p.is_visible('#railNote')
    assert ev("$('railNote').getBoundingClientRect().bottom <= $('settings').getBoundingClientRect().bottom")
    press('#railways')
    sync()
    assert not p.is_visible('#railNote')
    press('#railways')
    press('#layers')
    press('#areas')
    cutoff(2029)
    press('#pies')
    cutoff(2029)
    if not mobile:
        p.select_option('#jump', 'gepiu-1910')
        press('#period')
        press('#single')
        press('#period')
        cutoff(1910)
        ev("""()=>{
          window.railLabels=[];
          const write=CanvasRenderingContext2D.prototype.fillText;
          CanvasRenderingContext2D.prototype.fillText=function(text,...args){
            if(String(text).includes('RShapes'))railLabels.push(text);
            return write.call(this,text,...args)
          }
        }""")
        press('#download')
        with p.expect_download() as save:
            press('#saveMap')
        assert save.value.suggested_filename.endswith('1910.png')
        sync()
        assert ev("railLabels.some(s=>s.includes('Railways ≤ 1910'))")
        press('#carto')
        # A fresh hosted visit fetches the source index on demand.
        p.wait_for_selector('#modalContent a[href="https://www.openhistoricalmap.org/copyright"]', state='attached')
        assert 'OpenHistoricalMap' in p.inner_text('#modalContent')
    print('Mobile' if mobile else 'Desktop', 'railway cutoffs and layer controls passed', flush=True)
    p.context.close()


if __name__ == '__main__':
    check_input()
    target = sys.argv[1] if len(sys.argv) > 1 else '../index.html'
    url = target if target.startswith('http') else Path(target).resolve().as_uri()
    with sync_playwright() as pw:
        for mobile in (False, True):
            exercise(pw, url, mobile)
