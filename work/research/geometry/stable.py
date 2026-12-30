"""Refresh only changed district inventories and their spatial neighbors."""
from functools import cache

import numpy as np
import shapely as geo
from .boundaries import decode, parts


def equal_area(xy):
    # Same ellipsoidal cylinder as site/territory.js, up to scale.
    e = .08181919084262149
    s = np.tanh(np.deg2rad(xy[:, 1]))
    xy[:, 1] = s / (1 - e*e*s*s) + np.arctanh(e*s)/e
    return xy


def encoded(shape):
    def ring(r):
        xy = np.rint(np.array(r.coords) * 100000).astype(int)
        xy[1:] -= xy[:-1]
        return xy.ravel().tolist()
    return [[ring(p.exterior), *map(ring, p.interiors)] for p in parts(shape)]


def refresh(previous, inputs, shapes, tiles, weights):
    old = previous.get('inputs', {})
    changed = {k for k in old.keys() | inputs.keys() if old.get(k) != inputs.get(k)}
    prior = previous.get('groups', {})
    districts = sorted(k for k, row in inputs.items() if not row[3])

    @cache
    def shape(key):
        delta, rings = shapes[key]
        if delta:
            rings = [[np.cumsum(np.reshape(r, (-1, 2)), axis=0).ravel()/10
                      for r in polygon] for polygon in rings]
        return decode(rings).buffer(0)

    @cache
    def surface(key):
        return geo.transform(shape(key), equal_area).buffer(0)

    # Any local inventory can turn out to be the coarser one. Index
    # envelopes so small updates only decode the changed neighbourhood.
    before = previous.get('bounds', {})
    bounds = {k: list(shape(k).bounds) if k in changed else before[k] for k in inputs}
    keys = sorted(inputs)
    local = geo.STRtree(geo.box(*np.array([bounds[k] for k in keys]).reshape(-1,4).T))
    dirty = set(districts) if not old else set()
    if old:
        for key in changed:
            for extents in (before, bounds):
                if key in extents:
                    dirty.update(keys[i] for i in local.query(geo.box(*extents[key])))
    dirty.intersection_update(districts)
    result = {k: g for k, g in prior.items() if k in inputs and k not in dirty and not inputs[k][3]}
    if not dirty:
        return result, bounds
    for key in sorted(dirty):
        years = set(inputs[key][1])
        possible = [keys[i] for i in local.query(geo.box(*bounds[key])) if years.isdisjoint(inputs[keys[i]][1])]
        if len(possible) < 2:
            continue
        ref = surface(key)
        members = []
        for other in possible:
            cell = surface(other)
            if cell.area and cell.area < .8*ref.area and ref.intersection(cell).area >= .70*cell.area:
                members.append(other)
        if len(members) < 2:
            continue
        members.sort()
        countries = sorted({inputs[k][2] for k in members})
        group = result[key] = dict(members=members, countries=countries)
        if len(countries) > 1:
            group['status'] = 'border'
            continue
        if any(inputs[k][3] for k in members):
            group['status'] = 'protected'
            continue
        union = geo.union_all([shape(k) for k in members])
        land = geo.transform(union, equal_area).buffer(0)
        overlap = ref.intersection(land).area
        scores = [overlap/ref.area, overlap/land.area]
        group['coverage'] = [round(100*x, 2) for x in scores]
        if min(scores) < .80:
            group['status'] = 'coverage'
            continue
        if sum(surface(k).area for k in members) > 1.01*land.area:
            group['status'] = 'overlap'
            continue
        # The proposed label is a real constituent seat. Once reviewed it
        # is pinned in the register even if later census sizes change.
        anchor = max(members, key=lambda k: (weights[k], k))
        x, y = tiles[anchor][1:3]
        seat = geo.Point(x, -np.rad2deg(np.arcsinh(np.tan(np.deg2rad(y)))))
        if not shape(key).covers(seat):
            group['status'] = 'seat'
            continue
        group.update(anchor=anchor, status='candidate', outline=encoded(union))
    print('Compared', len(dirty), 'inventories affected by', len(changed), 'input changes')
    return result, bounds
