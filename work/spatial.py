"""Assign census locations to a single reference polygon before rendering."""
from collections import defaultdict
import shapefile
from pathlib import Path
import math, json, re
import numpy as np
import shapely as geo

root=Path('built')

def read(name):
    return json.loads((root/(name+'.json')).read_text())

def polygon(rings):
    # The same projected, rounded vertices as the atlas, including enclaves.
    outside,*holes=[np.asarray(r).reshape(-1,2) for r in rings]
    shape=geo.Polygon(outside,holes)
    # Coordinate rounding can collapse a narrow inlet. Use even-odd linework.
    return shape if shape.is_valid else geo.make_valid(shape)

def build():
    places={p[6]:p for p in read('census')}
    by_area=defaultdict(list)
    for k,rings in read('detail'):
        by_area[k].append(polygon(rings))
    for k,parts in read('prov'):
        if re.fullmatch(r'\d{6}',k):
            k='A'+k
        elif not re.fullmatch('H[0-9]{7}',k):
            continue
        by_area[k].extend(polygon(rings) for rings in parts)
    for group in read('localAreas').values():
        for k,parts in group.items():
            assert k not in by_area
            by_area[k].extend(polygon(rings) for rings in parts)
    area={k:sum(g.area for g in parts) for k,parts in by_area.items()}
    codes=[k for k,parts in by_area.items() for g in parts]
    shapes=[g for parts in by_area.values() for g in parts]
    index=geo.STRtree(shapes)
    # Swiss municipalities already have year-specific geometry and centers.
    pts=[p for p in places.values() if not p[6].startswith('CH')]
    xy=geo.points([[p[3]*10000,-1.8e6/math.pi*math.asinh(math.tan(math.radians(p[4])))] for p in pts])
    hits=defaultdict(set)
    for pi,gi in zip(*index.query(xy,predicate='covered_by')):
        hits[pts[pi][6]].add(codes[gi])
    # Prefer the finest available level. At an ambiguous edge prefer the
    # matched identifier, then the smaller shape, then the stable identifier.
    def rank(k):
        return 2 if k.startswith('A') and k[1:].isdigit() and len(k)==7 else 1 if k.startswith('J') else 0
    # Different publishers can shift an edge slightly. A point in a sliver of
    # overlap does not establish that one administrative unit contains another.
    # Require both a shared point and at least 90% coverage of the finer unit.
    def overlap(k,parent):
        shapes=by_area[parent]
        return sum(a.intersection(b).area for a in by_area[k] for b in shapes
                   if a.intersects(b))/area[k]

    targets={}
    parents={}
    for k,choices in hits.items():
        p=places[k]
        # All Swiss returns and the original 1910 datasets already have a
        # dated map or an explicit district/detail choice in the application.
        if k in by_area and all(r[0]==1910 for r in p[5]):
            continue
        ordered=sorted(choices,key=lambda a:(rank(a),a!=k,area[a],a))
        # District-level returns locate a seat, not a town population.
        if all(r[2].startswith('wAT01') and r[2][-1] not in '12' for r in p[5]):
            ordered=[a for a in ordered if rank(a)==2]
        if not ordered:continue
        dest=ordered[0]
        if dest!=k:targets[k]=dest
        for parent in ordered[1:]:
            if rank(parent)<=rank(dest) or area[parent]<=area[dest]*1.01:
                continue
            if overlap(dest,parent)>=.9:
                parents[k]=parent
                break

    # An outline may be present even when the year that supplied it has no
    # usable census row. Keep its own geographic anchor out of the census.
    with shapefile.Reader('sh/District',encodingErrors='replace') as districts:
        names={'A'+r[0]:r[2] for r in districts.iterRecords()}
    names.update({'M6401001':'Fiume','H6610000':'Zengg'})
    missing={}
    for k in sorted((set(targets.values())|set(parents.values()))-places.keys()):
        xy=max(by_area[k],key=lambda g:g.area).representative_point()
        lat=-math.degrees(math.atan(math.sinh(math.radians(xy.y/10000))))
        missing[k]=[names.get(k,'GISta area '+k),round(xy.x/10000,5),round(lat,5)]
    # Only IDs that move to a different outline or have a choice of levels
    # need storing. Entries with their own single outline use the ordinary ID.
    print('Target changes',len(targets),'nested choices',len(parents),'extra anchors',len(missing))
    output={'targets':targets,'parents':parents,'anchors':missing}
    (root/'spatial.json').write_text(json.dumps(output,separators=(',',':'),ensure_ascii=False))


if __name__=='__main__':
    build()
