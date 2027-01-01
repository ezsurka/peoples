"""Rebuild the national district table and its provincial comparison areas."""
import csv
import gzip
import html
import json
from pathlib import Path
import re
import sys
import zipfile

import pyproj
import shapely as geo
from shapely.geometry import Point, shape

from .boundaries import MAP, decode, districts, mercator, modern_land, parts, read, tile
from ..thrace import COLUMNS, PROVINCES, TABLE, district_rows, group, seat_rows


def transcribe(folder):
    source = read(folder, TABLE.split('/')[-1], TABLE)
    header = False
    with (MAP/'turkey1927.csv').open('w', encoding='utf8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['line','level','parent','name','population',*COLUMNS])
        for line, text in enumerate(source.read_text(encoding='utf-8-sig').splitlines(), 1):
            if not text.startswith('<tr>'):
                continue
            cells = re.split(r'<t[dh]\b[^>]*>', text)[1:]
            name, *values = [html.unescape(re.sub(r'<[^>]+>', '', v)).strip() for v in cells]
            if values[0] == 'Yekûn':
                continue
            if values[0] == 'Total':
                assert values == ['Total', *COLUMNS]
                header = True
                continue
            assert header and len(values) == len(COLUMNS)+1
            if name == 'Türkiye':
                country = line
                level, parent = 'country', ''
            elif text.startswith('<tr><th>'):
                province = line
                level, parent = 'province', country
            elif name.startswith('---'):
                level, parent = {'--- şehir':'urban', '--- köyler':'rural'}[name], district
            else:
                district = line
                level, parent = 'district', province
            writer.writerow([line,level,parent,name,*(0 if v == '-' else int(v) for v in values)])


def coordinates(folder, shapes):
    source = read(folder, 'TR.zip', 'https://download.geonames.org/export/dump/TR.zip')
    ids = {r['geonames_id']:(group(r['nuts'],line),r['seat']) for line,r in seat_rows().items()}
    assert len(ids)==391
    result = {}
    with zipfile.ZipFile(source).open('TR.txt') as stream:
        for record in stream:
            pid, name, _, _, lat, lon, kind, _, country, *_ = record.decode().split('\t')
            if pid not in ids:
                continue
            code, expected = ids.pop(pid)
            assert kind == 'P' and country == 'TR' and name == expected
            xy = [float(lon),float(lat)]
            point = mercator(Point(*xy))
            assert shapes[code].covers(point), (name,xy,code,shapes[code].distance(point))
            result[pid] = xy
    assert not ids
    return result


def build(atlas, folder):
    transcribe(folder)
    land = modern_land(atlas, 'TR')
    edirne = mercator(Point(26.56,41.68))
    thrace, = [g for g in parts(land) if g.covers(edirne)]
    project = pyproj.Transformer.from_crs(3035,4326,always_xy=True).transform
    shapes, names = {}, {}
    for f in json.loads((atlas/'v14/raw/nut10').read_bytes())['features']:
        code = f['properties']['NUTS_ID']
        if code.startswith('TR') and len(code)==5:
            polygon = mercator(geo.transform(shape(f['geometry']), project, interleaved=False))
            shapes[code] = polygon
            names[code] = f['properties']['NUTS_NAME']
    assert len(shapes)==81
    # GISCO excludes inland water such as Lake Van. Preserve those holes
    # instead of distributing a lake among adjacent districts as a border gap.
    footprint = geo.union_all(list(shapes.values()))
    lakes = [geo.Polygon(h) for p in parts(footprint) for h in p.interiors
             if geo.Polygon(h).area>.001]
    land = geo.union_all(parts(land.difference(geo.union_all(lakes).difference(footprint))))
    assert land.geom_type=='MultiPolygon' and land.is_valid
    layer = districts(shapes, land)
    # The straits separate the European mainland from Anatolia and the islands.
    # Split the two divided provinces without deleting either side.
    for code,label in [('TR100','İstanbul (Asian side and islands)'),('TR222','Çanakkale (Asian side and islands)')]:
        mainland, = [p for p in parts(layer[code]) if p.intersection(thrace).area > .98*p.area]
        layer[code+'A'] = layer[code].difference(mainland)
        layer[code] = mainland
        names[code+'A'] = label
        names[code] = PROVINCES[code][1]
    packed = {code:decode(tile(names[code],2010,'TR',code,g)[-1]) for code,g in layer.items()}
    union = geo.union_all(list(packed.values()))
    overlap = abs(sum(g.area for g in packed.values())-union.area)
    mismatch = union.symmetric_difference(geo.set_precision(land,0)).area/land.area
    assert geo.coverage_is_valid(list(packed.values()))
    assert overlap < 1e-8 and mismatch < 1e-5, (overlap,mismatch)
    seats = coordinates(folder, packed)
    # No district seat in Yalova. Do not copy a neighboring count.
    codes = {group(r['nuts'],line) for line,r in seat_rows().items()}
    assert layer.keys()-codes == {'TR425'}
    tiles = {code:tile(names[code],2010,'TR',code,layer[code]) for code in sorted(codes)}
    output = json.dumps(dict(tiles=tiles,seats=seats),ensure_ascii=False,sort_keys=True,separators=(',',':'))
    (MAP/'thrace1927.json.gz').write_bytes(gzip.compress(output.encode(),mtime=0))
    national, rows = district_rows()
    print(sum(national), 'in Türkiye,', len(rows), 'districts,', len(tiles), 'comparison areas')


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
