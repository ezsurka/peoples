"""Rebuild the public map frame from the same two sources as the preview.

Run in work/ with the research environment and the raw atlas folder as
argument. The web build can read the resulting files with the stdlib.
"""
from pathlib import Path
import gzip
import json
import struct
import sys
import zipfile

import numpy as np
import shapefile
import shapely as sh
from shapely.geometry import shape, LineString, Polygon, box

from modern import paths, project, scale, encode

OUT = Path('extent')
BUILT = Path('built')
COUNTRIES = set('ROU MDA SVN HRV BIH SRB KOS MNE ALB MKD BGR GRC'.split())


def source_mask(folder):
    with zipfile.ZipFile(folder/'histogis.zip') as archive:
        name, = [n for n in archive.namelist() if n.endswith('osterreich-ungarn__1909-02-27_1918-10-31.geojson')]
        empire = json.loads(archive.read(name))
        assert empire['properties']['id'] == 9950
    with shapefile.Reader(str(folder/'earth/ne_10m_admin_0_countries')) as reader:
        countries = {r.record['ADM0_A3']: shape(r.shape.__geo_interface__)
                     for r in reader.iterShapeRecords() if r.record['ADM0_A3'] in COUNTRIES | {'TUR'}}
    # The straits separate East Thrace from Anatolia in the source dataset.
    thrace, = [g for g in countries['TUR'].geoms if g.contains(sh.Point(26.56, 41.68))]
    return sh.union_all([shape(empire['geometry']), thrace, *(countries[k] for k in sorted(COUNTRIES))])


def pieces(geom, kind):
    if geom.is_empty:
        return
    if isinstance(geom, kind):
        yield geom
    elif hasattr(geom, 'geoms'):
        for part in geom.geoms:
            yield from pieces(part, kind)


def rounded(points, units):
    xy = np.rint(points * units).astype(np.int32)
    return xy[np.r_[True, np.any(np.diff(xy, axis=0), axis=1)]]


def pack(name, value):
    body = json.dumps(value, separators=(',', ':')).encode()
    (OUT/name).write_bytes(gzip.compress(body, compresslevel=7, mtime=0))


def main(folder):
    OUT.mkdir(exist_ok=True)
    mask = source_mask(folder)
    assert mask.is_valid
    # Retain exact coordinates for the server-side point test.
    pack('selection.gz', [list(r.coords) for p in pieces(mask, Polygon)
                          for r in (p.exterior, *p.interiors)])
    frame = sh.transform(mask, project)
    sh.prepare(frame)
    bounds = box(*frame.bounds)
    sh.prepare(bounds)
    # Intersect published lines, never stroke the artificial clipping edges.
    def cut(geom, kind=LineString):
        if not bounds.intersects(geom) or not frame.intersects(geom):
            return
        if frame.covers(geom):
            yield geom
        else:
            yield from pieces(geom.intersection(frame), kind)

    data = {}
    modern = bytearray(b'LSIB')
    def write(coords, rank):
        if len(coords) < 2:
            return
        modern.extend(struct.pack('<BI', rank, len(coords)))
        modern.extend(encode(coords))
    for poly in pieces(frame, Polygon):
        for ring in [poly.exterior, *poly.interiors]:
            points = rounded(sh.get_coordinates(ring), scale)
            if len(points) >= 4:
                write(points, 0)
    for rank, coords in paths((BUILT/'modern.bin').read_bytes()):
        for line in cut(LineString(coords/scale)):
            write(rounded(sh.get_coordinates(line), scale), rank or 4)
    (OUT/'modern.bin').write_bytes(modern)
    l, t, r, b = frame.bounds
    data['modernInfo'] = dict(frame=[l,b,r,t], labels=[], precision=scale, scoped=True)
    print('Scope', mask.bounds, 'Modern', len(modern), flush=True)

    def inputs(name):
        return json.loads((BUILT/(name+'.json')).read_bytes())
    def clip(raw, units, lake=False):
        if len(raw)<(6 if lake else 4):
            return
        xy=np.asarray(raw).reshape(-1,2)/units
        geom=Polygon(xy) if lake else LineString(xy)
        if not geom.is_valid:
            geom=sh.make_valid(geom)
        for part in cut(geom, Polygon if lake else LineString):
            coords=rounded(sh.get_coordinates(part.exterior if lake else part),units)
            if len(coords)>=(4 if lake else 2):
                yield coords.ravel().tolist()

    data['admin']=[part for line in inputs('admin') for part in clip(line,10000)]
    data['hydro']=[[lake,rank,part] for lake,rank,line in inputs('hydro')
                   for part in clip(line,10000,lake)]
    lines=data['historicLines']=[]
    for lo,hi,raw,*shared in inputs('historicLines'):
        start=0
        for end in (shared[0] if shared else [])+[len(raw)//2-1]:
            for part in clip(raw[start:2*end+2],scale):
                lines.append([lo,hi,part])
            start=2*end+2
    print('Historical, hydro, internal', len(lines), len(data['hydro']), len(data['admin']))
    pack('context.gz',data)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
