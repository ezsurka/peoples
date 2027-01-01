"""Construct approximate Turkish census provinces from whole districts."""
from collections import defaultdict
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
import unicodedata

import shapely as geo
from shapely.geometry import shape

from .boundaries import MAP, mercator, modern_land, districts, equal_area, decode, tile
from ..turkey import NAMES, read_provinces

# Successor provinces with a single principal predecessor. Subsequent
# district changes are listed separately to restore earlier affiliations.
MERGED = {'Aksaray':'Niğde','Bayburt':'Gümüşhane','Karaman':'Konya','Kırıkkale':'Ankara',
          'Batman':'Siirt','Şırnak':'Mardin','Bartın':'Zonguldak','Ardahan':'Kars','Iğdır':'Kars',
          'Karabük':'Zonguldak','Kilis':'Gaziantep','Yalova':'İstanbul','Osmaniye':'Adana','Düzce':'Bolu'}
MIXED = {
    'Aksaray':{'Ağaçören':'Ankara','Sarıyahşi':'Ankara'},
    'Şırnak':{'Şırnak merkez':'Siirt','Güçlükonak':'Siirt','Uludere':'Hakkâri','Beytüşşebap':'Hakkâri'},
    'Batman':{'Gercüş':'Mardin','Hasankeyf':'Mardin'},
    'Karabük':{'Ovacık':'Çankırı','Eskipazar':'Çankırı'},
    'Yalova':{'Armutlu':'Bursa','Altınova':'Kocaeli'},
    'Sakarya':{'Kaynarca':'Kocaeli'},
}


def predecessor(p,d,y):
    assert y in (1950,1955,1965)
    base = MIXED.get(p,{}).get(d,MERGED.get(p,p))
    if y>=1960:
        return base
    if y==1955:
        if p=='Kırşehir':
            if d in ('Kaman','Akpınar'):return 'Ankara'
            if d in ('Çiçekdağı','Akçakent'):return 'Yozgat'
            return 'Nevşehir'
        return base
    if p=='Nevşehir':
        if d=='Ürgüp':return 'Kayseri'
        if d in ('Avanos','Hacıbektaş','Kozaklı'):return 'Kırşehir'
        return 'Niğde'
    if p=='Uşak':
        return 'Manisa' if d=='Eşme' else 'Kütahya'
    if p=='Adıyaman':return 'Malatya'
    if p=='Sakarya':return 'Kocaeli'
    return base


# Spelling changes, former names and the part of Fatih which was
# separately reported as Eminönü. No town counts enter the map a second time.
ALIASES = {
    'Mağara':'Tufanbeyli', 'Sincanlı':'Sinanpaşa', 'Doğubeyazıt':'Doğubayazıt',
    'Bozhüyük':'Bozüyük', 'İmroz':'Imbros', 'Ş.Karahisar':'Şebinkarahisar',
    'Samandağı':'Samandağ', 'Yayladağ':'Yayladağı', 'Eğridir':'Eğirdir',
    'Adalar':'Prince Islands', 'Eminönü':'Fatih', 'Eyüp':'Eyüpsultan',
    'Arapkir':'Arapgir', 'Pötürge':'Pütürge', 'Baykam':'Baykan',
    'Çemişkezek':'Çemişgezek', 'Karabük':'Merkez',
}


def comparable(name):
    return ''.join(k.lower() for k in unicodedata.normalize('NFD',name.replace('ı','i')) if k.isalpha())


def district_checks(path):
    assignments = defaultdict(set)
    rows = []
    for feature in json.loads(path.read_bytes())['features']:
        props = feature['properties']
        province,district = props.get('ADM1_NAME',''),props['shapeName']
        years = [predecessor(province,district,y) if province else '' for y in (1950,1955,1965)]
        rows.append([props['shapeID'],province,district,*years])
        if province:
            assignments[years[-1]].add(district)
    assert len(rows)==len({r[0] for r in rows})==999
    assert sum(not row[1] for row in rows)==9
    # Compare historical affiliations with the separate district gazetteer.
    # A name match verifies membership, not the precise outline in 1965.
    count = 0
    with gzip.open(MAP/'turkey1965-population.csv.gz','rt',encoding='utf-8-sig') as file:
        for record in csv.DictReader(file):
            if record['class']=='hap':
                place = record['name'].removesuffix(' ili')
                province = NAMES.get(place,place)
            if record['class']!='hp':
                continue
            name = record['name'].removesuffix(' ilçesi')
            if name=='Merkez':
                assert province in assignments
            else:
                target = ALIASES.get(name,name)
                assert any(comparable(d)==comparable(target) or comparable(d.split()[0])==comparable(target)
                           for d in assignments[province]),(name,province)
            count += 1
    assert count==637 and len(assignments)==67
    with Path(__file__).with_name('turkish-districts.csv').open('w',encoding='utf8',newline='') as stream:
        writer = csv.writer(stream,lineterminator='\n')
        writer.writerow(['shape_id','province_2021','district_2021','grid_1945_1950','grid_1955','grid_1960_1965'])
        writer.writerows(rows)



def read_geo(path):
    out=[]
    for f in json.loads(path.read_bytes())['features']:
        p=f['properties']
        if not p.get('ADM1_NAME'): continue
        out.append((p['ADM1_NAME'],p['shapeName'],mercator(shape(f['geometry']).buffer(0))))
    assert len(out)==990
    return out


def compact(grids):
    # Reuse an identifier and the exact coordinates when a province
    # kept the same territory. Changed provinces get their own outlines.
    units,editions,known = {},{},{}
    for year,layer in sorted(grids.items()):
        entries = {}
        for name,value in sorted(layer.items()):
            key = name,sha256(json.dumps(value[-1]).encode()).hexdigest()
            code = known.setdefault(key,value[5])
            entries[name] = code
            units.setdefault(code,value)
        editions[year] = entries
    return dict(units=units,editions=editions)


def build(folder,atlas):
    path = folder/'districts.geojson'
    assert sha256(path.read_bytes()).hexdigest()=='eb616c700a4fc42714188d62b71904dbe1d0fcfb16bccebc8aa37dc50c32fe2b'
    district_checks(path)
    outlines = read_geo(path)
    for province,districts_by_name in MIXED.items():
        assert districts_by_name.keys()<={d for p,d,g in outlines if p==province}
    land = modern_land(atlas,'TR')
    assert land.bounds[2]>44.8, 'The map perimeter must include eastern Türkiye'
    result = {}
    for year in (1950,1955,1965):
        grouped = defaultdict(list)
        for province,district,g in outlines:
            grouped[predecessor(province,district,year)].append(g)
        names = {name for name,_,_,_ in read_provinces(year)[1]}
        assert names==grouped.keys(),(year,names^grouped.keys())
        zones = {k:geo.union_all(v,grid_size=.0001).intersection(land) for k,v in grouped.items()}
        layer = districts(zones,land)
        tiles = {name:tile(name,2021,'TR',str(year)+'-'+str(i),g)
                 for i,(name,g) in enumerate(sorted(layer.items()),1)}
        shapes = [decode(t[-1]) for t in tiles.values()]
        union = geo.union_all(shapes)
        assert geo.coverage_is_valid(shapes)
        assert abs(sum(g.area for g in shapes)-union.area)<1e-8
        delta = equal_area(geo.set_precision(land,0).symmetric_difference(union))/equal_area(land)
        assert delta<1e-5
        print(year,len(tiles),'provinces, relative area difference',delta)
        result[str(year)] = tiles
    body = json.dumps(compact(result),ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    (MAP/'turkish-provinces.json.gz').write_bytes(gzip.compress(body,mtime=0))


if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
