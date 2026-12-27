"""Protect settlement boundaries where generalization moves a census location.

The atlas draws rounded Mercator paths. Reinstate detailed source segments
on both sides of a boundary whenever simplification changes point membership.
"""
from pathlib import Path
import json
import numpy as np
from pyproj import Transformer
import shapefile
import shapely as geo
from shapely.geometry import shape

SCALE=10000/111319.49079327358


def project(ring):
    return np.rint(np.asarray(ring.coords)*[SCALE,-SCALE]).astype(int).ravel().tolist()


def displayed(rings):
    outer,*holes=[np.asarray(r).reshape(-1,2) for r in rings]
    poly=geo.Polygon(outer,holes)
    return poly if poly.is_valid else geo.make_valid(poly)


def detail_at(ring,simplified,points):
    """Keep the original bends near an affected point, leaving distant edges alone."""
    original=np.asarray(ring.coords)
    simple=np.asarray(simplified.coords)
    assert np.array_equal(simple[0],original[0])
    cuts=[0]
    for v in simple[1:-1]:
        cuts.append(cuts[-1]+1+np.flatnonzero(np.all(original[cuts[-1]+1:]==v,axis=1))[0])
    cuts.append(len(original)-1)
    result=[original[0]]
    for i,j in zip(cuts,cuts[1:]):
        if j>i+1 and np.any(geo.dwithin(points,geo.LineString(original[[i,j]]),80)):
            result.extend(original[i+1:j])
        result.append(original[j])
    # Rounding to 1/10,000 degree can itself displace a vertex by
    # several metres. Keep extra precision just around these locations.
    coords=np.asarray(result)*[SCALE,-SCALE]
    near=np.any(geo.dwithin(geo.points(result)[:,None],points[None,:],100),axis=1)
    return [v for pair,protect in zip(coords.tolist(),near)
            for x in pair for v in (round(x,4) if protect else round(x),)]


def protect():
    folder=Path('built')
    data=json.loads((folder/'detail.json').read_text())
    records=json.loads((folder/'census.json').read_text())
    locations=np.asarray([p[3:5] for p in records if not p[6].startswith('CH')])
    x,y=Transformer.from_crs(4326,3857,always_xy=True).transform(*locations.T)
    original_points=geo.points(x,y)
    map_points=geo.points(x*SCALE,-y*SCALE)
    parts=[]
    # geo.py writes the parts in source order. link_places.py relabels
    # two transposed IDs, preserving the position of each part.
    with shapefile.Reader('sh/MO_Telepules',encodingErrors='replace') as reader:
        for record in reader.iterShapes():
            parts.extend(geo.get_parts(shape(record.__geo_interface__)))
    assert len(parts)==len(data)
    def hits(index,xy):
        return set(zip(*geo.STRtree(index).query(xy,predicate='covered_by')))
    source=hits(parts,original_points)
    polygons=[displayed(rings) for _,rings in data]
    diff=hits(polygons,map_points)^source
    for i in sorted({i for point,i in diff}):
        pts=original_points[[point for point,k in diff if k==i]]
        poly=parts[i]
        approx=poly.simplify(60,preserve_topology=True)
        a=[poly.exterior,*poly.interiors]
        b=[approx.exterior,*approx.interiors]
        assert [project(r) for r in b]==data[i][1]
        data[i][1]=[detail_at(r,s,pts) for r,s in zip(a,b,strict=True)]
        polygons[i]=displayed(data[i][1])
    remaining=hits(polygons,map_points)^source
    assert not remaining,sorted(remaining)[:12]
    print('Restored detailed edges for',len({i for point,i in diff}),'parts.',
          len(source),'point memberships agree with the original GISta polygons.')
    (folder/'detail.json').write_text(json.dumps(data,separators=(',',':')))


if __name__=='__main__':
    protect()
