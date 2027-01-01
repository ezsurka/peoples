"""Rebuild the dated railway linework. See the accompanying geometry README."""
from argparse import ArgumentParser
from datetime import date
import json
from pathlib import Path
import re

from shapely import LineString, Point, Polygon, STRtree, contains_xy

from compile_extent import african_mainland
from map_extent import project
from modern import paths, scale


BUILT = Path(__file__).resolve().parents[2] / 'built'
LAST_RSHAPES = 1921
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


def segments(folder):
    early = json.loads((folder / 'RShapes.geojson').read_bytes())
    for feature in early['features']:
        data, shape = feature['properties'], feature['geometry']
        year = data['year']
        if not (year == int(year) and 1834 <= year <= LAST_RSHAPES and data['lid'] > 0):
            raise ValueError(f'Check RShapes coverage at {data}')
        assert shape['type'] == 'MultiLineString'
        for line in shape['coordinates']:
            yield int(year), data['lid'], [project(*xy) for xy in line]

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
        yield year, -way['id'], line


def pack(folder):
    rows = []
    _, africa = african_mainland(paths((BUILT / 'modern.bin').read_bytes()))
    for year, source, line in segments(folder):
        x, y = line[len(line) // 2]
        if contains_xy(africa, x * scale / 10000, y * scale / 10000):
            continue
        # A separate subpath per dated feature prevents straight links across
        # gaps. Positive IDs are RShapes lids, negative IDs are OHM ways.
        row = [year, source]
        x = y = 0
        for a, b in LineString(line).simplify(2.5, preserve_topology=False).coords:
            u, v = round(a), round(b)
            if (u, v) != (x, y):
                row.extend([u - x, v - y])
                x, y = u, v
        if len(row) >= 6:
            rows.append(row)
    return sorted(rows)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    rows = pack(args.folder)
    for name, polarity in [('RShapes', 1), ('OpenHistoricalMap', -1)]:
        years = [r[0] for r in rows if r[1] * polarity > 0]
        print(name, len(years), 'paths', min(years), max(years))
    (BUILT / 'railways.json').write_text(json.dumps(rows, separators=(',', ':')) + '\n')
