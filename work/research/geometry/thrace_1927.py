"""Rebuild the national district table and the five East Thrace comparison areas."""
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

from .boundaries import MAP, decode, districts, equal_area, mercator, modern_land, parts, read, tile
from ..thrace import COLUMNS, PROVINCES, SEATS, TABLE, district_rows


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
    ids = {str(seat):(code,name) for code,group in SEATS.items() for name,(_,seat) in group.items()}
    result = {}
    with zipfile.ZipFile(source).open('TR.txt') as stream:
        for record in stream:
            pid, name, _, _, lat, lon, kind, _, country, *_ = record.decode().split('\t')
            if pid not in ids:
                continue
            code, expected = ids.pop(pid)
            assert kind == 'P' and country == 'TR' and name == ('Istanbul' if expected=='İstanbul' else expected)
            xy = [float(lon),float(lat)]
            point = mercator(Point(*xy))
            assert [k for k,g in shapes.items() if g.covers(point)] == [code], (name,xy)
            result[pid] = xy
    assert not ids
    return result


def build(atlas, folder):
    transcribe(folder)
    # LSIB and GISCO both separate the two straits. Keep only the mainland
    # component from each province. Never join across water to reach a seat.
    edirne = mercator(Point(26.56,41.68))
    land, = [g for g in parts(modern_land(atlas, 'TR')) if g.covers(edirne)]
    project = pyproj.Transformer.from_crs(3035,4326,always_xy=True).transform
    shapes = {}
    for f in json.loads((atlas/'v14/raw/nut10').read_bytes())['features']:
        code = f['properties']['NUTS_ID']
        if code in PROVINCES:
            polygon = mercator(geo.transform(shape(f['geometry']), project, interleaved=False))
            shapes[code], = [p for p in parts(polygon) if p.intersection(land).area > .98*p.area]
    assert shapes.keys() == PROVINCES.keys()
    layer = districts(shapes, land)
    tiles = {code:tile(PROVINCES[code][1],2010,'TR',code,g) for code,g in layer.items()}
    packed = {code:decode(t[-1]) for code,t in tiles.items()}
    union = geo.union_all(list(packed.values()))
    overlap = abs(sum(g.area for g in packed.values())-union.area)
    mismatch = union.symmetric_difference(land).area/land.area
    land = geo.set_precision(land, 0)
    share = equal_area(union.intersection(land))/equal_area(land)
    print(f'{100*share:.5f}% land, {overlap} overlap, {mismatch} perimeter difference')
    assert geo.coverage_is_valid(list(packed.values()))
    assert overlap < 1e-8 and mismatch < 1e-5 and share > .99999
    seats = coordinates(folder, packed)
    output = json.dumps(dict(tiles=tiles,seats=seats),ensure_ascii=False,sort_keys=True,separators=(',',':'))
    (MAP/'thrace1927.json.gz').write_bytes(gzip.compress(output.encode(),mtime=0))
    national, rows = district_rows()
    print(sum(national), 'in Türkiye,', len(rows), 'mainland districts,', sum(sum(r[3]) for r in rows))


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
