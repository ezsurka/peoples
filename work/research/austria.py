"""State returns on the local census map, independent of national summaries.

Run python3 -m research.austria /path/to/Umgangssprache.ods to refresh A1.
"""
import csv
from collections import Counter
import json
from pathlib import Path
import sys
from xml.etree import ElementTree
from zipfile import ZipFile

from .countries import group_id
from .integrate import unpack

HERE = Path(__file__).parent
A1 = 'https://www.statistik.at/fileadmin/pages/402/Umgangssprache.ods'
STATES = {
    'AT11': ('Burgenland', 'Burgenland'), 'AT21': ('Carinthia', 'Kärnten'),
    'AT12': ('Lower Austria', 'Niederösterreich'), 'AT31': ('Upper Austria', 'Oberösterreich'),
    'AT32': ('Salzburg', 'Salzburg'), 'AT22': ('Styria', 'Steiermark'),
    'AT33': ('Tyrol', 'Tirol'), 'AT34': ('Vorarlberg', 'Vorarlberg'), 'AT13': ('Vienna', 'Wien')
}
CITIZENS = {1971: 7279630, 1981: 7263890, 1991: 7278096}
# The right column of table 13, p. 23. Only these five states are tabulated.
# Styria's last printed value is 1,195. The text recognition reads 1,196.
YEARBOOK = 'https://sbc.org.pl/Content/675776/PDF/iii5024-1938-00-0001.pdf#page=79'
AFFILIATION = {
    'AT13': (1743962, dict(de=1707985, cz=28403, hu=1042, hr=793, sk=437, ot=5302)),
    'AT12': (1452089, dict(de=1446734, cz=3192, hu=417, hr=340, sk=323, ot=1083)),
    'AT22': (976711, dict(de=974356, sl=1002, hu=158, ot=1195)),
    'AT21': (393651, dict(de=368381, sl=24857, ot=413)),
    'AT11': (292288, dict(de=237003, hr=40151, hu=8353, rm=6452, ot=329)),
}


def a1_columns(path):
    """Read the printed national column and each state from the same worksheet."""
    with ZipFile(path) as book:
        root = ElementTree.fromstring(book.read('content.xml'))
    sheet, = [s for s in root.findall('.//{*}table')
              if s.get('{urn:oasis:names:tc:opendocument:xmlns:table:1.0}name') == 'A1']
    rows = sheet.findall('{*}table-row')
    assert 'österreichischer Staatsbürgerschaft' in ''.join(rows[0].itertext())
    headings = [''.join(c.itertext()).replace('-', '') for c in rows[1][1:11]]
    assert headings == ['Österreich', *(state[1] for state in STATES.values())]
    languages = {'Kroatisch': 'Croatian', 'Slowenisch': 'Slovene', 'Tschechisch': 'Czech',
                 'Ungarisch': 'Hungarian', 'Slowakisch': 'Slovak', 'Serbokroatisch': 'Serbo-Croatian',
                 'Türkisch': 'Turkish', 'Sonstige (einschl. unbekannt)': 'Other or unknown'}
    for year, first, end in [(1971, 2, 11), (1981, 11, 23), (1991, 23, 35)]:
        assert ''.join(rows[first].itertext()).strip() == str(year)
        values = {}
        for row in rows[first+1:end]:
            name = ''.join(row[0].itertext()).removesuffix('2)').removesuffix('1)')
            counts = [int(c.get('{urn:oasis:names:tc:opendocument:xmlns:office:1.0}value')) for c in row[1:11]]
            assert name not in values and len(counts) == 10 and counts[0] == sum(counts[1:])
            values[name] = counts
        assert list(values)[:3] == ['Insgesamt', 'Ausschließlich Deutsch', 'Andere Sprache']
        assert values['Insgesamt'][0] == CITIZENS[year]
        for j, code in enumerate(['AT', *STATES]):
            groups = {languages[k]: v[j] for k, v in list(values.items())[3:] if v[j]}
            assert sum(groups.values()) == values['Andere Sprache'][j]
            groups['German only'] = values['Ausschließlich Deutsch'][j]
            assert sum(groups.values()) == values['Insgesamt'][j]
            yield year, code, chr(ord('B')+j), first+2, end, groups


def write_a1(path):
    with (HERE/'austria-a1.csv').open('w', encoding='utf8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['year', 'state', 'cells', 'citizens', 'groups'])
        for year, code, column, first, end, groups in a1_columns(path):
            if code != 'AT':
                writer.writerow([year, code, f'{column}{first}:{column}{end}', sum(groups.values()),
                                 json.dumps(groups, separators=(',', ':'))])


def attach_states(data):
    """Reuse checked provincial returns and keep the country control out of local sums."""
    official, fixed = data['official'], data['fixed']
    tiles = unpack('austria')
    assert tiles.keys() == STATES.keys()
    points = {}
    for code, (name, alias) in STATES.items():
        uid = 'D' + code
        tile = tiles[code]
        assert tile[4:6] == ['AT', code] and uid not in official['tiles'] and uid not in fixed['units']
        tile[0] = name
        tile[6] = uid
        official['tiles'][uid] = tile
        official['links'][uid] = {}
        fixed['units'][uid] = [uid]
        points[code] = [name, alias if name != alias else '', 'Austria', *tile[1:3], [], uid, '']
    assert not {p[6] for p in points.values()} & {p[6] for p in data['census']}
    data['census'].extend(points.values())

    def add(code, year, basis, total, groups, publisher, url, question, note, location, suffix=''):
        p = points[code]
        assert len(groups) > 1 and sum(groups.values()) == total and min(groups.values()) > 0
        assert not any(row[0] == year for row in p[5])
        key = f'wAT{year}{suffix}'
        population = 'Citizens enumerated' if year in (1934, 1939, *CITIZENS) else 'Recorded population'
        meta = [publisher, 'Austria', 'Federal state', url, 'austrianState', note, question, population]
        assert data['ext'].setdefault(key, meta) == meta
        counts = [v for pair in sorted(groups.items(), key=lambda item: -item[1]) for v in pair]
        p[5].append([year, basis, key, total, counts, code, location])
        official['links'][p[6]][key] = [p[6], 'federal state']

    # For 1934 the five citizen columns below have a common denominator.
    # Do not overlay the resident figures in the regional comparison view.
    for marker, code in [('AT-BGL', 'AT11'), ('AT-KTN', 'AT21')]:
        for year, basis, source, total, counts, _, question in data['countryReturns'][marker][3]:
            if year not in (1920, 1923, 1939, 1951):
                continue
            publisher, _, _, url, _, note, location = data['ext'][source]
            add(code, year, basis, total, dict(zip(counts[::2], counts[1::2])),
                publisher, url, question, note, location, marker[3])
    for code, (total, groups) in AFFILIATION.items():
        add(code, 1934, 'L', total, groups, 'Statistisches Jahrbuch für das Deutsche Reich', YEARBOOK,
            'Language of cultural affiliation', 'Austrian citizens only. The table covers five states. '
            'In Burgenland the Roma column records ethnic origin. The separate regional returns for '
            'Burgenland and Carinthia include residents without Austrian citizenship.',
            '1938 yearbook, p. 23, table 13 · ' + STATES[code][1])

    # The Burgenland series is already transcribed in the regional layer.
    row, = [r for r in data['regions'][9][3] if r[0] == 1961]
    assert row[2] == 271001
    burgenland = data['ext']['CTAT-BGL1951U']
    add('AT11', 1961, 'U', row[2], dict(zip(row[3][::2], row[3][1::2])), burgenland[0], burgenland[3],
        'Everyday language', 'Burgenland only. The groups follow the published regional series.',
        'Table 1, Burgenland, 1961', 'B')
    carinthia = data['ext']['CTAT-KTN1951U']
    add('AT21', 1961, 'U', 495226, {'de': 469457, 'rest': 495226 - 469457}, carinthia[0], carinthia[3],
        'Everyday language', 'Carinthia residents. Only the German count covers the whole state. '
        'The source reports Slovene and Windisch for selected areas, so the remaining population '
        'is shown together.', '2020 report, p. 52, 1961, note 5', 'K')

    controls = {r[0]: dict(zip(r[4][::2], r[4][1::2])) for r in data['countryReturns']['AT'][3]}
    totals = {year: Counter() for year in CITIZENS}
    with (HERE/'austria-a1.csv').open() as f:
        for record in csv.DictReader(f):
            year, code = int(record['year']), record['state']
            groups = {group_id(k, data['extraLabels']): n for k, n in json.loads(record['groups']).items()}
            totals[year].update(groups)
            add(code, year, 'U', int(record['citizens']), groups, 'Statistics Austria', A1,
                'Language of daily use', 'Austrian citizens only. People who also spoke German are counted '
                'once under the other language. The 2001 local census includes all residents.',
                'Table A1, ' + record['cells'] + ' · ' + STATES[code][1])
    for year, counts in totals.items():
        assert counts == controls[year] and sum(counts.values()) == CITIZENS[year]
    for p in points.values():
        p[5].sort()
    # 2001 publications 1–9 follow the same state order as the A1 columns.
    # This index also works before the local census files have been requested.
    data['austriaStates'] = {}
    for i, point in enumerate(points.values(), 1):
        source = f'wAT01{i}'
        assert point[0] in data['ext'][source][1]
        data['austriaStates'][source] = [point[6], [r[0] for r in point[5]]]
    assert Counter(r[0] for p in points.values() for r in p[5]) == {
        1920: 1, 1923: 2, 1934: 5, 1939: 1, 1951: 2, 1961: 2, 1971: 9, 1981: 9, 1991: 9}


def publish_states(data, root):
    """Offer the checked local records separately from the nationwide controls."""
    labels = dict(cz='Czech', de='German', hr='Croatian', hu='Hungarian', ot='Other',
                  rest='Remaining population', rm='Roma', scr='Serbo-Croatian', sk='Slovak',
                  sl='Slovene', tr='Turkish')
    labels.update(data['extraLabels'])
    state_ids = {row[0] for row in data['austriaStates'].values()}
    rows = []
    for p in data['census']:
        if p[6] not in state_ids:
            continue
        for year, _, key, total, counts, code, location in p[5]:
            publisher, _, _, url, _, note, question, _ = data['ext'][key]
            groups = {labels[k]: n for k, n in zip(counts[::2], counts[1::2])}
            assert sum(groups.values()) == total
            rows.append(dict(year=year, state=p[0], nuts2010=code, series=key, total=total,
                             question=question, scope=note, publisher=publisher, source_url=url,
                             location=location, **groups))
    columns = list(dict.fromkeys(k for row in rows for k in row))
    with (root / 'austria-states.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=columns, lineterminator='\n')
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda row: (row['year'], row['state'])))


if __name__ == '__main__':
    write_a1(Path(sys.argv[1]))
