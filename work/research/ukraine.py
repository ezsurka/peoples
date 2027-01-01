"""Reconcile the Datatowel edition separately from the Sebők locality series."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

from .integrate import MAP

SERIES = 'wUA01'
SOURCE = 'https://datatowel.in.ua/wp-content/pages/metro-ranges/lsetls.js'
CONTROL = dict(year=2001, place='Ukraine', question='Mother tongue', rows=29781, control=48225017)
SUPPLEMENT = MAP/'ukraine2001.csv'


def existing(data):
    return {r[5]:(p,r) for p in data['census'] for r in p[5] if r[2]==SERIES}


def generate(path):
    import shapely as geo
    from .geometry.boundaries import decode, project
    raw = path.read_bytes()
    assert sha256(raw).hexdigest()=='38d39bd9935db0f3d4307284e4794303dec8371850ed8a4c90b01c64694ac2c6'
    source = json.loads(raw[raw.index(b'['):])
    assert len(source)==29793 and sum(row[7] for row in source)==48240638
    from collections_atlas import supplements
    data = {p.stem:json.loads(p.read_bytes()) for p in Path('built').glob('*.json')
            if p.stem not in ('land','roCodes','chapters','borders','heg','west')}
    supplements(data)
    previous = existing(data)
    assert len(previous)==29186
    tiles = data['official']['tiles']
    keys = [k for k,t in tiles.items() if t[4]=='UA']
    tree = geo.STRtree([decode(tiles[k][-1]) for k in keys])
    with SUPPLEMENT.open('w',encoding='utf8',newline='') as stream:
        writer = csv.writer(stream,lineterminator='\n')
        writer.writerow(['line','lat','lon','name','zoom','type','district','region','population',
                         'ukrainian','russian','other','unit'])
        for line,row in enumerate(source,2):
            y,x,name,_,kind,district,region,n,u,r,o = row
            if line in previous:
                record = previous.pop(line)[1]
                counts = dict(zip(record[4][::2],record[4][1::2]))
                assert n==record[3] and [counts.get(k,0) for k in ('ua','ru','ot','su')]==[u,r,o,n-u-r-o]
                continue
            uid = ''
            if n>0 and u+r+o<=n:
                i, = tree.query(geo.Point(project(x,y)),predicate='within')
                uid = keys[i]
            writer.writerow([line,*row,uid])
        assert not previous


def attach_ukraine(data):
    geo = data['official']
    original = existing(data)
    lines = set(original)
    omitted = []
    with SUPPLEMENT.open(encoding='utf8') as stream:
        for row in csv.DictReader(stream):
            line = int(row['line'])
            assert line not in lines
            lines.add(line)
            n,u,r,o = (int(row[k]) for k in ('population','ukrainian','russian','other'))
            if u+r+o>n:
                assert not row['unit']
                omitted.append(n)
                continue
            uid = row['unit']
            assert geo['tiles'][uid][4]=='UA' and row['region']=='Закарпатська обл.'
            pid = 'ZUA01_'+str(line)
            assert pid not in geo['links']
            geo['links'][pid] = {SERIES:[uid,'inside']}
            pairs = sorted(zip(('ua','ru','ot','su'),(u,r,o,n-u-r-o)),key=lambda pair:-pair[1])
            counts = [v for k,value in pairs if value for v in (k,value)]
            text = row['type']+' '+row['name']+' · '+row['district']+' · '+row['region']
            # Only the isolated table uses these rows. The default map already
            # has the more detailed Transcarpathian edition in this territory.
            record = [2001,'L',SERIES,n,counts,line,text,'separate']
            data['census'].append([row['name'],'',row['region'],float(row['lon']),float(row['lat']),[record],pid,''])
    records = existing(data)
    assert lines==set(range(2,29795)) and len(omitted)==12 and sum(omitted)==15621
    assert len(records)==CONTROL['rows'] and sum(r[3] for p,r in records.values())==CONTROL['control']
    units = {geo['links'][p[6]][SERIES][0] for p,r in records.values()}
    parents = data['common']['parents']
    roots = {data['fixed']['owners'].get(uid,uid) for uid in units}
    data['additions'][SERIES] = dict(year=2001, question=CONTROL['question'], rows=len(records),
        population=CONTROL['control'], tiles=len(units), historic=len({parents.get(k,k) for k in roots}),
        note='Datatowel lists 29,793 settlements. This table includes all 29,781 balanced returns, including Transcarpathia. In 12 rows the language counts exceed the population. The automatic map uses the more detailed Sebők series where the two overlap.')


if __name__=='__main__':
    generate(Path(sys.argv[1]))
