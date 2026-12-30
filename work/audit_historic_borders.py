"""Sample both sides of every mapped border in the default Historic Tiles view.

From work, with the Playwright and geographic dependencies installed, run
    python3 audit_historic_borders.py ../index.html /tmp/border-review

Use the matching offline build, built/hydro.json, built/borders.json, and
earth/modern.gpkg. Results are screening points, not automatic repair targets.
A river, divided estate or protected survey cell can explain a blank point.

border-probes.csv records blank points at 100 m where either a reporting
reference also has colour inland, or both sides have colour at 1 km.
Exclude gaps explained by a missing return or the 20% reporting minimum.
The two-sided test additionally requires a blank at 25 m and the same
reference owner 1 km inland. Check the original survey before filling.

border-windows.csv counts distinct windows for each test. The last column
uses the two-sided test at least 500 m from the atlas's mapped hydrography.
Dated lines exclude segments already covered by modern borders.
"""
import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright
import shapely as geo

from modern import scale
from tile_frontiers import clean, line_index

UNITS = 10_000  # The atlas uses projected degrees in fixed-point coordinates.
STEP_KM = .25
WATER_M = 500


def capture(file):
    """Deduplicate rings by owner and path, retaining the state in each window."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(reduced_motion='reduce')
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.context.set_offline(True)
        page.goto(file.resolve().as_uri() + '#turnu-1966-historic', timeout=150000)
        page.wait_for_selector('#loading', state='hidden', timeout=150000)
        page.wait_for_function('!drawId&&!dirty&&!motion&&!sliding')
        views, refs = page.evaluate("""()=>{
          initFixed();planTiling();basis='auto';mode='c';selected=null;preferredYear=null;comparison=null;
          requestedStyle='historic';historicTiles=true;mapStyle='area';finerBorders=true;
          const shapes=[],refs=[],byOwner=new Map(),views=[];
          function shape(k,g){
            if(!byOwner.has(k))byOwner.set(k,new Map());
            const cache=byOwner.get(k);
            if(!cache.has(g.paths)){
              const v={k,paths:g.paths,plain:false,shown:[],excluded:[],missing:[]};
              cache.set(g.paths,v);shapes.push(v)
            }
            return cache.get(g.paths)
          }
          for(const [k,g] of fixedOutlines){
            shape(k,g).plain=true;
            refs.push([k,g.co||g.territory,formatPlace(historicLabel(g))])
          }
          for(const size of [1,5,10,20]){
            grouped=size>1;windowSize=size;
            for(const t of new Set(years.map(y=>grouped?firstYear(y):y))){
              year=t;views.push([size,t,shownYears().at(-1)])
            }
          }
          window.borderCheck={shapes,shape,views};
          return [views,refs]
        }""")
        for start in range(0, len(views), 8):
            count = page.evaluate("""start=>{
              const {views,shape,shapes}=borderCheck;
              for(let j=start;j<Math.min(views.length,start+8);j++){
                const [size,t]=views[j];
                grouped=size>1;windowSize=size;year=t;
                all=[...censusPool(shownYears())].map(p=>{
                  const r=choose(p,year);
                  return r?{p,r,outline:boundaryFor(p,r)}:null
                }).filter(Boolean).sort((a,b)=>b.r[3]-a.r[3]);
                planDisplay();
                if(tileByID.size!==areaPaintOrder.length||areaPaintOrder.some(a=>
                    !fixedOutlines.has(geometryID(a))||tileByID.get(geometryID(a))!==a))
                  throw Error('Unaccounted historic area in '+t);
                for(const [k,g] of fixedOutlines){
                  const a=tileByID.get(k),v=shape(k,a?.outline||historicOutline(k,t,grouped));
                  (a?v.shown:rejectedAreas.has(k)?v.excluded:v.missing).push(j)
                }
              }
              return shapes.length
            }""", start)
        # Stream the numeric rings in batches. A map can exceed 200 MB.
        def batches():
            for start in range(0, count, 500):
                yield from json.loads(page.evaluate("""start=>JSON.stringify(
                  borderCheck.shapes.slice(start,start+500).map(v=>
                    [v.k,v.plain,v.shown,v.excluded,v.missing,
                     v.paths.map(p=>p.rings.map(r=>Array.from(r)))])
                )""", start))

        index = Outlines(views, refs, batches())
        browser.close()
        if errors:
            raise RuntimeError(errors)
        return index


def bits(indices):
    return sum(1 << i for i in set(indices))


def active(mask):
    while mask:
        end = mask & -mask
        yield end.bit_length() - 1
        mask -= end


class Outlines:
    """One spatial lookup per probe, using a bit per view for each shape."""

    def __init__(self, views, refs, records):
        self.views = views
        self.refs = refs
        ids = {k: i for i, (k, *_) in enumerate(refs)}
        cells = []
        owners = []
        plain = []
        states = []
        reported = defaultdict(int)
        for k, reference, shown, excluded, missing, paths in records:
            owner = ids[k]
            masks = bits(shown), bits(excluded), bits(missing)
            reported[owner] |= masks[0]
            for part in paths:
                rings = [np.asarray(r).reshape(-1, 2) for r in part]
                form = clean(geo.Polygon(rings[0], rings[1:]))
                if form.is_empty:
                    continue
                cells.append(form)
                owners.append(owner)
                plain.append(reference)
                states.append(masks)
        self.owners = np.asarray(owners)
        self.plain = np.asarray(plain)
        self.states = np.asarray(states, dtype=object)
        self.reported = np.asarray([reported[i] for i in range(len(refs))], dtype=object)
        self.tree = geo.STRtree(cells)
        geo.prepare(self.tree.geometries)

    def locate(self, points, expected=None):
        i, j = self.tree.query(geo.points(points))
        inside = geo.intersects_xy(self.tree.geometries[j], *points[i].T)
        i, j = i[inside], j[inside]
        flags = np.zeros((len(points), 3), dtype=object)
        np.bitwise_or.at(flags, i, self.states[j])
        if expected is not None:
            matched = self.owners[j] == expected[i]
            same = np.zeros(len(points), dtype=object)
            np.bitwise_or.at(same, i[matched], self.states[j[matched], 0])
            return flags[:, 0], same
        reference = np.full(len(points), -1, dtype=int)
        fixed = self.plain[j]
        reference[i[fixed]] = self.owners[j[fixed]]
        return flags.T, reference


def stations(line):
    """Sample by ground distance, with one-kilometre normals at each midpoint."""
    pts = geo.get_coordinates(line) * UNITS / scale
    delta = np.diff(pts, axis=0)
    length = np.hypot(*delta.T)
    valid = length > 0
    if not valid.any():
        return np.empty((0, 4))
    start = pts[:-1][valid]
    delta, length = delta[valid], length[valid]
    mid = start[:, 1] + delta[:, 1] / 2
    per_km = UNITS * np.cosh(np.radians(mid / UNITS)) / 111.195
    dist = length / per_km
    end = np.cumsum(dist)
    n = math.ceil(end[-1] / STEP_KM)
    step = (np.arange(n) + .5) * (end[-1] / n)
    i = np.searchsorted(end, step)
    loc = start[i] + delta[i] * ((step - end[i]) / dist[i] + 1)[:, None]
    normal = delta[i, ::-1] * [1, -1] * (per_km[i] / length[i])[:, None]
    return np.column_stack([loc, normal])


def historic_edges():
    """Use the same HistoGIS and CShapes year ranges as the displayed lines."""
    lines, dates = [], []
    for lo,hi,arr,*extra in json.loads(Path('built/borders.json').read_text()):
        a = np.array(arr).reshape(-1,2)*10
        shared = set(extra[0] if extra else [])
        start = 0
        for i in range(1,len(a)):
            if i==len(a)-1 or (i in shared)!=((i-1) in shared) or i-start>=40:
                if i>start:
                    lines.append(geo.LineString(a[start:i+1]))
                    dates.append((lo,hi,start in shared))
                start = i
    return geo.STRtree(lines), dates


def boundaries(views):
    modern, pairs = line_index()
    old, periods = historic_edges()
    groups = defaultdict(list)
    always = (1 << len(views)) - 1
    for line, pair in zip(modern.geometries, pairs):
        groups['-'.join(sorted(pair)), always].append(line)
    for line, (lo, hi, shared) in zip(old.geometries, periods):
        if not shared:
            visible = bits(i for i, (_, _, t) in enumerate(views) if lo <= t <= hi)
            if visible:
                groups['Dated', visible].append(line)
    for (border, visible), lines in sorted(groups.items()):
        yield border, visible, np.vstack([stations(line) for line in lines])


def water_index():
    shapes = []
    for lake, _, coords in json.loads(Path('built/hydro.json').read_text()):
        pts = np.asarray(coords).reshape(-1, 2)
        shapes.append(clean(geo.Polygon(pts)) if lake and len(pts) >= 3 else geo.LineString(pts))
    return geo.STRtree(shapes)


def degrees(point):
    lon, y = point / UNITS
    lat = -math.degrees(math.atan(math.sinh(math.radians(y))))
    return round(lon, 6), round(lat, 6)


def inspect(index, water, border, visible, lines, writer, totals):
    def periods(mask):
        return ' '.join(str(t) if n == 1 else f'{t}–{t+n}'
                        for n, t, _ in (index.views[i] for i in active(mask)))

    origin, normal = lines[:, :2], lines[:, 2:]
    sides = []
    for sign in (-1, 1):
        near = origin + sign * .1 * normal
        flags, ref = index.locate(near)
        inland = origin + sign * normal
        far, same = index.locate(inland, ref)
        close = index.locate(origin + sign * .025 * normal)[0][0]
        sides.append((near, flags, ref, inland, far, same, close))
    for side, (near, flags, ref, inland, far, same, close) in enumerate(sides):
        opposite, across = sides[1-side][3:5]
        shown, excluded, missing = flags
        blank = visible & ~(shown | excluded | missing)
        reference = np.where(ref >= 0, index.reported[ref], 0)
        overlap = blank & reference & far
        between = blank & ~reference & far & across
        two_sided = overlap & same & across & ~close
        for mask, label in [(shown | far, 'colour'), (far & across, 'both'),
                            (overlap | between, 'review'), (two_sided, 'two_sided')]:
            totals[label] |= int(np.bitwise_or.reduce(mask)) & visible
        candidate = np.flatnonzero(overlap | between)
        if not len(candidate):
            continue
        hits, distances = water.query_nearest(geo.points(near[candidate]), all_matches=False,
                                               return_distance=True)
        for i, distance in zip(candidate[hits[0]], distances):
            metres = distance * 1000 / math.hypot(*normal[i])
            k, co, name = index.refs[ref[i]] if ref[i] >= 0 else ('', '', '')
            if metres >= WATER_M and two_sided[i]:
                totals['away_from_water'] |= two_sided[i]
            writer.writerow([border, *degrees(near[i]), k, name, co, round(metres),
                             periods(overlap[i]), periods(between[i]), periods(two_sided[i]),
                             *degrees(inland[i]), *degrees(opposite[i])])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('atlas', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    index = capture(args.atlas)
    print(len(index.views), 'windows,', len(index.refs), 'reference areas', flush=True)
    water = water_index()
    totals = defaultdict(Counter)
    with (args.output / 'border-probes.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['border', 'longitude', 'latitude', 'fixed_id', 'area', 'region',
                         'approx_water_m', 'reported_reference_windows', 'between_windows',
                         'same_area_and_both_sides_windows', 'inland_lon', 'inland_lat',
                         'opposite_lon', 'opposite_lat'])
        for border, visible, lines in boundaries(index.views):
            row = totals[border]
            row['stations'] += len(lines)
            row['visible'] |= visible
            inspect(index, water, border, visible, lines, writer, row)
    keys = ['visible', 'colour', 'both', 'review', 'two_sided', 'away_from_water']
    with (args.output / 'border-windows.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['border', 'stations', *[key + '_windows' for key in keys]])
        for border, row in sorted(totals.items()):
            writer.writerow([border, row['stations'], *[row[key].bit_count() for key in keys]])
    print('Modern borders', len(totals) - int('Dated' in totals))
    print('Sample stations including dated lines', sum(row['stations'] for row in totals.values()))


if __name__ == '__main__':
    main()
