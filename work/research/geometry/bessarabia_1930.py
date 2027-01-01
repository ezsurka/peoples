"""Import the complete Ethnodoc 1930 table and the corresponding historical counties."""
import csv
import gzip
from io import BytesIO
import json
from pathlib import Path
import sys
import zipfile

import openpyxl
import shapefile
import shapely as geo
from shapely.geometry import Point, shape

from .boundaries import MAP, decode, districts, equal_area, parts, largest, mercator, modern_land, read, tile
from ..bessarabia import COUNTIES, GROUPS, counties

DATA = 'https://lambda.ios-regensburg.de/sites/default/files/mda_1930_ethnodoc_data.'
BOUNDARIES = 'https://geo-spatial.org/vechi/file_download/29417'
HEADINGS = ('Gesamt|Rumänen|Ungarn|Deutsche|Russen|Rutenen, Ukrainer|Serben, Kroaten, Slowenen|Bulgaren|'
            'Tschechen,  Slowaken|Polen|Hutzulen|Juden|Griechen|Albaner|Armenier|Türken|Tataren|Gagausen|'
            'Zigeuner|Andere|keine Angabe zur ethnischen Zugehörigkeit').split('|')


def spelling(name):
    return name.replace('ţ','ț').replace('ş','ș')


def source(folder):
    book = read(folder,'mda1930.xlsx',DATA+'xlsx')
    plain = read(folder,'mda1930.csv',DATA+'csv')
    sheet, = openpyxl.load_workbook(book,data_only=True).worksheets
    cells = list(sheet.values)
    assert list(cells[8][1:])==HEADINGS
    # The CSV loses diacritics in the county labels. Compare its entire
    # numeric matrix and read the actual place names from the workbook.
    text = list(csv.reader(plain.read_text(encoding='cp1252').splitlines(),delimiter=';'))
    assert [i for i,r in enumerate(cells,1) if type(r[1])==int and r[1]>100] == [10,*COUNTIES]
    with (MAP/'bessarabia1930.csv').open('w',encoding='utf8',newline='') as stream:
        writer = csv.writer(stream,lineterminator='\n')
        writer.writerow(['row','county','population',*GROUPS])
        for i in (10,*COUNTIES):
            name,*values = cells[i-1]
            assert list(map(str,values))==text[i-1][1:]
            if i==10:
                assert name=='Bessarabien/'
                name='Bessarabia'
            writer.writerow([i,spelling(name),*(0 if v=='-' else v for v in values)])
    counties()


def pack(outlines, land):
    layer = districts(outlines,land)
    tiles = {str(i):tile(COUNTIES[i][0],1930,'MD',str(i),g) for i,g in layer.items()}
    unpacked = [decode(t[-1]) for t in tiles.values()]
    union = geo.union_all(unpacked)
    assert geo.coverage_is_valid(unpacked)
    assert abs(sum(g.area for g in unpacked)-union.area)<1e-8
    mismatch = equal_area(union.symmetric_difference(geo.set_precision(land,0)))/equal_area(land)
    print(len(tiles),'counties, perimeter difference',mismatch)
    assert mismatch<1e-5
    return tiles


def build(atlas,folder):
    source(folder)
    path = read(folder,'judete1930.zip',BOUNDARIES)
    with zipfile.ZipFile(path) as archive:
        files = {ext:BytesIO(archive.read('judete_1930_GEOwgs84.'+ext)) for ext in ('dbf','shp','shx')}
    index = {name:i for i,(name,_) in COUNTIES.items()}
    outlines = {}
    with shapefile.Reader(**files,encoding='cp1250') as reader:
        assert len(reader)==71
        for feat in reader.iterShapeRecords():
            if feat.record[-1]!='CHIŞINĂU':
                continue
            key = index.pop(spelling(feat.record[0]))
            outlines[key] = mercator(shape(feat.shape.__geo_interface__))
    assert not index and geo.coverage_is_valid(list(outlines.values()))
    whole = geo.set_precision(geo.coverage_union_all(list(outlines.values())),.0001)
    # The historical region follows the Prut and Dniester. Keep every
    # intersecting county intact. Use modern Moldova only to measure coverage.
    land = modern_land(atlas,'MD')
    east = largest(land.difference(whole))
    assert east.covers(mercator(Point(29.65,46.84)))  # Tiraspol
    # A polygon difference can also yield stray boundary lines. A
    # GeometryCollection has no perimeter for the partition algorithm.
    west = geo.union_all(parts(land.difference(east)))
    assert west.covers(mercator(Point(28.84,47.02)))  # Chișinău
    selected = {i:g.intersection(west) for i,g in outlines.items()}
    shares = {i:round(100*equal_area(selected[i])/equal_area(g),2) for i,g in outlines.items()}
    print('Area inside Moldova (%)',shares,'of modern territory',100*equal_area(west)/equal_area(land))
    assert min(shares.values())>7 and shares[17]<8 and shares[21]<10 and shares[19]<36
    results = pack(outlines,whole)
    output = json.dumps(results,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
    (MAP/'bessarabia1930.json.gz').write_bytes(gzip.compress(output,mtime=0))


if __name__ == '__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
