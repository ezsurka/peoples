"""One 1956 district roster for the tile maps. Keep town returns separate."""
from collections import Counter
import csv
from .integrate import MAP, unpack

SERIES = 'wBG1956N'
CITY = '+BG1956N'
TABLE = 'https://pop-stat.mashke.org/bulgaria-ethnic1956reg.htm'
COLUMNS = 'bg mk ru cz sr osl tr rm am gr jw ta ro karak al de hu kutso onsl'.split()
# NSI, Statistical Yearbook 1958, table 5. Name in the census, name and
# feature ID on the 1951–59 map, display name and independent population.
DISTRICTS = {
    2: ('Благоевград', 'Благоевградски', 'Blagoevgrad', 281015),
    6: ('Бургас', 'Бургаски', 'Burgas', 438873),
    11: ('Варна', 'Сталински', 'Varna', 550109),
    13: ('Враца', 'Врачански', 'Vratsa', 758972),
    9: ('Коларовград', 'Коларовградски', 'Kolarovgrad', 394058),
    10: ('Плевен', 'Плевенски', 'Pleven', 604717),
    3: ('Пловдив', 'Пловдивски', 'Plovdiv', 925753),
    12: ('Русе', 'Русенски', 'Ruse', 568969),
    5: ('София (градски)', 'София-град', 'Sofia City', 725838),
    7: ('София (селски)', 'Софийски', 'Sofia District', 681719),
    4: ('Стара Загора', 'Старозагорски', 'Stara Zagora', 638283),
    8: ('Търново', 'Търновски', 'Tarnovo', 455762),
    1: ('Хасково', 'Хасковски', 'Haskovo', 589641),
}
TOTALS = dict(zip(COLUMNS, (6506541,187789,10551,1199,484,1100,656025,197865,21954,7437,
                            6027,5993,3749,2085,1105,747,671,487,1900), strict=True))


def district_rows():
    totals = Counter()
    with (MAP/'bulgaria1956.csv').open(encoding='utf8') as stream:
        for i, (fid, row) in enumerate(zip(DISTRICTS, csv.DictReader(stream), strict=True)):
            local, _, name, population = DISTRICTS[fid]
            assert int(row['fid']) == fid and row['district'] == local and int(row['population']) == population
            assert int(row['row']) == 6 + 3*i
            counts = {key:int(row[key]) for key in COLUMNS}
            assert min(counts.values()) >= 0 and sum(counts.values()) == population
            totals.update(counts)
            yield fid, local, name, population, counts, int(row['row'])
    assert totals == TOTALS and sum(totals.values()) == 7613709


def city_rows(data):
    # The town of Elhovo (line 47 under Burgas) is a namesake of a
    # village near Stara Zagora. Use the same town as the 2011 register.
    points = {p[6]:p for p in data['census'] if p[6].startswith('BG')}
    village = points.pop('BG731669')
    town = points['BG731670']
    row, = village[5]
    assert row[:4] == [1956, 'N', CITY, 10325] and row[5] == 47
    assert town[0] == 'Elhovo' and town[5][0][:4] == [2011, 'N', '+BG2011N', 10552]
    assert data['official']['links'][town[6]]['+BG2011N'][0] == 'UBG11_27382'
    data['census'].remove(village)
    data['official']['links'].pop(village[6])
    town[5].insert(0, row)
    cities = [(p,r) for p in points.values() for r in p[5] if r[2] == CITY]
    assert len(cities) == 44 and sum(r[3] for _,r in cities) == 1108186
    return cities


def attach_bulgaria(data):
    official = data['official']
    fixed = data['fixed']['units']
    tiles = unpack('bulgaria1956')
    rows = list(district_rows())
    national, = [r for r in data['countryReturns']['BG'][3] if r[:2] == [1956, 'N']]
    control = {k:TOTALS[k] for k in ('bg', 'tr', 'rm')}
    control['ot'] = sum(TOTALS.values()) - sum(control.values())
    assert national[3] == sum(control.values()) and dict(zip(national[4][::2], national[4][1::2])) == control
    assert SERIES not in data['ext'] and 'D56' not in data['tableMapSources']
    data['tableMapSources']['D56'] = 'BG AU 1951–1959'
    data['extraLabels'].update(karak='Karakachan', kutso='Kutsovlach')
    data['ext'][SERIES] = ['Population Statistics', 'Bulgaria', 'District', TABLE, 'municipal',
                         'Each district includes towns and villages. Sofia City and Sofia District are separate. '
                         'The 1951–1959 outlines approximate the census boundaries.']
    units = {}
    for fid, local, name, population, counts, address in rows:
        uid = units[fid] = f'D56BG{fid:02}'
        tile = tiles.pop(str(fid))
        assert tile[0] == name and tile[3:6] == [1956, 'BG', str(fid)]
        assert uid not in fixed and uid not in official['tiles'] and uid not in official['links']
        tile[6] = uid
        official['tiles'][uid] = tile
        official['links'][uid] = {SERIES:[uid,'district']}
        fixed[uid] = [uid]
        data['municipal'][uid] = uid
        values = [v for k,n in sorted(counts.items(), key=lambda pair:-pair[1]) if n for v in (k,n)]
        row = [1956, 'N', SERIES, population, values, address, local]
        data['census'].append([name, local, 'Bulgaria', *tile[1:3], [row], uid, ''])
    assert not tiles
    # A pie selection can move to its full district. Its town count
    # never contributes to the district total.
    with (MAP/'bulgaria1956-cities.csv').open(encoding='utf8') as stream:
        parents = {int(row['line']):row for row in csv.DictReader(stream)}
    for p,r in city_rows(data):
        ref = parents.pop(r[5])
        assert ref['place'] == p[6] and int(ref['population']) == r[3]
        official['links'][p[6]][CITY] = [units[int(ref['fid'])], 'district']
    assert not parents
