"""Extend the 1900 register on the same Ostafin et al. cadastre as local_areas.py."""
import csv
import gzip
import io
import json
from pathlib import Path
import sys
import zipfile
import pyproj
import shapefile
from shapely.geometry import shape
from boundaries import MAP, ROOT, decode, geo, largest, lonlat, mercator, pack

BUILT = ROOT.parents[1] / 'built'


def inventory(path):
    for file in ('gal9.zip','gal10.zip'):
        with zipfile.ZipFile(path/'east'/file) as z:
            prefix, = [k[:-4] for k in z.namelist() if k.endswith('.shp') and 'CmC_part' in k]
            trans = pyproj.Transformer.from_crs(z.read(prefix+'.prj').decode(), 4326, always_xy=True)
            with shapefile.Reader(**{ext:io.BytesIO(z.read(prefix+'.'+ext))
                                     for ext in ('shp','dbf','shx')}) as reader:
                for r in reader.iterShapeRecords():
                    code = 'GAL'+r.record.CmC
                    if r.record.Code_1910 == '02/00/009/009/217/217':
                        code = 'GAL009-217'
                    g = shape(r.shape.__geo_interface__)
                    yield code, r.record.N1910_1, geo.transform(g, trans.transform, interleaved=False)


def build(path):
    read = lambda k: json.loads((BUILT/(k+'.json')).read_text())
    places = {p[6]:p for p in read('census') if p[6].startswith('GALG')}
    roster = list(inventory(path))
    tree = geo.STRtree([g for _,_,g in roster])
    used = read('localAreas')['galicia']
    assigned = [decode(g) for g in used.values()]
    existing = geo.STRtree(assigned)
    modern = {k:decode(v[-1]) for part in ('official','regional') for k,v in read(part)['tiles'].items()
              if k.startswith(('UPL21_', 'UUA21_'))}
    units = list(modern)
    index = geo.STRtree(list(modern.values()))
    areas, targets, anchors, owners = {}, {}, {}, {}
    with (MAP/'galicia-links.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        pid = row['place_id']
        p = places[pid]
        assert pid not in used and p[5][0][6] == row['printed_name_and_court']
        hit, = tree.query(geo.Point(*p[3:5]), predicate='within')
        code,name,shape = roster[hit]
        assert code == row['unit'] and name == row['cadastral_name']
        targets[pid] = code
        if code in used or code in areas:
            continue
        g = mercator(shape).buffer(0)
        # Exclude duplicate footprints even when a prior alias has a different ID.
        assert all(g.intersection(assigned[i]).area < g.area*.1 for i in existing.query(g))
        areas[code] = pack(g)
        anchors[code] = [name, *lonlat(largest(g).representative_point())]
        owner = max((units[i] for i in index.query(g)), key=lambda k:g.intersection(modern[k]).area)
        owners[code] = owner
    print(len(areas), 'cadastral areas', len(targets), 'returns')
    assert len(areas)==110 and len(targets)==137
    raw = json.dumps(dict(areas=areas,targets=targets,anchors=anchors,owners=owners),
                     ensure_ascii=False, sort_keys=True, separators=(',',':')).encode()
    (MAP/'galicia.json.gz').write_bytes(gzip.compress(raw, mtime=0))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
