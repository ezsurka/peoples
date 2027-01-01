"""Whole Czech district returns. The national figures are checks, never extra map points."""
import csv
from collections import Counter, defaultdict
from .integrate import MAP, unpack

SERVICE = 'https://services1.arcgis.com/LPm07959azIAvFRD/arcgis/rest/services/urrlab_historicky_gis_cesko/FeatureServer'
TABLE_91 = 'https://csu.gov.cz/docs/107516/e046b9bd-4037-d220-7f1f-c681f3e1a753/tab84_1.xls?version=1.0'
LAYERS = {1930:4, 1950:6, 1961:7, 1980:9, 1991:10}
# Czech Statistical Office, table 1-16. Compare like-for-like categories.
# Keep the original grouping for Czechoslovak and for the joint Slavic columns.
CONTROLS = {
    1930: (330, 10674386, dict(csl=7304588+44451, ruk=22657, nem=3149820, mad=11427,
                              pol=92689, rom=227, zid=37093, nji=11434)),
    1950: (182, 8896133, dict(ces=8343558, slo=258025, ruk=19384, nem=159938, pol=70816,
                             mad=13201, jin=19770, nez=11441)),
    1961: (76, 9571531, dict(ces=9023501, slo=275997, ruk=19549, nem=134143, pol=66540,
                            mad=15152, jin=26554, nez=10095)),
    1980: (76, 10291927, dict(ces=9733925, slo=359370, rus=5051, ukr=10271, nem=58211,
                             pol=66123, mad=19676, jin=18264, nez=21036)),
    1991: (76, 10302215, dict(ces=8363768, mor=1362313, sle=44446, slo=314877, rus=5062, ukr=8220,
                             rom=32903, nem=48556, pol=59383, mad=19932, nji=1926+18812+22017)),
}


def columns(year):
    return CONTROLS[year][2].keys()


def validate(year, rows):
    count, total, control = CONTROLS[year]
    assert len(rows) == len({row['code'] for row in rows}) == len({row['name'] for row in rows}) == count
    totals = Counter()
    for row in rows:
        assert row['year'] == year and row['code'].startswith(str(year%100)) and row['name']
        counts = {k:row[k] for k in columns(year)}
        assert all(type(v) is int and v >= 0 for v in counts.values())
        assert sum(counts.values()) == row['population'] > 0
        totals.update(counts)
    assert sum(totals.values()) == total
    difference = {k:totals[k]-v for k,v in control.items() if totals[k] != v}
    # Both the district and region layers reproduce this one-person discrepancy.
    # Preserve the published cells and disclose it in each 1961 source note.
    assert difference == (dict(nem=1, mad=-1) if year == 1961 else {}), (year, difference)


GROUPS = dict(csl='cslo', ces='cz', slo='sk', nem='de', pol='pl', mad='hu', rom='rm', zid='jw',
              ruk='czruk', rus='ru', ukr='ua', mor='mo', sle='si', nji='ou', jin='ot', nez='na')


def district_rows():
    by_year = defaultdict(list)
    with (MAP/'czechia.csv').open(encoding='utf8') as stream:
        for record in csv.DictReader(stream):
            row = {k:v if k in ('name', 'code') else int(v) for k,v in record.items() if v}
            assert row.keys() == {'year', 'code', 'name', 'population', *columns(row['year'])}
            by_year[row['year']].append(row)
    assert by_year.keys() == LAYERS.keys()
    for year, rows in by_year.items():
        validate(year, rows)
    return by_year


def district_note(year):
    if year == 1930:
        return ('People present. The census combined Czech and Slovak as Czechoslovak. '
                'Russian and Ukrainian are also grouped. The Hlučín district lies outside the atlas selection.')
    if year == 1950:
        return ('People present. The census groups Ukrainian and Russian together. '
                'The Hlučín district lies outside the atlas selection.')
    note = ('Resident population of each whole district, including land outside the visible frame. '
            'Historic Tiles use 1991 districts for comparison.')
    if year == 1961:
        note += (' The district and regional tables agree. Their sum differs from the national summary '
                 'by one more German and one fewer Hungarian.')
    return note


def unit_id(code):
    # The 1961, 1980 and 1991 references share KOD_91. The earlier grids
    # are independent. Identical suffixes there do not imply continuity.
    return 'DCZ' + (code if code[:2] in ('30','50') else '_'+code[2:])


def attach_districts(data):
    from collections_atlas import delta_encode

    layers = district_rows()
    tiles = unpack('czechia')
    official = data['official']
    fixed = data['fixed']['units']
    data['tableMapSources']['DCZ'] = 'Charles University · URRlab'
    data['extraLabels']['czruk'] = 'Russian and Ukrainian'
    points = {}
    for year in sorted(layers, reverse=True):
        series = f'wCZ{year}N'
        assert series not in data['ext']
        unit = 'Judicial district' if year == 1930 else 'District'
        data['ext'][series] = ['Charles University · URRlab', 'Czechia', unit, f'{SERVICE}/{LAYERS[year]}',
                               'czechDistrict', district_note(year)]
        data['refinements']['calendars']['CZ'][str(year)] = len(layers[year])
        for row in layers[year]:
            code, name = row['code'], row['name']
            uid = unit_id(code)
            tile = tiles.pop(code)
            assert tile[0] == name and tile[3:6] == [year, 'CZ', code]
            if year in (1961, 1980):
                p = points[uid]
                assert p[0] == name or (p[0],name) == ('Zlín','Gottwaldov')
                if p[0] != name:
                    p[1] = name
                # Unlike base outlines, vintages are packed before the final
                # build step. Both web and standalone use the same deltas.
                delta_encode({uid:tile})
                official['vintages'].setdefault(uid, []).append([year, code, tile[-1]])
            else:
                assert uid not in official['tiles'] and uid not in fixed and uid not in points
                tile[6] = uid
                official['tiles'][uid] = tile
                official['links'][uid] = {}
                fixed[uid] = [uid]
                p = points[uid] = [name, '', 'Czechia', *tile[1:3], [], uid, '']
            groups = [(GROUPS[k], row[k]) for k in columns(year) if row[k]]
            counts = [v for pair in sorted(groups, key=lambda a:-a[1]) for v in pair]
            assert len(set(counts[::2])) == len(groups)
            p[5].append([year, 'N', series, row['population'], counts, int(code), name])
            official['links'][uid][series] = [uid, 'district']
    assert not tiles and not points.keys() & {p[6] for p in data['census']}
    for p in points.values():
        p[5].sort()
    data['census'].extend(points.values())


def verify_districts(measured, scoped):
    """Match every visible district, denominator and vintage to the selected census."""
    expected = {}
    years = district_rows()
    for width in (1, 10, 20):
        latest = {t-t%width:t for t in sorted(years)}
        for start, year in latest.items():
            for style in ('pie','area','historic'):
                vintage = 1991 if style == 'historic' and year >= 1961 else year
                rows = expected[width, start, style] = []
                for row in years[year]:
                    if scoped and row['code'] in ('30312','50312'):
                        assert row['name'] == 'Hlučín'
                        continue
                    uid = unit_id(row['code'])
                    rows.append([year, int(row['code']), row['population'], uid, uid,
                                 None if style == 'pie' else vintage])
    for width, start, style, values in measured:
        key = width, start, style
        if style == 'pie':
            for value in values:
                value[-1] = None  # Symbols can carry the underlying outline.
        wanted = expected.pop(key)
        if sorted(wanted) != sorted(values):
            diff = set(map(tuple, values)) ^ set(map(tuple, wanted))
            raise ValueError(f'Czech district mismatch {key}: {len(values)}/{len(wanted)} {sorted(diff)[:3]}')
    if expected:
        raise ValueError('Missing Czech district views: '+str(list(expected)))
