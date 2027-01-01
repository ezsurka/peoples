"""Measure selected land, cross-edition marker positions and overlap after packing.

From work: python3 -m research.geometry.check_czechia ATLAS_INPUTS
"""
import gzip
import json
from pathlib import Path
import sys
import shapely as geo
from shapely.geometry import Point, Polygon

import map_extent
from ..czechia import district_rows
from ..integrate import unpack
from .boundaries import decode, equal_area, mercator, modern_land, project


def check(folder):
    tiles = unpack('czechia')
    land = geo.set_precision(modern_land(folder, 'CZ'), 0)
    with gzip.open(map_extent.ROOT/'selection.gz', 'rt') as stream:
        rings = [geo.make_valid(mercator(Polygon(ring))) for ring in json.load(stream)]
    target = land.intersection(geo.symmetric_difference_all(rings))
    area = equal_area(target)
    for year, rows in district_rows().items():
        selected, excluded = [], set()
        for row in rows:
            key = row['code']
            district = decode(tiles[key][-1])
            marker = tiles['91'+key[2:] if year >= 1961 else key][1:3]
            assert district.covers(Point(project(*marker))), (year, key)
            if map_extent.inside(*marker):
                selected.append(district)
            else:
                excluded.add(row['name'])
        assert excluded == ({'Hlučín'} if year < 1961 else set())
        union = geo.union_all(selected)
        assert abs(sum(g.area for g in selected)-union.area) < 1e-8
        share = equal_area(union.intersection(target)) / area
        print(year, len(selected), 'districts,', f'{100*share:.5f}% of selected land')
        assert share > .9997, (year, share)


if __name__ == '__main__':
    check(Path(sys.argv[1]))
