"""Verify the processed atlas with Python 3.10+ and the standard library only."""
import csv, json, statistics, re, sys, struct
from collections import Counter, defaultdict
from pathlib import Path
root=Path('built')
def read(n):return json.loads((root/(n+'.json')).read_text())
ps=read('census');ext=read('ext')
pp=read('poplinks');tk=read('tklinks')
regions=read('regions')
categories=set(re.findall(r"(\w+):'",Path('site/atlas.js').read_text().split('const labels={')[1].split('};')[0]))
categories.update(read('extraLabels'))
types=Counter();sites=defaultdict(set);years=defaultdict(set);totals={}
by_source=Counter()
footnoted={}
lookup={}
dates=Counter()
def split(arr):
    assert len(arr)%2==0 and set(arr[::2])<=categories,set(arr[::2])-categories
    assert len(set(arr[::2]))==len(arr)//2 and all(type(n)==int and n>0 for n in arr[1::2])
    return dict(zip(arr[::2],arr[1::2]))
for p in ps:
    name,alias,reg,x,y,rows,i,g=p
    assert i not in lookup and name and rows and -28<=x<=69 and 29<=y<=76,i
    lookup[i]=p
    assert rows==sorted(rows,key=lambda a:(a[0],a[1]=='L'))
    seen=set()
    for r in rows:
        t,m,s,n,values=r[:5]
        assert (t,m) not in seen and m in ('L','N','X','U')
        assert len(values)>0 and n>0
        counts=split(values)
        kind=ext[s][4] if s in ext else None
        if kind in ('shares','rounded'):
            assert values[1]==max(counts.values())<=10000
            assert abs(sum(counts.values())-10000)<=(1 if kind=='shares' else 40)
        else:
            assert values[1]==max(counts.values())<=n
            if t==1920 and s.startswith('v') and len(r)==8:
                assert m=='N' and sum(counts.values())==r[7]!=n and r[5]>0
                footnoted[i]=r
            else:
                assert sum(counts.values())==n or m=='X' or kind=='manylang'
        assert totals.setdefault((i,t),n)==n
        assert s in ext or re.fullmatch(r"ksh(0[1-9]|1[0-9]|20)",s) or s in tk or s in pp or s.startswith('v') and len(s)==3 or s in ('h80','h90','h00','h10','h20','h30','h41','hr','at','bg','bk')
        if s in ext or s in tk or s.startswith('v') or s in ('bk','bg','h00','h20','h30','h41'):assert r[5]>0
        by_source[s]+=1
        sites[t].add(i);years[i].add(t);types[m]+=1;dates[t,m]+=1;seen.add((t,m))
for name,file,note,series in regions:
    for t,kind,n,arr in series:assert sum(split(arr).values())==n
def check(i,t,m,n,**kw):
    r=next(r for r in lookup[i][5] if r[0]==t and r[1]==m)
    assert r[3]==n and split(r[4]).items()>=kw.items(),(i,r)
check('M3717018',2011,'N',618,ro=560,rm=40,na=17,ot=1)
check('M3717015',2011,'N',518,ro=313,rm=191,na=14)
check('M5700001',1910,'L',60808,hu=50704,ro=7562)
check('M5700001',1920,'N',83542,hu=41583,ro=28274)
check('M5700001',1992,'N',328602,ro=248572,hu=74871)
check('M5700001',1992,'L',328602,ro=251697,hu=74591)
assert len(footnoted)==27
assert footnoted['M4203032'][7]==2488
check('M4203032',1920,'N',2487,hu=1902,ro=275,jw=202,ot=109)
check('M4203002',1920,'N',556,hu=529,ro=15,jw=9,ot=3)
print('1920 published discrepancies',len(footnoted),'villages',sum(r[3] for r in footnoted.values()),'residents')
from hungary_1900 import read_rows
assert {k:r for k,p in lookup.items() for r in p[5] if r[2]=='h00'}==dict(read_rows())
check('M2400002',1900,'L',102991,hu=98197,de=3174,sk=157,ro=308,rt=4,hr=42,sr=836,ot=273)
check('M0100001',1900,'L',43982,hu=33959,de=7717,hr=769)
check('M3800001',1900,'L',75006,hu=73641,de=801,ro=202)
check('M2700002',1900,'L',57812,hu=57283,de=401)
check('M0300001',1900,'L',37543,hu=35571,de=1316)
check('M0104047',1900,'L',328,hu=295,de=30,hr=3)
check('M0104026',1900,'L',451,hu=444,de=7)
check('M0907038',1900,'L',5292,hu=5159,de=112)
check('M2806029',1900,'L',576,hu=574,sk=2)
assert by_source['h00']==3907 and sum(r[3] for p in ps for r in p[5] if r[2]=='h00')==6434151
print('Hungary 1900',by_source['h00'],'new returns, 8 county language totals checked')
from hungary_interwar import interwar_rows
interwar=interwar_rows()
assert {(k,r[0]):r for k,p in lookup.items() for r in p[5] if r[2] in ('h20','h30')}==interwar
assert len({k for k,y in interwar})==3233
check('M4505000',1920,'L',37141,hu=36501,de=189,sk=253,ro=78,rt=3,hr=5,sr=17,ot=95)
check('M4505000',1930,'L',35824,hu=35366,de=112,sk=246,ro=36,hr=2,sr=11,ot=51)
check('M2400002',1920,'L',119109,hu=115270,sr=319)
check('M2400002',1930,'L',135071,hu=133054,bss=20)
check('M0200001',1920,'L',39109,hu=38278)
check('M0200001',1930,'L',40714,hu=40133)
check('M1403000',1920,'L',17963,hu=17463,ot=59)
check('M1107024',1920,'L',1766,hu=1755)
check('M3607003',1920,'L',9460,hu=9428,sk=9,ot=2)
check('M0802003',1930,'L',11340,ot=9)
print('Hungary 1920 and 1930',by_source['h20'],by_source['h30'],'checked census returns')
from hungary_1941 import additions
new_cities=additions(lookup)
assert {(k,r[1]):r for k,p in lookup.items() for r in p[5] if r[2]=='h41'}==new_cities
check('M2400002',1941,'L',136752,hu=135048,yh=4)
check('M2400002',1941,'N',136752,hu=135605,jw=61)
check('M2700001',1941,'L',1164963,hu=1130050)
check('M2700001',1941,'N',1164963,hu=1142171)
print('Hungary 1941',len(new_cities),'new returns, 19 population cross-checks and 2 sets of column totals')
check('M2700001',1949,'L',1057912,hu=1046927)
check('M1900001',1930,'N',123844,hu=18890)
check('M3407000',2001,'L',115568,hu=8123)
check('M2300002',1921,'L',90961,hu=26749)
check('A101023',1910,'U',1834436)
check('BA3204520',1961,'N',5105,sr=2201,hr=979,mu=1103)
check('BA3204520',1971,'N',5456,sr=2063,hr=813,mu=2147)
check('BA3204520',1981,'N',6834,sr=1989,hr=663,mu=2250)
check('BA3204519',1961,'N',1372,sr=40,mu=1299)
check('BA3204519',1971,'N',1936,sr=26,mu=1897)
check('BA3204519',1981,'N',2267,sr=21,mu=2142)
check('CZ3067696',1910,'U',223741,de=18753,csm=202067,foreign=2570)
check('GALG702550',1900,'U',159877,pl=120634,rt=15159)
check('GAL009-217',1900,'U',10071,pl=9819)
check('GAL217',1900,'U',181,rt=177)
check('GAL3823',1900,'U',46295,pl=35259,rt=6688)
check('GAL4882',1900,'U',30415,pl=18808,rt=7880)
check('UA710719',1900,'U',67622,de=34441,pl=8601,hu=37,ot=258)
check('RS792680',1961,'N',585234,sr=486280)
check('BA3191281',1991,'N',416497,mu=208827)
check('SI3196359',1910,'U',46630,sl=37818)
check('BG727011',2011,'N',1202761,bg=1056738)
check('GR734077',1928,'L',244680,gr=173572)
check('XK786714',2024,'N',143469,al=140145)
check('MK785842',2021,'N',422540,mk=263711)
check('PL7531926',1921,'N',936713,pl=677690,jw=252301)
check('PL7531926',2021,'X',1860281,pl=1837570,ua=8496)
check('PL7531926',2021,'L',1860281,pl=1848653,en=80043)
check('IT3181913',1991,'L',98158,it=7259,de=2662,lad=79)
check('IT3181913',2001,'L',94989,it=7300,de=2629,lad=71)
check('IT3181913',2011,'L',102575,it=7380,de=2552,lad=68)
check('IT3181913',2024,'L',106357,it=7471,de=2474,lad=55)
check('UA703448',2001,'L',2566953,ua=1851994,ru=648653)
check('GALG702550',2001,'L',725202,ua=641688,ru=72125)
check('RO683506',1992,'L',2067545,ro=2045529)
check('RO683506',2021,'L',1716961,ro=1259131)
check('LV456172',1989,'N',910455,lv=3650,ru=4730)
check('LV456172',2011,'L',658640,lv=254188,ru=326478)
check('EE588409',1922,'N',122419,et=102568,ru=7513)
check('EE588409',2021,'N',437817,et=233520,ru=149883)
check('BY625144',2009,'N',1836808,by=1455825,ru=184070)
check('M0708000',2001,'U',11334,de=9960,bhr=317,hu=373)
check('AT2774326',2001,'U',90141,de=80610,sl=1722)
for i,(units,n) in enumerate([(171,277569),(132,559404),(25,1545804),(18,1376797),(6,515327),(17,1183303),(9,673504),(4,351095),(23,1550123)],1):
    a='wAT01'+str(i)
    assert by_source[a]==units and sum(r[3] for p in ps for r in p[5] if r[2]==a)==n
assert by_source['wPL21X']==by_source['wPL21L']==2477
check('IT3181913',1971,'L',105757,it=7722,de=2240,lad=38)
check('IT3181913',1981,'L',105180,it=7363,de=2577,lad=60)
assert by_source['wIT1971']==by_source['wIT1981']==by_source['wIT1991']==by_source['wIT2001']==by_source['wIT2011']==by_source['wIT2024']==116
for t,n in [(1971,414041),(1981,430568),(1991,440508),(2001,462999),(2011,504643),(2024,537533)]:
    assert sum(r[3] for p in ps for r in p[5] if r[2]=='wIT'+str(t))==n
for s in ('wPL21X','wPL21L'):
    assert sum(r[3] for p in ps for r in p[5] if r[2]==s)==38036118
assert all(by_source[c] and read('tableTitles')[c] for c in ext if c.startswith('w'))
assert all(url.startswith('https://') and area and unit and by_source[k] for k,(_,area,unit,url,*rest) in ext.items())
assert all(lookup[i][5][0][2]=='at'for i in read('detailDistricts'))
swiss=read('swiss')
chdates=sorted({r[0] for p in ps for r in p[5] if r[2].startswith('wCH')})
assert len(chdates)==13 and len(swiss)==4455
for t,n,total in zip(chdates,[3190,3188,3165,3157,3136,3121,3107,3101,3095,3072,3028,3021,2896],
        [2846102,2917754,3315443,3753293,3880320,4066400,4265703,4714992,5429061,6269783,6365960,6873687,7288010]):
    rows=[r for p in ps if p[6].startswith('CH') for r in p[5] if r[0]==t]
    assert len(rows)==len(set(r[7] for r in rows))==n and sum(r[3] for r in rows)==total
    assert all(str(r[7]) in swiss for r in rows)
check('CH3786',1880,'L',757,roh=354,de=316)
check('CH3786',2000,'L',3069,roh=511,de=1886)
check('CH261',1910,'L',190733,de=172634)
check('CH5192',2000,'L',26560,it=20998)
for x,y,h,parts in swiss.values():
    assert 5.85<x<10.6 and 45.7<y<47.9 and h>0 and parts
    for polygon in parts:
        for ring in polygon:
            assert len(ring)>=8 and len(ring)%2==0 and ring[:2]==ring[-2:]
def window_count(t,width):
    dates=range(t,t+width)
    ids=set().union(*(sites.get(y,set()) for y in dates))
    ch=[y for y in chdates if y in dates]
    if len(ch)>1:
        ids={k for k in ids if not k.startswith('CH') or k in sites[ch[-1]]}
    if 1910 in dates:
        ids.difference_update(read('detailDistricts'))
    return len(ids)
print('New tables',len(set(item[3] for item in ext.values())), 'new observations',sum(by_source[k] for k in ext))
for width in [5,10,20]:
    print('Window counts',width,[(t,window_count(t,width)) for t in sorted(set(y//width*width for y in sites))])
keys,mixes=read('heg')
assert not mixes[0] and all(998<=sum(v[1::2])<=1003 and max(v[::2])<len(keys) for v in mixes[1:])
grid=memoryview((root/'heg.bin').read_bytes()).cast('I')
assert sys.byteorder=='little'
state=[0]*(1121*564);j=0;cells=[]
for t in range(1886,2021):
    length=int(grid[j]);j+=1;pos=0
    for _ in range(length):
        pos+=grid[j];v=grid[j+1]
        assert pos<len(state) and v<len(mixes)
        state[pos]=v;j+=2
    cells.append(len(state)-state.count(0))
    if t in (1910,1992):
        v=mixes[state[int((76.9999332-46.77)/.0833333)*1121+int((23.6+24.5000622)/.0833333)]]
        assert dict(zip(v[::2],v[1::2]))[keys.index('romanian [org]')]==(628 if t==1910 else 950)
assert j==len(grid)
def inspect_modern():
    info=read('modernInfo')
    data=(root/'modern.bin').read_bytes()
    assert data[:4]==b'LSIB' and info['precision']==100000
    left=set(dict(info['labels']))
    vertices=Counter()
    pos=4
    while pos<len(data):
        left.discard(pos)
        rank,n=struct.unpack_from('<BI',data,pos)
        pos+=5
        assert 0<=rank<=3 and n>=2
        vertices[rank]+=n
        for _ in range(2*n):
            while data[pos]&128:pos+=1
            pos+=1
    assert pos==len(data) and not left
    assert vertices=={0:940292,1:1725111,2:9130,3:1001},vertices
    assert info['counts']['HU']==54506
    print('Modern land-border vertices',sum(vertices.values())-vertices[0],'shoreline',vertices[0],'Hungary',info['counts']['HU'])
inspect_modern()
def inspect_lines(name):
    dated=set()
    vertices=0
    for lo,hi,arr,*excluded in read(name):
        assert lo<=hi and len(arr)>=4 and len(arr)%2==0
        dated.update(range(lo,hi+1))
        vertices+=len(arr)//2
        if excluded:
            assert len(excluded)==1 and excluded[0]==sorted(set(excluded[0]))
            assert all(0<=idx<len(arr)//2-1 for idx in excluded[0])
    assert dated=={1850,1880,1881,*range(1886,2020)}
    return dated,vertices
dated,reference_count=inspect_lines('borders')
dates_drawn,full_count=inspect_lines('historicLines')
assert dates_drawn==dated and full_count>reference_count
def inspect_frontiers():
    # Each edge can recur in other time periods, but never twice on the same map.
    seen={}
    for lo,hi,arr,*_ in read('historicLines'):
        mask=((1<<(hi-lo+1))-1)<<(lo-1850)
        points=list(zip(arr[::2],arr[1::2]))
        for a,b in zip(points,points[1:]):
            key=(a,b) if a<b else (b,a)
            assert a!=b and not seen.get(key,0)&mask,(lo,hi,key)
            seen[key]=seen.get(key,0)|mask
    sources=defaultdict(set)
    with open('historic-border-sources.csv',encoding='utf-8') as stream:
        for r in csv.DictReader(stream):
            years=set(range(int(r['from_year']),int(r['to_year'])+1))
            assert years and years<=dated and int(r['source_vertices'])>=2
            if r['decision']=='draw':
                sources[r['source']].update(years)
                if r['source']=='HistoGIS' and 'Österreich-Ungarn' in (r['area'],r['neighbour_or_extent']):
                    assert max(years)<1918
    assert sources=={
        'HistoGIS':{1850,1880,1881,*range(1886,1920)},
        'Ostafin et al.':{1880,1881,*range(1886,1918)},
        'GISta Hungarorum':set(range(1888,1918)),
        'Atlas Fontium':set(range(1921,1938)), 'RoHGIS':set(range(1929,1939)),
        'BKG VG-Hist':set(range(1945,1990)), 'CShapes 2.0':set(range(1886,2020)),
    }
    print('Historical borders',len(dated),'dates,',full_count,'vertices,',len(sources),'sources')
inspect_frontiers()
def inspect_survey():
    edges=set()
    extra=0
    for x,y,u,v,*delta in read('surveyLines'):
        assert (x,y)<(u,v) and (x,y,u,v) not in edges
        edges.add((x,y,u,v))
        assert delta and len(delta)%2==0 and all(isinstance(d,int) for d in delta)
        extra+=len(delta)//2
    assert len(edges)>100000 and extra>700000
    print('Historic boundary vertices',full_count,'shared survey edges',len(edges),'restored bends',extra)
inspect_survey()
unit_ids=set()
def inspect_polygon(id,rings):
    assert rings
    for r in rings:
        assert len(r)>=8 and len(r)%2==0 and r[:2]==r[-2:]
    unit_ids.add('A'+id if id.isdigit() and len(id)==6 else id)
for id,poly in read('detail'):inspect_polygon(id,poly)
for id,areas in read('prov'):
    for poly in areas:inspect_polygon(id,poly)
fills=Counter()
for p in ps:
    for t,m,s,*rest in p[5]:
        if s in {'h80','h90','h00','h10','h20','h30','h41','hr','at'}:
            assert p[6] in unit_ids,p[6]
            fills[t]+=1
assert fills=={1880:12388,1890:12459,1900:3907,1910:13467,1920:2999,1930:2965,1941:23},fills
linked=[(p,r) for p in ps if p[6] in unit_ids for r in p[5]]
village_refs=read('villageRefs')
recovered=village_refs['returns']
assert len(recovered)==14 and len({key[:-1] for key in recovered})==11
for ref,(co,page) in recovered.items():
    k,m=ref[:-1],ref[-1]
    row,=[r for r in lookup[k][5] if r[0]==2002 and r[1]==m]
    assert row[2]==('RO2002' if m=='N' else 'RO2002L') and row[5]>0 and page>0
check('M3714021',2002,'N',1020,hu=931,ro=62,rm=24,su=3)
check('M3714021',2002,'L',1020,hu=959,ro=54,rm=5,su=2)
assert len(linked)==162105+len(interwar)+3+len(new_cities)+len(footnoted)+len(recovered)+12
v1920=lambda r: r[0]==1920 and r[1]=='N' and r[2].startswith('v')
assert sum(v1920(r) for p in ps for r in p[5])==3942
assert sum(v1920(r) for p,r in linked)==3937
assert sum(r[2].startswith('v') and r[0]==1992 and r[1]=='N' for p,r in linked)==3961
assert sum(r[0]==1992 for p,r in linked if r[1]=='N')==3971
assert all(p[6] in unit_ids for p in [lookup['M5700001'],lookup['M2700001']])
local=read('localAreas')
local_ids=set()
for layer,n in [('galicia',5321),('courts',32),('czech',8441),('tyrol',116),('counties',19)]:
    units=local[layer]
    assert len(units)==n and not (set(units)&(local_ids|unit_ids))
    for k,polygons in units.items():
        assert k in lookup and polygons and not k.startswith('CH')
        expected=1900 if layer=='galicia' else 1910
        if layer=='counties':
            assert {r[0] for r in lookup[k][5]}=={1960,1970,1980,1990}
        elif layer=='tyrol':
            assert {r[0] for r in lookup[k][5] if r[2].startswith('wIT')}=={1971,1981,1991,2001,2011,2024}
        else:
            assert any(r[0]==expected and r[1]=='U' for r in lookup[k][5])
        for rings in polygons:
            assert rings and all(len(r)>=8 and len(r)%2==0 and r[:2]==r[-2:] for r in rings)
    local_ids.update(units)
assert by_source['+Gal00']==5610
assert all(k in local_ids for k in ['CZ3067696','GALG702550','GAL009-217','GAL217'])
supplement=list(csv.DictReader(open('galicia-supplement.csv',encoding='utf-8-sig')))
assert len(supplement)==len({r['atlas_id'] for r in supplement})==75
assert sum(int(r['population_1900']) for r in supplement)==319129
for r in supplement:
    k=r['atlas_id']
    assert k in local['galicia']
    assert lookup[k][5][0][3]==int(r['population_1900'])
assert len(local_ids)==13910+19
spatial=read('spatial')
targets=spatial['targets']
parents=spatial['parents']
valid=unit_ids|local_ids
assert set(targets)<=lookup.keys() and set(targets.values())<=valid
assert set(parents)<=lookup.keys() and set(parents.values())<=valid
assert set(spatial['anchors'])==(set(targets.values())|set(parents.values()))-lookup.keys()
assert all(k!=v for k,v in targets.items())
assert all(targets.get(k,k)!=v for k,v in parents.items())
# Point-in-polygon fallback cannot redirect a documented settlement into
# a neighbouring settlement even where the map is simplified.
assert not set(targets)&(local_ids|{k for k in unit_ids if k.startswith(('M','H'))})
assert 'M3717018' in unit_ids and 'M3717015' in unit_ids
assert targets['RO679640']==targets['RO678612']=='M6204004'
assert parents['M0905031']==parents['M0905100']=='A104022'
for area,count,total,nationalities in [
    ('M6204004',15,3049,{'ro':3032,'hu':17}),
    ('M6204007',25,5719,{'ro':5715,'hu':3,'ot':1}),
    ('M6204010',12,4996,{'ro':4912,'hu':41,'rm':28,'de':8,'ot':4,'jw':3})
]:
    for question in 'NL':
        members=[r for k in sites[1966] if targets.get(k,k)==area
                   for r in lookup[k][5] if r[0]==1966 and r[1]==question]
        assert len(members)==count and sum(r[3] for r in members)==total
        groups=Counter()
        for r in members:
            groups.update(split(r[4]))
        assert sum(groups.values())==total
        if question=='N':assert groups==nationalities
print('Spatial index',len(targets),'assignments',len(parents),'nested choices',len(spatial['anchors']),'additional anchors')


# Official units stay separate from the census and from the historical reference.
official=read('official');tiles=official['tiles'];links=official['links']
ro=read('roCodes')
communes=read('communes')
oldunits=set()
for k,g in communes.items():
    record,=[r for r in lookup[k][5] if r[2]=='RC1956']
    assert k in g['villages'] and record[3]==sum(n for u,n in g['villages'].values())
    assert set(g['units'])=={u for u,n in g['villages'].values()}
    assert oldunits.isdisjoint(g['units']) and g['page']>0
    assert all(tiles[u][6] in g['villages'] for u in g['units'])
    oldunits.update(g['units'])
    assert all(links[i][g['source']][0]==u and n>0 for i,(u,n) in g['villages'].items())
    assert g['rings'] and all(len(r)>=8 and len(r)%2==0 and r[:2]==r[-2:] for group in g['rings'] for r in group)
assert len(communes)==49 and len(oldunits)==102
assert communes['M4203032']['villages']=={
    'M4203032':['URO21_142239',3190],'M4203002':['URO21_142239',753],
    'M4203027':['URO21_180037',1659],'M4203028':['URO21_180037',648]}
print('Wider 1956 returns',len(communes),'across',len(oldunits),'municipalities')

assert len(tiles)==26567 and len(links)==58736
assert set(links)<=lookup.keys() and set(tiles).isdisjoint(lookup)
assert len(ro)==len(set(ro.values()))==3181
assert set(ro)=={k for k in sites[2021] for r in lookup[k][5] if r[2] in ('RO2021','wRO2021N','wRO2021L')}
assert set(ro).isdisjoint(('RO673167','RO682416','RO673397'))
assert {ro[k] for k in ('ROU17334','RO682413','ROU38063')}=={'17334','15313','38063'}
for uid,(name,x,y,t,co,code,seat,parts) in tiles.items():
    assert uid=='U'+co+str(t)[2:]+'_'+code and t in (2011,2021)
    assert name and -28<x<69 and 29<y<76
    assert not seat or any(link[0]==uid for link in links[seat].values())
    assert parts and all(rings and all(len(r)>=8 and len(r)%2==0 and r[:2]==r[-2:] for r in rings) for rings in parts)
reached=set()
for k,refs in links.items():
    assert set(refs)<={r[2] for r in lookup[k][5]}
    for s,(uid,how) in refs.items():
        assert how in ('SIRUTA','TERYT','GKZ','parent','exact','accent','inside')
        if k in ro:assert uid=='URO21_'+ro[k] and how=='SIRUTA'
        reached.add(uid)
assert reached==tiles.keys()
for co,questions,n,total in [('RO','NL',3181,19053815),('PL','XL',2477,38036118)]:
    for m in questions:
        records=[(links[k][r[2]][0],r[3]) for k in sites[2021] for r in lookup[k][5]
                 if r[:2]==[2021,m] and (k in ro if co=='RO' else r[2]=='wPL21'+m)]
        assert len(records)==len(set(uid for uid,_ in records))==n
        assert all(uid.startswith('U'+co+'21_') for uid,_ in records)
        assert sum(count for _,count in records)==total
        print('Local units',co,2021,m,n,total)
pietroasa={k:r[3] for k in sites[2011] for r in lookup[k][5] if r[:2]==[2011,'N'] and
           links.get(k,{}).get(r[2],[None])[0]=='URO21_30336'}
assert len(pietroasa)==7 and sum(pietroasa.values())==3209
assert pietroasa['M3717018']==618 and pietroasa['M3717015']==518
print('Official boundary layers',len(tiles),'polygons',len(links),'locations',sorted(Counter((a[4],a[3]) for a in tiles.values()).items()))

from hungary_counties import COLS, UNITS
for col,(t,m) in COLS.items():
    expected={1960:9961044,1970:10300996,1980:10709463,1990:10374823}[t]
    county=[(k,r) for k,p in lookup.items() for r in p[5] if r[2].startswith('ksh') and r[:2]==[t,m]]
    assert len(county)==len(set(k for k,r in county))==20
    assert sum(r[3] for k,r in county)==expected
    for k,r in county:
        assert r[5]==col and (k=='M2700001' if r[2]=='ksh01' else k=='KHU'+UNITS[int(r[2][3:])-1])
        if t==1970:assert 'k70' in r[4] and 'hr' not in r[4] and 'sr' not in r[4]
check('KHU332',1970,'L',438971,ro=8409,sk=11111)
check('M2700001',1970,'L',2001083,hu=1984324)
check('KHU331',1960,'L',589744,hu=573994)
check('KHU331',1960,'N',589744,hu=583235)
assert [len(r[3]) for r in regions[-2:]]==[10,5]
print('Hungary 1960–1990',20,'units per column,',len(COLS),'checked national population totals')
other=[r for k in local_ids for r in lookup[k][5]]
print('Additional Austrian, Galician, South Tyrolean and Hungarian geography',len(local_ids),'records',len(other))
mapped_dates={r[0] for _,r in linked}|set(chdates)|{r[0] for r in other}
print('GISta linked observations',len(linked),'plus Swiss',sum(by_source['wCH'+str(t)] for t in chdates))
print('All matched dates',len(mapped_dates),sorted(mapped_dates))
print('Local geometry by year',sorted(Counter(t for p in ps if p[6] in unit_ids or p[6] in local_ids or p[6].startswith('CH') for t in set(r[0] for r in p[5])).items()))
print('Historical border snapshots',len(dated),'area matches including district alternatives',dict(sorted(fills.items())))
print('Mapped IDs',len(ps),'multi-year',sum(len(v)>1 for v in years.values()),'unique coordinates',len(set((p[3],p[4]) for p in ps)))
print('Observations',sum(types.values()),'measures',types,'dates',len(sites))
print('Site years',sum(map(len,sites.values())))
print('Regional series',len(regions),'rows',sum(len(s[-1]) for s in regions))
print('Grids',len(cells),'min/max cells',min(cells),max(cells),'classes',len(keys),'mixes',len(mixes)-1)
print('Sources',dict(sorted(by_source.items())))
print('Varga places',len({p[6] for p in ps for r in p[5] if r[2].startswith('v')}))
print('Varga 1992 N',sum(r[0]==1992 and r[1]=='N' and r[2].startswith('v') for p in ps for r in p[5]))
for t in sorted(sites):
    print('|',t,'|',format(len(sites[t]),','),'|',' | '.join(format(dates[t,m],',') for m in 'NLUX'),'|')
# Statistical groups form disjoint clusters. No cluster is assigned again.
comparisons=read('comparisons')
children=[k for values in comparisons.values() for k in values]
assert not set(children).intersection(comparisons)
assert len(children)==len(set(children))
assert all(0<=v<=100 for members in comparisons.values() for v in members.values())
for ref,(co,page) in recovered.items():
    src='RO2002' if ref[-1]=='N' else 'RO2002L'
    assert links[ref[:-1]][src]==links[ref[:-1]]['v'+co]
assert len(village_refs['owners'])==70
partitions=read('partition')
partition_owner={}
for id,g in partitions['unions'].items():
    assert set(comparisons[id])==set(g['old']+g['units'])
    assert g['anchor'] in g['units'] and g['seat'] in lookup
    assert len(g['units'])>1 and len(g['old'])>=1 and g['rings']
    if 'swiss' in g:
        assert all(k.startswith('F') and k[1:] in swiss for k in comparisons[id])
        continue
    for uid in g['units']:
        assert uid in tiles and uid not in partition_owner and uid not in comparisons
        partition_owner[uid]=id
        assert comparisons[id][uid]==100
assert set(partitions['clipped'])<=set(comparisons)
assert set(partitions['thin'])<=set(comparisons)
for key,(main,unit) in partitions['cores'].items():
    assert main in comparisons[key] and partition_owner.get(unit,unit)==key
assert set(comparisons['ZHU21_14456'])=={'M2403003','M2404000','UHU21_14456','UHU21_29179'}
for keys,dates,values in [
    (['M2403003','M2404000'],[1880,1890,1900,1910,1920,1930],[29154,31204,31764,32023,32831,33276]),
    (['M2404000','HU717077'],[2001,2011,2022],[32159,28921,25434])]:
    assert [sum(next(r[3] for r in lookup[k][5] if r[0]==t) for k in keys) for t in dates]==values
print('Common areas',len(partitions['unions']),'joined histories',len(partitions['joined']))
for k,(unit,why,co,page,old,prior) in village_refs['owners'].items():
    assert links[k]['v'+co]==[unit,why] and why in ('SIRUTA','parent')
    parent=partition_owner.get(unit,unit)
    assert comparisons[parent][k]>=0 and unit!=old
    assert k not in comparisons.get(old,{})
assert comparisons['URO21_26653']=={'M3709006':38.13,'M3709037':93.36}
print('Verified village links',len(village_refs['owners']),'recovered 2002 rows',len(recovered))
for unit,names,totals in [
    ('URO21_26653',{'Sântandrei','Palota'},[1498,1871,2273,2524,1329]),
    ('URO21_142239',{'Nușfalău','Bilghez'},[2092,2337,2645,3059,3043]),
    ('URO21_157969',{'Ohaba Lungă','Dubești','Ohaba Română','Ierșnic'},[2492,2714,2822,3167,2855]),
    ('URO21_156767',{'Dumbrava','Răchita','Bucovăț'},[1995,2183,4223,4413,4005])
]:
    villages=[p for p in ps if p[6] in comparisons[unit]]
    assert {p[0] for p in villages}==names
    assert [sum(r[3] for p in villages for r in p[5] if r[0]==t and r[1]==('N' if t==1920 else 'L'))
            for t in (1880,1890,1900,1910,1920)]==totals
print('Comparison outlines',len(comparisons),'unique subordinate geometries',len(children))
for t,n in [(1900,54109),(1920,73025),(1930,88830),(1941,98621)]:
    members=comparisons['URO21_26564']
    assert len(members)==3
    for m in ['L'] if t==1900 else ['N'] if t==1920 else ['N','L']:
        assert sum(next(r[3] for r in lookup[k][5] if r[:2]==[t,m]) for k in members)==n
check('M3700001',1977,'N',170531,ro=91925,hu=75125)
frontiers=read('frontiers')
sections=frontiers['divided']
assert len(sections)==47 and sum(len(s[3]) for s in sections.values())==385
places_on_sides=set()
for id,(old,co,lead,members,polys) in sections.items():
    assert old in frontiers['edits'] and lead in members and all(k in lookup for k in members)
    if old.startswith(('A','J')):
        assert all(pid.startswith(co) for pid in members)
    assert not places_on_sides.intersection(members)
    places_on_sides.update(members)
    assert id not in unit_ids
# A single modern cut for each source outline, independent of the census.
assert set(frontiers)=={'edits','divided'}
for items in [frontiers['edits'],{k:s[4] for k,s in sections.items()}]:
    for k,polys in items.items():
        assert polys and all(rings for rings in polys)
        for rings in polys:
            for deltas in rings:
                assert len(deltas)>=8 and not len(deltas)%2
                assert not sum(deltas[2::2]) and not sum(deltas[3::2])
for k in ['M3705009','M3705018','M3709024','M3704007','M4404009']:
    assert k in frontiers['edits']
fixed=read('fixed')
assert set(fixed['units']).isdisjoint(fixed['owners'])
assert set(fixed['owners'].values())<=set(fixed['units'])
parts=[k for units in fixed['units'].values() for k in units]
assert len(parts)==len(set(parts))
assert len([k for k in parts if k.startswith('URO21_')])==3181
assert len([k for k in parts if k.startswith('UHU21_')])==3155
assert fixed['units']['URO21_31379']==['URO21_31379']
assert fixed['units']['RO56_M3709021']==['URO21_29467','URO21_32201']
assert all(fixed['owners'].get(k)=='URO21_31379' for k in ['M3711003','M3711021','M4203008'])
print('Modern border edits',len(frontiers['edits']),'fixed reference areas',len(fixed['units']),'component units',len(parts))
# The preceding checks target the imported base, with source versions
# preserved. Validate the final publication after the cross-source edits.
from collections_atlas import supplements
supplement=read('new_tables')
catalog={'spatial':spatial,'official':official,'census':ps,'ext':ext,'regional':read('regional'),
         'extraLabels':read('extraLabels'),'new_tables':supplement}
catalog.update(west=read('west'),fixed=fixed,tableTitles=read('tableTitles'),refinements={'calendars':{}})
supplements(catalog)
ps=catalog['census']
categories.update(catalog['extraLabels'])
published={p[6]:p for p in ps}
assert len(published)==len(ps)==127211
assert {v[0] for v in official['links']['RO668838'].values()}=={'URO21_59238'}
assert published['RO668838'][3:5]==published['RO668842'][3:5] and spatial['targets']['RO668838']=='M5701011'
assert {r[0] for r in published['M4805003'][5]}=={1880,1890,1910}
assert min(r[0] for r in published['RO680333'][5])==1941
# Check the finished archive too, including additions from new_tables.
with open('Transylvania-1910-1920.csv',encoding='utf-8-sig',newline='')as f:
    comparisons1920=list(csv.DictReader(f))
matched={row['GISta_1910_ID']:row for row in comparisons1920 if row['GISta_1910_ID']}
returns={p[6]:r for p in ps for r in p[5]if v1920(r)}
assert len(returns)==len(comparisons1920)==3948
assert len(matched)==3943 and set(matched)==set(returns)&unit_ids
for key,entry in matched.items():
    earlier=next(r for r in published[key][5]if r[2]=='h10')
    assert earlier[3]==int(entry['GISta_1910_population'])
    assert returns[key][3]==int(entry['Varga_1920_population'])
print('Transylvania',len(returns),'returns in 1920,',len(matched),'direct 1910 links verified')
assert len({r[0]for p in ps for r in p[5]})==70
# Varga, Arad pp. 1–3. Earlier returns for separate settlements must
# reconcile to the retrospective municipal total without adding it again.
for year,measure,total,names in [
    (1900,'L',69307,5),(1920,'N',76008,5),(1930,'L',87662,4),(1930,'N',87662,4),
    (1941,'N',97407,4),(1966,'N',126000,1),(1977,'N',171193,1)
]:
    members=[r for pid in ('M4400001','M4401007','M4401015','M4709004','M4709015')
             for r in published[pid][5] if r[:2]==[year,measure]]
    assert len(members)==names and sum(r[3] for r in members)==total,(year,members)
assert sum(len(p[5])for p in ps)==561744
assert sum(len({r[0] for r in p[5]})for p in ps)==472168
assert all(p[5] and sorted(p[5],key=lambda r:(r[0],r[1]=='L'))==p[5]for p in ps)
n=Counter()
for p in supplement['census']+[published[k]for k in supplement['amendments']]:
    seen=set()
    for r in p[5]:
        y,m,s,count,pairs=r[:5]
        if p[6] in supplement['amendments'] and r not in supplement['amendments'][p[6]]:continue
        assert (y,m) not in seen and (s in ext or s in pp or s in tk or s in ('var','vhd','hr','hr00')), (p[6],y,m,s)
        seen.add((y,m))
        assert count==sum(split(pairs).values()) and pairs[1]==max(pairs[1::2])
        if s in ('hr','hr00'):
            assert p[6] in unit_ids or p[6]=='HR3191055'
        else:
            assert links[p[6]][s][0] in tiles
            if s in tk:assert p[6] in unit_ids
        n[s,y]+=count
from croatia_1900 import read_rows as political_communes
assert {pid:r for pid,r,keys in political_communes()}=={p[6]:r for p in ps for r in p[5]if r[2]=='hr00'}
assert n['hr00',1900]==2416304-3019
assert len(supplement['hrTiles'])==len(supplement['hrUnions'])==21
for uid,keys in supplement['hrUnions'].items():
    dest={fixed['owners'].get(k,k) for k in keys}
    assert (uid in fixed['owners'])==(len(dest)==1)
    if len(dest)==1:assert fixed['owners'][uid] in dest
for k,u in supplement['referenceSeats'].items():
    assert fixed['owners'][k]==fixed['owners'].get(u,u)
for pid,src,total in [('H7100001','hr00',24930),('H7200001','hr00',61002),
                      ('HR3191055','hr00',3182),('HR3191055','hr',3296),
                      ('RO681850','RO1992',43552),('RO7733099','RO1992',29062)]:
    assert next(r[3] for r in published[pid][5] if r[2]==src)==total
for pid,n1900 in [('M1307000',8488),('M1501023',344)]:
    assert next(r[3] for r in published[pid][5] if r[2].startswith('tksk') and r[0]==1900)==n1900
print('Croatia-Slavonia 1900, eight counties, four cities and all language columns verified')
for co,year,expected in [('BA',2013,3531159),('ME',2003,620145),('ME',2011,620029),('ME',2023,623633),
                         ('XK',2011,1739825),('XK',2024,1585566),('MD',2004,3383332),('MD',2014,2804801),('MD',2024,2409207)]:
    for m in 'N' if year==2004 else 'NL':
        assert n['w'+co+str(year)+('D'if co=='MD'else '')+m,year]==expected
assert n['wRO1956N',1956]==38330
assert [r[3]for r in published['M5514000'][5]if r[0]==1956]==[36498,36498]
assert n['wMK2021D',2021]==1836713
assert [n['wGR'+str(t),t] for t in (1907,1920,1928,1951)]==[2631952,2908272,6204684,7632801]
assert n['wFI11rm',2025]==5652881 and all(n['wFI11rm',t]>4900000 for t in range(1990,2026))
assert len([p for p in ps if p[6].startswith('FIKU') and len(p[5])==36])==308
for pid,y,expected in [('RS792680',1953,470172),('RS787657',1953,60704),('H7200001',1953,350829),
                       ('M2300003',1981,170020),('SI3195506',1961,82530),('HR3190586',1981,47583),
                       ('MD618426',2014,339079)]:
    assert next(r[3] for r in published[pid][5] if r[0]==y)==expected
assert len(fixed['units'])==44935
assert len(catalog['municipalGroups']['USK21_bratislava'])==17 and len(catalog['municipalGroups']['USK21_kosice'])==22
assert fixed['owners']['M1900001']=='USK21_bratislava' and fixed['owners']['M2800001']=='USK21_kosice'
assert all(fixed['owners'].get(k)==supplement['largerUnions'].get(root,root) for k,root in supplement['owners'].items())
assert fixed['owners']['M2909000']==links['M2909000']['tkuk'][0]
assert len([k for k in fixed['units'] if k.startswith('UMK11_')])==71
assert sum(1 for p in ps for r in p[5] if r[2]=='wUA01' and links[p[6]][r[2]][0] in tiles)==29186
# The atlas and audit share the exact same withdrawals and replacements.
for src,size,expected in [('+HR2001N',546,4437460),('wHR2011N',556,4284889),('wHR2011L',556,4284889),('+HR2021N',556,3871833)]:
    rows=[(links[p[6]][src][0],r)for p in ps for r in p[5] if r[2]==src]
    assert len(rows)==len(set(uid for uid,r in rows))==size
    assert len(set(fixed['owners'].get(uid,uid)for uid,r in rows))==506
    assert sum(r[3]for _,r in rows)==expected
    assert all(r[3]==sum(r[4][1::2])for _,r in rows)
for pid,src,total in [('HR3188498','+HR1991N',7718),('BA3203653','+BA1981N',12055),
                      ('BA3202081','+BA1948N',9098),('XK787157','+XK1953N',21709),
                      ('RO669013','RO2011',1889),('RO675997','RO2011',1078)]:
    assert next(r[3]for r in published[pid][5]if r[2]==src)==total
for source in ['+XK1953N','+XK1961N','+XK1971N','+XK1981N']:
    assert tiles[links['XK784875'][source][0]][0]=='Drenas'
    assert tiles[links['XK784874'][source][0]][0]=='Peja'
assert sum(1 for p in ps if len({r[0]for r in p[5]})>1)==72057
print('Croatia municipal returns, Yugoslav settlement corrections and Romanian villages checked')
for src,size,pop,units in [('+BG2011N',5114,7364475,4594),('wBG2011N',264,7364570,264),('+BG2021N',265,6519789,265)]:
    rows=[(links[p[6]][src][0],r)for p in ps for r in p[5] if r[2]==src]
    assert len(rows)==size and sum(r[3]for _,r in rows)==pop
    assert len(set(k for k,r in rows))==units
    assert len(set(r[5] for _,r in rows))==size
    if src!='+BG2011N':assert len(set(fixed['owners'].get(k,k) for k,r in rows))==264
assert links['BG728347']['+BG2021N'][0]=='UBG21_PVN23'
assert links['BG732720']['+BG1956N'][0]=='UBG11_07603'
assert links['BG732718']['+BG2021N'][0]=='UBG21_VAR05'
assert links['BG732719']['+BG2021N'][0]=='UBG21_RSE04'
assert {p[6] for p in ps if any(r[2]=='+BG2011N'and r[5]in (4462,4467)for r in p[5])}=={'BGE38902','BGE38916'}
for pid,src,total in [('HR3191055','+HR1921L',3036),('SI3191033','+SI1948N',2035),
                      ('SI3199297','+SI1953N',6761),('RS789210','+RS1953N',3669),
                      ('RS837140','+RS1953N',1625)]:
    assert next(r[3] for r in published[pid][5] if r[2]==src)==total
print('Bulgaria national totals, geography and Yugoslav source corrections checked')
# The two levels come from the same census. Each series stands alone.
for series,size,total in [('+AL2011N',373,2800138),('+AL2011L',373,2800138),
                          ('wAL2011N',12,2800138),('wAL2011L',12,2800138),
                          ('wAL2023N',12,2402113),('wAL2023U',12,2402113)]:
    rows=[(links[p[6]][series][0],r) for p in ps for r in p[5]if r[2]==series]
    assert len(rows)==len(set(uid for uid,r in rows))==size
    assert sum(r[3]for uid,r in rows)==total
    assert len(set(fixed['owners'].get(uid,uid) for uid,r in rows))==12
assert {k for k in fixed['units'] if k.startswith('UAL')}=={'UAL23_'+str(j).zfill(2) for j in range(1,13)}
assert not any(k.startswith('UAL21_') for k in tiles)
for pid,first in [('AL11_133',245),('AL11_138',317)]:
    r=published[pid][5][0]
    assert r[3]==355 and split(r[4])['al']==first
print('Albania, both census questions, 373 local units and 12 fixed counties verified')
# Reconcile all six local tables, each category and each comparison.
assert not fixed['units'].keys() & fixed['owners'].keys()
for tag,expected,size,pop in [
        ('wGB2001N',7194,7142,52041984),('wGB2011N',7201,7142,56075912),
        ('wGB2021N',7264,7142,59597771),('wIE2011N',3409,3395,4525281),
        ('wIE2016N',3409,3395,4689921),('wIE2022N',3420,3395,5084879)]:
    rows=[(links[p[6]][tag][0],r) for p in ps for r in p[5] if r[2]==tag]
    assert len(rows)==len(set(uid for uid,r in rows))==expected
    owners=set()
    for k,r in rows:
        assert r[3]==sum(split(r[4]).values()) and r[3]>0
        assert k in tiles and (tiles[k][3]==r[0] or r[0] in {v[0] for v in official['vintages'][k]})
        owner=fixed['owners'].get(k,k)
        assert owner in fixed['units']
        owners.add(owner)
    assert len(owners)==size and sum(r[3] for k,r in rows)==pop
    print(tag,expected,'units',size,'historic areas',pop,'usual residents')
assert sum(len(set(r[0]for r in p[5]))>1 for p in ps)==72057
assert [r[3] for r in published['PGB21_E02000001'][5]]==[7185,7375,8584]
assert [r[3] for r in published['PIE22_2AE19629185813A3E055000000000001'][5]]==[4070,4463,4864]


# Independent checks on every scored survey and every rendered edition.
def check_boundaries():
    with open('boundary-fit.csv',encoding='utf-8-sig') as file:
        evidence=list(csv.DictReader(file))
    choices=set()
    for row in evidence:
        finer=int(row['fine_cells'])>int(row['reference_areas'])
        assert finer==(row['use_fine']=='True')
        assert max(int(row[key])for key in ('fine_cells','reference_areas','direct_links'))<=int(row['matched_places'])
        if finer:
            choices.add((row['territory'],row['inventory'],row['vintage'],int(row['census'])))
    geo=read('refinements')
    assert geo['namesakeKm']==20
    namesakes=geo['namesakes']
    assert all(k in fixed['units'] and 0<=km<=geo['namesakeKm'] and 0<=pct<=100
               for k,km,pct in namesakes.values())
    assert 10<namesakes['UEE11_0794'][1]<=20
    assert namesakes['M3709006'][0]=='URO21_26653'
    assert 'M5001007' not in namesakes  # The nearer Lunca already has its own tile.
    for cell,owner in [('M1903005','USK21_504637'),('M1903006','USK21_504645')]:
        assert geo['cellNames'][cell]==official['tiles'][owner][0]
        assert any(1900 in dates_ and tiles==[cell] for dates_,_,_,tiles,*_ in geo['areas'][owner])
    for year in (1910,1930,1966,1977):
        groups={uid:set(ids) for uid in ('URO21_26653','URO21_26564')
                for dates_,_,_,ids,*_ in geo['areas'][uid] if year in dates_}
        assert groups['URO21_26653']=={'M3709006','M3709037'}
        assert 'M3709006' not in groups['URO21_26564']
    # Fit scores are useful diagnostics. The edition itself follows the
    # actual regional inventory selected by the local Tiles planner.
    cells=defaultdict(set)
    used_by_year=defaultdict(set)
    dates=Counter()
    for owner,variants in geo['areas'].items():
        assert owner in fixed['units']
        used=set()
        for years,source,vintage,tiles,shape,extent,cut,co in variants:
            assert tiles and len(tiles)==len(set(tiles)) and (shape or len(tiles)==1)
            if source:
                assert all(namesakes[k][0]==owner for k in tiles if k in namesakes)
            assert years and used.isdisjoint(years) and len(extent)==4 and isinstance(cut,bool)
            used.update(years)
            for year in years:
                assert used_by_year[year].isdisjoint(tiles)
                used_by_year[year].update(tiles)
                key=co,year
                if source:cells[key].update(tiles)
                dates[key]+=1
    assert dates=={(co,int(t)):n for co,table in geo['counts'].items()for t,(n,_)in table.items()}
    for uid,variants in geo['local'].items():
        used=set()
        for years,rings in variants:
            assert rings and years and used.isdisjoint(years)
            # A one-cell edition equal to its base uses the reference path.
            assert all(uid in used_by_year[t] or uid in fixed['units'] for t in years)
            used.update(years)
    # The same modern line divides the local inventory before and after 1920.
    assert len(cells['RO',1910])==4157 and cells['RO',1910]==cells['RO',1941]
    assert 'X18' in cells['RO',1941]
    assert {k for k in sections if k.endswith('_RO_0')} <= cells['RO',1910]
    assert ('RO',1956) not in cells and ('UA',1941) in cells and ('RS',1931) in cells
    salonta={t:(ids,cut) for dates_,_,_,ids,_,_,cut,_ in geo['areas']['URO21_26975'] for t in dates_}
    assert salonta[1880]==salonta[1920]==(['M3712009'],True)
    fills=read('borderFills')
    assert any(1910 in years for years,*_ in fills['local']['M4406007'])
    for layer,changes in fills.items():
        assert layer in ('local','areas')
        for uid,variants in changes.items():
            used=set()
            for years,rings,box in variants:
                assert years and used.isdisjoint(years)
                assert rings and len(box)==4 and box[0]<box[2] and box[1]<box[3]
                if layer=='areas':
                    assert all(any(t in dates and parts and set(ids)&fills['local'].keys()
                                   for dates,_,_,ids,parts,*_ in geo['areas'][uid]) for t in years)
                used.update(years)
    print('Local outlines extended to the border',len(fills['local']))
    names=read('placeNames')
    assert set(names['places'])<=set(p[6] for p in ps)
    assert names['places']['M3700001'][2]['de']=='Großwardein'
    assert names['places']['M3700001'][2]['hu']=='Nagyvárad'
    print('Compared',len(evidence),'regional inventories,',len(choices),'finer fits, checked',len(dates),'region-years')
    print('Checked names for',len(names['places']),'places and dated outlines for',sum(dates.values()),'historic area-years')
check_boundaries()
from research.integrate import attach
catalog['localAreas']=local
attach(catalog)
from research.countries import attach_countries
from research.austria import attach_states
catalog['regions'] = regions
attach_countries(catalog)
attach_states(catalog)
pmr = [official['links'][p[6]]['wPMR04'][0] for p in ps if any(r[2]=='wPMR04' for r in p[5])]
assert Counter(official['tiles'][uid][0] for uid in pmr)=={'Bender':3, 'Transnistria':113}
assert not set(pmr).intersection(catalog['municipal'])
assert all(r[8] for p in ps for r in p[5] if r[2]=='hr00')
print('Published inventory',len(ps),'identifiers,',sum(len(p[5]) for p in ps),'observations,',sum(len({r[0] for r in p[5]}) for p in ps),'place-years,',len({r[0] for p in ps for r in p[5]}),'years')
print('Municipal totals, component replacements, council membership and additional source labels checked')
print('All checks passed')
