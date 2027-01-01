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
        'Slovenia': 'SI', 'Russian Empire': 'RU', 'Belarus': 'BY',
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


def settlement_links(data, by_id):
    """Local source crosswalks are edition-specific. Never copy a nearby return."""
    inventory = data['official']
    spatial = data['spatial']
    with (MAP/'settlement-links.csv').open() as stream:
        for row in csv.DictReader(stream):
            pid, src, unit = row['place_id'], row['series'], row['unit']
            place = by_id[pid]
            assert place[0] == row['place'] and any(r[2] == src for r in place[5])
            if row['method'] == 'district':
                # The former Feldkirch district also covers Dornbirn.
                assert pid == 'AT01804' and unit == spatial['targets']['AT01803']
                spatial['targets'][pid] = unit
                continue
            assert inventory['tiles'][unit][0] == row['reference']
            links = inventory['links'].setdefault(pid,{})
            assert src not in links
            links[src] = [unit, row['method']]

    gal = unpack('galicia')
    local = data['localAreas']['galicia']
    assert not local.keys() & gal['areas'].keys()
    local.update(gal['areas'])
    assert set(gal['targets'].values()) <= local.keys()
    assert set(gal['owners'].values()) <= data['fixed']['units'].keys()
    assert all(by_id[pid][5][0][2] == '+Gal00' for pid in gal['targets'])
    spatial['targets'].update(gal['targets'])
    spatial['anchors'].update(gal['anchors'])
    data['fixed']['owners'].update(gal['owners'])

    # A district may cover several present-day municipalities. Each
    # candidate also has to pass both containment tests in the browser.
    candidates = data['districtPlaces'] = {}
    with (MAP/'district-settlements.csv').open() as stream:
        for row in csv.DictReader(stream):
            pid, src, unit = row['place_id'], row['series'], row['unit']
            assert pid.startswith(inventory['tiles'][unit][4])
            assert by_id[pid][0] == row['place'] and inventory['tiles'][unit][0] == row['reference']
            assert any(r[2] == src for r in by_id[pid][5])
            candidates.setdefault(pid,{})[src] = [row['district'],unit]

    # Use one combined block where the census cannot resolve a later
    # split. Only blocks with a single historic owner can be compared.
    owners = data['fixed']['owners']
    for uid,(points,keys,outline) in unpack('croatia').items():
        assert uid not in inventory['tiles']
        inventory['tiles'][uid] = outline
        data['hrUnions'][uid] = keys
        parents = {owners.get(k,k) for k in keys}
        if len(parents)==1:
            owners[uid], = parents
        for pid in points:
            r, = [r for r in by_id[pid][5] if r[2]=='hr00']
            assert r[8] is None
            r[8] = uid


def map_note(key, original):
    """Keep research instructions in the catalogue and show census scope on the map."""
    if key=='xRS1910L':
        return 'The preliminary census distinguishes Serbian from all other languages combined.'
    if key=='xRS1900N':
        return 'The census mixes origin and language. Belgrade city and district have separate totals.'
    if key.startswith('xYU'):
        return 'This federal table overlaps local returns for the same census. It opens separately.'
    if key=='xSK1980N':
        return 'The district figures overlap the settlement series and open separately.'
    if key.startswith('xFI'):
        note = 'These returns predate the register series, which starts in 1990.'
        if 'absentee' in original:
            note += ' The census lists absentees separately from language responses.'
        return note
    if key.startswith('xCY'):
        return 'Island-wide censuses and recent censuses cover different territories.'
    return original


def comparison_links(data):
    # Keep the source crosswalk intact for Tiles. This second lookup operates
    # on whole reference areas, after any dated local and namesake decisions.
    parents, areas = {}, {}
    refs = data['fixed']['units']
    for key, (items, members, outline, display) in unpack('comparisons').items():
        assert key in refs and set(items + members) <= refs.keys(), key
        assert bool(outline) == (members != [key])
        areas[key] = [members, outline, display]
        for uid in items:
            if uid != key:
                assert uid not in parents, uid
                parents[uid] = key
    assert not parents.keys() & areas.keys()
    data['common'] = dict(parents=parents, areas=areas)


def attach(data):
    tables = unpack('returns')
    tiles = unpack('outlines')
    # Census-specific boundaries are keyed to the published source row, not
    # the approximate marker. Several rows can describe one mapped area.
    attached, owners = {}, {}
    data['tableMapSources'] = {}
    for path in sorted(MAP.glob('*-areas.json.gz')):
        bundle = unpack(path.name.removesuffix('.json.gz'))
        assert not tiles.keys() & bundle['tiles'].keys()
        tiles.update(bundle['tiles'])
        owners.update(bundle['owners'])
        data['tableMapSources'].update(bundle['sources'])
        if 'trimmed' in bundle:
            assert set(bundle['trimmed']) <= bundle['tiles'].keys()
            data.setdefault('tableBorderTiles', []).extend(bundle['trimmed'])
        for key, mapping in bundle['links'].items():
            assert key not in attached
            assert mapping.keys() == {r[3] for r in tables[key]}
            for row in tables[key]:
                assert not row[2]
                row[2] = mapping[row[3]]
                assert row[2] in bundle['tiles'] or row[2] in data['official']['tiles']
            attached[key] = bundle['notes'][key]
    official = data['official']
    by_id = {p[6]: p for p in data['census']}
    assert not (tiles.keys() & official['tiles'].keys())
    official['tiles'].update(tiles)
    assert owners.keys() <= tiles.keys() and set(owners.values()) <= tiles.keys()-owners.keys()
    data['fixed']['units'].update({k: [k] for k in tiles if k not in owners})
    data['fixed']['owners'].update(owners)
    comparison_links(data)
    parents = data['common']['parents']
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
        if key[1:3] != 'BY' and key not in attached and '' not in refs:
            assert max(refs.values()) == 1
        data['ext'][key] = [s['publisher'], s['place'], s['unit'], s['url'], 'catalogue']
        metadata[key] = dict(year=t, question=s['question'], note=map_note(key,s['note']),
                             tiles=0 if '' in refs else len(refs), rows=len(rows), population=int(s['control']))
        roots = {data['fixed']['owners'].get(uid,uid) for uid in refs}
        metadata[key]['historic'] = len({parents.get(uid,uid) for uid in roots})
        if key in attached:
            metadata[key]['geography'] = attached[key]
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
    assert sum(m['rows'] for m in metadata.values()) == 20740
    assert all(m['tiles'] for m in metadata.values())
    settlement_links(data, by_id)


if __name__ == '__main__':
    pack(Path(sys.argv[1]))
