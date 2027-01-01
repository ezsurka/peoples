"""Preserve all published provincial and subordinate returns for six Turkish censuses."""
import csv
from collections import defaultdict
import gzip
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys

from ..read_tables import html_table
from ..integrate import MAP
from ..turkey import NAMES

CONTROLS = {
    1935:(57,16157450), 1945:(63,18790174), 1950:(63,20947188),
    1955:(66,24064763), 1960:(67,27754820), 1965:(67,31391421)
}


def read_country():
    with Path('research/countries/returns.csv').open(encoding='utf-8-sig') as file:
        return {int(r[1]):json.loads(r[-1]) for r in csv.reader(file) if r[0]=='TR' and r[2]=='L'}


def parse(year,raw,control):
    records = list(html_table(raw))
    size = len(records[2][2])
    english = records[1][2]
    assert english[1]=='Total'
    province_class = 'd' if year in (1955,1960) else 'db'
    fields = [i for i in range(2,size) if english[i]]
    labels = [english[i] for i in fields]
    numbers,parents,names = {},defaultdict(list),{}
    output = []
    for i,k,r in records:
        assert len(r) in (size,size+1)
        if k=='h':
            parent,level = '','header'
        else:
            assert r[1].isdecimal()
            assert all(x=='-' or x.isdecimal() for x in (r[j] for j in fields))
            assert all(not r[j] for j in range(2,size) if j not in fields)
            counts = tuple(int(r[j]) if r[j]!='-' else 0 for j in fields)
            assert sum(counts)==int(r[1])
            numbers[i] = counts
            if k=='hap':
                assert i==3 and r[0]=='Türkiye'
                parent,level = '','country'
            elif k=='hp':
                parent,level = 3,'national breakdown'
            elif k==province_class:
                province = i
                parent,level = 3,'province'
                names[i] = r[0]
            elif year==1965 and k=='dai':
                parent,level = division,'town detail'
            else:
                parent,level = province,'subdivision'
                division = i
            if parent:
                parents[parent,level].append(i)
        output.append([i,k,level,parent,*r])
    for (parent,level),ids in parents.items():
        assert tuple(map(sum,zip(*(numbers[i] for i in ids))))==numbers[parent],(year,parent)
    n,pop = CONTROLS[year]
    assert sum(numbers[3])==pop and len(names)==len(set(names.values()))==n
    assert {k:v for k,v in zip(labels,numbers[3]) if v}==control
    width=max(map(len,output))
    data=StringIO()
    writer=csv.writer(data,lineterminator='\n')
    writer.writerow(['row','source_class','level','parent','name','population',*(f'c{i:02}'for i in range(1,size-1)),*(['places'] if width==size+5 else [])])
    writer.writerows(r+['']*(width-len(r)) for r in output)
    return data.getvalue().encode('utf-8-sig'),len(records),len(numbers),len(fields)


def population(folder):
    # The 1965 gazetteer supplies an independent population check. It
    # never contributes an additional count to the language distribution.
    raw = folder/'turkey-census1965.htm'
    assert sha256(raw.read_bytes()).hexdigest()=='9be0b570673e13091f063b9880f7eba6b348de128f7703b11be57fd02ed22dae'
    records = list(html_table(raw))
    assert len(records)==38548
    output = StringIO()
    writer = csv.writer(output,lineterminator='\n')
    writer.writerow(['row','class','parent','name','population'])
    rows,children,provinces = {},defaultdict(list),{}
    for i,k,(name,count) in records:
        if k=='h':
            writer.writerow([i,k,'',name,count])
            continue
        rows[i] = int(count)
        if i==2:
            parent = ''
        elif k=='hap':
            parent,province = 2,i
            place = name.removesuffix(' ili')
            provinces[NAMES.get(place,place)] = rows[i]
        elif k=='hp':
            parent,district = province,i
        elif k=='da':
            parent,town = district,i
        elif k=='di':
            parent = town
        elif k=='db':
            parent,commune = district,i
        else:
            assert k=='d'
            parent = commune
        if parent:
            children[parent].append(i)
        writer.writerow([i,k,parent,name,count])
    assert len(provinces)==67 and rows[2]==31391421
    assert sum(k=='hp' for _,k,_ in records)==637
    for parent,ids in children.items():
        assert sum(rows[j] for j in ids)==rows[parent],parent
    with gzip.open(MAP/'turkey1965.csv.gz','rt',encoding='utf-8-sig')as source:
        totals = {NAMES.get(r['name'],r['name']):int(r['population']) for r in csv.DictReader(source)
                  if r['level']=='province'}
    assert totals==provinces,totals.items()^provinces.items()
    (MAP/'turkey1965-population.csv.gz').write_bytes(gzip.compress(output.getvalue().encode('utf-8-sig'),mtime=0))


def collect(folder,target):
    index=[['year','source','file','rows','statistics','provinces','population','categories','input_sha256','output_sha256']]
    controls=read_country()
    for year,(n,pop) in CONTROLS.items():
        raw=folder/f'turkey-lang{year}.htm'
        result,rows,statistics,ncolumns=parse(year,raw,controls[year])
        output=target/f'turkey{year}.csv.gz'
        output.write_bytes(gzip.compress(result,mtime=0))
        index.append([year,'https://pop-stat.mashke.org/'+raw.name,output.name,rows,statistics,n,pop,ncolumns,
                      sha256(raw.read_bytes()).hexdigest(),sha256(result).hexdigest()])
        print(year, n,pop,statistics,ncolumns)
    with (target/'turkey.csv').open('w',encoding='utf8',newline='')as f:
        csv.writer(f,lineterminator='\n').writerows(index)


if __name__=='__main__':
    collect(Path(sys.argv[1]),MAP)
    population(Path(sys.argv[1]))
