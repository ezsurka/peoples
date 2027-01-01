"""One non-overlapping reporting level per republic, with independent totals."""
from collections import defaultdict
import csv

from . import soviet_tables as archive
from .countries import group_id
from .integrate import MAP, unpack

REPUBLICS = 'RU UA BY KZ KG TJ TM UZ AZ GE AM LV LT MD EE'.split()
REGIONS = {1959:166,1970:184,1979:181,1989:175}


def read_grid(year,columns,register):
    records = archive.records(year)
    header = records[0][2]
    # The 1959 "including" columns are subdivisions, not extra people.
    indices = [i for i,h in enumerate(header) if i>=2 and not h.startswith('в т.ч.')]
    assert [(int(c['index']),c['source']) for c in columns]==[(i,header[i]) for i in indices]
    countries,areas,nested = {},defaultdict(list),defaultdict(list)
    codes = iter(['SU',*REPUBLICS])
    for i,kind,fields in records:
        if kind not in ('hap','hp','db'):
            continue
        vector = tuple(int(fields[j]) if fields[j].isdecimal() else 0 for j in indices)
        assert sum(vector)==int(fields[1]),(year,i)
        if kind=='hap':
            code = next(codes)
            countries[code] = vector
        elif kind=='hp':
            row = register.pop((year,i))
            assert row['republic']==code and row['source']==fields[0]
            areas[code].append((row,vector))
            parent = i
        else:
            assert year==1959
            nested[parent].append(vector)
    assert list(countries)==['SU',*REPUBLICS]
    assert set(areas)==set(REPUBLICS[:15 if year<=1970 else 10])
    assert sum(map(len,areas.values()))==REGIONS[year]
    assert sum(map(len,nested.values()))==(27 if year==1959 else 0)

    def reconcile(total,parts,parent=None):
        actual = tuple(map(sum,zip(*parts,strict=True)))
        assert sum(total)==sum(actual)
        if year==1959:
            # Unpublished counts are rolled into Other in smaller territories.
            # Don't invent a distribution for them, or force them into named groups.
            # Row 60 identifies 33 Komi in the Jewish AO. Its parent
            # Khabarovsk Krai (57) reports an ellipsis in that column.
            extra = {col['source']:a-b for a,b,col in zip(actual,total,columns,strict=True)
                     if a>b and col['source']!='Прочие'}
            assert extra==({'Коми и коми-пермяки':33} if parent==57 else {})
        else:
            assert actual==total
    for code,rows in areas.items():
        reconcile(countries[code],[v for _,v in rows])
        for row,vector in rows:
            children = nested.pop(int(row['row']),None)
            if children:
                reconcile(vector,children,int(row['row']))
    assert not nested
    assert tuple(map(sum,zip(*(countries[c] for c in REPUBLICS))))==countries['SU']
    return countries,areas


def attach_soviet(data):
    with (MAP.parent/'geometry/soviet-regions.csv').open() as source:
        rows = list(csv.DictReader(source))
        register = {(int(r['year']),int(r['row'])):r for r in rows}
        assert len(register)==len(rows)
    columns = defaultdict(list)
    with (MAP/'soviet-columns.csv').open() as source:
        for r in csv.DictReader(source):
            columns[int(r['year'])].append(r)
    grid = unpack('soviet-territories')
    official = data['official']
    assert 'DSV' not in data['tableMapSources']
    data['tableMapSources']['DSV'] = 'Soviet regions'
    places = {}
    for year in REGIONS:
        totals,areas = read_grid(year,columns[year],register)
        keys = [group_id(c['label'],data['extraLabels']) for c in columns[year]]
        assert len(set(keys))==len(keys)
        for code in REPUBLICS:
            country, = [r for r in data['countryReturns'][code][3] if r[:2]==[year,'N']]
            assert country[3]==sum(totals[code])
            assert dict(zip(country[4][::2],country[4][1::2]))=={
                k:v for k,v in zip(keys,totals[code]) if v},(year,code)
            if code not in areas:
                continue
            series = f'w{code}{year}N'
            publisher,title,_,url = data['ext'][country[2]][:4]
            assert series not in data['ext'] and url.endswith(f'ussr-ethnic{year}.htm')
            data['ext'][series] = [publisher,title,'Region',url,'sovietRegion',
                'Census nationality for the whole reporting area. Reconstructed boundaries are approximate.'+
                (' Some smaller groups are included in Other in the regional returns.' if year==1959 else '')]
            shapes = grid['editions'].pop(series)
            assert len(shapes)==len(set(shapes.values()))==len(areas[code])
            for row,vector in areas[code]:
                name,original = row['label'],row['source']
                uid = shapes.pop(row['unit'])
                tile = grid['units'][uid]
                assert tile[0]==name and tile[3:7]==[2025,code,row['unit'],uid]
                if uid not in places:
                    assert uid not in official['tiles'] and uid not in official['links']
                    assert uid not in data['fixed']['units']
                    official['tiles'][uid] = tile
                    official['links'][uid] = {}
                    data['fixed']['units'][uid] = [uid]
                    places[uid] = [name,original if original!=name else '',title,*tile[1:3],[],uid,'']
                    data['census'].append(places[uid])
                assert series not in official['links'][uid]
                official['links'][uid][series] = [uid,'census crosswalk']
                values = [v for k,n in sorted(zip(keys,vector),key=lambda p:-p[1]) if n for v in (k,n)]
                places[uid][5].append([year,'N',series,sum(vector),values,int(row['row']),original])
    assert not register and not grid['editions'] and grid['units'].keys()==places.keys()
