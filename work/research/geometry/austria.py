"""Rebuild the nine state outlines from the atlas's GISCO and LSIB downloads.

From work, run python3 -m research.geometry.austria /path/to/atlas-inputs
"""
from collections import defaultdict
import gzip
import json
from pathlib import Path
import sys

import pyproj
import shapely as geo
from shapely.geometry import shape

from .boundaries import MAP, coverage, decode, mercator, modern_land, tile


def build(path):
    # Eurostat GISCO NUTS_RG_01M_2010_3035_LEVL_3. The first four
    # characters identify a federal state, including Vienna in its own right.
    regions = defaultdict(list)
    for f in json.loads((path / 'v14/raw/nut10').read_bytes())['features']:
        code = f['properties']['NUTS_ID']
        if code.startswith('AT'):
            regions[code[:4]].append(shape(f['geometry']))
    assert len(regions) == 9 and sum(map(len, regions.values())) == 35
    transform = pyproj.Transformer.from_crs(3035, 4326, always_xy=True).transform
    shapes = coverage({k: mercator(geo.transform(geo.union_all(v), transform, interleaved=False))
                       for k, v in regions.items()}, .0008)
    # Node all nine outlines once. Clip at the common atlas perimeter, then
    # assign narrow border differences to the state with the longest shared edge.
    land = modern_land(path, 'AT')
    edges = geo.union_all([land.boundary, *(g.boundary for g in shapes.values())], grid_size=.0001)
    faces = geo.get_parts(geo.polygonize(geo.get_parts(edges)))
    for g in [land, *shapes.values()]:
        geo.prepare(g)
    members = defaultdict(list)
    for face in faces:
        point = face.representative_point()
        if not land.covers(point):
            continue
        owner = next((k for k, g in shapes.items() if g.covers(point)), None)
        if not owner:
            neighbours = [k for k, g in shapes.items() if g.intersects(face)]
            owner = (max(neighbours, key=lambda k: shapes[k].boundary.intersection(face).length)
                     if len(neighbours) > 1 else neighbours[0] if neighbours
                     else min(shapes, key=lambda k: shapes[k].distance(point)))
        members[owner].append(face)
    result = {k: geo.coverage_union_all(v) for k, v in members.items()}
    assert len(result) == 9 and geo.coverage_is_valid(list(result.values()))
    tiles = {}
    for key, polygon in result.items():
        tiles[key] = tile(key, 2010, 'AT', key, polygon)
    packed = [decode(t[-1]) for t in tiles.values()]
    union = geo.union_all(packed)
    assert abs(sum(g.area for g in packed) - union.area) < 1e-9
    mismatch = union.symmetric_difference(land).area / land.area
    print('Fraction of Austrian land differing after coordinate rounding', mismatch)
    assert mismatch < 1e-5
    return tiles


if __name__ == '__main__':
    data = build(Path(sys.argv[1]))
    blob = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    (MAP / 'austria.json.gz').write_bytes(gzip.compress(blob, mtime=0))
