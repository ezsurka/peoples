"""Prepare continuous source grids alongside the independent border editions."""
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
import shapely as geo

from pack_refinements import common_edges, compact, geometry, read
from tile_frontiers import source_shapes


def inventories():
    # Work on complete inventories. County outlines overlap their settlements
    # by design and must never take land from them during polygonization.
    villages, districts = defaultdict(list), defaultdict(list)
    for key, rings in read('detail'):
        villages[key].append(rings)
    for key, parts in read('prov'):
        if key.startswith('H'):
            villages[key].extend(parts)
        elif key.isdecimal() and len(key) == 6:
            districts['A' + key].extend(parts)
    yield villages
    yield districts
    yield from read('localAreas').values()


def contacts():
    """Find possible meetings before the browser chooses the active reports.

    Include both the original and the repaired footprint. A point contact
    or intersecting bounding boxes alone do not justify dividing a survey.
    """
    raw = source_shapes()
    fills = read('borderFills')['local']
    targets = (read('frontiers')['edits'].keys() | fills.keys()) & raw.keys()
    keys = sorted(raw)
    shapes = np.array([geometry(raw.pop(k)) for k in keys])
    index = geo.STRtree(shapes)
    neighbors = {}
    for i, key in enumerate(keys):
        if key not in targets:
            continue
        area = shapes[i]
        if key in fills:
            area = geo.union_all([area] + [geometry(p[1]) for p in fills[key]])
        hits = index.query(area, predicate='intersects')
        # A line shared by both boundaries, or land shared by two grids.
        keep = geo.relate_pattern(area, shapes[hits], '2********') | geo.relate_pattern(area, shapes[hits], '****1****')
        neighbors[key] = sorted(keys[j] for j in hits[keep] if i != j)
    return neighbors


def refresh():
    """Rebuild the mesh at import time, without a geometry library on the host."""
    local = read('refinements')['local']
    overrides = local.keys() | read('frontiers')['edits'].keys() | read('borderFills')['local'].keys()
    repairs = {}
    for source in inventories():
        keys = sorted(source)
        shapes = np.array([geometry(source[k]) for k in keys])
        network = common_edges(shapes)
        if len(network) != len(keys):
            raise ValueError(f'Survey cells lost during repair: {[k for i,k in enumerate(keys) if i not in network]}')
        # Reject overlaps and unmatched shared vertices before publishing a
        # new grid. Real holes, detached parcels and islands remain valid.
        if not geo.coverage_is_valid(list(network.values())):
            raise ValueError(f'Inconsistent shared edges on survey starting with {keys[0]}')
        for i, key in enumerate(keys):
            cell = network[i]
            if not cell.is_valid or cell.area <= 0:
                raise ValueError(f'Invalid survey cell {key}')
            # Geometric equality alone ignores an extra vertex on a shared
            # edge. Retain the same segment endpoints on both sides.
            if geo.equals_exact(geo.normalize(shapes[i]), geo.normalize(cell), 0):
                if key in overrides:
                    repairs[key] = -1
                continue
            rings = compact(cell)
            repairs[key] = next((j for j, entry in enumerate(local.get(key, ()))
                                 if entry[1] == rings), rings)
    for name, data in [('seamless', repairs), ('surveyContacts', contacts())]:
        Path(f'built/{name}.json').write_text(json.dumps(data, separators=(',', ':'), sort_keys=True))


if __name__ == '__main__':
    refresh()
