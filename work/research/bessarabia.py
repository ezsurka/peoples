"""The nine historical counties, including their territory in present-day Ukraine."""
import csv

from .countries import group_id
from .integrate import MAP, unpack

SERIES = 'wMD1930N'
SOURCE = 'https://lambda.ios-regensburg.de/dataset/ethnodoc-md-1930-1'
GROUPS = ('Romanian','Hungarian','German','Russian','Ruthenian or Ukrainian',
          'Serbian, Croatian or Slovene','Bulgarian','Czech or Slovak','Polish','Hutsul',
          'Jewish','Greek','Albanian','Armenian','Turkish','Tatar','Gagauz','Roma','Other','Undeclared')
# Worksheet rows. The Romanian census groups all nine under Bessarabia.
COUNTIES = {
    13: ('Bălți',386721), 15: ('Cahul',196693), 17: ('Cetatea Albă',341176),
    19: ('Hotin',392430), 21: ('Ismail',225509), 23: ('Lăpușna',419621),
    25: ('Orhei',279292), 27: ('Soroca',316368), 29: ('Tighina',306592),
}


def counties():
    with (MAP/'bessarabia1930.csv').open(encoding='utf8') as stream:
        table = list(csv.DictReader(stream))
    assert [(int(r['row']),r['county'],int(r['population'])) for r in table] == [
        (10,'Bessarabia',2864402), *((i,*v) for i,v in COUNTIES.items())]
    counts = [tuple(int(r[key]) for key in GROUPS) for r in table]
    assert all(min(row)>=0 and sum(row)==int(r['population']) for r,row in zip(table,counts))
    assert tuple(map(sum,zip(*counts[1:]))) == counts[0]
    return counts[0], dict(zip(COUNTIES,counts[1:],strict=True))


def attach_bessarabia(data):
    total, rows = counties()
    keys = [group_id(name,data['extraLabels']) for name in GROUPS]
    control, = [r for r in data['countryReturns']['MD'][3] if r[:2]==[1930,'N']]
    assert len(set(keys))==len(GROUPS) and control[3]==sum(total)
    assert dict(zip(keys,total)) == dict(zip(control[4][::2],control[4][1::2]))
    assert SERIES not in data['ext'] and 'D30' not in data['tableMapSources']
    data['tableMapSources']['D30'] = 'Andrei Nacu'
    data['ext'][SERIES] = ['IOS · Ethnodoc', 'Bessarabia', 'County', SOURCE, 'county',
        'Each count covers an entire 1930 county, including land now in Ukraine. '
        'The outlines show Bessarabia west of the Dniester. They differ from modern Moldova.']
    official = data['official']
    layer = unpack('bessarabia1930')
    assert len(layer)==len(rows)
    for i,counts in rows.items():
        name,population = COUNTIES[i]
        uid = f'D30MD{i}'
        tile = layer[str(i)]
        assert tile[0]==name and tile[3:6]==[1930,'MD',str(i)]
        assert uid not in official['tiles'] and uid not in data['fixed']['units'] and uid not in official['links']
        tile[6] = uid
        official['tiles'][uid] = tile
        official['links'][uid] = {SERIES:[uid,'census crosswalk']}
        data['fixed']['units'][uid] = [uid]
        values = [v for k,n in sorted(zip(keys,counts),key=lambda pair:-pair[1]) if n for v in (k,n)]
        row = [1930,'N',SERIES,population,values,i,name]
        data['census'].append([name,'','Bessarabia',*tile[1:3],[row],uid,''])
