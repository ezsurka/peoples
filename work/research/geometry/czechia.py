"""Reproduce the Czech district import from Charles University's public data.

From work: python3 -m research.geometry.czechia ATLAS_INPUTS CACHE
Only the build-time refresh needs the GIS libraries and xlrd.
"""
import csv
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import sys

import shapely as geo
from shapely.geometry import shape
import xlrd

from .boundaries import MAP, decode, districts, mercator, modern_land, read, tile
from ..czechia import LAYERS, SERVICE, TABLE_91, columns, validate


def layer(folder, index):
    url = f'{SERVICE}/{index}/query?where=1%3D1&outFields=*&outSR=4326&geometryPrecision=5&f=geojson'
    obj = json.loads(read(folder, f'layer{index}.geojson', url).read_bytes())
    assert not obj.get('exceededTransferLimit')
    return obj['features']


def check_1991(folder, rows):
    """Table 84/1 splits the residual differently. Compare the shared categories once."""
    sheet = xlrd.open_workbook(read(folder, 'cz91.xls', TABLE_91)).sheet_by_index(0)
    assert sheet.row_values(0)[0].startswith('Tab. 84/1.')
    names = {x['name']: x for x in rows}
    keys = 'population ces slo mor sle mad rom pol nem ukr'.split()
    for i in range(6, 90):
        row = sheet.row_values(i)
        if not row[0]:
            continue
        name = row[0].strip().replace(' - ', '-').replace('Hl. m. Praha', 'Praha')
        record = names.pop(name)
        assert [record[k] for k in keys] == [row[j] for j in (1, 2, 3, 4, 5, 7, 8, 9, 10, 12)]
        # A dash in the Czechoslovak column must also reconcile with
        # the complete table row and the university's combined balance.
        if row[6] == '-':
            row[6] = 0
        assert row[1] == sum(row[2:])
        assert row[6]+row[11]+row[13] == record['rus']+record['nji']
    assert not names and sheet.cell_value(90, 1) == 10302215


def returns(year, features):
    prefix = 'o_nar2_' if year in (1930, 1980, 1991) else 'o_nar_'
    for f in features:
        p = f['properties']
        key = str(p[f'KOD{year%100}_NAKI'])
        total = p['o_po' if year < 1961 else 'o_bo']
        values = {k.removeprefix(prefix): v for k, v in p.items() if k.startswith(prefix)}
        assert values.keys() == set(columns(year))
        if year == 1930:
            # 27 blank Polish cells in the detailed series are explicit
            # zeroes in the short series for the same district.
            if values['pol'] is None:
                assert p['o_nar_pol'] == 0
                values['pol'] = p['o_nar_pol']
            assert all(values[k] == p['o_nar_'+k] for k in ('csl','ruk','nem','mad','pol'))
            assert values['rom']+values['zid']+values['nji'] == p['o_nar_nji']
        if year >= 1961:
            assert key[2:] == str(p['KOD_91'])
        yield dict(year=year, code=key, name=p['NAZEV'], population=total, **values)


def check_regions(folder, index, features, year):
    groups = defaultdict(Counter)
    prefix = 'o_nar2_' if year >= 1980 else 'o_nar_'
    fields = ['o_bo' if year >= 1961 else 'o_po', *(prefix+k for k in columns(year))]
    for f in features:
        p = f['properties']
        groups[p['KRAJ']].update({k:p[k] for k in fields})
    for f in layer(folder, index+7):
        p = f['properties']
        assert groups.pop(p['KRAJ']) == {k:p[k] for k in fields}
    assert not groups


def build(atlas, folder):
    folder.mkdir(exist_ok=True, parents=True)
    land = modern_land(atlas, 'CZ')
    tiles, records = {}, []
    for year, index in LAYERS.items():
        features = layer(folder, index)
        rows = list(returns(year, features))
        validate(year, rows)
        if year >= 1950:
            check_regions(folder, index, features, year)
        if year == 1991:
            check_1991(folder, rows)
        shapes = {row['code']: mercator(shape(f['geometry'])) for row, f in zip(rows, features, strict=True)}
        layer_shapes = districts(shapes, land)
        for row in rows:
            key = row['code']
            assert key not in tiles
            tiles[key] = tile(row['name'], year, 'CZ', key, layer_shapes[key])
        packed = [decode(tiles[key][-1]) for key in layer_shapes]
        union = geo.union_all(packed)
        overlap = abs(sum(g.area for g in packed) - union.area)
        mismatch = union.symmetric_difference(land).area / land.area
        print(year, len(rows), 'districts, overlap', overlap, 'perimeter difference', mismatch)
        assert overlap < 1e-8 and mismatch < 1e-5
        records.extend(sorted(rows, key=lambda x:x['code']))
    with (MAP/'czechia.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for r in records for k in r)),
                                lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)
    data = json.dumps(tiles, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    (MAP/'czechia.json.gz').write_bytes(gzip.compress(data, mtime=0))


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
