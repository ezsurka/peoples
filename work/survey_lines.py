"""Restore surveyed bends along intact, shared 1910 polygon edges.

Only geometry is added. A clipped or split segment keeps its existing
topology. Do not change any reporting surface, area ID or allocation.
"""
from collections import Counter
import json
from pathlib import Path

import numpy as np
import shapefile
import shapely as geo
from pyproj import Transformer
from shapely.geometry import shape

from boundary_detail import SCALE
from modern import scale

ROOT=Path('built')
RATIO=scale//10000


def settlements():
    # The detail file and shape parts have the same order, including
    # two settlements for which the gazetteer corrects transposed IDs.
    data=json.loads((ROOT/'detail.json').read_text())
    with shapefile.Reader('sh/MO_Telepules',encodingErrors='replace') as reader:
        rows=iter(data)
        for record in reader.iterShapes():
            for poly in geo.get_parts(shape(record.__geo_interface__)):
                yield next(rows)[1],poly
    assert next(rows,None) is None


def provinces():
    # Match the inventory and length filter used by geo.py.
    rows=iter(json.loads((ROOT/'prov.json').read_text()))
    transform=Transformer.from_crs(3857,4326,always_xy=True).transform
    for name in ('MO_Megye','District','Region','HR_PolKoz'):
        with shapefile.Reader('sh/'+name,encodingErrors='replace') as reader:
            for record in reader.iterShapeRecords():
                code=record.record[4 if name=='MO_Megye' else 0]
                if (name=='District' and code[0]>'4') or (name=='Region' and code[0]=='5'):continue
                k,parts=next(rows)
                assert k==code
                polys=geo.get_parts(shape(record.shape.__geo_interface__))
                keep=geo.length(geo.transform(polys,transform,interleaved=False))>.001
                yield from zip(parts,polys[keep],strict=True)
    assert next(rows,None) is None


def bends(surveys):
    """Match both directions to the same sequence of source points."""
    counts=Counter()
    detail={}
    confirmed={}
    for rings,poly in surveys:
        for ring,raw in zip(rings,[poly.exterior,*poly.interiors],strict=True):
            xy=np.asarray(raw.coords)*[SCALE,-SCALE]
            samples=np.rint(xy*RATIO).astype(int).tolist()
            # Rounding sometimes collapses consecutive points. Walk in
            # source order rather than selecting a nearby point by distance.
            anchors=list(map(tuple,np.rint(xy).astype(int).tolist()))
            prior=0
            points=list(zip(ring[::2],ring[1::2]))
            for a,b in zip(points,points[1:]):
                if a==b:continue
                key=(a,b) if a<b else (b,a)
                counts[key]+=1
                try:
                    after=anchors.index((round(b[0]),round(b[1])),prior+1)
                except ValueError:
                    # An edited anchor does not identify a unique source arc.
                    continue
                start,prior=prior,after
                if after<=start+1 or a!=anchors[start] or b!=anchors[after]:continue
                rawpoints=samples[start+1:after]
                if a>b:rawpoints.reverse()
                path=[]
                for pt in rawpoints:
                    if not path or pt!=path[-1]:path.append(pt)
                if counts[key]==1:detail[key]=path
                elif counts[key]==2 and detail.get(key)==path:confirmed[key]=path
    return counts,{key:path for key,path in confirmed.items() if counts[key]==2}


def safe_edges(counts,detail):
    # Reject any bend that would cross another restored line or a
    # straight segment left by the census-year overlay.
    keys=list(detail)
    others=[k for k in counts if k not in detail]
    original=geo.linestrings(np.asarray(keys+others)*RATIO)
    lines=np.array([geo.LineString([tuple(v*RATIO for v in a),*detail[a,b],
                                      tuple(v*RATIO for v in b)]) for a,b in keys])
    ok=geo.is_simple(lines)
    for network in [original,lines]:
        i,j=geo.STRtree(network).query(lines,predicate='intersects')
        distinct=i!=j
        i,j=i[distinct],j[distinct]
        bad=~geo.touches(lines[i],network[j])
        ok[i[bad]]=False
    for i in np.flatnonzero(ok):
        a,b=keys[i]
        # Absolute endpoints are in the same grid as the saved rings.
        # Intermediate points use the finer national grid, delta encoded.
        prev=[v*RATIO for v in a]
        out=[*a,*b]
        for x,y in detail[a,b]:
            out.extend((x-prev[0],y-prev[1]))
            prev=(x,y)
        yield out


def editions():
    """Trace the local patches, international cuts, and dissolved editions."""
    from fixed_areas import unpack
    d=json.loads((ROOT/'refinements.json').read_text())
    for versions in d['local'].values():
        for _,parts in versions:yield from parts
    for versions in d['areas'].values():
        for _,src,_,_,parts,*_ in versions:
            if src=='GISta' and parts:yield from parts
    del d
    frontiers=json.loads((ROOT/'frontiers.json').read_text())
    for versions in frontiers['edits'].values():
        for dates,encoded in versions:yield from unpack(encoded)
    for _,_,_,_,version in frontiers['divided'].values():
        yield from unpack(version[1])
    for table in json.loads((ROOT/'borderFills.json').read_text()).values():
        for versions in table.values():
            for _,parts,_ in versions:yield from parts


def preserve_cuts(records):
    # A later survey can trim one end of an edge or introduce a new
    # junction. Do not bend a line across a cut in any of its editions.
    candidates={((r[0],r[1]),(r[2],r[3])) for r in records}
    cuts=set()
    for part in editions():
        sides=[]
        for ring in part:
            pts=list(zip(ring[::2],ring[1::2]))
            sides.extend((a,b) if a<b else (b,a) for a,b in zip(pts,pts[1:]) if a!=b)
        if not candidates.isdisjoint(sides):
            cuts.update(k for k in sides if k not in candidates)
    if not cuts:return records
    index=geo.STRtree(geo.linestrings(np.asarray(sorted(cuts))*RATIO))
    safe=[]
    for row in records:
        x,y,u,v=row[:4]
        points=[(x*RATIO,y*RATIO)]
        for dx,dy in zip(row[4::2],row[5::2]):
            points.append((points[-1][0]+dx,points[-1][1]+dy))
        points.append((u*RATIO,v*RATIO))
        curve=geo.LineString(points)
        nearby=index.query(curve,predicate='intersects')
        if len(nearby) and not geo.relate_pattern(curve,index.geometries[nearby],'FF*******').all():continue
        safe.append(row)
    return safe


def build():
    records={}
    for source in (settlements,provinces):
        counts,detail=bends(source())
        print(source.__name__,len(detail),'matched shared edges',flush=True)
        for row in safe_edges(counts,detail):
            key=tuple(row[:4])
            if records.setdefault(key,row)!=row:records[key]=None
    records=preserve_cuts([v for v in records.values() if v])
    print('Restored',len(records),'edges and',sum(len(r)//2-2 for r in records),'interior vertices')
    (ROOT/'surveyLines.json').write_text(json.dumps(records,separators=(',',':')))


if __name__=='__main__':
    build()
