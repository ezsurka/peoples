"""Select dated international lines for the overlay alone. See Historic-borders.md."""
from collections import defaultdict
import csv
from difflib import SequenceMatcher
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sqlite3
from zipfile import ZipFile

import numpy as np
import pyproj
import shapefile
import shapely as geo
from shapely.ops import substring


SOURCES = Path('border-sources')
GEOD = pyproj.Geod(ellps='WGS84')
# A common 31 December snapshot for every available census and estimate date.
DATES = [1850, 1880, 1881, *range(1886, 2020)]
GRID = .000001


def checked(name, digest, folder=SOURCES):
    path = folder / name
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'Check version of {path} against Historic-borders.md')
    return path


def histogis(window):
    """State exteriors only. A country touching the sea does not outline its coast."""
    with ZipFile('histogis.zip') as archive:
        assert archive.comment == b'60c7453a5ebbf276fe7af3f975f6db2b519c1f08'
        for name in sorted(archive.namelist()):
            if not name.endswith('.geojson'):
                continue
            raw = archive.read(name)
            p = json.loads(raw)['properties']
            if not p['source_name'].startswith(('Europe Stateborders', 'German States Stateborders',
                                                'German Empire Stateborders')) or p['title'] == 'Bodensee':
                continue
            start = int(p['start_date'][:4])
            end = int(p['end_date'][:4]) - (p['end_date'][5:] != '12-31')
            if not any(start <= y <= end for y in DATES):
                continue
            g = geo.from_geojson(raw)
            if not g.is_valid:
                g = g.buffer(0)
            yield g.boundary.intersection(window), start, end, p['id'], p['title']


def cshapes(features):
    for g, r in features:
        end = r.gweyear - ((r.gwemonth, r.gweday) < (12, 31))
        if r.gwsyear <= end:
            yield g.boundary, r.gwsyear, end, r.gwcode, r.cntry_name


def unmatched(boundary, shared, nodes):
    for arc in geo.get_parts(geo.line_merge(geo.difference(boundary, shared, grid_size=GRID))):
        if arc.is_closed or arc.length > .4:
            continue
        a, b = arc.coords[0], arc.coords[-1]
        if a in nodes and b in nodes:
            yield tuple(sorted((a, b))), arc


def common_arcs(left, right, shared):
    """Near-identical rings sometimes encode a bend with different intermediate points.

    Only recover a source arc when both neighbours have a path between the
    same open ends of this frontier. Never connect endpoints with a new line.
    """
    if geo.get_num_geometries(shared) < 2:
        return shared
    nodes = set(map(tuple, geo.get_coordinates(shared.boundary)))
    if not nodes:
        return shared
    choices = defaultdict(list)
    for ends, arc in unmatched(left, shared, nodes):
        choices[ends].append(arc)
    restored = []
    for ends, arc in unmatched(right, shared, nodes):
        for other in choices.get(ends, []):
            if geo.hausdorff_distance(arc, other) <= .001:
                restored.append(max((other, arc), key=geo.count_coordinates))
                del choices[ends]
                break
    if not restored:
        return shared
    return geo.line_merge(geo.multilinestrings([*geo.get_parts(shared), *restored]))


def pairs(shapes, source):
    """Index each neighbouring pair once per intersecting source validity interval."""
    shapes = list(shapes)
    tree = geo.STRtree([g for g, *_ in shapes])
    yearly = defaultdict(dict)
    for i, (g, a, b, key, title) in enumerate(shapes):
        for j in sorted(tree.query(g)):
            if j <= i:
                continue
            h, c, d, other, label = shapes[j]
            lo, hi = max(a, c), min(b, d)
            if lo > hi or key == other:
                continue
            shared = geo.line_merge(geo.intersection(g, h, grid_size=GRID))
            if shared.is_empty:
                continue
            if source == 'HistoGIS':
                shared = common_arcs(g, h, shared)
            k = tuple(sorted((key, other)))
            sides = (title, label) if key < other else (label, title)
            for y in DATES:
                if lo <= y <= hi:
                    assert k not in yearly[y], (source, y, k)
                    yearly[y][k] = (source, f'{k[0]} / {k[1]}', *sides, shared)
    return yearly


def degrees(g, crs):
    convert = pyproj.Transformer.from_crs(crs, 4326, always_xy=True).transform
    return geo.transform(g, convert, interleaved=False)


def outer_ring(reader, count, grid, crs):
    districts = []
    for record in reader.iterShapes():
        g = geo.geometry.shape(record.__geo_interface__)
        districts.append(g if g.is_valid else g.buffer(0))
    assert len(districts) == count
    mainland = max(geo.get_parts(geo.union_all(districts, grid_size=grid)), key=geo.area)
    return degrees(mainland.exterior, crs)


def carpathians():
    """Original district surveys, before any atlas tile clipping or display rounding."""
    path = checked('gal8.zip', '08fb458cc519b3c2307f7ca6a7c0a8291083a614de5a7e5449b9d718f3695cac', Path('east'))
    with ZipFile(path) as archive:
        prefix, = [name[:-4] for name in archive.namelist() if name.endswith('_DP.shp')]
        files = {f: BytesIO(archive.read(prefix+'.'+f)) for f in ('shp', 'shx', 'dbf')}
        with shapefile.Reader(**files) as reader:
            galicia = outer_ring(reader, 83, .001, archive.read(prefix+'.prj').decode())
    path = checked('MO_Megye.shp', '8e291d065a084d08ac3ee49681d99258ce5ce5f94c2c9dba503f5972dbe04b3a', Path('sh'))
    with shapefile.Reader(str(path)) as reader:
        hungary = outer_ring(reader, 63, .0001, 3857)
    return {
        365: ('Ostafin et al.', '13_GAL_1910_DP', galicia, 1880, 1096),
        360: ('GISta Hungarorum', 'MO_Megye', hungary, 1888, 204),
    }


def survey_section(frontier, ring, expected):
    """Keep both tripoints. Change sources only at actual crossings along the shared side."""
    points = geo.get_parts(frontier.intersection(ring))
    assert len(points) == expected
    positions = geo.line_locate_point(frontier, points)
    lo, hi = min(positions), max(positions)
    a, b = geo.line_locate_point(ring, points[[positions.argmin(), positions.argmax()]])
    middle = substring(ring, a, b)
    ends = [substring(frontier, 0, lo), substring(frontier, hi, frontier.length)]
    assert geo.hausdorff_distance(middle, substring(frontier, lo, hi)) < .1
    assert geo.LineString([*ends[0].coords, *middle.coords[1:-1], *ends[1].coords]).is_simple
    return geo.multilinestrings(ends), middle


def german_frontiers():
    """Dissolve the BKG districts active at each year-end before extracting the interface."""
    path = checked('vg-hist.zip', '3f246d8dece3c8787cbdfb457b48300b9cfda8434b1ab0a9ed83a6932bdf55f4')
    with ZipFile(path) as archive:
        files = {f: BytesIO(archive.read('vg-hist/VG_HIST.'+f)) for f in ('shp', 'shx', 'dbf')}
    districts = []
    with shapefile.Reader(**files) as reader:
        for record in reader.iterShapeRecords():
            r = record.record
            if r.BEG > '19891231' or r.END < '19451231':
                continue
            districts.append((r.BEG, r.END, r.STG, r.VGHID2, geo.geometry.shape(record.shape.__geo_interface__)))
    for y in range(1945, 1990):
        at = str(y)+'1231'
        groups = defaultdict(list)
        for start, end, state, land, g in districts:
            if start <= at <= end:
                # The pre-1949 occupation-zone line already shown in CShapes.
                # BKG identifies those five eastern states by Land until 1949.
                if y < 1949 and land in ('QBB', 'QMV', 'QSN', 'QST', 'QTH'):
                    state = 'DDR'
                groups[state].append(g)
        east = geo.union_all(groups['DDR'] + groups['XOB'])
        west = geo.union_all(groups['DEU'])
        line = geo.line_merge(east.boundary.intersection(west.boundary))
        assert line.geom_type == 'LineString' and len(line.coords) > 2500
        sides = ('Western zones', 'Soviet zone') if y < 1949 else ('West Germany', 'East Germany')
        yield y, ('BKG VG-Hist', 'VG_HIST', *sides, degrees(line, 5243))
        if groups['XWB']:
            berlin = geo.union_all(groups['XWB'])
            # Only the administrative perimeter, never a tracing of the Wall.
            assert berlin.boundary.difference(east.boundary).length < .01
            yield y, ('BKG VG-Hist', 'XWB', 'West Berlin', 'Surrounding sectors', degrees(berlin.boundary, 5243))


def land_arc(ring, start, end):
    """Remove the seaward run at two source vertices. Keep the longer land route."""
    xy = geo.get_coordinates(ring)[:-1]
    def vertex(anchor):
        d = np.linalg.norm(xy-anchor, axis=1)
        assert d.min() < .0001
        return d.argmin()
    i, j = sorted((vertex(start), vertex(end)))
    paths = [xy[i:j+1], np.concatenate((xy[j:], xy[:i+1]))]
    return max(map(geo.LineString, paths), key=geo.length)


def polish_frontier(year, count, digest):
    path = checked(f'pl{year}.geojson', digest)
    districts = [geo.geometry.shape(f['geometry']) for f in json.loads(path.read_bytes())['features']]
    assert len(districts) == count and all(g.is_valid for g in districts)
    mainland = max(geo.get_parts(geo.union_all(districts, grid_size=1e-7)), key=geo.area)
    return land_arc(mainland.exterior, (18.05590, 54.82722), (18.56169, 54.46395))


def partition_editions(first, second):
    """Split only at existing vertices. The encoder can then store identical runs once."""
    data = [list(line.coords) for line in (first, second)]
    cuts = [{0, len(xy)-1} for xy in data]
    for i, j, length in SequenceMatcher(None, *data, autojunk=False).get_matching_blocks():
        if length >= 40:
            cuts[0].update((i, i+length-1))
            cuts[1].update((j, j+length-1))
    for xy, offsets in zip(data, cuts):
        order = sorted(offsets)
        yield geo.MultiLineString([xy[i:j+1] for i, j in zip(order, order[1:])])


def interwar():
    """Published Polish district and Romanian county perimeters, excluding the sea."""
    first = polish_frontier(1921, 276, '7cecab17e33870afae28fae2301ddb7a5cf7a8ecd097ebf067c77bb6731bee7b')
    poland = polish_frontier(1931, 283, '36fc5aa30bb7b6da478c1be1c14f4e485106da3e6a6d1e86f0064a86756c8956')
    path = checked('romania.gpkg', 'c05bd3307e6866428c154a334c2b760b625abf6ae98d7047f04d7e34509d5543')
    with sqlite3.connect(f'file:{path}?mode=ro', uri=True) as db:
        counties = []
        for raw, in db.execute('select geom from jud_interb order by fid'):
            assert raw[:4] == b'GP\x00\x03'  # 8 byte header and 32 byte XY envelope
            counties.append(geo.from_wkb(raw[40:]))
    assert len(counties) == 71 and all(g.is_valid for g in counties)
    ring = degrees(geo.union_all(counties).exterior, 3844)
    romania = land_arc(ring, (28.06475, 43.32178), (30.47781, 46.07528))
    # Poland has the denser shared Carpathian frontier. End the Romanian
    # runs at the actual first and last crossings so this edge appears once.
    crossings = geo.get_parts(romania.intersection(poland))
    at = geo.line_locate_point(romania, crossings)
    assert len(at) > 300 and 3 < max(at)-min(at) < 5
    remainder = geo.multilinestrings([substring(romania, 0, min(at)), substring(romania, max(at), romania.length)])
    return first, poland, romania, remainder



# HistoGIS feature IDs to the Gleditsch-Ward country codes used by this atlas.
# Multiple editions of the same polity can have different feature IDs.
COUNTRIES = {
    210: [10060], 211: [10061], 212: [10058], 220: [10091], 225: [10042],
    230: [10093], 235: [10011, 10110], 255: [10092], 300: [9949, 9950],
    325: [10088], 339: [10115], 340: [10105, 10118], 341: [10097, 10111, 10120],
    350: [10102, 10121], 355: [10107, 10123], 360: [10103, 10119],
    365: [10095], 380: [10016, 10108], 385: [10109], 390: [10083, 10126],
    640: [10104, 10106, 10112, 10124], 3461: [10101],
}
CODES = {v: k for k, ids in COUNTRIES.items() for v in ids}


def country_pair(keys, year):
    """Match external boundaries even where the sources split territories differently."""
    def code(k):
        if k == 355 and year < 1908:
            return 640  # HistoGIS includes autonomous Bulgaria in the Ottoman extent.
        if k in (3461, 3462):
            return 300 if year >= 1908 else 3461
        return k
    return tuple(sorted(map(code, keys)))


def spans(years):
    start = end = years[0]
    for year in years[1:]:
        if year > end + 1:
            yield start, end
            start = year
        end = year
    yield start, end


def compile_lines(features, window, add):
    base = pairs(cshapes(features), 'CShapes 2.0')
    academy = pairs(histogis(window), 'HistoGIS')
    surveys = carpathians()
    sections = {}
    germany = defaultdict(list)
    for year, entry in german_frontiers():
        germany[year].append(entry)
    early, poland, romania, rest = interwar()
    polish = dict(zip(('p_19210', 'p_19310'), partition_editions(early, poland)))
    inventory = defaultdict(list)

    def note(entry, use='draw'):
        inventory[(use, *entry)].append(year)

    for year in DATES:
        overrides = {}
        for ids, entry in academy[year].items():
            if CODES.get(ids[0]) == 300 and CODES.get(ids[1]) in surveys:
                source, tag, ring, start, count = surveys[CODES[ids[1]]]
                if year >= start:
                    if ids not in sections:
                        sections[ids] = survey_section(entry[-1], ring, count)
                    ends, middle = sections[ids]
                    note(entry, 'partly replaced by '+source)
                    note((source, tag, *entry[2:4], middle))
                    entry = (*entry[:-1], ends)
            if year < 1886 or any(i not in CODES for i in ids):
                # Includes Andorra, Liechtenstein, San Marino and Gibraltar.
                note(entry)
                continue
            key = country_pair([CODES[i] for i in ids], year)
            if key[0] == key[1]:
                note(entry, 'annexation in CShapes')
                continue
            if key == (212, 220) and year <= 1918:
                # The short French-Luxembourg frontier is missing in CShapes.
                note(entry)
                continue
            if year == 1917 and key in ((365, 380), (365, 385)):
                note(entry, 'separate Finland in CShapes')
                continue
            if year >= 1918:
                # The last HistoGIS sheets do not fully capture the postwar settlement.
                # Require the same pair and a surviving year-end CShapes frontier.
                if (key not in base[year] or key not in base[1917] or
                        not base[year][key][-1].equals(base[1917][key][-1])):
                    note(entry, 'changed after 1917')
                    continue
            note(entry)
            overrides[key] = 'HistoGIS'

        # These two census maps are snapshots. Reuse only over the reviewed
        # interwar intervals, checking all country pairs against their dated
        # CShapes geometry. Never project these borders into the war years.
        for code, start, end, reference, entry in [
            (290, 1921, 1925, 1921, ('Atlas Fontium', 'p_19210', 'Poland', 'Land frontier', early)),
            (290, 1926, 1937, 1931, ('Atlas Fontium', 'p_19310', 'Poland', 'Land frontier', poland)),
            (360, 1929, 1938, 1930, ('RoHGIS', 'jud_interb', 'Romania',
                                    'Except Poland' if year <= 1937 else 'Land frontier',
                                    rest if year <= 1937 else romania)),
        ]:
            if not start <= year <= end:
                continue
            keys = {k for k in base[year] if code in k}
            assert keys and keys == {k for k in base[reference] if code in k}
            for k in keys:
                assert base[year][k][-1].equals(base[reference][k][-1])
                overrides.setdefault(k, entry[0])
            note(entry)
        for entry in germany[year]:
            note(entry)
            overrides[260, 265] = entry[0]
        used = set()
        for ids, entry in base[year].items():
            key = country_pair(ids, year)
            if key in overrides:
                used.add(key)
                note(entry, 'replaced by '+overrides[key])
            else:
                note(entry)
        assert overrides.keys() == used, (year, overrides.keys()-used)

    report = []
    for (use, source, tag, left, right, line), years in inventory.items():
        vertices = geo.count_coordinates(line)
        length = round(abs(GEOD.geometry_length(line))/1000, 3)
        for lo, hi in spans(years):
            report.append((lo, hi, source, tag, left, right, vertices, length, use))
            if use == 'draw':
                add(polish.get(tag, line), lo, hi)
    with open('historic-border-sources.csv', 'w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['from_year', 'to_year', 'source', 'source_ids', 'area', 'neighbour_or_extent',
                         'source_vertices', 'km', 'decision'])
        writer.writerows(sorted(report))
