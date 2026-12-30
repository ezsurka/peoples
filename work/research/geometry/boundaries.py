"""Compile census boundaries to the atlas coordinate grid. No GIS modules run on the site."""
import gzip
import json
from pathlib import Path
import sys
import numpy as np
import shapely as geo
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parent
MAP = ROOT.parent / 'map'


def modern_land(path, code):
    """Use the atlas land mask on the supplemental tables' projection grid."""
    sys.path.append(str(ROOT.parents[1]))
    from tile_frontiers import state_polygons, scale
    land = state_polygons({code}, path / 'earth/modern.gpkg')[code]
    return geo.set_precision(geo.transform(land, lambda xy: xy / scale), .0001)


def records():
    with gzip.open(MAP / 'returns.json.gz', 'rt') as stream:
        return json.load(stream)


def project(x, y):
    return np.array([x, -np.rad2deg(np.arcsinh(np.tan(np.deg2rad(y))))]).T


def lonlat(p):
    return [round(p.x, 6), round(float(np.rad2deg(np.arctan(np.sinh(-np.deg2rad(p.y))))), 6)]


def mercator(shape):
    return geo.transform(shape, lambda xy: project(*xy.T))


def decode(rings):
    polygons = []
    for polygon in rings:
        shell, *holes = [np.array(r).reshape(-1, 2) / 10000 for r in polygon]
        polygons.append(Polygon(shell, holes).buffer(0))
    return geo.union_all(polygons)


def parts(g):
    return [p for p in geo.get_parts(g) if p.geom_type == 'Polygon' and not p.is_empty]


def largest(g):
    return max(parts(g), key=lambda p:p.area)


def pack(g):
    def ring(r):
        return np.rint(np.array(r.coords)*10000).astype(int).ravel().tolist()
    shape = geo.set_precision(g, .0001)
    rings = [[ring(p.exterior), *map(ring, p.interiors)] for p in parts(shape)]
    assert rings
    return rings


def tile(name, year, country, code, g):
    rings = pack(g)
    return [name, *lonlat(largest(decode(rings)).representative_point()), year, country, code, None, rings]


def save(name, tiles, links, owners, sources, notes, existing=None, land=None):
    existing = existing or {}
    used = {u for table in links.values() for u in table.values()}
    assert used | set(owners.values()) == tiles.keys() | existing.keys()
    assert owners.keys() <= used and not owners.keys() & set(owners.values())
    assert notes.keys() == links.keys()
    geometry = {k: decode(v[-1]) for k,v in tiles.items()}
    for key, table in links.items():
        local = set(table.values())
        fixed = {owners.get(k,k) for k in local}
        for layer in (local, fixed):
            shapes = [geometry[k] for k in sorted(layer) if k not in existing]
            if not shapes:
                continue
            assert len(shapes) == len(layer)
            assert all(p.is_valid and not p.is_empty for p in shapes)
            overlaps = sum(p.area for p in shapes)-geo.union_all(shapes).area
            assert overlaps < 1e-8, (key, overlaps)
        print(key, len(table), 'returns', len(local), 'tiles', len(fixed), 'reference areas')
    payload = dict(tiles=tiles, links=links, owners=owners, sources=sources, notes=notes)
    if land is not None:
        edge = land.boundary
        payload['trimmed'] = sorted(k for k,g in geometry.items() if g.boundary.intersection(edge).length)
    b = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    (MAP / (name+'-areas.json.gz')).write_bytes(gzip.compress(b, mtime=0))


def coverage(shapes, simplify=0):
    """Node all shared edges once on the atlas grid, keeping holes and islands."""
    ids = list(shapes)
    polys = geo.set_precision([shapes[k] for k in ids], .0001)
    edges = geo.union_all(geo.boundary(polys), grid_size=.0001)
    faces = geo.get_parts(geo.polygonize(geo.get_parts(edges)))
    tree = geo.STRtree(polys)
    buckets = {k: [] for k in ids}
    for face in faces:
        hits = tree.query(face.representative_point(), predicate='within')
        if len(hits):
            i = max(hits, key=lambda i: (polys[i].area, -i))
            buckets[ids[i]].append(face)
    result = [geo.union_all(buckets[k]) for k in ids]
    if simplify:
        result = geo.coverage_simplify(result, simplify)
    return dict(zip(ids, result))
