"""Dissolve complete local inventories on a stable historic-area crosswalk.

All edits are transfers within one reference partition. Each patch leaves
one area and enters its neighbour in the same edition. Missing villages
cannot punch holes in the map. A source footprint never changes a count.
"""
from pathlib import Path
import json
from collections import defaultdict, Counter
from functools import lru_cache

import shapely as geo
from fixed_areas import read, geometry, unpack, source_shapes, clean, polygons
from partition import encode

EPS=1e-6


def inventory():
    data=read('fixed')
    raw=source_shapes()
    for layer in ('regional','new_tables'):
        raw.update({k:v[-1] for k,v in read(layer)['tiles'].items()})
    raw.update({k:v[-1] for k,v in data['extra'].items()})
    frontier=read('frontiers')['edits']
    versions={k:{y:i for i,(years,_) in enumerate(changes) for y in years} for k,changes in frontier.items()}

    @lru_cache(None)
    def shape(k,index):
        return geometry(raw[k] if index is None else unpack(frontier[k][index][1]))

    def local(k,t):
        return shape(k,versions.get(k,{}).get(t))

    local.keys=raw.keys

    @lru_cache(None)
    def base(k):
        return geometry(data['edits'][k]) if k in data['edits'] else local(k,2021)
    return data,base,local


def union(parts):
    if len(parts)==1:return parts[0]
    return clean(geo.union_all(parts))


def check(changes,base):
    # Every active edition starts with a previously validated disjoint
    # reference. Verify each changed shape is inside the previous coverage
    # of its peers and their union still covers that same region.
    if not changes:return
    keys=list(changes)
    tree=geo.STRtree(list(changes.values()))
    for i,k in enumerate(keys):
        g=changes[k]
        assert g.is_valid and g.area>0,k
        for j in tree.query(g):
            if j<i and not g.relate_pattern(changes[keys[j]],'F********'):
                overlap=g.intersection(changes[keys[j]]).area
                assert overlap<EPS,(k,keys[j],overlap)
    old=union([base(k) for k in keys])
    now=union(list(changes.values()))
    error=old.symmetric_difference(now).area
    assert error<max(1e-4,old.area*1e-11),error


def match_complete(fixed,base,local,choices):
    """Match a whole source partition before looking up census dates.

    A source cell may have no census row, may be an unnamed component, or
    may lack a link in the statistical crosswalk. It still owns land.
    The ranking uses square metres in ETRS89 / LAEA Europe on intersections
    computed in the exact displayed coordinates. Ties use a stable ID.
    """
    from pyproj import Transformer
    transform=Transformer.from_crs(3857,3035,always_xy=True).transform
    def equal_area(g):
        return geo.transform(g,lambda x,y:transform(x*11.131949079327358,-y*11.131949079327358),interleaved=False).area
    def country(k):
        ref=fixed['units'][k][0]
        if ref.startswith('F'):return 'CH'
        if ref.startswith('U'):return ref[1:3]
        return ''
    refs=sorted(fixed['units'])
    countries={k:country(k) for k in refs}
    print('Indexing',len(refs),'complete reference areas',flush=True)
    index=geo.STRtree([base(k) for k in refs])
    names=read('localAreas')
    pools={
        ('GISta',1910):{k for k,_ in read('detail')}|{k for k,_ in read('prov') if k.startswith('H')},
        ('Galicia',1910):set(names['galicia']),
        ('ČÚZK · modern cadastre grouped by 1910 unit',None):set(names['czech'])
    }
    for k in local.keys():
        if k.startswith(('UAL11_','UMK11_','UEE11_','UBG11_')) and k not in fixed['units']:
            src='INSTAT' if k.startswith('UAL') else 'GISCO'
            pools.setdefault((src,2011),set()).add(k)
    for t,ids in choices['swiss'].items():
        pools['Swiss FSO',int(t)]=set(ids)
    result={'calendars':choices['calendars'],'layers':{},'sources':{},'totals':{}}
    for (source,vintage),ids in pools.items():
        by_owner=defaultdict(list)
        misses=[]
        for i in sorted(ids):
            g=local(i,None)
            hits=[]
            for j in index.query(g,predicate='intersects'):
                k=refs[j]
                if g.relate_pattern(base(k),'F********'):continue
                piece=clean(g.intersection(base(k)))
                if piece.area>EPS:hits.append((equal_area(piece),k))
            if not hits:
                misses.append(i)
                continue
            winner=max(hits)[1]
            by_owner[winner].append(i)
        assert sum(map(len,by_owner.values()))+len(misses)==len(ids)
        result['totals'][source+' '+str(vintage)]=[len(ids),len(misses)]
        print(source,vintage,len(ids),'matched',len(ids)-len(misses),'groups',len(by_owner),'outside',misses[:4],flush=True)
        for k,children in by_owner.items():
            co=countries[k]
            layer=co+'|'+source+'|'+str(vintage or '')
            # The reference geography already uses the last Swiss survey.
            if source=='Swiss FSO' and vintage==max(map(int,choices['swiss'])):continue
            if co not in result['calendars']:continue
            result['sources'][layer]=[co,source,vintage,[]]
            result['layers'].setdefault(layer,{})[k]=children
    from fit_editions import decisions,observations
    result['fits']=decisions(result,observations(),fixed,local)
    return result


def close_seams(faces,old,new,limit):
    """Allocate narrow cracks between independently simplified local tiles.

    Only adjust faces INSIDE the reference footprint with no local claim.
    An intact local polygon, an island and a hole outside the inventory
    cannot be taken from their owner. Work on the common noded network
    so the two sides of a corrected edge always use the same vertices.
    """
    import numpy as np
    # In 1/10000 projected degrees, twice area / perimeter estimates
    # the width of a strip. Require a narrow face and substantial common
    # edges with real local polygons, not just a corner or a short edge.
    missing=np.flatnonzero((old<limit)&(new==limit))
    perimeter=geo.length(faces[missing])
    narrow=missing[(perimeter>0)&(2*geo.area(faces[missing])<=8*perimeter)]
    if not len(narrow):return
    small,other=geo.STRtree(faces).query(faces[narrow],predicate='touches')
    keep=(old[other]<limit)&(new[other]<limit)
    small,other=narrow[small[keep]],other[keep]
    lengths=geo.length(geo.intersection(geo.boundary(faces[small]),geo.boundary(faces[other])))
    contacts=defaultdict(Counter)
    for i,j,length in zip(small,other,lengths):
        if length>0:contacts[i][new[j]]+=length
    for i,cells in contacts.items():
        if sum(cells.values())>=.4*faces[i].length:
            new[i]=max(cells,key=lambda k:(cells[k],-k))


def combined(assignment,base,local):
    """Node the source and reference edges together, then dissolve faces.

    Each face is used once. Source edges win wherever the fine layer
    exists, including places without returns. On a sheet margin or in
    a region too coarse to supply a successor, use the reference land.
    Borders of the reference region are never crossed.
    """
    import numpy as np
    keys=sorted(assignment)
    source=np.array([union([local(i,None) for i in assignment[k]])for k in keys])
    ref=np.array([base(k) for k in keys])
    # Make one topology, not a series of independent clipped polygons.
    # Shared intersections must have identical coordinates on both sides.
    boundaries=geo.boundary(np.concatenate((ref,source)))
    network=geo.union_all(boundaries)
    faces=geo.get_parts(geo.polygonize(geo.get_parts(network)))
    points=geo.point_on_surface(faces)
    def owners(polys):
        face,owner=geo.STRtree(polys).query(points,predicate='covered_by')
        result=np.full(len(faces),len(keys),dtype='int32')
        np.minimum.at(result,face,owner)
        return result
    old=owners(ref)
    new=owners(source)
    close_seams(faces,old,new,len(keys))
    chosen=np.where((old<len(keys))&(new<len(keys)),new,old)
    pieces=defaultdict(list)
    for i,face in zip(chosen,faces):
        if i<len(keys):pieces[keys[i]].append(face)
    result={}
    for k in keys:
        assert pieces[k],k
        g=clean(geo.coverage_union_all(pieces[k]))
        assert g.area>EPS and g.is_valid,k
        if len(assignment[k])>1 or g.symmetric_difference(base(k)).area>EPS:
            result[k]=g
    return result



def layers_for(choices,regions):
    """Use a single mesh when adjoining surveys meet in a census year."""
    bydate=defaultdict(list)
    for label,(co,src,vintage,dates) in choices['sources'].items():
        if regions and co not in regions:continue
        for t in dates:
            bydate[co,t].append(label)
    editions=defaultdict(list)
    for (co,t),labels in bydate.items():
        editions[tuple(labels)].append(t)
    for labels,dates in editions.items():
        merged=defaultdict(list)
        metadata=defaultdict(list)
        for label in labels:
            co,src,vintage,_=choices['sources'][label]
            for k,ids in choices['layers'][label].items():
                merged[k].extend(ids)
                metadata[k].append((src,vintage))
        assert all(len(set(ids))==len(ids) for ids in merged.values())
        yield co,dates,merged,metadata


def refine(choices,regions=()):
    fixed,base,local=inventory()
    versions=defaultdict(list)
    counts={}
    for co,dates,entries,metadata in layers_for(choices,regions):
        if not any(len(ids)>1 for ids in entries.values()):continue
        changed=combined(entries,base,local)
        check(changed,base)
        groups=sum(len(x)>1 for x in entries.values())
        print(co,dates,len(changed),'outlines',groups,'grouped',flush=True)
        for k,g in changed.items():
            src=' + '.join(x[0] for x in metadata[k])
            (vintage,)={x[1] for x in metadata[k]}
            versions[k].append([dates,src,vintage,entries[k],encode(geo.normalize(g))])
        for t in dates:
            counts.setdefault(co,{})[t]=[len(changed),groups]
    return dict(areas=dict(versions),counts=counts,calendars=choices['calendars'])



if __name__=='__main__':
    import sys
    choices=json.loads(Path(sys.argv[1]).read_text())
    if '--match' in sys.argv:
        result=match_complete(*inventory(),choices)
    else:
        result=refine(choices,sys.argv[3:])
    Path(sys.argv[2]).write_text(json.dumps(result,separators=(',',':'),ensure_ascii=False))
