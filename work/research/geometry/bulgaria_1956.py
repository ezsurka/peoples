"""Rebuild Bulgaria 1956 from two census transcriptions and the district layer."""
import csv
import gzip
import html
import json
from pathlib import Path
import re
import sys

import shapely as geo
from shapely.geometry import Point, shape

from .boundaries import MAP, decode, districts, equal_area, mercator, modern_land, read, tile
from ..bulgaria import CITY, COLUMNS, DISTRICTS, TABLE, TOTALS, city_rows, district_rows

LAYER = 'https://services3.arcgis.com/jzslazl8UKsLRsUc/ArcGIS/rest/services/BG_AU_1951_1959/FeatureServer/1'
HEADINGS = ('Bulgarians Macedonians Russians Czechs Serbs Other_Slavs Turks Romanies Armenians Greeks '
            'Jews Tatars Romanians Karakachans Albanians Germans Hungarians Kutsovlachs Other_non-Slavs')


def table(folder, url):
    path = read(folder, url.split('/')[-1], url)
    for line, text in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        if text.lower().startswith('<tr>'):
            cells = re.split(r'<t[dh]\b[^>]*>', text)[1:]
            yield line, [html.unescape(re.sub(r'<[^>]+>', '', value)).strip() for value in cells]


def numbers(row):
    values = [0 if cell == '-' else int(cell) for cell in row[2:]]
    assert min(values) >= 0 and sum(values[1:]) == values[0]
    return values


def census(folder):
    rows = [r for line,r in table(folder, TABLE)]
    assert rows[1][3:] == [k.replace('_', ' ') for k in HEADINGS.split()]
    assert rows[2][0] == 'България' and numbers(rows[2]) == [7613709, *TOTALS.values()]
    assert len(rows) == 5 + len(DISTRICTS)*3
    for i in range(2, len(rows), 3):
        total, towns, villages = rows[i:i+3]
        assert towns[1] == '- urban' and villages[1] == '- rural'
        assert numbers(total) == [a+b for a,b in zip(numbers(towns), numbers(villages), strict=True)]
    with (MAP/'bulgaria1956.csv').open('w', encoding='utf8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['row','fid','district','population',*COLUMNS])
        for i, fid in enumerate(DISTRICTS):
            row = 5+3*i
            writer.writerow([row+1, fid, rows[row][0], *numbers(rows[row])])
    return list(district_rows())


def check_cities(folder, outlines):
    from collections_atlas import supplements
    data = {k:json.loads(Path('built', k+'.json').read_bytes()) for k in
            ('census','official','regional','new_tables','ext','spatial','extraLabels')}
    supplements(data)
    cities = {r[5]:(p,r) for p,r in city_rows(data)}
    parents = {(name,str(pop)):fid for fid,(name,_,_,pop) in DISTRICTS.items()}
    fid = None
    results = []
    for line, values in table(folder, data['ext'][CITY][3]):
        key = values[0],values[2]
        if key in parents:
            fid = parents.pop(key)
        if line not in cities:
            continue
        p,r = cities.pop(line)
        assert fid and values[0].startswith('гр. ') and values[1] == 'gr. '+r[6].split(' · ')[0]
        columns = 'bg mk ru osl tr rm am gr jw ta ro onsl'.split()
        total, *counts = numbers(values)
        assert r[3] == total and dict(zip(r[4][::2],r[4][1::2])) == {
            k:n for k,n in zip(columns,counts,strict=True) if n}
        point = mercator(Point(*p[3:5]))
        assert [i for i,g in outlines.items() if g.covers(point)] == [fid], (p[0],fid)
        results.append([line,p[6],values[0],fid,total])
    assert not parents and not cities and len(results) == 44
    with (MAP/'bulgaria1956-cities.csv').open('w', encoding='utf8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['line','place','town','fid','population'])
        writer.writerows(results)


def build(atlas, folder):
    folder.mkdir(exist_ok=True, parents=True)
    rows = census(folder)
    query = '/query?where=1%3D1&outFields=*&outSR=4326&geometryPrecision=5&f=geojson'
    obj = json.loads(read(folder, 'bg1956.geojson', LAYER+query).read_bytes())
    assert not obj.get('exceededTransferLimit')
    shapes = {}
    for feature in obj['features']:
        p = feature['properties']
        fid = p['FID']
        assert fid not in shapes and p['Type'] == 'Окръг' and p['Name'] == DISTRICTS[fid][1]
        assert p['Date_From'] == -599616000000 and p['Date_To'] == -347241600000
        shapes[fid] = mercator(shape(feature['geometry']))
    assert shapes.keys() == DISTRICTS.keys() and all(g.is_valid for g in shapes.values())
    assert sum(g.area for g in shapes.values()) - geo.union_all(list(shapes.values())).area < 1e-8
    land = modern_land(atlas, 'BG')
    layer = districts(shapes, land)
    tiles = {str(fid):tile(name,1956,'BG',str(fid),layer[fid]) for fid,_,name,*_ in rows}
    packed = {int(k):decode(v[-1]) for k,v in tiles.items()}
    union = geo.union_all(list(packed.values()))
    overlap = abs(sum(g.area for g in packed.values()) - union.area)
    mismatch = union.symmetric_difference(land).area / land.area
    print(len(packed), 'districts, overlap', overlap, 'perimeter difference', mismatch)
    assert overlap < 1e-8 and mismatch < 1e-5
    assert geo.coverage_is_valid(list(packed.values()))
    land = geo.set_precision(land, 0)
    share = equal_area(union.intersection(land)) / equal_area(land)
    print(f'{100*share:.5f}% of Bulgarian land in the atlas')
    assert share > .99999
    assert packed[5].touches(packed[7]) and packed[5].covers(mercator(Point(23.32,42.70)))
    assert packed[11].covers(mercator(Point(27.91,43.21)))
    check_cities(folder, packed)
    output = json.dumps(tiles, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    (MAP/'bulgaria1956.json.gz').write_bytes(gzip.compress(output, mtime=0))


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
