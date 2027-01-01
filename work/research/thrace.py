"""Read the entire Turkish census table. Only mainland East Thrace enters the atlas."""
from collections import Counter, defaultdict
import csv

from .countries import group_id
from .integrate import MAP, unpack

SERIES = 'wTR1927L'
TABLE = 'https://pop-stat.mashke.org/turkey-lang1927.htm'
COLUMNS = ('Turkish', 'Kurdish', 'Arabic', 'Greek', 'Circassian', 'Judeo-Spanish', 'Armenian',
           'Albanian', 'Bulgarian', 'Tatar', 'French', 'Italian', 'English', 'Persian',
           'Other and unknown', 'Not distributed')
# Province in 1927, label for the whole mapped group and covered population.
PROVINCES = {
    'TR100': ('İstanbul', 'İstanbul (European side)', 623186),
    'TR211': ('Tekirdağ', 'Tekirdağ', 131446),
    'TR212': ('Edirne', 'Edirne', 150840),
    'TR213': ('Kırklareli', 'Kırklareli', 108989),
    'TR222': ('Çanakkale', 'Gallipoli Peninsula', 19489),
}
# Kaza name, resident count and GeoNames ID of the seat. The printed
# European section includes Asian districts and omits the Gallipoli ones.
SEATS = {
    'TR100': {'İstanbul': (245982,745044), 'Bakırköy': (23732,751214),
              'Beyoğlu': (302887,750640), 'Çatalca': (50585,749644)},
    'TR211': {'Tekirdağ': (33747,738927), 'Çorlu': (19466,748893), 'Hayrabolu': (21334,745697),
              'Malkara': (26095,741771), 'Saray': (18790,740205), 'Şarköy': (12014,740000)},
    'TR212': {'Edirne': (68279,747712), 'Kavaklı': (12395,743817),
              'Keşan': (36101,743439), 'Uzunköprü': (34065,738251)},
    'TR213': {'Kırklareli': (47402,743166), 'Babaeski': (20785,751371), 'Demirköy': (3399,748399),
              'Lüleburgaz': (21773,741855), 'Vize': (15630,738154)},
    'TR222': {'Eceabat': (5857,747728), 'Gelibolu': (13632,746983)},
}
CONTROL = (822445,1757,2921,78881,86,44451,37578,6887,10801,444,5455,4611,1097,954,15582,0)


def census():
    """Check all levels, including the two city-only districts, before selecting any row."""
    records = {}
    children = defaultdict(list)
    districts = {}
    with (MAP/'turkey1927.csv').open(encoding='utf8') as stream:
        for r in csv.DictReader(stream):
            line = int(r['line'])
            level = r['level']
            counts = tuple(int(r[k]) for k in COLUMNS)
            assert line not in records and min(counts) >= 0 and sum(counts) == int(r['population'])
            records[line] = (level, counts)
            if level == 'country':
                assert len(records) == 1 and not r['parent'] and r['name'] == 'Türkiye'
                national = line
                continue
            parent = int(r['parent'])
            assert records[parent][0] == {'province':'country','district':'province',
                                           'urban':'district','rural':'district'}[level]
            children[parent].append(line)
            if level == 'province':
                province = r['name']
                province_line = line
            if level == 'district':
                key = province, r['name']
                assert parent == province_line and key not in districts
                districts[key] = line, counts
    assert Counter(level for level,_ in records.values()) == {
        'country':1, 'province':63, 'district':391, 'urban':69, 'rural':67}
    for line, (level, counts) in records.items():
        subset = children.get(line, [])
        if level in ('country', 'province') or subset:
            if level == 'district':
                assert [records[i][0] for i in subset] in (['urban'], ['urban','rural'])
            assert subset and tuple(map(sum, zip(*(records[i][1] for i in subset)))) == counts, line
    return records[national][1], districts


def district_rows():
    national, districts = census()
    seats = unpack('thrace1927')['seats']
    selected = []
    for code, (province, _, population) in PROVINCES.items():
        total = 0
        for name,(expected,seat) in SEATS[code].items():
            line, counts = districts[province, name]
            assert sum(counts) == expected
            total += expected
            selected.append((code, name, line, counts, seats.pop(str(seat))))
        assert total == population
    assert not seats and len(selected) == 21
    assert tuple(map(sum, zip(*(r[3] for r in selected)))) == CONTROL and sum(CONTROL) == 1033950
    return national, selected


def attach_thrace(data):
    national, rows = district_rows()
    keys = [group_id(name, data['extraLabels']) for name in COLUMNS]
    control, = [r for r in data['countryReturns']['TR'][3] if r[:2] == [1927,'L']]
    assert len(set(keys)) == len(keys) and control[3] == sum(national) == 13648270
    assert dict(zip(control[4][::2], control[4][1::2])) == dict(zip(keys, national))
    assert SERIES not in data['ext']
    data['ext'][SERIES] = ['Population Statistics', 'Türkiye', 'District', TABLE, 'district',
        'Each pie represents a whole 1927 district at its seat. Both tile views group the 21 mainland '
        'districts of East Thrace into five areas on approximate 2010 provincial outlines.']
    official = data['official']
    tiles = unpack('thrace1927')['tiles']
    assert tiles.keys() == PROVINCES.keys()
    for code, tile in tiles.items():
        uid = 'D'+code
        assert tile[0] == PROVINCES[code][1] and tile[3:6] == [2010,'TR',code]
        assert uid not in official['tiles'] and uid not in data['fixed']['units']
        official['tiles'][uid] = tile
        data['fixed']['units'][uid] = [uid]
    for code, name, line, counts, point in rows:
        pid = 'TR27_'+str(line)
        assert pid not in official['links']
        official['links'][pid] = {SERIES:['D'+code,'census crosswalk']}
        values = [v for k,n in sorted(zip(keys,counts), key=lambda pair:-pair[1]) if n for v in (k,n)]
        row = [1927, 'L', SERIES, sum(counts), values, line, name]
        data['census'].append([name, '', 'Türkiye', *point, [row], pid, ''])
