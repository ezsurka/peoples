"""Assemble the regional tables' reference territories from the atlas sources.

The output has two mutually exclusive layouts. Coordinates are delta-coded
in the atlas's usual ten-thousandths of a Web Mercator degree.
"""
from pathlib import Path
import json

import numpy as np
from pyproj import Transformer
import shapefile
import shapely as geo
from shapely.geometry import shape

from tile_frontiers import clean, polygons, state_polygons

UNIT=10000/111319.49079327358
transform=Transformer.from_crs(3035,3857,always_xy=True).transform
# The source defines the first two county groups in the remarks to the
# Upper Hungary and Transcarpathia tables. Transylvania uses the 15 eastern
# counties as an approximation to the pre-union voivodeship.
UPPER={19,18,13,15,20,21,12,16,22,31,33,28,32,35}
NORTHEAST={34,29,43,39}
TRANSYLVANIA=set(range(49,64))
PREKMURJE={2,10,15,31,33,47,56,59,78,80,86,97,105,132,152,156,158,161,187}

def mercator(g):
    return geo.transform(clean(g),lambda a:a*[UNIT,-UNIT])

def gisco(g):
    return mercator(geo.transform(g,transform,interleaved=False))

def inventory():
    counties={}
    with shapefile.Reader('sh/MO_Megye') as data:
        for record in data.iterShapeRecords():
            counties[int(record.record['IDMegye'][1:])]=mercator(shape(record.shape.__geo_interface__))
    assert len(counties)==63
    def counties_in(ids):
        return clean(geo.union_all([counties[i] for i in sorted(ids)]))
    with shapefile.Reader('sh/HR_PolKoz') as data:
        croatia=clean(geo.union_all([mercator(shape(r.__geo_interface__)) for r in data.shapes()]))
    parts={'RS':[],'SI':[],'BU':[]}
    with shapefile.Reader('v9/lau21.zip') as data:
        for row in data.iterRecords():
            co,code=row['CNTR_CODE'],row['LAU_ID']
            if co=='HU' and code=='13578':key='BU'
            elif co=='RS' and code.startswith('8'):key='RS'
            elif co=='SI' and int(code) in PREKMURJE:key='SI'
            else:continue
            parts[key].append(clean(shape(data.shape(row.oid).__geo_interface__)))
    assert [len(parts[k]) for k in ('RS','SI','BU')]==[46,19,1]
    units={k:gisco(geo.union_all(cells)) for k,cells in parts.items()}
    at=[shape(r['geometry']) for r in json.loads(Path('v14/raw/nut10').read_bytes())['features']
        if r['properties']['NUTS_ID'].startswith('AT11')]
    assert len(at)==3
    units['AT']=gisco(geo.union_all(at))
    states=state_polygons({'AT','HU','SI','HR','RS','RO','SK','UA'})
    borders={k:geo.set_precision(geo.transform(g,lambda a:a/10),1) for k,g in states.items()}
    # A regional total is retrospective on a single, stable footprint.
    # The former Hungarian eastern frontier splits Romania and Ukraine.
    east=counties_in(counties)
    for k in ('RO','UA'):
        units[k]=east
    def align(co):
        # Use the detailed common national border along the outer edges of
        # subdivision maps. Only attach slivers within the boundary strip.
        g=borders[co]
        piece=g.intersection(geo.set_precision(units[co],1))
        if co in ('SI','RS','AT'):
            patch=piece.buffer(150,quad_segs=2).intersection(g.boundary.buffer(150,quad_segs=2)).intersection(g)
            piece=piece.union(patch)
        main=max(polygons(piece),key=lambda p:p.area)
        return geo.Polygon(main.exterior)
    present={1:align('RO'),3:borders['SK'],5:align('UA'),6:align('RS'),
             8:borders['HR'],9:align('AT'),10:align('SI'),12:borders['HU']}
    historic={0:counties_in(TRANSYLVANIA),2:counties_in(UPPER),4:counties_in(NORTHEAST),
              7:croatia,11:units['BU']}
    return present,historic

def tiles(regions,detail):
    # Shared intersections must be resolved *before* simplification. Snap
    # and node the full subdivision, then simplify each shared edge once.
    output=[]
    for i,g in regions.items():
        cell=geo.set_precision(clean(g),1)
        for previous in output:
            if cell.intersects(previous):
                assert cell.intersection(previous).area/cell.area<.0001
                cell=clean(cell.difference(previous))
        output.append(cell)
    edges=geo.union_all([g.boundary for g in output],grid_size=1)
    faces=geo.get_parts(geo.polygonize(geo.get_parts(edges)))
    for g in output:geo.prepare(g)
    groups=[[] for g in output]
    for face in faces:
        point=face.representative_point()
        for j,g in enumerate(output):
            if g.covers(point):
                groups[j].append(face)
                break
    shapes=[geo.coverage_union_all(cells) for cells in groups]
    assert geo.coverage_is_valid(shapes)
    result=geo.coverage_simplify(shapes,detail)
    assert geo.coverage_is_valid(result)
    for key,before,g in zip(regions,shapes,result):
        assert g.is_valid and g.area>0 and abs(before.area/g.area-1)<.005
        print(key,geo.get_num_coordinates(g),int(g.area/1e6),g.geom_type,flush=True)
        yield key,g

def pack(g):
    paths=[]
    for poly in polygons(g):
        part=[]
        for ring in [poly.exterior,*poly.interiors]:
            a=geo.get_coordinates(ring).astype('int32')
            a[1:]=np.diff(a,axis=0)
            part.append(a.ravel().tolist())
        paths.append(part)
    return paths

if __name__=='__main__':
    layouts=inventory()
    shapes={key:pack(g) for layer in layouts for key,g in tiles(layer,30)}
    assert sorted(shapes)==list(range(13))
    dest=Path('regional-boundaries.json')
    dest.write_text(json.dumps(shapes,separators=(',',':'))+'\n')
    print('Regional boundaries',dest.stat().st_size,flush=True)
