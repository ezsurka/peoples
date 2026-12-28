"""One atlas-wide, non-overlapping set of comparison polygons, independent of time.

Build a complete reference inventory before looking up individual returns.
Only the crosswalk maps older reporting units to this inventory. A different
census, question or set of contributing settlements cannot redraw the map.
"""
from collections import defaultdict, Counter
import json
from pathlib import Path
import re

import numpy as np
import shapely as geo
from spatial import read, polygon
from partition import encode
from tile_frontiers import source_shapes, clean, polygons, local, state_polygons
from official_areas import layers, GEO
from local_areas import pack

ROOT=Path('built')


def supplementary(registered):
    # The source maps contain only polygons with an observed census link.
    # Include the missing municipalities in the comparison fabric, even if
    # their only available returns turn out to be from an earlier edition.
    new={}
    units={}
    pts={}
    for (co,t),code,name,g in layers():
        if co in ('EE','BG') and t!=2021:
            continue
        if co in ('EL','AL') or (co=='AT' and not code.startswith(('1','2'))):
            continue
        k='U'+co+str(t)[2:]+'_'+code
        if k in registered:
            continue
        loc=max(polygons(g),key=lambda p:p.area).representative_point()
        x,y=GEO(loc.x,loc.y)
        pts[k]=[name,'','',x,y]
        units[k]=[g]
        new[k]=[name,round(x,5),round(y,5),t,co,code]
    paths=pack(units,3035,pts)
    return {k:[*v,paths[k]] for k,v in new.items()}


def assemble():
    # The countrywide INSTAT inventory replaces the temporary 2021
    # Albanian municipality proxies for the 2011 commune returns.
    tiles={k:v for k,v in read('official')['tiles'].items() if not k.startswith('UAL21_')}
    additions={k:v for layer in ('regional','new_tables') for k,v in read(layer)['tiles'].items()}
    tiles.update(additions)
    extra=supplementary(tiles)
    tiles.update(extra)
    print('Additional reference areas',Counter(k[:5] for k in extra),flush=True)
    raw=source_shapes()
    raw.update({k:v[-1] for k,v in additions.items()})
    raw.update({k:v[-1] for k,v in extra.items()})
    return compile_map(tiles,extra,raw)


def geometry(parts):
    return clean(geo.union_all([polygon(r) for r in parts]))


def unpack(enc):
    return [[(np.asarray(r).reshape(-1,2).cumsum(axis=0).ravel()/10).tolist() for r in part] for part in enc]


def match_perimeter(strata,shapes,redraw,code,land):
    """Align the continuous municipal inventory with one precise perimeter.

    Different line generalizations can leave thin gaps between the same
    border in two sources. Each connected strip belongs to the neighbor
    with the most shared edge. No census counts enter this operation.
    """
    region=sorted(k for k,units in strata.items() if units[0].startswith('U'+code+'21_'))
    land=geo.transform(land,lambda a:a/10)
    geo.prepare(land)
    for k in region:
        g=shapes[k]
        if land.covers(g):
            continue
        clipped=clean(g.intersection(local(land,g)))
        assert clipped.area>0,(code,k)
        if g.area-clipped.area>1e-8:
            shapes[k]=clipped
            redraw.add(k)
    areas=[shapes[k] for k in region]
    index=geo.STRtree(areas)
    uncovered=land.difference(geo.union_all(areas))
    fragments=defaultdict(list)
    for patch in polygons(uncovered):
        if patch.area<=1e-6:
            continue
        touch=sorted(index.query(patch,predicate='intersects'))
        if touch:
            i=max(touch,key=lambda j:areas[j].intersection(patch).length)
        else:
            i=index.nearest(patch)
        fragments[region[i]].append(patch)
    for k,parts in fragments.items():
        shapes[k]=clean(geo.union_all([shapes[k],*parts]))
        redraw.add(k)
    print(code,len(region),'areas aligned with reference perimeter',len(fragments),'edge adjustments',flush=True)




def compile_map(tiles,extra,raw):
    frontiers=read('frontiers')['edits']
    changes={k:enc for k,variants in frontiers.items() for years,enc in variants if 2021 in years}
    def shape(k):
        return geometry(unpack(changes[k]) if k in changes else raw[k])

    # The 1956 municipalities and the split-town comparisons can share a
    # child. Unite those families before dissolving the reference layer.
    owners={m:k for k,children in read('comparisons').items() for m in children}
    groups=read('partition')['unions']
    wide=read('communes')
    for seat,row in sorted(wide.items()):
        root='RO56_'+seat
        for k in row['units']:
            if k in owners:
                owners[owners[k]]=root
            owners[k]=root
        for k in row['villages']:
            if k in raw:
                owners[k]=root
    for k in owners:
        while owners[k] in owners:
            owners[k]=owners[owners[k]]
    places=read('census')
    swiss={('F'+str(r[7])) for p in places for r in p[5] if r[2].startswith('wCH') and r[0]==2000}
    pointids={p[6] for p in places}
    ancillary=set(read('spatial')['anchors'])|set(read('spatial')['targets'].values())
    del places
    strata=defaultdict(list)
    # Complete municipal totals and finer village returns may use different
    # divisions. Only the dissolved footprint belongs in the fixed atlas.
    supplement=read('new_tables')
    joint=supplement['owners']
    wider=supplement['largerUnions']
    # A previous two-borough comparison in Košice is nested in
    # the complete city. Only the larger footprint remains selectable.
    for key,group in groups.items():
        parents={joint.get(k) for k in group.get('units',())}
        if len(parents)==1 and None not in parents:
            joint[key]=next(iter(parents))
    owners.update(joint)
    # City municipalities can already own earlier villages, e.g. Zemun.
    for child,parent in owners.items():
        owners[child]=joint.get(parent,parent)
    # A 2001 reporting unit can straddle two descendants, one of
    # which already belongs to a larger historic comparison. Dissolve
    # the complete set of children once. Keep the 2001 handle as an
    # alias, never as a second overlapping polygon.
    for child,parent in wider.items():
        assert child in joint.values() and parent in groups
        owners[child]=parent
        for key,dest in list(owners.items()):
            if dest==child:owners[key]=parent
    for k in sorted(tiles):
        if k in joint:continue
        if not k.startswith(('UBG11','UEE11','UEL21')):
            strata[owners.get(k,k)].append(k)
    for k in sorted(swiss):
        strata[owners.get(k,k)].append(k)
    for k in sorted(read('localAreas')['tyrol']):
        strata[k].append(k)
    # Reuse the official geometry already carried for ordinary and dissolved
    # units. Encode only differences, so the browser shares the same paths.
    shapes={}
    redraw=set()
    for k,components in strata.items():
        default=groups[k]['units'] if k in groups else wide[k[5:]]['units'] if k.startswith('RO56_') else [k]
        if set(components)!=set(default):
            shapes[k]=clean(geo.union_all([shape(u) for u in components]))
            redraw.add(k)
        else:
            shapes[k]=shape(k)
    print('Primary units',len(shapes),'reference cells',sum(map(len,strata.values())),flush=True)
    # Repair sub-pixel overlaps inside a source and at borders of independent
    # inventories. Earlier processing order is deterministic for all dates.
    for co,land in state_polygons({'RO','HU'}).items():
        match_perimeter(strata,shapes,redraw,co,land)
    keys=sorted(shapes,key=lambda k:0 if strata[k][0].startswith(('URO21','UHU21')) else 1)
    tree=geo.STRtree([shapes[k] for k in keys])
    for i,k in enumerate(keys):
        g=shapes[k]
        other=[shapes[keys[j]] for j in sorted(tree.query(g)) if j<i and
               not g.relate_pattern(shapes[keys[j]],'F********')]
        if other:
            h=clean(g.difference(geo.union_all(other)))
            assert h.area>.45*g.area,(k,g.area,h.area)
            shapes[k]=h
            redraw.add(k)
    baseline=geo.STRtree([shapes[k] for k in keys])
    # Make the smaller, independent historic inventories outside the main
    # municipal coverage disjoint too. A coarser total must never be copied
    # into all the smaller municipalities it covers.
    regional=read('localAreas')
    fallback=[set(regional['galicia']),set(regional['czech']),
              {k for k in raw if k.startswith(('M','H','X'))},
              set(regional['courts']),{k for k in raw if re.fullmatch('A[0-9]{6}',k)}]
    excluded=Counter()
    for layer in fallback:
        pending={}
        for k in sorted(layer & (pointids|ancillary)):
            if k in owners or k in shapes:
                continue
            g=shape(k)
            matches={}
            for i in sorted(baseline.query(g,predicate='intersects')):
                u=keys[i]
                area=shapes[u].intersection(g).area
                if area>0:
                    matches[u]=area
            if matches:
                best=max(matches,key=matches.get)
                if sum(matches.values())>.5*g.area:
                    if matches[best]>.5*g.area or (not k.startswith(('J','A')) and matches[best]>.25*g.area):
                        owners[k]=best
                    else:
                        excluded[k[0]]+=1
                    continue
                g=clean(g.difference(geo.union_all([shapes[u] for u in matches])))
                redraw.add(k)
            if g.area>0:
                pending[k]=g
        # A vintage can contain a few independently generalized edges.
        series=list(pending)
        tree=geo.STRtree(list(pending.values()))
        for i,k in enumerate(series):
            g=pending[k]
            blockers=[shapes[series[j]] for j in sorted(tree.query(g)) if j<i and series[j] in shapes and
                      not g.relate_pattern(shapes[series[j]],'F********')]
            if blockers:
                g=clean(g.difference(geo.union_all(blockers)))
                redraw.add(k)
            if g.area>1e-6:
                shapes[k]=g
                strata[k].append(k)
        keys=list(shapes)
        baseline=geo.STRtree(list(shapes.values()))
    # 2011 units with no majority match have no separate footprint in the
    # later reference edition. Attach each to its greatest intersection.
    for k in tiles:
        if k.startswith(('UBG11','UEE11')) and k not in owners:
            g=shape(k)
            matches={keys[i]:shapes[keys[i]].intersection(g).area for i in baseline.query(g)
                     if keys[i].startswith(k[:3]+'21')}
            if matches and max(matches.values())>0:
                owners[k]=max(matches,key=matches.get)
    # A settlement can have a sprawling 1910 polygon but a single
    # documented seat in the council inventory. Follow that seat through
    # all censuses, exactly as for the later point-only tkuk returns.
    for pid,ref in read('regional')['links'].items():
        if pid.startswith('M') and 'tkuk' in ref and pid not in strata:
            unit=ref['tkuk'][0]
            assert unit in strata and unit.startswith('UUA21_')
            owners[pid]=unit
    # Seat evidence resolves divided estates and historic spellings.
    # Assign all periods together. Never change a polygon or separate
    # the children of a dissolved comparison group.
    for pid,unit in supplement['referenceSeats'].items():
        dest=owners.get(unit,unit)
        assert dest in strata and pid not in strata
        owners[pid]=dest
    # A 1900 political commune may have split before the 1910 survey.
    # Only use its undivided return if every successor shares one owner.
    for uid,keys in supplement['hrUnions'].items():
        parents={owners.get(k,k) for k in keys}
        if len(parents)==1:
            owners[uid]=next(iter(parents))
    owners={u:k for u,k in sorted(owners.items()) if k in strata and u!=k}
    assert not set(strata).intersection(owners)
    print('Static units',len(shapes),'adjusted',len(redraw),'attached',len(owners),'too coarse',excluded,flush=True)
    verify(shapes)
    print('Reference names',[(k,v)for k,v in strata.items() if k in ('URO21_31379','URO21_26564','RO56_M3709021')])
    return dict(units=dict(strata),owners=owners,extra=extra,
                edits={k:encode(shapes[k]) for k in sorted(redraw) if k in shapes})


def verify(shapes):
    names=list(shapes)
    values=np.asarray(list(shapes.values()))
    assert geo.is_valid(values).all() and (geo.area(values)>0).all()
    i,j=geo.STRtree(values).query(values,predicate='intersects')
    x,y=i[i<j],j[i<j]
    overlaps=[]
    for a,b in zip(x,y):
        if values[a].relate_pattern(values[b],'F********'):
            continue
        area=values[a].intersection(values[b]).area
        if area>1e-6:
            overlaps.append((names[a],names[b],area))
    print('Checked',len(x),'intersecting pairs;',len(overlaps),'positive overlaps',flush=True)
    assert not overlaps,overlaps[:5]


if __name__=='__main__':
    data=assemble()
    (ROOT/'fixed.json').write_text(json.dumps(data,separators=(',',':'),ensure_ascii=False))
