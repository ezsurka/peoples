"""Use a single partition of contemporary units for comparable local series.

The historical map and point series remain unchanged. Two different joins
can point in opposite directions, for example when a city annexed one
village and lost another. Collapse those joins before forming any series.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json

import shapely as geo
from compare_areas import best, geography, historic
from romania_splits import dissolve
from spatial import read, polygon, labels
from pyproj import Transformer


def history_size(p, early):
    """The core of a group is chosen once, never from the size of a jump."""
    if not p:
        return 0
    return max((r[3] for r in p[5] if (r[0] <= 1910)==early), default=0)


class Partition:
    def __init__(self):
        self.parents = {}

    def find(self, key):
        first = self.parents.setdefault(key,key)
        if first != key:
            self.parents[key] = self.find(first)
        return self.parents[key]

    def join(self, a, b):
        left,right = self.find(a),self.find(b)
        if left != right:
            self.parents[max(left,right)] = min(left,right)

    def clusters(self):
        parts=defaultdict(set)
        for k in sorted(self.parents):
            parts[self.find(k)].add(k)
        return parts.values()


def swiss_splits(shapes, places, fixed):
    """Use the same territory on both sides of a Swiss municipal split.
    Only join successors that are predominantly inside the former commune.
    Consecutive editions with unchanged outlines have the same geometry ID.
    """
    register=read('swiss')
    dates=defaultdict(set)
    seats={}
    for k,p in places.items():
        for r in p[5]:
            if r[2].startswith('wCH'):
                u='F'+str(r[7])
                dates[r[0]].add(u)
                seats[u]=k
    latest=max(dates)
    current=sorted(dates[latest])
    tree=geo.STRtree([shapes[k] for k in current])
    graph=Partition()
    for u,children in fixed.items():
        if not u.startswith('F'):
            continue
        for child in children:
            g=shapes[child]
            for i in tree.query(g):
                other=current[i]
                if u==other:
                    continue
                target=shapes[other]
                if g.intersection(target).area>target.area/2:
                    graph.join(u,other)
    unions={}
    for parts in graph.clusters():
        targets=sorted(parts)
        past=sorted({k for u in targets for k in fixed.pop(u,{})})
        # The first common municipality supplies a name for the series.
        earliest=min((t for t,ids in dates.items() if ids.intersection(past)))
        old=max(sorted(dates[earliest].intersection(past)),key=lambda k:shapes[k].area)
        seat=seats[old]
        anchor=next((k for k in targets if seats[k]==seat),targets[0])
        ident='ZCH00_'+anchor[1:]
        rings=geo.union_all([polygon(ring) for k in targets for ring in register[k[1:]][3]])
        outline=geo.union_all([shapes[k] for k in targets])
        fixed[ident]={k:min(100,round(100*shapes[k].intersection(outline).area/shapes[k].area,2))
                      for k in past+targets}
        unions[ident]=dict(units=targets, old=past, seat=seat, anchor=anchor, swiss=latest,
                           rings=encode(rings))
    print('Swiss split histories',len(unions))
    return unions


def encode(shape):
    return [[[v for pt in loop.coords for v in pt]
             for loop in (p.exterior,*p.interiors)] for p in geo.get_parts(shape)
            if p.geom_type=='Polygon']



def disjoint_outlines(groups, unions, tiles):
    """Clip border slivers only for the statistics overlay, leaving the
    underlying census map and all membership and population data intact.
    Work in the exact display coordinates so shared edges stay coincident.
    """
    swiss=read('swiss')
    def paths(k):
        if k in unions:
            return unions[k]['rings']
        if k.startswith('F'):
            return swiss[k[1:]][3]
        return tiles[k][7]

    def edition(k):
        if k.startswith(('F','ZCH')):
            return 2000
        return tiles[unions[k]['anchor'] if k in unions else k][3]

    keys=sorted(groups,key=lambda k:(-edition(k),k))
    shapes=[geo.union_all([polygon(r) for r in paths(k)]).buffer(0) for k in keys]
    tree=geo.STRtree(shapes)
    trimmed={}
    for i,shape in enumerate(shapes):
        earlier=[shapes[j] for j in sorted(tree.query(shape)) if j<i and
                 not shape.relate_pattern(shapes[j],'F********')]
        if not earlier:
            continue
        clipped=shape.difference(geo.union_all(earlier))
        # Never erase a reference area or conceal a substantial conflict.
        assert clipped.is_valid and clipped.area>.95*shape.area,keys[i]
        shapes[i]=clipped
        trimmed[keys[i]]=encode(clipped)
    print('Adjusted comparison edges',len(trimmed))
    return trimmed



def partition(shapes, table, original):
    places={p[6]:p for p in read('census')}
    official=read('official')
    tiles=official['tiles']
    table={k:v for k,v in table.items() if k in places}
    graph=Partition()
    # Keep Switzerland and comparisons between two Eurostat editions.
    fixed={k:v for k,v in original.items() if k.startswith(('F','UEE','UBG'))}
    shared=swiss_splits(shapes,places,fixed)
    # A missing modern municipality can make a tiny fringe of its old
    # territory the best remaining candidate. Leave it on the local map.
    for ref,children in list(fixed.items()):
        if not ref.startswith(('UBG','UEE')):
            continue
        fixed[ref]={k:v for k,v in children.items() if v>=50 or
                    shapes[ref].covers(shapes[k].representative_point())}
        if not fixed[ref]:
            del fixed[ref]
    groups=dict(fixed)
    previous={v:k for k,ids in original.items() for v in ids}
    facts=read('villageRefs')['owners']
    project=Transformer.from_crs(4326,3035,always_xy=True).transform
    def in_tile(u,shape):
        seat=places.get(tiles[u][6])
        xy=seat[3:5] if seat else tiles[u][1:3]
        return shape.covers(geo.Point(*project(*xy)))
    def named(k,u):
        # The same census ID and an independent name and location agree.
        # This protects seats in compact valleys whose alpine pasture
        # accounts for most of the territory of a different municipality.
        name={s for _,s in labels([tiles[u][0],''])}
        return tiles[u][6]==k and any(s in name for _,s in labels(places[k])) and in_tile(u,shapes[k])
    seats={}
    historical={}
    for k,options in table.items():
        # Include the city even when it is larger than its best modern
        # counterpart and the latter already has another, smaller child.
        u=best(options)
        if k in facts:
            u=facts[k][0]
        elif not named(k,u):
            confirmed={j:value for j,value in options.items()
                       if tiles[j][4]==tiles[u][4] and named(k,j)}
            if confirmed:
                u=seats[k]=best(confirmed)
        historical[k]=u
        graph.join(k,u)
    # A modern division attaches to the same parent as the town split
    # from it. Keep later national censuses on their own side of borders.
    for k,ids in original.items():
        if k not in table:
            continue
        co=tiles[historical[k]][4]
        for u in ids:
            # At the outer edge a municipality can intersect only a
            # sliver of the historical dataset. It is not a subdivision.
            if tiles[u][4]==co and (table[k].get(u,0)*2>=shapes[u].area or in_tile(u,shapes[k])):
                graph.join(k,u)

    # A small municipality on each side of a split can have attracted
    # a different satellite. Link the two main places when the modern
    # anchor explicitly identifies the same historical place as well.
    for u,tile in tiles.items():
        k=tile[6]
        if k not in table or k not in original or u not in original:
            continue
        if u in table[k] and tiles[historical[k]][4]==tile[4] and in_tile(u,shapes[k]):
            graph.join(k,u)

    unions=dict(shared)
    cores={}
    missing=[]
    cross=[]
    seen=set()
    for parts in graph.clusters():
        past=sorted(parts.intersection(table))
        now=sorted(parts.difference(past))
        assert past and now and not seen.intersection(parts)
        seen.update(parts)
        assert len({tiles[k][4] for k in now})==1
        # The source area with the largest known historical population
        # identifies the main settlement when other fragments are present.
        main=max(past,key=lambda k:(history_size(places[k],True),shapes[k].area))
        unit=historical[main]
        seat=tiles[unit][6] or main
        old_areas=[shapes[k] for k in past]
        new_areas=[shapes[k] for k in now]
        footprint=geo.union_all(new_areas) if len(now)>1 else new_areas[0]
        shares={k:round(100*sum(table[k].get(u,0) for u in now)/shapes[k].area,2) for k in past}
        # Municipal boundaries can have subpixel slivers after simplification.
        shares={k:min(100.0,value) for k,value in shares.items()}
        if len(now)==1:
            ident=unit
            groups[unit]=shares
        else:
            ident='Z'+unit[1:]
            groups[ident]={**shares,**{u:100 for u in now}}
            merged=dissolve(tiles,now)
            unions[ident]=dict(units=now,old=past,anchor=unit,seat=seat,rings=merged)
        coverage=100*sum(table[k].get(u,0) for u in now for k in past)/footprint.area
        # Do not let a peripheral hamlet stand for an absent city. Check
        # the union's spatial support and the independent settlement ID.
        same_seat=any(tiles[u][6] in past for u in now)
        # A same-name locality in a second edition can use a separate
        # place ID. Never discard such a match merely for a shifted pin.
        names={s for _,s in labels([tiles[unit][0],''])}
        same_seat|=any(s in names for k in past for _,s in labels(places[k]))
        covered=any(in_tile(unit,q) for q in old_areas)
        if not same_seat and (coverage<50 or (tiles[unit][6] and not covered)):
            missing.append(ident)
        cores[ident]=[main,unit]
        if len(set(previous.get(k,k) for k in past+now if k in previous or k in original))>1:
            cross.append(ident)
    # The normalized supports use one administrative vintage throughout.
    # Check that every participating modern unit and every early geometry
    # occurs exactly once, including all of the new multi-part supports.
    all_modern=[u for k in groups if k not in fixed for u in (unions[k]['units'] if k in unions else [k])]
    assert len(set(all_modern))==len(all_modern)
    assert set(table)=={v for k,rows in groups.items() if k not in fixed for v in rows if v in table}
    assert not set(groups).intersection(m for ids in groups.values() for m in ids)
    assert sum(map(len,groups.values()))==len(set(m for rows in groups.values() for m in rows))
    print('Historical polygons',len(table),'modern municipalities',len(all_modern),
          'joined comparisons',len(cross),'low spatial coverage',len(missing))
    print('Joint areas',len(unions),'two editions with subdivisions',
          sum(len(f['old'])>1 for f in unions.values()),Counter(k[1:3] for k in cross))
    print('Szentes',groups['ZHU21_14456'],cores['ZHU21_14456'])
    assert set(groups['ZHU21_14456'])=={'M2404000','M2403003','UHU21_29179','UHU21_14456'}
    print('All comparisons',len(groups),'members',sum(map(len,groups.values())))
    # If only the villages surrounding a Bulgarian municipality have
    # returns, the absence of its capital cannot be inferred from counts.
    # Check the administrative point and the actual name of each old unit.
    for ref,children in fixed.items():
        if not ref.startswith('UBG'):
            continue
        if not any(tiles[k][0]==tiles[ref][0] or in_tile(ref,shapes[k]) for k in children):
            missing.append(ref)
    clipped=disjoint_outlines(groups,unions,tiles)
    print('Named seats',len(seats),'thin incl. Bulgaria',len(missing))
    return groups,dict(unions=unions,cores=cores,thin=sorted(missing),joined=sorted(cross),
                       clipped=clipped,seats=seats)


def generate(shapes=None,table=None,original=None):
    if shapes is None:
        shapes,early,current,official=geography()
        table,_=historic(early,current,official)
    groups,index=partition(shapes,table,original if original is not None else read('comparisons'))
    for name,value in [('comparisons',groups),('partition',index)]:
        Path('built',name+'.json').write_text(json.dumps(value,separators=(',',':'),sort_keys=True))


if __name__=='__main__':
    generate()
