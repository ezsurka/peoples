"""Check railway dates, painted linework and exports in the actual atlas."""
import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map
import numpy as np
import shapefile
import shapely as sh
from shapely import LineString, box
from research.geometry.railways import (METRES_TO_GRID, gista, gista_territory, italy_territory,
                                        overview, pack, soften_steps, start_year)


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
    assert paths == sorted(paths, key=lambda row: (row[0], str(row[1]), row[2]))
    assert all(len(r) >= 7 and len(r) % 2 == 1 and r[1] and (not r[2] or r[0] < r[2]) for r in paths)
    base = [r for r in paths if isinstance(r[1], int)]
    assert max(r[0] for r in base if r[1] > 0) == 1921
    assert any(r[1] < 0 and r[0] > 2000 for r in base)
    assert any(r[:3] == [1858, 16692, 1917] for r in base)
    assert all(until == 1917 and key > 0 for _, key, until, *_ in base if until)
    for prefix, total, ids, first, last in [('G', 851, 846, 1917, 1917), ('I', 860, 843, 1839, 1913)]:
        rows = [r for r in paths if str(r[1]).startswith(prefix)]
        assert len(rows) == total and len({r[1] for r in rows}) == ids
        assert rows[0][0] == first and rows[-1][0] == last and all(not r[2] for r in rows)

    # A border crossing keeps its foreign portion when a survey takes over.
    country, italy = box(0, -1, 2, 1), box(4, -1, 6, 1)
    def pieces(year):
        return [(until, tuple(x for x, _ in coords)) for until, coords in
                overview(LineString([(-1, 0), (1, 0)]), year, country, italy)]
    assert pieces(1900) == [(1917, (0, 1)), (0, (-1, 0))]
    assert pieces(1917) == [(0, (-1, 0))]
    assert pieces(1918) == [(0, (-1, 1))]
    assert not list(overview(LineString([(4, 0), (5, 0)]), 1913, country, italy))
    line = LineString([(0, 0), (170, 0), (170, 80), (340, 80)])
    smooth = soften_steps(line)
    assert smooth.coords[0] == line.coords[0] and smooth.coords[-1] == line.coords[-1]
    assert smooth.length < line.length


def check_surveys(folder):
    """Optional independent checks using the raw countrywide sources."""
    rows = json.loads(Path('built/railways.json').read_bytes())
    assert pack(folder) == rows

    def line(row):
        return LineString(np.cumsum(np.array(row[3:]).reshape(-1, 2), axis=0))

    gi = folder / 'gista'
    for footprint, cutoff in [(gista_territory(gi), 1917), (italy_territory(folder.parent), 1913)]:
        assert footprint.is_valid
        # Allow only the encoding tolerance at an international boundary.
        interior = footprint.buffer(-4)
        sh.prepare(interior)
        for row in rows:
            year, key, until = row[:3]
            if isinstance(key, int) and key > 0 and year <= cutoff and not until:
                assert not interior.intersects(line(row)), key

    with shapefile.Reader(str(gi / 'vasutallomas')) as reader:
        xy = [point for feature in reader.iterShapes() for point in feature.points]
    stations = sh.points(np.array(xy) * METRES_TO_GRID)

    def offsets(lines):
        tree = sh.STRtree(lines)
        return sh.distance(stations, tree.geometries[tree.nearest(stations)])

    original = offsets([LineString(coords) for _, _, _, coords in gista(gi)])
    atlas = offsets([line(row) for row in rows if str(row[1]).startswith('G')])
    assert len(atlas) == 2995 and sum(atlas < 5) == 2987
    assert np.array_equal(original < 5, atlas < 5) and np.max(np.abs(original - atlas)) < 4
    print('National masks, station positions and reproducible railway build passed', flush=True)


def check_ties(ev):
    # Count the actual painted cross ties outside the centre stroke.
    assert ev("""()=>{
      const saved=railwayBlocks;
      try{
        const p=new Path2D();p.moveTo(0,0);p.lineTo(625/240,0);
        railwayBlocks=[{since:1917,until:Infinity,p}];
        const canvas=document.createElement('canvas');canvas.width=625;canvas.height=11;
        const c=canvas.getContext('2d');c.setTransform(240,0,0,240,0,5.5);
        drawRailways(c,()=>true,240,1919);
        const pixels=c.getImageData(0,3,625,1).data,starts=[];
        for(let i=3;i<pixels.length;i+=4)
          if(pixels[i]>5&&(!pixels[i-4]||pixels[i-4]<=5))starts.push((i-3)/4);
        return starts
      }finally{railwayBlocks=saved}
    }""") == [int(15.15 + i * 31.25) for i in range(20)]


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
        # Cefa station, Episcopia Bihorului, the former Oradea line, a
        # 1911 Italian section and a 1920 addition outside either survey.
        assert ev("""()=>{
          const c=document.createElement('canvas').getContext('2d');
          c.lineWidth=.0002;
          const track=railwayPath(()=>true,railwayCutoff());
          return [[21.72,-53.2328],[21.8796,-53.5252],[21.9253,-53.4546],
                  [9.2604,-51.4795],[25.9768,-83.5108]].map(([x,y])=>c.isPointInStroke(track,x,y))
        }""") == [year >= 1917, year >= 1917, year < 1917, year >= 1911, year >= 1920]

    def ink():
        return ev("""()=>{
          const [x,y]=screen(21.72,-53.2328);
          if(x<3||x>=W-3||y<3||y>=H-3)throw Error('Rail sample outside viewport');
          return [...bg.getImageData(x*dpr-2,y*dpr-2,5,5).data]
        }""")

    cutoff(1919)
    assert ev('year===1910 && borderYear===1910 && historicTiles')
    if not mobile:
        check_ties(ev)
        # Both directions must erase the previous survey before fading.
        p.emulate_media(reduced_motion='no-preference')
        ev("""()=>{
          const present=presentTimeMotion;
          window.fadeSamples=[];
          presentTimeMotion=state=>{
            const alpha=(u,v)=>{
              const [x,y]=screen(u,v);
              return state.c.getImageData(x*timeInk.width/W,y*timeInk.height/H,1,1).data[3]
            };
            fadeSamples.push([periodEnd(),alpha(21.72,-53.2328),alpha(21.7439,-53.1939)]);
            present(state)
          }
        }""")
    press('#period')
    press('#later')
    cutoff(1920)
    press('#earlier')
    cutoff(1919)
    for _ in range(3):
        press('#earlier')
    cutoff(1916)
    press('#later')
    cutoff(1917)
    press('#later')
    press('#later')
    cutoff(1919)
    press('#single')
    cutoff(1910)
    press('#ten')
    cutoff(1919)
    if not mobile:
        assert ev('fadeSamples.slice(-2)') == [[1910,0,255],[1919,255,0]]
        p.emulate_media(reduced_motion='reduce')
    press('#five')
    cutoff(1914)
    press('#twenty')
    cutoff(1919)
    press('#ten')
    press('#period')
    cutoff(1919)
    if not mobile:
        for expected in [1919, 1910]:
            if expected == 1910:
                press('#period')
                press('#single')
                press('#period')
                cutoff(expected)
            before = ink()
            press('#layers')
            press('#railways')
            sync()
            assert ev('railwayCutoff()===null')
            assert (ink() != before) == (expected == 1919)
            press('#railways')
            press('#layers')
            cutoff(expected)
            assert ink() == before
        press('#period')
        press('#ten')
        press('#period')
        cutoff(1919)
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
            if(/RShapes|Ciccarelli|Frisnyák/.test(text))railLabels.push(text);
            return write.call(this,text,...args)
          }
        }""")
        press('#download')
        with p.expect_download() as save:
            press('#saveMap')
        assert save.value.suggested_filename.endswith('1910.png')
        sync()
        assert ev("railLabels.some(s=>s.includes('Railways ≤ 1910'))")
        assert ev("railLabels.some(s=>s.includes('Ciccarelli')) && !railLabels.some(s=>s.includes('Frisnyák'))")
        press('#carto')
        # A fresh hosted visit fetches the source index on demand.
        p.wait_for_selector('#modalContent a[href="https://www.openhistoricalmap.org/copyright"]', state='attached')
        credits = p.inner_text('#modalContent')
        assert all(name in credits for name in ['OpenHistoricalMap', 'Frisnyák', 'Ciccarelli', 'Groote'])
    print('Mobile' if mobile else 'Desktop', 'railway cutoffs and layer controls passed', flush=True)
    p.context.close()


if __name__ == '__main__':
    check_input()
    if len(sys.argv) > 2:
        check_surveys(Path(sys.argv[2]))
    target = sys.argv[1] if len(sys.argv) > 1 else '../index.html'
    url = target if target.startswith('http') else Path(target).resolve().as_uri()
    with sync_playwright() as pw:
        for mobile in (False, True):
            exercise(pw, url, mobile)
