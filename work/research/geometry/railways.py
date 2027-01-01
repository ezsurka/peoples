"""Rebuild the dated railway linework. See the accompanying geometry README."""
from argparse import ArgumentParser
from datetime import date
import json
from pathlib import Path
import re

import numpy as np
import shapefile
import shapely as sh
from shapely import LineString, Point, Polygon, STRtree, contains_xy
from shapely.geometry import shape

from compile_extent import african_mainland, empire_1909, pieces
from map_extent import project
from modern import paths, project as project_degrees, scale


BUILT = Path(__file__).resolve().parents[2] / 'built'
LAST_RSHAPES = 1921
GISTA_YEAR = 1917
LAST_ITALY = 1913
# Both country surveys use EPSG:3857. The atlas counts southward from
# the equator in ten-thousandths of a projected degree.
METRES_TO_GRID = np.array([1., -1.]) * 10000 / np.deg2rad(6378137.)
OHM_QUERY = '[out:json][timeout:160];(way["railway"="rail"]["start_date"~"^(192[2-9]|19[3-9][0-9]|20[0-2][0-9])"][!"service"](34,-12,72,61);way["railway"="rail"]["start_date"][!"service"](49.6,-11,60.9,1.9););out tags geom;'


def england_wales():
    # RShapes omits England and Wales. Use the existing MSOA footprint only
    # to select whole OHM ways in this gap, never as a railway alignment.
    def ring(flat):
        return list(zip(flat[::2], flat[1::2]))

    tiles = json.loads((BUILT / 'west.json').read_bytes())['tiles']
    return STRtree([Polygon(ring(outer), [ring(hole) for hole in holes])
                    for key, row in tiles.items() if key.startswith('UGB21_')
                    for outer, *holes in row[7]])


def dated(value):
    """Return a year only for a valid calendar date, month or year."""
    if not re.fullmatch(r'[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?', value):
        return None
    try:
        return date.fromisoformat(value + '-01' * (2 - value.count('-'))).year
    except ValueError:
        return None


def start_year(tags):
    if tags.get('railway') != 'rail' or 'service' in tags:
        return None
    if tags.get('license', 'CC0') not in ('CC0', 'public domain'):
        return None
    if re.search(r'openstreetmap|\bosm\b', tags.get('source', ''), re.I):
        return None
    if ('fixme:start_date' in tags or 'start_date:range' in tags or
            re.search('start|open|date|year', tags.get('fixme', ''), re.I)):
        return None
    # A range supplies a safe upper bound only if its end is dated. Never
    # backdate a line from an electrification, a closure or a construction start.
    dates = [dated(tags.get('start_date', ''))]
    for key in ('opening_date', 'start_date:edtf', 'start_date_edtf'):
        if key in tags:
            dates.append(dated(tags[key].split('/')[-1]))
    return max(dates) if None not in dates else None


def gista(folder):
    """Frisnyák's 1917 timetable is evidence of existence by that year."""
    with shapefile.Reader(str(folder / 'vasutvonal')) as reader:
        if len(reader) != 846:
            raise ValueError('Incomplete GISta railway survey')
        for rec in reader.iterShapeRecords():
            for path in pieces(shape(rec.shape.__geo_interface__), LineString):
                yield GISTA_YEAR, 'G' + rec.record.ID, 0, np.asarray(path.coords) * METRES_TO_GRID


def gista_territory(folder):
    counties = []
    for source, count in [('MO_Megye', 63), ('HR_Megye', 8)]:
        with shapefile.Reader(str(folder / source)) as reader:
            if len(reader) != count:
                raise ValueError(f'Incomplete GISta counties in {source}')
            counties.extend(sh.make_valid(shape(rec.__geo_interface__)) for rec in reader.iterShapes())
    # Small gaps between county polygons and inland lakes are inside the
    # national survey too. Keeping them would expose slivers of the old map.
    country = sh.union_all(counties)
    if not isinstance(country, Polygon):
        raise ValueError('Check GISta county union')
    border = Polygon(country.exterior).simplify(40)
    return sh.transform(border, lambda xy: xy * METRES_TO_GRID)


def italy(folder):
    survey = json.loads((folder / 'italy.json').read_bytes())
    features = survey['features']
    if (survey.get('exceededTransferLimit') or survey['spatialReference']['latestWkid'] != 3857
            or len(features) != 1059 or len({f['attributes']['OID'] for f in features}) != 1059):
        raise ValueError('Check the national Italian railway download')
    for feature in features:
        data = feature['attributes']
        year = data['YearConstruction']
        # Links from city centres to the network are for journey modelling.
        if year == 0 and data['MAINLIGHT'] == 'none' and data['TRUNK'] == 'modelled link for O-D calculation':
            continue
        if not (1839 <= year <= LAST_ITALY and data['MAINLIGHT'] in ('main', 'light')):
            raise ValueError(f'Check Italian construction year at {data}')
        for path in feature['geometry']['paths']:
            yield year, 'I' + str(data['OID']), 0, np.asarray(path) * METRES_TO_GRID


def italy_territory(folder):
    # Keep the Italian coast's offshore digitising errors inside the mask.
    # The survey predates the transfer of the Austrian territories.
    with shapefile.Reader(str(folder / 'earth/ne_10m_admin_0_countries')) as reader:
        countries = {r.record['ADM0_A3']: shape(r.shape.__geo_interface__)
                     for r in reader.iterShapeRecords() if r.record['ADM0_A3'] in
                     {'ITA', 'SMR', 'VAT', 'FRA', 'CHE', 'AUT', 'SVN'}}
    land = sh.union_all([countries[k] for k in ('ITA', 'SMR', 'VAT')])
    neighbours = sh.union_all([countries[k] for k in ('FRA', 'CHE', 'AUT', 'SVN')])
    footprint = land.buffer(.08).difference(neighbours).difference(empire_1909(folder))
    return sh.transform(footprint.simplify(.0004), lambda xy: project_degrees(xy) * 10000)


def soften_steps(line):
    """Filter short steps in the digitised overview, keeping endpoints fixed."""
    line = sh.remove_repeated_points(line)
    if len(line.coords) <= 2:
        return line
    xy = np.asarray(line.segmentize(50).coords)
    distance = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    radius = np.minimum(140, np.minimum(distance, distance[-1] - distance))
    samples = distance[:, None] + radius[:, None] * np.linspace(-1, 1, 9)
    filtered = np.column_stack([np.interp(samples, distance, axis).mean(axis=1) for axis in xy.T])
    filtered[[0, -1]] = xy[[0, -1]]
    return LineString(filtered).simplify(8, preserve_topology=False)


def overview(line, year, hungary, italian):
    # National surveys replace the earlier drawing over their entire
    # territory. Split border crossings so the foreign portion survives.
    if year <= LAST_ITALY and italian.intersects(line):
        line = line.difference(italian)
    if year <= GISTA_YEAR and hungary.intersects(line):
        if hungary.covers(line):
            if year < GISTA_YEAR:
                yield GISTA_YEAR, line.coords
            return
        if year < GISTA_YEAR:
            inside = line.intersection(hungary)
            for part in pieces(inside, LineString):
                yield GISTA_YEAR, part.coords
        line = line.difference(hungary)
    for part in pieces(line, LineString):
        yield 0, part.coords


def segments(folder):
    yield from gista(folder / 'gista')
    yield from italy(folder)
    hungary = gista_territory(folder / 'gista')
    italian = italy_territory(folder.parent)
    sh.prepare(hungary)
    sh.prepare(italian)
    early = json.loads((folder / 'RShapes.geojson').read_bytes())
    for feature in early['features']:
        data, shape = feature['properties'], feature['geometry']
        year = data['year']
        if not (year == int(year) and 1834 <= year <= LAST_RSHAPES and data['lid'] > 0):
            raise ValueError(f'Check RShapes coverage at {data}')
        assert shape['type'] == 'MultiLineString'
        for line in shape['coordinates']:
            route = soften_steps(LineString([project(*xy) for xy in line]))
            for until, coords in overview(route, year, hungary, italian):
                yield int(year), data['lid'], until, coords

    footprint = england_wales()
    extra = json.loads((folder / 'ohm.json').read_bytes())
    if extra.get('remark') or not extra['elements']:
        raise ValueError('Incomplete Overpass response')
    last_full_year = int(extra['osm3s']['timestamp_osm_base'][:4]) - 1
    for way in extra['elements']:
        year = start_year(way['tags'])
        if not year or year > last_full_year:
            continue
        line = [project(p['lon'], p['lat']) for p in way['geometry']]
        if year <= LAST_RSHAPES and not footprint.query(Point(line[len(line) // 2]), predicate='intersects').size:
            continue
        yield year, -way['id'], 0, line


def pack(folder):
    rows = []
    _, africa = african_mainland(paths((BUILT / 'modern.bin').read_bytes()))
    for year, source, until, line in segments(folder):
        x, y = line[len(line) // 2]
        if contains_xy(africa, x * scale / 10000, y * scale / 10000):
            continue
        # A separate subpath per dated feature prevents straight links across
        # gaps. "until" retires a drawing, never signifies a closure.
        row = [year, source, until]
        x = y = 0
        for a, b in LineString(line).simplify(2.5, preserve_topology=False).coords:
            u, v = round(a), round(b)
            if (u, v) != (x, y):
                row.extend([u - x, v - y])
                x, y = u, v
        if len(row) >= 7:
            rows.append(row)
    return sorted(rows, key=lambda row: (row[0], str(row[1]), row[2]))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    rows = pack(args.folder)
    for name, pattern in [('RShapes', '[0-9]'), ('OpenHistoricalMap', '-'), ('GISta', 'G'), ('Italy', 'I')]:
        years = [r[0] for r in rows if re.match(pattern, str(r[1]))]
        print(name, len(years), 'paths', min(years), max(years))
    (BUILT / 'railways.json').write_text(json.dumps(rows, separators=(',', ':')) + '\n')
