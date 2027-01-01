"""National and provincial language controls, including country and town subtotals."""
from collections import defaultdict
import csv
import gzip
from hashlib import sha256
from io import StringIO

from .countries import group_id
from .integrate import MAP, unpack

NAMES={'Seyhan':'Adana','Çoruh':'Artvin','İçel':'Mersin','Afyon Karahisar':'Afyonkarahisar',
       'Maraş':'Kahramanmaraş','Diyarbekir':'Diyarbakır','İsparta':'Isparta','Elâziğ':'Elazığ',
       'Hakkari':'Hakkâri','Hakâri':'Hakkâri','Urfa':'Şanlıurfa','Sıvas':'Sivas','Elâziz':'Elazığ','Gümüşane':'Gümüşhane'}


# The 1935 figures are retained independently until the earlier frontier
# with the Sanjak of Alexandretta and the eastern districts are verified.
GRIDS = {1945:1950,1950:1950,1955:1955,1960:1965,1965:1965}


def index():
    with (MAP/'turkey.csv').open(encoding='utf8') as file:
        entries = {int(r['year']):r for r in csv.DictReader(file)}
    assert list(entries)==[1935,*GRIDS]
    return entries


def read_provinces(year):
    info = index()[year]
    content = gzip.decompress((MAP/info['file']).read_bytes())
    assert sha256(content).hexdigest()==info['output_sha256']
    source = list(csv.DictReader(StringIO(content.decode('utf-8-sig'))))
    assert len(source)==int(info['rows'])
    cols = {k:v for k,v in source[1].items() if k.startswith('c') and v}
    assert len(cols)==len(set(cols.values()))==int(info['categories'])
    rows,children,provinces = {},defaultdict(list),[]
    for i,r in enumerate(source,1):
        assert int(r['row'])==i
        level = r['level']
        if level=='header':
            continue
        vector = tuple(0 if r[k]=='-' else int(r[k]) for k in cols)
        assert min(vector)>=0 and sum(vector)==int(r['population'])
        rows[i] = vector
        if level=='country':
            assert i==3 and int(r['population'])==int(info['population'])
            continue
        parent = int(r['parent'])
        assert parent in rows
        children[parent,level].append(i)
        if level=='province':
            name = r['name']
            assert parent==3
            provinces.append((NAMES.get(name,name),name,i,vector))
    assert len(rows)==int(info['statistics'])
    assert len(provinces)==len({r[0] for r in provinces})==int(info['provinces'])
    for (parent,level),ids in children.items():
        assert tuple(map(sum,zip(*(rows[i] for i in ids))))==rows[parent],(year,parent,level)
    return dict(zip(cols.values(),rows[3])),provinces


def attach_provinces(data):
    official = data['official']
    layer = unpack('turkish-provinces')
    by_grid = layer['editions']
    assert set(by_grid)==set(map(str,GRIDS.values()))
    assert 'DTP' not in data['tableMapSources']
    data['tableMapSources']['DTP'] = 'Türkiye districts'
    entries = index()
    places = {}
    for year,info in entries.items():
        total,rows = read_provinces(year)
        keys = [group_id(name,data['extraLabels']) for name in total]
        country, = [r for r in data['countryReturns']['TR'][3] if r[:2]==[year,'L']]
        assert len(set(keys))==len(keys) and country[3]==sum(total.values())
        assert dict(zip(keys,total.values()))==dict(zip(country[4][::2],country[4][1::2]))
        if year not in GRIDS:
            continue
        series = f'wTR{year}L'
        assert series not in data['ext']
        data['ext'][series] = ['Population Statistics','Türkiye','Province',info['source'],'province',
            'Each count covers an entire census province. Approximate outlines group 2021 districts '
            'using historical assignments. The census includes towns and rural residents.']
        shapes = by_grid[str(GRIDS[year])]
        assert shapes.keys()=={name for name,_,_,_ in rows}
        for name,original,ordinal,counts in rows:
            tile = layer['units'][shapes[name]]
            assert tile[0]==name and tile[3:5]==[2021,'TR']
            uid = 'DTP'+tile[5]
            if uid not in places:
                assert uid not in official['tiles']
                assert uid not in data['fixed']['units'] and uid not in official['links']
                tile[6] = uid
                official['tiles'][uid] = tile
                official['links'][uid] = {}
                data['fixed']['units'][uid] = [uid]
            assert official['tiles'][uid]==tile and series not in official['links'][uid]
            official['links'][uid][series] = [uid,'census crosswalk']
            values = [v for k,n in sorted(zip(keys,counts),key=lambda p:-p[1]) if n for v in (k,n)]
            row = [year,'L',series,sum(counts),values,ordinal,original]
            if uid not in places:
                places[uid] = [name,original if original!=name else '','Türkiye',*tile[1:3],[],uid,'']
                data['census'].append(places[uid])
            places[uid][5].append(row)
