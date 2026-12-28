"""Pack the checked census tables offline. Web builds need only the standard library."""
import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAP = HERE / 'map'


def catalogue():
    with (HERE / 'additional-datasets.csv').open(encoding='utf-8-sig') as file:
        return [s for s in csv.DictReader(file) if s['check'] == 'Balanced']


def series(s):
    country = {
        'Albania': 'AL', 'Kingdom of Serbia': 'RS', 'Bulgaria': 'BG', 'Croatia': 'HR',
        'Dodecanese, Greece': 'GR', 'North Macedonia': 'MK', 'Yugoslavia': 'YU',
        'Slovenia': 'SI', 'European Russia and Vistula provinces': 'RU', 'Belarus': 'BY',
        'Lithuania': 'LT', 'Slovakia': 'SK', 'Finland': 'FI', 'Cyprus': 'CY',
        'Malta': 'MT', 'Basque Country, Spain': 'ES', 'England and Wales': 'GB',
    }[s['place']]
    measure = {'Ethnic affiliation': 'N', 'Historical classification': 'N',
               'Home language': 'U'}.get(s['question'], 'L')
    return 'x' + country + s['year'] + measure


def unpack(name):
    with gzip.open(MAP / (name + '.json.gz'), 'rt', encoding='utf8') as file:
        return json.load(file)


def pack(folder):
    """Match an extracted row by its source and row number, never by its name alone."""
    with gzip.open(MAP / 'locations.csv.gz', 'rt', encoding='utf8') as file:
        locations = {(r['file'], r['row']): r for r in csv.DictReader(file)}
    outlines = unpack('outlines')
    names = json.loads((MAP / 'categories.json').read_text())
    output = {}
    for s in catalogue():
        key = series(s)
        assert key not in output
        rows = output[key] = []
        with (folder / (s['file'] + '.csv')).open(encoding='utf-8-sig') as file:
            table = csv.DictReader(file)
            categories = table.fieldnames[table.fieldnames.index('population') + 1:]
            for r in table:
                address = r['source_row']
                loc = locations.pop((s['file'], address))
                assert r['place'] == loc['label']
                assert not int(r['missing_cells']) and not int(r['population_minus_known'])
                tile = loc['tile']
                label = r['place']
                if key == 'xGB2011L':
                    assert r['code'] == outlines[tile][5]
                    label = outlines[tile][0]
                groups = [[names[c][0], int(r[c])] for c in categories if int(r[c])]
                groups.sort(key=lambda pair: -pair[1])
                assert len(groups) == len({k for k, n in groups})
                counts = [v for pair in groups for v in pair]
                assert sum(counts[1::2]) == int(r['population'])
                # Alternative Belarus questions use the identical district and city roster.
                # Other historical lists retain their census-specific units.
                pid = r['atlas_place'] or key[:7] + '_' + address
                marker = None if r['atlas_place'] else [
                    label, r['alternate'] or r['code'], r['parent'] or s['place'],
                    float(loc['x']), float(loc['y'])]
                if r['atlas_place']:
                    assert tile and tile == r['atlas_tile']
                rows.append([pid, marker, tile, address, int(r['population']), counts])
    assert not locations
    payload = json.dumps(output, ensure_ascii=False, separators=(',', ':')).encode()
    (MAP / 'returns.json.gz').write_bytes(gzip.compress(payload, mtime=0))


def attach(data):
    tables = unpack('returns')
    tiles = unpack('outlines')
    official = data['official']
    by_id = {p[6]: p for p in data['census']}
    assert not (tiles.keys() & official['tiles'].keys())
    official['tiles'].update(tiles)
    data['fixed']['units'].update({k: [k] for k in tiles})
    categories = json.loads((MAP / 'categories.json').read_text())
    for k, label in categories.values():
        if label:
            data['extraLabels'][k] = label
    metadata = data['additions'] = {}
    for s in catalogue():
        key = series(s)
        rows = tables.pop(key)
        t, measure = int(s['year']), key[-1]
        assert len(rows) == len({r[0] for r in rows}) == len({r[3] for r in rows}) == int(s['rows'])
        assert sum(r[4] for r in rows) == int(s['control']) == int(s['population'])
        refs = Counter(r[2] for r in rows)
        assert len(refs) == 1 or '' not in refs
        if key[1:3] != 'BY' and '' not in refs:
            assert max(refs.values()) == 1
        data['ext'][key] = [s['publisher'], s['place'], s['unit'], s['url'], 'catalogue']
        metadata[key] = dict(year=t, question=s['question'], note=s['note'],
                             tiles=0 if '' in refs else len(refs), rows=len(rows))
        for pid, marker, tile, address, total, counts in rows:
            if pid not in by_id:
                assert marker
                p = by_id[pid] = marker + [[], pid, '']
                data['census'].append(p)
            p = by_id[pid]
            if marker:
                assert p[:5] == marker
                assert all(r[3] == total for r in p[5])
            else:
                assert any(r[0] == t and r[1] == 'N' for r in p[5])
            if tile:
                assert tile in official['tiles']
                official['links'].setdefault(pid, {})[key] = [tile, 'census crosswalk']
            assert total > 0 and sum(counts[1::2]) == total
            assert all(v > 0 for v in counts[1::2])
            p[5].append([t, measure, key, total, counts, address, p[0]])
            p[5].sort(key=lambda r: (r[0], r[1] in ('L', 'U'), r[1] == 'U'))
    assert not tables and len(metadata) == 44
    assert sum(m['rows'] for m in metadata.values()) == 20565


if __name__ == '__main__':
    pack(Path(sys.argv[1]))
