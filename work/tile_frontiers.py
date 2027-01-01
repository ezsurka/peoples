"""Build alternate border shapes for comparisons and mixed survey margins.

The input data and spatial crosswalk are never edited. Coordinates here use
the same 1e-5 projected degrees as LSIB, ten times the source tile precision.
"""
from collections import defaultdict
import json
from pathlib import Path
import re
import sqlite3

import numpy as np
import shapely as geo

from modern import gpkg, project, features, clipped, scale
from spatial import read, polygon

ROOT = Path('built')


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


def state_polygons(codes, database=gpkg, *, whole=False):
    countries = {}
    with sqlite3.connect(database.resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as db:
        for code,blob in db.execute('select GENC_2,geom from DoS_WP_11_4 order by fid'):
            if code not in codes:
                continue
            g = geo.from_wkb(blob[40:])
            if not whole:
                # The border repair mesh has a smaller working envelope.
                # Full editions must retain all coastal and inland parts.
                if not geo.intersects(g,geo.box(2,34,41,62)):
                    continue
                g = geo.clip_by_rect(g,0,31,43,65)
            g = projected(g)
            countries[code] = clean(geo.union(countries[code],g)) if code in countries else g
    for g in countries.values():
        geo.prepare(g)
    return countries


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


def detached_parts(edits):
    """Keep other sides of a divided survey cell with independent returns.

    The original edit keeps the part containing the historical seat. A
    separate polygon needs an independently identified location in the
    former territory and a matching modern country.
    """
    targets=read('spatial')['targets']
    links=read('official')['links']
    rows={p[6]:p for p in read('census') if p[6] in targets and targets[p[6]] in edits}
    raw=defaultdict(list)
    for k,rings in read('detail'):
        if k in edits:raw[k].append(rings)
    for k,paths in read('prov'):
        if k.isdecimal() and len(k)==6:
            k='A'+k
        if k in edits and k.startswith(('A','J')):
            raw[k].extend(paths)
    full={key:footprint(parts) for key,parts in raw.items()}
    owned={}
    codes=set()
    for pid,p in rows.items():
        key=targets[pid]
        if key not in full:continue
        point=geo.Point(project(np.array([[p[3],p[4]]]))[0]*scale)
        if not full[key].covers(point):continue
        if key.startswith(('A','J')):
            # A local register may span several modern states even inside
            # one political district. Check the place's own country code
            # against its point below. Never apportion a district total.
            if not any(r[2].startswith('+') for r in p[5]):continue
            co=pid[:2]
        else:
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
        candidates[key,co].add(pid)

    divided={}
    for (key,co),places in sorted(candidates.items()):
        packed=edits[key]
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
        # Rounding an intersection to the atlas grid can put its last
        # segment back on the principal side. Node against the seat last.
        if geo.intersection(piece,seat,grid_size=1).area:
            piece=clean(geo.difference(piece,seat,grid_size=1))
        if piece.is_empty or not all(piece.covers(owned[p][2])for p in foreign):continue
        assert geo.intersection(piece,seat,grid_size=1).area==0, (key,co)
        # The largest recorded settlement supplies the label. Its counts
        # never determine the border or the eligibility of another place.
        lead=max(foreign,key=lambda p:max(r[3] for r in rows[p][5]))
        id=f'{key}_{co}_0'  # preserve published IDs
        divided[id]=[key,co,lead,foreign,encode(piece)]
    print('Additional sides of modern borders',len(divided),sum(len(d[3])for d in divided.values()))
    return divided

def compile_borders():
    raw=source_shapes()
    ids=sorted(raw)
    places=read('census')
    anchors={p[6]:geo.Point(project(np.array([[p[3],p[4]]]))[0]*scale) for p in places}
    del places
    owners=country_codes()
    now,sides=line_index()
    # Restrict detailed country processing to the area of atlas coverage.
    bounds=geo.box(2e5,-77e5,41e5,-37e5)
    codes={c for i in now.query(bounds,predicate='intersects') for c in sides[i]}
    countries=state_polygons(codes)
    print('Borders',len(countries),'countries',len(ids),'source outlines',flush=True)
    overrides={}
    for k in ids:
        g=footprint(raw.pop(k))
        # A detached parcel can lie wholly across a later frontier, so no
        # edge ever crosses either part of this tile (e.g. Șiclău). Look
        # between the parts, then subtract only actual foreign land.
        extent=g.convex_hull if g.geom_type=='MultiPolygon' else g
        live=now.query(extent,predicate='intersects')
        adjacent={c for i in live for c in sides[i] if c in countries}
        if len(adjacent)<2:
            continue
        co=state_code(k,g,owners,countries,adjacent,anchors)
        # Subtract neighbouring land, leaving coastal detail and lakes
        # to the survey. A historical state boundary is only an overlay.
        foreign={c for i in live if co in sides[i] for c in sides[i] if c!=co and c in countries}
        shape=g
        for other in sorted(foreign):
            shape=clean(geo.difference(shape,local(countries[other],g)))
        if not shape.is_empty and g.area-shape.area>=1:
            packed=encode(shape)
            if packed:
                overrides[k]=packed
    print('Trimmed',len(overrides),flush=True)
    return dict(edits=overrides,divided=detached_parts(overrides))


if __name__=='__main__':
    data=compile_borders()
    (ROOT/'frontiers.json').write_text(json.dumps(data,separators=(',',':')))
