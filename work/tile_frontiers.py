"""Build alternate outlines only where a dated land border cuts a tile.

The input data and spatial crosswalk are never edited. Coordinates here use
the same 1e-5 projected degrees as LSIB, ten times the source tile precision.
"""
from collections import defaultdict, Counter
import json
from pathlib import Path
import re
import sqlite3

import numpy as np
import shapely as geo
from shapely.ops import split

from modern import gpkg, project, features, clipped, scale
from spatial import read, polygon

ROOT = Path('built')
SHARED_DISTANCE = .10  # projected degrees from a shared historical line


def polygons(g):
    if g.is_empty:
        return
    if g.geom_type == 'Polygon':
        yield g
    elif hasattr(g, 'geoms'):
        for part in g.geoms:
            yield from polygons(part)


def clean(g):
    if not g.is_valid:
        g = geo.make_valid(g)
    if g.geom_type in ('Polygon', 'MultiPolygon'):
        return g
    return geo.union_all(list(polygons(g)))


def projected(g):
    return clean(geo.transform(g, lambda xy: np.rint(project(xy) * scale)))


def footprint(paths):
    parts = [polygon(rings) for rings in paths]
    return clean(geo.transform(geo.union_all(parts), lambda p: p * 10))


def encode(g):
    # Delta encoding avoids repeating the prefixes of high precision vertices.
    out = []
    for p in polygons(geo.set_precision(g, 1)):
        rings = []
        for ring in [p.exterior, *p.interiors]:
            a = geo.get_coordinates(ring).astype('int32')
            a[1:] = np.diff(a, axis=0)
            rings.append(a.ravel().tolist())
        out.append(rings)
    return out


def source_shapes():
    pieces = defaultdict(list)
    for k, rings in read('detail'):
        pieces[k].append(rings)
    for k, paths in read('prov'):
        pieces['A'+k if k.isdecimal() and len(k)==6 else k].extend(paths)
    for layer in read('localAreas').values():
        pieces.update(layer)
    pieces.update({'F'+k:v[3] for k,v in read('swiss').items()})
    official = read('official')['tiles']
    pieces.update({k:v[7] for k,v in official.items()})
    partition = read('partition')
    pieces.update({k:v['rings'] for k,v in partition['unions'].items()})
    pieces.update({'RO56_'+k:v['rings'] for k,v in read('communes').items()})
    # The canonical comparison outlines remove small overlaps between editions.
    for k, rings in partition['clipped'].items():
        if rings != pieces[k]:
            pieces['@'+k] = rings
    return pieces


def line_index():
    """Retain the two sides of each high-definition shared land boundary."""
    sides = []
    lines = []
    with sqlite3.connect(gpkg.resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as db:
        for _,(a,b),g in features(db,'DoS_LSIB_11_4',',CC1,CC2'):
            for line in clipped(g):
                xy = np.rint(project(geo.get_coordinates(line))*scale)
                for i in range(0,len(xy)-1,192):
                    piece = geo.LineString(xy[i:i+193])
                    if piece.length:
                        lines.append(piece)
                        sides.append((a,b))
    return geo.STRtree(lines), sides


def state_polygons(codes):
    countries = {}
    with sqlite3.connect(gpkg.resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as db:
        for code,blob in db.execute('select GENC_2,geom from DoS_WP_11_4 order by fid'):
            if code not in codes:
                continue
            g = geo.from_wkb(blob[40:])
            if not geo.intersects(g,geo.box(2,34,41,62)):
                continue
            # Only the European part is needed for large transcontinental states.
            g = projected(geo.clip_by_rect(g,0,31,43,65))
            countries[code] = clean(geo.union(countries[code],g)) if code in countries else g
    for g in countries.values():
        geo.prepare(g)
    return countries


def historic_edges():
    """Use the same HistoGIS and CShapes year ranges as the displayed lines."""
    lines, dates = [], []
    for lo,hi,arr,*extra in read('borders'):
        a = np.array(arr).reshape(-1,2)*10
        shared = set(extra[0] if extra else [])
        start = 0
        for i in range(1,len(a)):
            if i==len(a)-1 or (i in shared)!=((i-1) in shared) or i-start>=40:
                if i>start:
                    lines.append(geo.LineString(a[start:i+1]))
                    dates.append((lo,hi,start in shared))
                start = i
    return geo.STRtree(lines), dates


def country_codes():
    owners = {}
    for unit,children in read('comparisons').items():
        if unit.startswith(('Z','U')):
            owners.update({c:unit[1:3] for c in children})
    for k,group in read('communes').items():
        owners.update({c:'RO' for c in group['villages']})
    # Select the side containing the documented settlement. An estate
    # crossing a later border may have its largest part abroad.
    for pid,uid in read('new_tables')['referenceSeats'].items():
        owners[pid]=uid[1:3]
    return owners


def native(k,owners):
    k = k.removeprefix('@')
    if k.startswith(('U','Z')) and re.match(r'^[UZ][A-Z]{2}\d{2}_',k):
        return k[1:3]
    if k.startswith('RO56_'):
        return 'RO'
    if k.startswith('KHU'):
        return 'HU'
    if k.startswith('IT'):
        return 'IT'
    if k.startswith('F'):
        return 'CH'
    return owners.get(k)


def state_code(k,g,owners,countries,adjacent,anchors):
    co = native(k,owners)
    if co in adjacent:
        return co
    point = anchors.get(k)
    if point is not None and g.covers(point):
        for c in sorted(adjacent):
            if countries[c].contains(point):
                return c
    return max(sorted(adjacent),key=lambda c:local(countries[c],g).intersection(g).area)


def local(country,g):
    left,bottom,right,top=g.bounds
    return clean(geo.clip_by_rect(country,left-100,bottom-100,right+100,top+100))


def cut_old(g,edges,anchor):
    """For changed international borders use the actual dated linework.
    Preserve islands and holes. Split only a piece that a frontier traverses.
    """
    if not edges:
        return g
    knife=geo.union_all(edges)
    result=[]
    for p in polygons(g):
        split_parts=list(polygons(split(p,knife)))
        if len(split_parts)<=1:
            result.append(p)
            continue
        selected=next((v for v in split_parts if anchor is not None and v.contains(anchor)),None)
        result.append(selected if selected is not None else max(split_parts,key=lambda v:v.area))
    return clean(geo.union_all(result))



def detached_parts(edits):
    """Keep the other side of a divided settlement when it has its own returns.

    The original edit keeps the part containing the historical seat. A
    separate polygon needs an independently identified location in the
    former territory, a compatible dated cut and a matching country.
    """
    targets=read('spatial')['targets']
    links=read('official')['links']
    rows={p[6]:p for p in read('census') if p[6] in targets and targets[p[6]] in edits}
    raw=defaultdict(list)
    for k,rings in read('detail'):
        if k in edits:raw[k].append(rings)
    full={key:footprint(parts) for key,parts in raw.items()}
    owned={}
    codes=set()
    for pid,p in rows.items():
        key=targets[pid]
        if key not in full:continue
        point=geo.Point(project(np.array([[p[3],p[4]]]))[0]*scale)
        if not full[key].covers(point):continue
        countries={native(ref[0],{}) for ref in links.get(pid,{}).values()}
        countries.discard(None)
        if len(countries)!=1:continue
        co=countries.pop()
        codes.add(co)
        owned[pid]=key,co,point
    countries=state_polygons(codes)
    candidates=defaultdict(set)
    for pid,(key,co,point) in owned.items():
        if co not in countries or not countries[co].covers(point):continue
        for i,(years,_) in enumerate(edits[key]):
            if any(r[0] in years for r in rows[pid][5]):
                candidates[key,i,co].add(pid)

    divided={}
    for (key,i,co),places in sorted(candidates.items()):
        years,packed=edits[key][i]
        parts=[]
        for rings in packed:
            shell,*holes=[np.cumsum(np.array(r).reshape((-1,2)),axis=0) for r in rings]
            parts.append(geo.Polygon(shell,holes))
        seat=clean(geo.union_all(parts))
        foreign=sorted(p for p in places if not seat.covers(owned[p][2]))
        if not foreign:continue
        country=local(countries[co],full[key])
        # Do not keep land that still belongs to the principal side.
        if seat.intersection(country).area>seat.area*.001:continue
        piece=clean(geo.difference(full[key],seat,grid_size=1))
        piece=clean(geo.intersection(piece,country,grid_size=1))
        if piece.is_empty or not all(piece.covers(owned[p][2])for p in foreign):continue
        assert geo.intersection(piece,seat,grid_size=1).area==0
        # The largest recorded settlement supplies the label. Its counts
        # never determine the border or the eligibility of another place.
        lead=max(foreign,key=lambda p:max(r[3] for r in rows[p][5] if r[0]in years))
        id=f'{key}_{co}_{i}'
        divided[id]=[key,co,lead,foreign,[years,encode(piece)]]
    print('Additional sides of dated borders',len(divided),sum(len(d[3])for d in divided.values()))
    return divided

def compile_borders():
    raw=source_shapes()
    ids=sorted(raw)
    places=read('census')
    anchors={p[6]:geo.Point(project(np.array([[p[3],p[4]]]))[0]*scale) for p in places}
    years=sorted({r[0] for p in places for r in p[5]})
    del places
    owners=country_codes()
    now,sides=line_index()
    old,periods=historic_edges()
    # Restrict detailed country processing to the area of atlas coverage.
    bounds=geo.box(2e5,-77e5,41e5,-37e5)
    codes={c for i in now.query(bounds,predicate='intersects') for c in sides[i]}
    countries=state_polygons(codes)
    print('Borders',len(countries),'countries',len(ids),'source outlines',flush=True)
    by_year = {t:set(i for i,(lo,hi,_) in enumerate(periods) if lo<=t<=hi) for t in years}
    shapes={k:footprint(raw[k]) for k in ids}
    del raw
    overrides={}
    stats=Counter()
    for k,g in shapes.items():
        # A detached parcel can lie wholly across a later frontier, so no
        # edge ever crosses either part of this tile (e.g. Șiclău). Look
        # between the parts, then subtract only actual foreign land.
        extent=g.convex_hull if g.geom_type=='MultiPolygon' else g
        live=now.query(extent,predicate='intersects')
        dated=set(old.query(g,predicate='intersects'))
        if not len(live) and not dated:
            continue
        adjacent={c for i in live for c in sides[i] if c in countries}
        # Only use a modern boundary when the dated atlas has that frontier
        # at this location. This excludes later internal divisions of larger
        # states, e.g. Romania's western frontier before 1920.
        replacements=defaultdict(set)
        if len(adjacent)>=2:
            co=state_code(k,g,owners,countries,adjacent,anchors)
            for i in live:
                if co not in sides[i]:
                    continue
                other=next((c for c in sides[i] if c!=co and c in countries),None)
                if not other:
                    continue
                line=now.geometries[i].intersection(extent)
                replacements[other].update(int(j) for j in old.query(line,predicate='dwithin',distance=SHARED_DISTANCE*scale)
                     if periods[j][2])
                replacements[other].add(-1)
        if not replacements and not dated:
            continue
        # Group dates using identical cutting lines. No shape is duplicated
        # per census or recalculated in a pan or a zoom.
        plans=defaultdict(list)
        for t in years:
            active=by_year[t]
            foreign=tuple(sorted(c for c,edges in replacements.items() if t>2019 or edges & active))
            cuts=tuple(sorted(j for j in dated&active if not (periods[j][2] and foreign)
                              and not (foreign and periods[j][1]==2019)))
            if foreign or cuts:
                plans[foreign,cuts].append(t)
        versions=defaultdict(list)
        for (foreign,cuts),times in plans.items():
            shape=g
            for other in foreign:
                domain=local(countries[other],g)
                shape=clean(geo.difference(shape,domain))
            if cuts and not shape.is_empty:
                shape=cut_old(shape,[old.geometries[j] for j in cuts],anchors.get(k))
            if shape.is_empty or g.area-shape.area<1:
                continue
            encoded=json.dumps(encode(shape),separators=(',',':'))
            if encoded!='[]':
                versions[encoded].extend(times)
                stats['dated' if cuts else 'shared']+=1
        if versions:
            overrides[k]=[[sorted(dates),json.loads(data)] for data,dates in versions.items()]
    print('Trimmed',len(overrides),stats,flush=True)
    return dict(years=years,edits=overrides,divided=detached_parts(overrides))


if __name__=='__main__':
    data=compile_borders()
    (ROOT/'frontiers.json').write_text(json.dumps(data,separators=(',',':')))
