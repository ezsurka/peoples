"""Preserve and check the Balta edition, separate from the USSR regional table."""
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
from io import StringIO
from pathlib import Path
import sys

from .read_tables import html_table

SOURCE = 'https://pop-stat.mashke.org/ussr-historic-partial/ussr1926-ethnic-loc-moldavskaja.htm'
DIGEST = 'fd4dc8170bad169bb8050b5646962171d8012e1c0377ae47b50468bc9f04cdeb'
OUTPUT = Path(__file__).parent/'extent/candidates/moldavia1926.csv.gz'
LEVELS = dict(h='header',hap='republic',hp='district',db='council',d='local',da='local',dai='part')
# These returns publish one vector of nationality counts across consecutive places.
SHARED = {183:(183,184),862:(862,863),864:(864,865,866,867)}
# These parts already contribute to the two published suburban totals.
PARTS = {11:(13,16,18,20),1022:(1024,1025,1027)}
COLUMNS = 'row,level,parent,group_row,source_class,place,type,population,Ukrainian,Moldovan,Jewish,Russian,German,Bulgarian,Polish,Other'.split(',')


def checked(table):
    assert len(table)==1097
    assert Counter(k for _,k,_ in table)==dict(h=11,hap=1,hp=12,db=218,d=841,da=7,dai=7)
    shared = {i:head for head,places in SHARED.items() for i in places}
    parts = {i:head for head,places in PARTS.items() for i in places}
    numbers = {}
    children = defaultdict(list)
    result = []
    for expected,(i,k,r) in enumerate(table,1):
        assert i==expected and len(r)==11
        parent = ''
        if k!='h':
            if k=='hap':
                republic = i
            elif k=='hp':
                parent,district = republic,i
            elif k=='db':
                parent,council = district,i
            elif k=='dai':
                parent = parts[i]
            else:
                parent = council
            if parent:
                children[parent].append(i)
            assert all(x=='-' or x.isdecimal() for x in r[2:] if x)
            if k=='dai' or shared.get(i,i)!=i:
                assert r[3:]==['']*8
            else:
                assert all(r[2:])
            numbers[i] = tuple(int(x) if x.isdecimal() else 0 for x in r[2:])
            if i not in shared and k!='dai':
                assert numbers[i][0]==sum(numbers[i][1:]),i
        result.append([str(i),LEVELS[k],str(parent),str(shared.get(i,'')),k,*r])
    assert numbers[2]==(572339,276600,174588,48750,47301,10717,6223,4955,3205)
    for i,ids in SHARED.items():
        assert sum(numbers[j][0] for j in ids)==sum(numbers[i][1:])
    for parent,ids in children.items():
        if parent in PARTS:
            assert sum(numbers[j][0] for j in ids)==numbers[parent][0]
        else:
            assert tuple(map(sum,zip(*(numbers[j] for j in ids))))==numbers[parent],parent
    return result


def verify():
    with gzip.open(OUTPUT,'rt',encoding='utf-8-sig',newline='') as stream:
        reader = csv.reader(stream)
        assert next(reader)==COLUMNS
        records = list(reader)
    assert records==checked([(int(r[0]),r[4],r[5:]) for r in records])
    print('Moldavian ASSR 1926 checked 848 local rows, 218 councils, 12 districts, 572339 people')


if __name__=='__main__':
    if len(sys.argv)>1:
        raw = Path(sys.argv[1])
        assert sha256(raw.read_bytes()).hexdigest()==DIGEST
        output = StringIO()
        writer = csv.writer(output,lineterminator='\n')
        writer.writerow(COLUMNS)
        writer.writerows(checked(list(html_table(raw))))
        OUTPUT.write_bytes(gzip.compress(output.getvalue().encode('utf-8-sig'),mtime=0))
    verify()
