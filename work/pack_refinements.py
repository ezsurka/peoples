"""Dissolve census-year Tiles on a single shared edge network.

The comparison ID is a statistical key. Its modern perimeter never clips
an earlier surface. Both map views get the same repaired local rings.
"""
import json
from pathlib import Path
import math
from collections import defaultdict, Counter

import numpy as np
import shapely as geo
from refine_areas import inventory,schedules,read,clean,geometry,encode,EPS


def compact(g):
    return [[[int(x) if x.is_integer() else x for x in ring] for ring in part]
            for part in encode(geo.normalize(g))]


def stitch(faces,labels,limit):
    """Fill narrow slivers from independently simplified cadastral lines.

    Keep real holes. Only a narrow gap with edges on two or more different
    tiles in the edition may be joined to its longest neighbour.
    """
    missing=np.flatnonzero(labels==limit)
    perimeter=geo.length(faces[missing])
    narrow=missing[(perimeter>0)&(2*geo.area(faces[missing])<=8*perimeter)]
    if not len(narrow):return
    small,other=geo.STRtree(faces).query(faces[narrow],predicate='touches')
    keep=labels[other]<limit
    small,other=narrow[small[keep]],other[keep]
    lengths=geo.length(geo.intersection(geo.boundary(faces[small]),geo.boundary(faces[other])))
    contacts=defaultdict(Counter)
    for i,j,length in zip(small,other,lengths):
        if length>0:contacts[i][labels[j]]+=length
    for i,cells in contacts.items():
        if len(cells)>1 and sum(cells.values())>=.8*faces[i].length:
            labels[i]=max(cells,key=lambda k:(cells[k],-k))


def common_edges(shapes):
    """Assign each atomic face once. Identical vertices on both sides
    prevent both overlapping colours and dangling internal outlines.
    """
    network=geo.union_all(geo.boundary(shapes))
    faces=geo.get_parts(geo.polygonize(geo.get_parts(network)))
    face,owner=geo.STRtree(shapes).query(geo.point_on_surface(faces),predicate='covered_by')
    labels=np.full(len(faces),len(shapes),dtype='int32')
    np.minimum.at(labels,face,owner)
    stitch(faces,labels,len(shapes))
    pieces=defaultdict(list)
    for i,g in zip(labels,faces):
        if i<len(shapes):pieces[i].append(g)
    return {i:clean(geo.coverage_union_all(gs)) if len(gs)>1 else gs[0] for i,gs in pieces.items()}


def calendar(plan,fixed,local):
    bydate=schedules(plan,fixed)
    shown=defaultdict(set)
    for territory,dates,keys in json.loads(Path('tile-inventory.json').read_text()):
        for t in dates:shown[t].update(keys)
    # A directly published unit or a union of official units uses the same
    # dated local cells. Never also include its containing district.
    for t,cells in shown.items():
        targets=bydate[t]
        parts=defaultdict(set)
        for k in sorted(cells):
            owner=fixed['owners'].get(k,k)
            if owner in targets or owner not in fixed['units']:continue
            children=fixed['units'][owner]
            if k in children or k==owner:
                parts[owner].add(k)
        for owner,present in parts.items():
            group=fixed['units'][owner]
            co='CH' if group[0].startswith('F') else group[0][1:3] if group[0].startswith('U') else ''
            members=[owner] if owner in present and owner not in group else group
            if co:plan['calendars'].setdefault(co,{}).setdefault(str(t),len(parts))
            targets[owner]=(co,None,None,sorted(members))
    return bydate


def build(plan,cache,dates=None):
    fixed,base,local=inventory()
    active=calendar(plan,fixed,local)
    for t,entries in sorted(active.items()):
        if dates and t not in dates or not entries or (cache/f'{t}.json').exists():continue
        owners={}
        for owner,(co,src,vintage,members) in entries.items():
            for i in members:
                assert i not in owners,(t,i,owner,owners.get(i))
                owners[i]=owner
        # The local inventory is independent of the order of the returns.
        # An original fine survey takes priority at a mixed survey margin.
        keys=sorted(owners,key=lambda k:(entries[owners[k]][1] is None,k.startswith(('A','J')),k))
        shapes=np.array([local(i,t) for i in keys])
        tiled=common_edges(shapes)
        changed={}
        byowner=defaultdict(list)
        for i,k in enumerate(keys):
            if i not in tiled:
                print('Covered entirely',t,k,owners[k],flush=True)
                continue
            g=tiled[i]
            assert g.is_valid and g.area>0,(t,k)
            # Avoid duplicating an unmodified polygon in the payload.
            if not geo.equals(shapes[i],g):changed[k]=compact(g)
            byowner[owners[k]].append((k,g))
        areas={}
        for owner,parts in byowner.items():
            co,src,vintage,members=entries[owner]
            ids=[p[0] for p in parts]
            g=parts[0][1] if len(parts)==1 else clean(geo.coverage_union_all([p[1] for p in parts]))
            assert g.is_valid and g.area>EPS,(t,owner)
            assert abs(sum(p.area for _,p in parts)-g.area)<1e-4,(t,owner)
            if not src and len(ids)==1 and ids[0]==owner and g.equals(base(owner)):continue
            bounds=[math.floor(x) if i<2 else math.ceil(x) for i,x in enumerate(g.bounds)]
            # Single-cell editions reuse the actual local paths in the browser.
            parts=None if len(ids)==1 and not ids[0].startswith('X') else compact(g)
            cut=any(local.version(k,t) is not None or '_' in k and k[0]=='M' for k in ids)
            areas[owner]=[co,src,vintage,ids,parts,bounds,cut]
        print(t,'local',len(keys),'repaired',len(changed),'historic',len(byowner),'editions',len(areas),flush=True)
        (cache/f'{t}.json').write_text(json.dumps([changed,areas],separators=(',',':'),ensure_ascii=False))
    return plan['calendars']


def combine(cache,calendars):
    out={'calendars':calendars,'counts':{},'areas':{},'local':{}}
    def store(table,k,t,record):
        variants=out[table].setdefault(k,[])
        for v in variants:
            if v[1:]==record:
                v[0].append(t)
                return
        variants.append([[t],*record])
    for path in sorted(cache.glob('[0-9][0-9][0-9][0-9].json')):
        t=int(path.stem)
        changed,areas=json.loads(path.read_text())
        for k,rings in changed.items():store('local',k,t,[rings])
        used=set()
        for k,(co,src,year,ids,parts,bbox,cut) in areas.items():
            assert used.isdisjoint(ids) and len(ids)==len(set(ids))
            used.update(ids)
            counters=out['counts'].setdefault(co,{}).setdefault(t,[0,0])
            counters[0]+=1
            if len(ids)>1:counters[1]+=1
            store('areas',k,t,[src,year,ids,parts,bbox,cut,co])
    return out


if __name__=='__main__':
    import sys
    plan=json.loads(Path(sys.argv[1]).read_text())
    cache=Path(sys.argv[2])
    cache.mkdir(exist_ok=True)
    dates=set(map(int,sys.argv[3:]))
    calendars=build(plan,cache,dates)
    (cache/'calendars.json').write_text(json.dumps(calendars))
