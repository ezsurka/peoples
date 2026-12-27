"""Assign census locations to a single reference polygon before rendering."""
from collections import defaultdict
import shapefile
from pathlib import Path
import math, json, re, unicodedata
from link_places import km, MAX_KM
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

def level(k):
    if re.fullmatch(r'A\d{6}',k):return 2
    if re.fullmatch(r'J\d{9}',k):return 1
    return 0


def labels(p):
    # Compare complete modern and historical names. Preserve word boundaries,
    # non-Latin scripts and meaningful qualifiers such as Upper and Lower.
    for field,sep in zip(p[:2],(r'[|;/]',r'[·|;/]')):
        for raw in re.split(sep,field):
            name=unicodedata.normalize('NFC',' '.join(raw.casefold().split()))
            if name and any(c.isalpha() for c in name):
                plain=name.translate(str.maketrans('łđø','ldo'))
                plain=''.join(c for c in unicodedata.normalize('NFD',plain)
                              if not unicodedata.combining(c))
                yield name,plain


def names_by_area(areas):
    lookup=defaultdict(list)
    for k,p in areas.items():
        for name,plain in set(labels(p)):
            lookup[level(k),plain].append((name,k,p))
    return lookup


def named_area(p,lookup,covered,levels=(0,)):
    # The atlas' reviewed crosswalk and this fallback use the same distance
    # ceiling. For homonyms prefer containment, then the smaller distance.
    matches=[]
    for name,plain in set(labels(p)):
        for rank in levels:
            for other,k,ref in lookup.get((rank,plain),()):
                # Homonyms across the Sava (Brod, Šamac, Kostajnica)
                # refer to separate towns in Bosnia and Croatia-Slavonia.
                if k.startswith('H') and p[6].startswith('BA'):continue
                gap=km(p,ref)
                if gap<=MAX_KM:
                    matches.append((name!=other,k not in covered,gap,k))
    if matches:
        folded,_,distance,k=min(matches)
        return k,('accent' if folded else 'exact'),round(distance,3)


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
    # Different publishers can shift an edge slightly. A point in a sliver of
    # overlap does not establish that one administrative unit contains another.
    # Require both a shared point and at least 90% coverage of the finer unit.
    def overlap(k,parent):
        shapes=by_area[parent]
        return sum(a.intersection(b).area for a in by_area[k] for b in shapes
                   if a.intersects(b))/area[k]

    targets={}
    parents={}
    # An outline may be present even when the year that supplied it has no
    # usable census row. Keep its own geographic anchor out of the census.
    with shapefile.Reader('sh/District',encodingErrors='replace') as districts:
        names={'A'+r[0]:r[2] for r in districts.iterRecords()}
    names.update({'M6401001':'Fiume','H6610000':'Zengg'})
    references={k:places[k] for k in by_area if k in places}
    for k in sorted(by_area.keys()-places.keys()):
        xy=max(by_area[k],key=lambda g:g.area).representative_point()
        lat=-math.degrees(math.atan(math.sinh(math.radians(xy.y/10000))))
        references[k]=[names.get(k,'GISta area '+k),'','',round(xy.x/10000,5),round(lat,5)]
    lookup=names_by_area(references)
    named={}
    for p in pts:
        k=p[6]
        if k in by_area and all(r[0]==1910 for r in p[5]):
            continue
        choices=hits.get(k,set())
        # A district seat is a proxy for a district, never a town-level count.
        district=all(r[2].startswith('wAT01') and r[2][-1] not in '12' for r in p[5])
        if district:
            choices={a for a in choices if level(a)==2}
        if k in by_area:
            preferred=k
        else:
            match=named_area(p,lookup,choices,(2,) if district else (0,))
            preferred=match[0] if match else None
            if match:
                named[k]=match[1:]
        # Identity, then nearby names, then the geographic fallback. A matched
        # village takes its own district context, not that of a displaced pin.
        if preferred:
            choices=hits.get(preferred,choices)|{preferred}
        ordered=sorted(choices,key=lambda a:(a!=preferred,level(a),area[a],a))
        if not ordered:continue
        dest=ordered[0]
        if dest!=k:targets[k]=dest
        for parent in ordered[1:]:
            if level(parent)<=level(dest) or area[parent]<=area[dest]*1.01:
                continue
            if overlap(dest,parent)>=.9:
                parents[k]=parent
                break

    missing={k:[references[k][0],*references[k][3:5]]
             for k in sorted((set(targets.values())|set(parents.values()))-places.keys())}
    print('Nearby names',len(named),'outside outline',sum(targets[k] not in hits[k] for k in named))
    # Only IDs that move to a different outline or have a choice of levels
    # need storing. Entries with their own single outline use the ordinary ID.
    print('Target changes',len(targets),'nested choices',len(parents),'extra anchors',len(missing))
    output={'targets':targets,'parents':parents,'anchors':missing,'named':named}
    (root/'spatial.json').write_text(json.dumps(output,separators=(',',':'),ensure_ascii=False))


if __name__=='__main__':
    build()
