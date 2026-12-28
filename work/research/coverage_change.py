"""Compare two standalone editions. Usage: python coverage_change.py OLD.html NEW.html OUTPUT.csv

Requires Playwright Chromium, NumPy, Shapely 2 and pyproj. Areas refer to
drawn reporting polygons, including any water in the supplied outlines.
"""
import csv
from pathlib import Path
import sys

import numpy as np
from playwright.sync_api import sync_playwright
from pyproj import Transformer
import shapely as geo

# Work in the European equal-area projection. The atlas stores projected
# coordinates at 10,000 units per degree of longitude with south positive.
project = Transformer.from_crs(3857, 3035, always_xy=True)


def footprint(shapes):
    polygons = []
    for rings in shapes:
        outer, *holes = [np.asarray(r).reshape((-1, 2)) for r in rings]
        polygons.append(geo.Polygon(outer, holes))
    if not polygons:
        return geo.Polygon()
    valid = geo.make_valid(np.asarray(polygons))
    return geo.union_all(valid, grid_size=.001)


def km2(geom):
    def transform(x, y):
        return project.transform(x * 11.131949079327358, -y * 11.131949079327358)
    return geo.transform(geom, transform, interleaved=False).area / 1e6


def measure(browser, path):
    page = browser.new_page()
    page.context.set_offline(True)
    page.goto(Path(path).resolve().as_uri(), timeout=120000)
    page.wait_for_selector('#loading', state='hidden', timeout=120000)
    counts, outlines = {}, {}
    page.evaluate('initFixed();planTiling();grouped=false;officialFirst=true')
    for basis in ('auto', 'lang'):
        data = page.evaluate('''filter => {
          basis=filter;
          const results={};
          for(const t of years){
            year=t;
            const stats=results[t]={};
            for(const view of ['pie','area','historic']){
              mapStyle=view==='pie'?'pie':'area';
              requestedStyle=view;historicTiles=view==='historic';
              const rows=[];
              for(const p of byYear[t]){
                const r=choose(p,t,false);
                if(r)rows.push({p,r,outline:boundaryFor(p,r)})
              }
              let items=view==='pie'?rows:areaPlan(rows,historicTiles);
              if(historicTiles)items=poolHistoric(items);
              const inputs=items.flatMap(a=>a.parts||[a]);
              const ids=new Set(items.map(a=>view==='pie'?a.p[6]:geometryID(a)));
              if(ids.size!==items.length||new Set(inputs.map(a=>a.p)).size!==inputs.length)
                throw Error('Repeated area or source in '+t+' '+view);
              stats[view]=items.length
            }
          }
          return results
        }''', basis)
        for t, values in data.items():
            counts[basis, int(t)] = values
    # In automatic mode these are the only new polygon inventories. Include
    # older layers in their vicinity, even across a modern boundary. The
    # difference of the two unions cancels all unchanged parts of the map.
    for t in (1947, 1989, 1991, 1999, 2001, 2019, 2021):
        for style in ('area', 'historic'):
            shapes = page.evaluate('''([t,view])=>{
              if(!byYear[t])return [];
              basis='auto';year=t;requestedStyle=view;mapStyle='area';historicTiles=view==='historic';
              const rows=[];
              for(const p of byYear[t]){
                const r=choose(p,t,false);
                if(r)rows.push({p,r,outline:boundaryFor(p,r)})
              }
              let items=areaPlan(rows,historicTiles);
              if(historicTiles)items=poolHistoric(items);
              const bounds={1947:[[25,34,31,38]],1989:[[19,39,22,43]],1991:[[13,45,17,47]],
                1999:[[23,51,33,57]],2001:[[20,53,27,57]],2019:[[23,51,33,57]],
                2021:[[-4,42,0,44],[14,35,15,37]]};
              return items.flatMap(a=>a.outline.paths)
                .filter(f=>bounds[t].some(([w,s,e,n])=>f.a<e&&f.c>w&&f.b<merc(s)&&f.d>merc(n)))
                .map(f=>f.rings.map(surveyRing))
            }''', [t, style])
            outlines[t, style] = footprint(shapes)
    page.context.close()
    return counts, outlines


def compare(old, new, output):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        before, base = measure(browser, old)
        after, now = measure(browser, new)
        browser.close()
    with Path(output).open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerow(['measure', 'year', 'view', 'before', 'after', 'net', 'net_footprint_km2'])
        for key in sorted(after):
            basis, t = key
            for style, n in after[key].items():
                old_n = before.get(key, {}).get(style, 0)
                change = ''
                if basis == 'auto' and style != 'pie':
                    change = 0
                    if (t, style) in now:
                        a, b = base[t, style], now[t, style]
                        change = round(km2(b.difference(a)) - km2(a.difference(b)), 2)
                    else:
                        assert old_n == n, (key, style)
                writer.writerow([basis, t, style, old_n, n, n - old_n, change])


if __name__ == '__main__':
    compare(*sys.argv[1:])
