"""Match complete inventories to stable statistical areas, then dissolve the
local polygons selected by Tiles, including the frontier edits for that census.
"""
from pathlib import Path
import json
from collections import defaultdict, Counter
from functools import lru_cache

import shapely as geo
from fixed_areas import read, geometry, unpack, source_shapes, clean, polygons
from partition import encode
from spatial import named_area, names_by_area

EPS=1e-6
NAMESAKE_KM=20.0
# GISta's present-name index transposes these two local polygons. The TK
# settlement tables pair the original names with Plavecký Mikuláš (Pozsony
# row 533) and Plavecký Peter (Nagyszombat row 3338), respectively. Correct
# the cell labels independently of later administrative reporting links.
CELL_NAMES={'M1903005':'Plavecký Mikuláš','M1903006':'Plavecký Peter'}


def inventory():
    data=read('fixed')
    raw=source_shapes()
    for layer in ('regional','new_tables'):
        raw.update({k:v[-1] for k,v in read(layer)['tiles'].items()})
    raw.update({k:v[-1] for k,v in data['extra'].items()})
    raw.update({k:v[-1] for k,v in read('new_tables')['hrTiles'].items()})
    frontiers=read('frontiers')
    for k,entry in frontiers['divided'].items():
        raw[k]=unpack(entry[-1][1])
    frontier=frontiers['edits']
    versions={k:{y:i for i,(years,_) in enumerate(changes) for y in years} for k,changes in frontier.items()}

    @lru_cache(None)
    def shape(k,index):
        return geometry(raw[k] if index is None else unpack(frontier[k][index][1]))

    def local(k,t):
        return shape(k,versions.get(k,{}).get(t))

    local.keys=raw.keys
    local.version=lambda k,t:versions.get(k,{}).get(t)

    @lru_cache(None)
    def base(k):
        return geometry(data['edits'][k]) if k in data['edits'] else local(k,2021)
    return data,base,local


def union(parts):
    if len(parts)==1:return parts[0]
    return clean(geo.union_all(parts))


def tile_places(db,fixed):
    """Resolve the names before a detailed edition can change the label.

    Use the same seats as the atlas, including dissolved communes, areas
    with no census row, and Swiss geometries with their own survey IDs.
    """
    # Compare complete local names. Two different settlements can share a
    # translated alias, e.g. Horní Zálezly and Dolní Zálezly (Salesel).
    points={p[6]:[p[0],'',*p[2:5],[],p[6]] for p in db['census']}
    places=dict(points)
    for k,(name,x,y) in db['spatial']['anchors'].items():
        places.setdefault(k,[name,'','',x,y,[],k])
    for k,v in fixed['extra'].items():
        places[k]=[v[0],'',v[4],v[1],v[2],[],k]
    for k,(name,x,y,_,co,_,seat,_) in db['official']['tiles'].items():
        point=points.get(seat)
        # Measure to the independent reference point, even when today's
        # municipality and the historic settlement share one seat ID.
        places[k]=[name,point[0] if point else '',co,x,y,[],k]
    for k,v in read('partition')['unions'].items():
        places[k]=points[v['seat']]
    for seat in read('communes'):
        places['RO56_'+seat]=points[seat]
    for k,name in CELL_NAMES.items():
        places[k]=[name,'',*points[k][2:]]
    swiss={}
    for p in db['census']:
        for r in p[5]:
            if r[2].startswith('wCH'):
                k='F'+str(r[7])
                if r[0]>swiss.get(k,0):
                    swiss[k]=r[0]
                    places[k]=points[p[6]]
    return places


def match_complete(fixed,base,local,choices):
    """Match a whole source partition before looking up census dates.

    A source cell may have no census row, may be an unnamed component, or
    may lack a link in the statistical crosswalk. It still owns land.
    Prefer a nearby namesake in the same territory. Otherwise rank by
    square metres in ETRS89 / LAEA Europe, breaking ties by stable ID.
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
    from fit_editions import decisions,observations
    db=observations()
    places=tile_places(db,fixed)
    regions=defaultdict(dict)
    for k in refs:
        if countries[k] and k in places:regions[countries[k]][k]=places[k]
    lookup={co:names_by_area(group) for co,group in regions.items()}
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
    result={'calendars':choices['calendars'],'layers':{},'sources':{},'totals':{},'namesakes':{}}
    for (source,vintage),ids in pools.items():
        by_owner=defaultdict(list)
        geographic={}
        matches={}
        closest={}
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
            geographic[i]=winner
            co=countries[winner]
            if co in lookup and i in places:
                # Reuse the full-name, accent and distance rules of Tiles.
                # Matching may change the union, never the source polygon.
                areas={k:size for size,k in hits}
                match=named_area(places[i],lookup[co],areas,max_km=NAMESAKE_KM)
                if match:
                    target,_,distance=match
                    rank=(target not in areas,distance,i)
                    if target not in closest or rank<closest[target]:closest[target]=rank
                    if target!=winner:
                        matches[i]=(target,distance,100*areas.get(target,0)/equal_area(g))
        # A nearby homonym can occur twice on the same local grid. Keep
        # overlapping parts, but do not annex a second, detached village.
        for i,winner in geographic.items():
            if i in matches:
                target,distance,overlap=matches[i]
                if overlap or closest[target][2]==i:
                    result['namesakes'][i]=[target,distance,round(overlap,2)]
                    winner=target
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
    print('Local tiles assigned by nearby name',len(result['namesakes']),flush=True)
    result['fits']=decisions(result,db,fixed,local)
    return result


def dated_inventory(choices,fixed):
    """Expand the actual census map to the complete local grids it uses.

    A reporting cell selects an inventory, never just that cell. A unit
    which the census publishes at the coarser level keeps that geography.
    A later return across a border cannot activate a neighbouring survey.
    """
    shown=defaultdict(dict)
    for territory,dates,cells in json.loads(Path('tile-inventory.json').read_text()):
        for t in dates:
            for k in cells:
                shown[t][k]=territory
    tables=read('new_tables')
    groups=tables['hrUnions']
    aggregate=tables['skopje']
    divided=read('frontiers')['divided']
    links=read('official')['links']
    assigned=fixed['owners']
    for label,grid in choices['layers'].items():
        co,source,vintage,_=choices['sources'][label]
        children={i for ids in grid.values() for i in ids}
        for t,local in sorted(shown.items()):
            if source=='Swiss FSO' and t!=vintage:continue
            live={k for k in children.intersection(local) if local[k] in ('',co)}
            if not live:continue
            choices['calendars'][co].setdefault(str(t),len(live))
            # The 1900 Croatian political communes were reported before
            # their successors split. Use the actual 1900 boundary once.
            merged={k:groups[k] for k in groups.keys()&local.keys() if children.intersection(groups[k])}
            replaced={x for ids in merged.values() for x in ids}
            # A published city and the ten geographic pieces it supersedes
            # describe the same land. Retain the census unit exactly once.
            for child,parent in aggregate.items():
                replaced.add(child if parent in local else parent)
            additions=defaultdict(list)
            for k,ids in merged.items():
                target=assigned.get(k)
                if target not in grid:
                    # No common owner. Keep its local surface together.
                    targets=Counter(a for a,items in grid.items() for i in items if i in ids)
                    target=max(targets,key=targets.get)
                additions[target].append(k)
            for k,(old,territory,seat,points,(years,_)) in divided.items():
                if co!=territory or source!='GISta' or t not in years:continue
                # After the division, the separately enumerated side
                # has its own municipal link. Do not copy its parent.
                targets={assigned.get(unit,unit) for pid in points for unit,*_ in links.get(pid,{}).values()
                         if unit.startswith('U'+co)}
                if len(targets)==1:
                    target=next(iter(targets))
                    if target in fixed['units']:additions[target].append(k)
            for owner in sorted(grid.keys()|additions.keys()):
                ids=grid.get(owner,[])
                if not live.intersection(ids) and not additions.get(owner) and (
                        owner in local or any(k in local for k in fixed['units'][owner])):
                    continue
                members=sorted([k for k in ids if k not in replaced]+additions.get(owner,[]))
                if members:yield t,owner,co,source,vintage,members


def schedules(plan,fixed):
    output=defaultdict(dict)
    for t,owner,co,src,vintage,members in dated_inventory(plan,fixed):
        if owner in output[t]:
            region,other,y,ids=output[t][owner]
            assert co==region and y==vintage
            src=other+' + '+src
            members=ids+members
        output[t][owner]=(co,src,vintage,members)
    return output
