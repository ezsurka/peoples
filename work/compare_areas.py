"""Build a disjoint crosswalk of the local polygon editions used by the atlas.

Only the statistics use this table. The original source polygons, census
records and map assignments remain intact. Geometry is measured in ETRS89-LAEA.
"""
from collections import Counter, defaultdict
import json
import re
from pathlib import Path

import numpy as np
from pyproj import Transformer
import shapely as geo
from spatial import polygon, read


def equal_area(pieces):
    # Coordinates in the bundle are Web Mercator world degrees, downward y.
    scale = np.pi * 6378137 / 1800000
    project = Transformer.from_crs(3857, 3035, always_xy=True).transform
    shapes = []
    for rings in pieces:
        polygons = [polygon(part) for part in rings]
        shapes.append(geo.union_all(polygons) if len(polygons) > 1 else polygons[0])
    result = geo.transform(shapes, lambda x, y: project(x*scale, -y*scale), interleaved=False)
    bad = ~geo.is_valid(result) | (geo.get_type_id(result) == 7)
    result[bad] = geo.buffer(result[bad], 0)
    return result


def intersections(source, target, region):
    """All positive intersections. Frontier fragments outside coverage are excluded."""
    keys = sorted(k for k in source if k in region)
    ids = sorted(target)
    a = [source[k] for k in keys]
    b = [target[k] for k in ids]
    if not a or not b:
        return {}
    left, right = geo.STRtree(b).query(a, predicate='intersects')
    areas = geo.area(geo.intersection(np.take(a, left), np.take(b, right)))
    table = defaultdict(dict)
    for i, j, overlap in zip(left, right, areas):
        if overlap > 0:
            table[keys[i]][ids[j]] = float(overlap)
    return table


def best(matches):
    # Deterministic tie break. A unit is never split between its neighbors.
    return min(matches, key=lambda uid: (-matches[uid], uid))


def geography():
    src = defaultdict(list)
    for k, rings in read('detail'):
        src[k].append(rings)
    for k, parts in read('prov'):
        if re.fullmatch('H[0-9]{7}', k):
            src[k].extend(parts)
    for layer, parts in read('localAreas').items():
        if layer in ('galicia', 'czech'):
            src.update(parts)
    official = read('official')
    modern = {k: a[7] for k, a in official['tiles'].items()
              if a[4] in ('AT','RO','HU','HR','SI','RS','SK','PL','CZ','EE','BG')}
    swiss = {'F'+k: a[3] for k, a in read('swiss').items()}
    all_shapes = {**src, **modern, **swiss}
    shapes = dict(zip(all_shapes, equal_area(all_shapes.values())))
    early = {k: shapes[k] for k in src}
    current = {k: shapes[k] for k in modern if k[:5] not in ('UEE11', 'UBG11')}
    return shapes, early, current, official


def historic(early, current, official):
    possible = {k: g for k, g in current.items() if k[1:3] not in ('BG','EE')}
    # Select a matching geographic region first. A polygon across the external
    # edge of coverage must not be pulled in by a narrow border intersection.
    refs = {k: next(iter(m.values()))[0] for k, m in official['links'].items() if k in early}
    keys = sorted(early)
    mid = geo.point_on_surface([early[k] for k in keys])
    ids = sorted(possible)
    index = geo.STRtree([possible[k] for k in ids])
    region = set(refs)
    region.update(keys[i] for i in index.query(mid, predicate='covered_by')[0])
    table = intersections(early, possible, region)
    return table, refs


def match_layers(table, shapes):
    """Match both directions where the older edition is locally coarser."""
    reverse = defaultdict(dict)
    for k, options in table.items():
        for other, value in options.items():
            reverse[other][k] = value
    # Assign the finer historic tiling across the entire region first.
    # Where subdivisions went the other way, the historic outline can
    # instead be the reference. Never mix overlapping editions or chain
    # a group into its neighbor through a second vintage.
    groups = defaultdict(list)
    assigned = set()
    for layer in (table, reverse):
        for k, options in layer.items():
            other = best(options)
            if k in groups or other in assigned or shapes[other].area < shapes[k].area:
                continue
            assigned.add(k)
            groups[other].append(k)
    for k, options in table.items():
        other = best(options)
        if shapes[other].area >= shapes[k].area:
            assert k in groups[other]
    return groups


def swiss_matches(shapes, places):
    # The same geometry ID may recur in many annual tables. Map it only once,
    # directly to the last (least subdivided) national edition, with no chaining.
    units = defaultdict(set)
    for p in places.values():
        for r in p[5]:
            if r[2].startswith('wCH'):
                units[r[0]].add('F'+str(r[7]))
    target = units[max(units)]
    early = set.union(*units.values()) - target
    table = intersections({k: shapes[k] for k in early}, {k: shapes[k] for k in target}, early)
    result = defaultdict(list)
    for k, options in table.items():
        result[best(options)].append(k)
    return result


def generate():
    shapes, early, current, official = geography()
    places = {x[6]: x for x in read('census')}
    table, refs = historic(early, current, official)
    # Only use a historical reference that has its own census return.
    table = {k:v for k,v in table.items() if k in places}
    groups = match_layers(table, shapes)
    for co in ('BG','EE'):
        source = {k:g for k,g in shapes.items() if k.startswith('U'+co+'11_')}
        target = {k:g for k,g in current.items() if k.startswith('U'+co+'21_')}
        for k, options in intersections(source, target, source).items():
            groups[best(options)].append(k)
    groups.update(swiss_matches(shapes, places))
    children = [k for ids in groups.values() for k in ids]
    assert len(set(children)) == len(children)
    assert not set(children).intersection(groups)
    assert all(shapes[k].intersects(shapes[id]) for k, ids in groups.items() for id in ids)
    # A crosswalk describes statistical supports, not alternate map fills.
    audit = Counter()
    for k, ids in groups.items():
        audit['fine tiles'] += len(ids)
        audit['reference areas'] += 1
        audit['several fine tiles'] += len(ids) > 1
        for pid in ids:
            if pid in refs:
                audit['linked places checked'] += 1
                audit['different from named or point link'] += refs[pid] != k
            if pid in table:
                assert best(table[pid]) == k
    for target, expected in {
        'URO21_157969': {'M4601016', 'M4601017', 'M4608009', 'M4608020'},
        'URO21_156767': {'M4601024', 'M4604008', 'M4604020'},
    }.items():
        assert set(groups[target]) == expected
        footprint = geo.union_all([shapes[k] for k in groups[target]])
        ref = shapes[target]
        common = footprint.intersection(ref).area
        print(target, 'intersection/union %.2f%%, coverage %.2f%%' % (
            100*common/footprint.union(ref).area, 100*common/ref.area))
        print([(places[k][0], round(100*table[k][target]/shapes[k].area,2)) for k in groups[target]])
    print('Reference areas by geography', Counter(
        k[1:3] if k.startswith('U') else 'Swiss' if k.startswith('F') else 'historic' for k in groups))
    print('Statistical areas', dict(audit))
    # Retain fractions for inspection. This describes the area intersecting
    # the reference, not the probability of a census or population match.
    overlap = geo.area(geo.intersection(
        [shapes[k] for k, ids in groups.items() for _ in ids],
        [shapes[k] for k in children]))
    shares = {k: round(100 * area / shapes[k].area, 2) for k, area in zip(children, overlap)}
    data = {k: {v:shares[v] for v in sorted(ids)} for k, ids in sorted(groups.items())}
    (Path('built')/'comparisons.json').write_text(json.dumps(data, separators=(',',':')))


if __name__ == '__main__':
    generate()
