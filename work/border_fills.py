"""Close gaps between clipped census grids along a shared land frontier.

Run after collect_refinements.py with the World Polygons GeoPackage used by
tile_frontiers.py. Save the map outlines separately so the reporting land
used to qualify a census return never includes inferred border strips.
"""
from collections import defaultdict
from functools import lru_cache
import json
from math import isclose
from pathlib import Path

import shapely as geo
from pack_refinements import compact
from refine_areas import inventory, geometry, read, EPS
from tile_frontiers import clean, polygons, historic_edges, state_polygons, SHARED_DISTANCE
from modern import scale

# Map and reference rings use 1/10000 projected degrees. The small buffer
# recovers shared edges after noding without counting a corner as an edge.
UNITS = 10000
TOLERANCE = 1e-5
MIN_EDGE = 100 * TOLERANCE


def grids(editions, fixed, countries):
    # The complete inventory includes cells with no observations. A hole
    # inside one of those cells is not a gap between boundary sources.
    dates = defaultdict(dict)
    for owner, variants in editions['areas'].items():
        for years, _, _, cells, _, _, _, co in variants:
            if co in countries:
                for t in years:
                    dates[co, t].update(dict.fromkeys(cells, owner))
    # A county, or a municipality identical to its reference shape,
    # need not have an entry in the refinement table.
    for _, years, ids in json.loads(Path('tile-inventory.json').read_text()):
        for k in ids:
            co = k[1:3] if k.startswith(('U', 'K', 'Z')) else k[:2]
            if co in countries:
                for t in years:
                    dates[co, t].setdefault(k, fixed['owners'].get(k, k))
    return dates


def split_gap(gap, refs, reference_ids):
    # Intersect the gap alone. Never transfer existing land across a
    # municipal boundary just because a later inventory draws it differently.
    for j in sorted(refs.query(gap, predicate='intersects')):
        part = refs.geometries[j].intersection(gap)
        if part.area > EPS:
            for piece in polygons(part):
                yield reference_ids[j], piece
            gap = gap.difference(refs.geometries[j])
    # Some municipal grids also stop just short of the national line.
    for piece in polygons(gap):
        yield None, piece


def extend(land, frontier, other, refs, cells, owners, blocked, dated):
    """Allocate only connected, border-facing gaps bounded by this grid."""
    keys = list(cells)
    shapes = list(cells.values())
    index = geo.STRtree(shapes)
    # A divided estate may have its statistical owner across the border.
    # Require the actual retained polygon to be on the side we are filling.
    domestic = geo.contains(land, geo.point_on_surface(shapes))
    pieces = defaultdict(list)
    empty = land.difference(geo.union_all([*shapes, *blocked]))

    @lru_cache(None)
    def edge(j):
        return shapes[j].boundary.buffer(TOLERANCE, quad_segs=1)

    for gap in polygons(empty):
        if gap.area <= EPS or not frontier.intersects(gap) or other.intersects(gap):
            continue
        contact = gap.buffer(TOLERANCE).intersection(frontier)
        if contact.length < MIN_EDGE:
            continue
        if dated is not None and not len(dated.query(contact, predicate='dwithin', distance=SHARED_DISTANCE * UNITS)):
            continue
        nearby = index.query(gap, predicate='dwithin', distance=TOLERANCE)
        neighbours = sorted(nearby[domestic[nearby]])
        # A divided settlement across the national line can have the
        # longest coincident edge. Only the inland edge identifies a donor.
        border = contact.buffer(TOLERANCE)
        for owner, piece in split_gap(gap, *refs):
            if piece.area <= EPS:
                continue
            inside = piece.boundary.difference(border)
            choices = []
            for j in neighbours:
                shared = inside.intersection(edge(j)).length
                if shared > MIN_EDGE:
                    choices.append((owners[keys[j]] == owner, shared, keys[j]))
            # Prefer the same reference municipality, then longest contact
            # and stable cell ID. Without a local neighbour leave it blank.
            if choices:
                pieces[max(choices)[2]].append(piece)
    result = {}
    for k, additions in sorted(pieces.items()):
        g = clean(geo.union_all([cells[k], *additions]))
        added = sum(a.area for a in additions)
        assert g.is_valid and isclose(g.area, cells[k].area + added, rel_tol=1e-12, abs_tol=EPS), k
        result[k] = g
    return result


def generate(countries):
    fixed, base, original = inventory()
    editions = read('refinements')
    dates = grids(editions, fixed, countries)
    old, intervals = historic_edges()
    # Frontier files store 1e-5 projected degrees, the tile grids 1e-4.
    historical = geo.transform(old.geometries, lambda xy: xy / (scale / UNITS))
    detail = {k for k, _ in read('detail')} | {k for k, _ in read('prov') if k.startswith('H')}
    result = {'local': {}, 'areas': {}}

    def store(table, k, t, shape):
        variants = result[table].setdefault(k, [])
        rings = compact(shape)
        for v in variants:
            if v[1] == rings:
                v[0].append(t)
                return
        variants.append([[t], rings, list(shape.bounds)])

    @lru_cache(None)
    def patched(k, i):
        return geometry(editions['local'][k][i][1])

    def cell(k, t):
        for i, (years, _) in enumerate(editions['local'].get(k, [])):
            if t in years:
                return patched(k, i)
        return original(k, t)

    for co, land in sorted(countries.items()):
        frontier = geo.line_merge(geo.union_all([
            land.boundary.intersection(other.boundary)
            for code, other in countries.items() if code != co]))
        other = land.boundary.difference(frontier)
        geo.prepare(land)
        geo.prepare(other)
        geo.prepare(frontier)
        ids = sorted(k for k, group in fixed['units'].items()
                     if group[0].startswith('U'+co) and frontier.intersects(base(k)))
        refs = geo.STRtree([base(k) for k in ids])
        # Include the next row of local cells as well as cells on the line.
        available = sorted(detail | {k for (c, t), cells in dates.items() if c == co for k in cells})
        grid = geo.STRtree([original(k, None) for k in available])
        close = {available[i] for i in grid.query(frontier, predicate='intersects')}
        close.update(available[j] for j in grid.query(geo.union_all(refs.geometries), predicate='intersects'))
        for (code, t), owners in sorted(dates.items()):
            if code != co or t <= 1910:
                continue
            # As in tile_frontiers, a modern edge is eligible only where
            # the dated atlas marks the frontier as shared at this census.
            shared = tuple(i for i, (lo, hi, same) in enumerate(intervals) if same and lo <= t <= hi)
            if t <= 2019 and not shared:
                continue
            dated = geo.STRtree(historical[list(shared)]) if t <= 2019 else None

            keys = sorted(close & owners.keys())
            if not keys:
                continue
            # A clipped old settlement can belong to a different grid on
            # the other side. Reserve its surviving land, even with no row
            # in this census. Also protect missing municipal returns.
            blocked = []
            if detail.intersection(keys):
                blocked = [cell(k, t) for k in sorted((close & detail) - owners.keys())]
            elif not any(k.startswith('KHU') for k in keys):
                blocked = [base(k) for k in sorted(set(ids) - set(owners.values()))]
            cells = {k: cell(k, t) for k in keys}
            changes = extend(land, frontier, other, (refs, ids), cells, owners, blocked, dated)
            for k, g in changes.items():
                store('local', k, t, g)
            for owner in sorted({owners[k] for k in changes}):
                v = next((v for v in editions['areas'].get(owner, []) if t in v[0]), None)
                if v and v[4]:
                    merged = clean(geo.union_all([changes[k] if k in changes else cell(k, t) for k in v[3]]))
                    store('areas', owner, t, merged)
            print(co, t, len(changes), 'border tiles extended', flush=True)
    return result


if __name__ == '__main__':
    # The Hungary–Romania border and the two adjoining borders with Serbia.
    states = state_polygons({'HU', 'RO', 'RS'})
    data = generate({k: geo.transform(g, lambda xy: xy / (scale / UNITS)) for k, g in states.items()})
    Path('built/borderFills.json').write_text(json.dumps(data, separators=(',', ':')))
