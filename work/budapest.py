"""Budapest and the municipalities annexed in 1950. Call after add_tk.py and regions.py."""
from pathlib import Path
import json,csv,zipfile
from buds import parse_kalmar
db=json.load(open('built/census.json'))
d={p[6]:p for p in db}
assert not any(r[2]=='bk' for r in d['M2700001'][5])
districts={p[0]:p for p in db if p[1]=='Budapest'}
districts['Pestszenterzsébet']=districts['Erzsébetfalva']
districts['Budatétény']=districts['Kistétény']
extra={'3045476':'Sashalom','3045974':'Rákoshegy','3048274':'Mátyásföld','3046438':'Pestszentimre'}
for line in zipfile.ZipFile('HU.zip').open('HU.txt'):
    r=line.decode().split('\t')
    if r[0] in extra:
        assert r[10]=='05' and r[7]=='PPLX'
        name=extra[r[0]]
        p=[name,'Budapest','Pest-Pilis-Solt-Kiskun',float(r[5]),float(r[4]),[],'HU'+r[0],r[0]]
        assert p[6] not in d
        db.append(p);districts[name]=p
def mix(values,keys='hu de sk ot',bycount=True):
    assert len(keys.split())==len(values)-1 and sum(values[1:])==values[0]
    cells=[(k,v) for k,v in zip(keys.split(),values[1:]) if v]
    if bycount:cells.sort(key=lambda t:-t[1])
    return [v for a in cells for v in a]
def add(p,y,src,values,page,detail,keys='hu de sk ot'):
    assert not any(r[0]==y for r in p[5])
    p[5].append([y,'L',src,values[0],mix(values,keys),page,detail])
# Kalmár, Table 5/a. Columns count people by mother tongue. Exclude the last column (ability to speak Hungarian).
suburb={1900:[125953,90097,28072,5081,2703],1920:[302317,268796,26358,3549,3614],1930:[434777,404409,24049,2866,3453],1941:[541724,519199,18743,1261,2521],1949:[530188,527446,404,497,1841]}
city={1900:[732322,578458,104520,25168,24176],1920:[928996,837858,60425,14011,16702],1930:[1006184,948950,38460,7764,11010],1941:[1164963,1130050,22586,3476,8851],1949:[1057912,1046927,2702,1382,6901]}
rows=parse_kalmar()
for y,vals in suburb.items():
    separate=[r[3:] for r in rows if r[2]==y]
    assert [sum(c) for c in zip(*separate)]==vals
    add(d['M2700001'],y,'bk',city[y],315,'Table 5/a · Budapest before the 1950 expansion')
for page,name,y,*values in rows:
    add(districts[name],y,'bk',values,page,'Table 5 · '+name+' · separate municipality before 1950')
# Kocsis, Table 3. Use the complete enlarged area only in the regional series before 1950.
reg=json.load(open('built/regions.json'))
src=dict(csv.reader(open('sources.tsv'),delimiter='\t'))['bud.pdf']+'#page=20'
text=open('bud.txt').read().split('3. táblázat. Budapest')[1].split(' %')[0]
series=[]
for line in text.splitlines():
    cells=line.split()
    if len(cells)<=8 or not cells[0].isdigit():continue
    y,*values=map(int,cells)
    keys='hu sk ro hr sr sl de rm ot'
    if y==1880:keys='hu sk ro sc sl de rm ot'
    if y==1960:keys='hu sk ro hr sr de rm ot'
    series.append([y,'Mother tongue',values[0],mix(values,keys,False)])
    if y>1950:add(d['M2700001'],y,'bg',values,20,'Table 3 · Enlarged Budapest after 1950',keys)
assert len(series)==12
reg.append(['Greater Budapest',src,'Károly Kocsis, Table 3. This series applies the enlarged Budapest boundary to earlier years. The settlement map uses separate pre-1950 municipalities. The two sources also differ in their definition of the population. The 1960 line has no separate Slovene count.',series])
for p in db:p[5].sort(key=lambda row:(row[0],row[1]=='L'))
print(len(rows),'annexed municipality returns,',len(db),'places,',sum(len(p[5]) for p in db),'records')
for k,data in [('regions',reg),('census',db)]:
    Path('built/'+k+'.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))

