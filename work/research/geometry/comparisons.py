"""Link census inventories to common areas. Run after compiling the local tile bundles."""
from collections import defaultdict
import csv
from functools import cache
import gzip
import json

import numpy as np
import shapely as geo
from boundaries import MAP, ROOT, decode, parts

BUILT = ROOT.parents[1] / 'built'


def read(name):
    return json.loads((BUILT / (name + '.json')).read_text())


def bundle(name):
    with gzip.open(MAP / (name + '.json.gz'), 'rt') as stream:
        return json.load(stream)


def encoded(g):
    """Preserve the 1/100,000 degree precision of national edge repairs."""
    def delta(ring):
        xy = np.rint(np.array(ring.coords) * 100000).astype(int)
        xy[1:] -= xy[:-1]
        return xy.ravel().tolist()
    return [[delta(p.exterior), *map(delta, p.interiors)] for p in parts(g)]


def build():
    fixed = read('fixed')
    cuts = read('frontiers')['edits']
    tiles = read('official')['tiles']
    for name in ('regional', 'new_tables'):
        tiles.update(read(name)['tiles'])
    tiles.update(fixed['extra'])
    tiles.update(bundle('outlines'))
    for name in ('serbia', 'finland', 'bulgaria', 'cyprus', 'yugoslavia'):
        tiles.update(bundle(name + '-areas')['tiles'])

    @cache
    def shape(uid):
        if uid in fixed['edits']:
            return decode(fixed['edits'][uid])
        if uid in cuts:
            return decode([[np.cumsum(np.reshape(r, (-1, 2)), axis=0).ravel()/10
                            for r in polygon] for polygon in cuts[uid]])
        return decode(tiles[uid][-1])

    @cache
    def surface(uid):
        # Atlas rings store Mercator ordinates. Compare land on an equal-area
        # cylinder so the latitude of a cell cannot bias its largest overlap.
        def project(xy):
            xy[:, 1] = np.tanh(np.deg2rad(xy[:, 1]))
            return xy
        return geo.transform(shape(uid), project).buffer(0)

    def roster(prefix):
        keys = fixed['units'] if prefix.startswith('U') else tiles
        return sorted(k for k in keys if k.startswith(prefix))

    groups = defaultdict(list)
    drawings = defaultdict(list)
    report = []
    assigned = set()

    def add(key, unit, reference, reason, draw=False):
        assert unit not in assigned, unit
        assigned.add(unit)
        groups[key].append(unit)
        if draw:
            drawings[key].append(unit)
        overlap = surface(unit).intersection(surface(reference)).area/surface(unit).area
        report.append([key, unit, tiles[unit][0], reference, reason, round(100*overlap, 3)])

    def best(unit, choices):
        g = surface(unit)
        value, key = max((g.intersection(surface(k)).area, k) for k in choices)
        assert value > 0, unit
        return key

    # A single modern Belgrade is too coarse to separate the capital from
    # its 1900 district. The 1910 srez-to-district links already follow the
    # printed roster. The north has a separate, continuous municipal series.
    districts = roster('DRS00_')
    districts.remove('DRS00_6')
    def serbia(key):
        return 'URS21_belgrade' if key == 'DRS00_8' else key
    for uid in districts:
        add(serbia(uid), uid, uid, '1900 district')
    add('URS21_belgrade', 'DRS00_6', 'DRS00_6', 'capital and district')
    for uid in roster('URS21_'):
        if uid.startswith('URS21_8'):
            add(uid, uid, uid, 'northern municipality', True)
        else:
            district = best(uid, districts)
            add(serbia(district), uid, district, 'largest overlap', True)

    for uid in roster('DBG26_'):
        add(uid, uid, uid, '1926 district')
    for uid in roster('UBG21_'):
        key = best(uid, roster('DBG26_'))
        add(key, uid, key, 'largest overlap', True)

    # Åland was counted with Turku and Pori through 1910. The earliest
    # Oulu roster predates the separate northern province. Retain the
    # census totals even where the territory later changed.
    provinces = dict.fromkeys(roster('DFI_'))
    for uid in provinces:
        provinces[uid] = {'DFI_Abo-Björneborg':'DFI_Turku1880', 'DFI_Ahvenanmaa':'DFI_Turku1880',
                          'DFI_Oulu1930':'DFI_Oulu1880', 'DFI_Oulu':'DFI_Oulu1880',
                          'DFI_Lappi':'DFI_Oulu1880'}.get(uid, uid)
        add(provinces[uid], uid, uid, 'province roster')
    # The 1897 map omits small islands. Use the actual 1880 register
    # spellings for these coastal places rather than proximity across sea.
    coastal = {'445':'Paraisten p.', '304':'Kustawi', '231':'Kaskinen', '072':'Hailuoto'}
    roster1880 = {p[0]:row for _,p,_,row,*_ in bundle('returns')['xFI1880L']}
    links = bundle('finland-areas')['links']['xFI1880L']
    for uid in roster('UFI21_'):
        original = coastal.get(uid[6:])
        key = links[roster1880[original]] if original else best(uid, sorted(set(provinces.values())))
        add(key, uid, key, original or 'largest overlap', True)

    for uid in roster('DSI'):
        add('USI21_'+uid[3:], uid, uid, '1991 municipality')
    for uid in roster('USI21_'):
        ref = best(uid, roster('DSI'))
        add('USI21_'+ref[3:], uid, ref, 'largest overlap', True)
    for uid in roster('ULT11_'):
        ref = 'DLT'+uid[6:8]
        add(ref, uid, ref, 'municipality code', True)
    for uid in roster('DLT'):
        add(uid, uid, uid, '2001 municipality')
    for uid in roster('DAL'):
        key = best(uid, roster('UAL23_'))
        add(key, uid, key, 'largest overlap')
    for uid in roster('DEL'):
        add('UEL10_421', uid, 'UEL10_421', 'Dodecanese')
    for uid in roster('DMK'):
        key = best(uid, roster('UMK11_'))
        add(key, uid, key, 'largest overlap')
    for uid in roster('DYU48_'):
        add(uid.replace('48_', '61_'), uid, uid, 'republic roster')
    for uid in roster('DCY21_'):
        key = uid.replace('21_', '81_')
        # The recent Famagusta return covers less than one fifth of the
        # island-wide district. It cannot represent the old district.
        if uid != 'DCY21_3':
            add(key, uid, key, 'district code')
    # The complete recent Serbian inventory carries the same modern-border
    # repairs as Tiles. Never let a display-only strip enter the land test.
    fills = read('borderFills')['local']
    patches = {uid:decode(rings) for uid in roster('URS21_')
               for years, rings, _ in fills.get(uid, []) if 2022 in years}
    for uid, patch in patches.items():
        assert shape(uid).difference(patch).area < 1e-8, uid
    result = {}
    serbia_grid = []
    for key, items in sorted(groups.items()):
        members = drawings.get(key, [key])
        assert members and key in tiles
        if key not in items:
            assert key not in assigned
        outline = None
        if members != [key]:
            g = geo.union_all([shape(k) for k in members], grid_size=.00001)
            assert g.is_valid and not g.is_empty
            outline = encoded(g)
        display = None
        if key.startswith(('URS','DRS')):
            drawn = geo.union_all([patches.get(k, shape(k)) for k in members], grid_size=.00001)
            serbia_grid.append(drawn)
            if any(k in patches for k in members):
                display = encoded(drawn)
        result[key] = [sorted(items), members, outline, display]
    assert len(serbia_grid) == 62
    assert sum(g.area for g in serbia_grid) - geo.union_all(serbia_grid).area < 1e-8
    assert len(set(provinces.values())) == 8
    for prefix,n in [('URS',46+1),('DRS',15),('USI',192),('DFI',8),('UBG',0),
                     ('DBG',16),('UAL',12),('UMK',71),('DLT',60),('DCY',4)]:
        keys = [k for k in result if k.startswith(prefix)]
        assert len(keys) == n, (prefix, len(keys))
        if prefix in ('DRS','DBG','DFI','USI','DLT'):
            assert all(drawings.get(k) for k in keys)
    with (MAP/'comparison-links.csv').open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['historic_id','unit_id','unit_name','reference_id','method','overlap_percent'])
        writer.writerows(sorted(report))
    raw = json.dumps(result, ensure_ascii=False, separators=(',',':')).encode()
    (MAP/'comparisons.json.gz').write_bytes(gzip.compress(raw, mtime=0))
    print(len(result), 'common areas from', len(report), 'reference units')


if __name__ == '__main__':
    build()
