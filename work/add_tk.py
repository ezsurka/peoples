"""Extend census.py's gazetteer with public TK settlement series. Run after census.py."""
import re, json, html, collections, csv, zipfile, unicodedata, math
from collections import Counter, defaultdict
from pathlib import Path
def tables(c):
    with open('elte'+c+'.html') as file:
        header=[];row=[]
        for s in file:
            if '<tr id="record-' in s:row=[int(s.split('"')[1].split('-')[1])]
            elif '</tr>' in s and row:
                yield row
                row=[]
            elif '</td>' in s and row:
                row.append(html.unescape(re.sub('<[^>]*>','',s)).strip())
            elif '<td>' in s and not row:header.append(re.sub('<[^>]*>','',s).strip())
            elif '</thead>' in s:yield [0]+header
def norm(s):
    return re.sub('[^0-9a-z]','',unicodedata.normalize("NFD",s.lower().replace('đ','dj').replace('ł','l')))
def dist(p,q):return math.hypot((p[0]-q[0])*75,(p[1]-q[1])*111)
places=json.load(open('built/census.json'))
assert not any(r[2].startswith('tk') for p in places for r in p[5]),'Run census.py first'
urls=dict(csv.reader(open('sources.tsv'),delimiter='\t'))
index={p[6]:p for p in places}
links={}
defnames={'Szlovákia':'sk','Szlovénia':'si','Ukrajna':'uk','Szerbia':'va'}
hungarian=defaultdict(set)
previous=defaultdict(set)
recent=defaultdict(set)
for row in list(csv.reader(open('MAI_NEV_ES_ORSZAG.csv')))[1:]:
    if row[-1] not in defnames or row[0] not in index:continue
    area=defnames[row[-1]]
    hungarian[area,norm(row[1])].add(row[0])
    previous[area,norm(row[10])].add(row[0])
for p in places:
    for s,k in [('RS','va'),('SK','sk')]:
        if any(r[2].startswith(s) for r in p[5]):recent[k,norm(p[0])].add(p[6])
# Confirm modern Transcarpathian spellings against the matching 1910 point.
uknames=defaultdict(dict)
for line in zipfile.ZipFile('UA.zip').open('UA.txt'):
    r=line.decode().split('\t')
    if r[10]!='25' or r[7] not in ('PPL','PPLA','PPLA2','PPLA3'):continue
    for s in [r[1],*r[3].split(',')]:
        if norm(s):uknames[norm(s)][r[0]]=[r[1],float(r[5]),float(r[4])]
for (area,s),ids in hungarian.items():
    if area!='uk' or len(ids)!=1:continue
    p=index[next(iter(ids))]
    for n in (s,norm(p[0])):
        near=[(id,t[0])for id,t in uknames[n].items() if dist(t[1:3],p[3:5])<=4.2]
        if len(near)==1:
            if not p[1]:p[1]=p[0]
            p[7],p[0]=near[0];break
for k,name in [('M2909000','Mukachevo'),('M3407000','Uzhhorod')]:
    p=index[k]
    assert p[0]==name,(p[0],name)
def single(ids):return next(iter(ids)) if len(ids)==1 else None
def lineage(a,name,hist,sub,t,n):
    # A formerly independent settlement can share the present-day name with its parent.
    # Require the old name in that case, or a match to the same population in a second source.
    histids=set()
    for hu in hist:
        if hu:histids.update(hungarian[a,norm(hu)])
    old=single(histids)
    now=recent[a,norm(name)]
    prev=previous[a,norm(name)]
    if not name or not norm(name):now=set();prev=set()
    if old and now and old not in now and all(dist(index[old][3:5],index[i][3:5])>12 for i in now) and norm(name)!=norm(index[old][0]):return
    if old:return old
    if a=='uk':return single(prev)
    if sub:
        matched=[i for i in prev|now if any(r[0]==t and r[3]==n for r in index[i][5])]
        return single(matched)
    if len(now)==1 and (not prev or now&prev):return single(now)
    if len(prev)==1 and not now:return single(prev)
    return single([i for i in prev|now if any(r[0]==t and r[3]==n for r in index[i][5])])
ref=next(tables('sk4'))
bydate=Counter()
records=defaultdict(list)
accepted=Counter()
for c in ['va','uk','si']+['sk'+str(j) for j in range(3,11)]:
    area=c[:2]
    h,*data=tables(c)
    links['tk'+c]=urls['elte'+c+'.html']
    problems=Counter()
    if area=='sk':
        assert set(h)==set(ref)
        order=[h.index(key) for key in ref]
    for r in data:
        if len(r)!=len(h):problems['length']+=1;continue
        if area=='sk':
            r=[r[i] for i in order]
            name,hist,sub,y,m,flag,total,values=r[1],[r[4],r[5],r[6]],r[2],r[10],r[11],r[15],r[16],r[17:28]
            keys='hu sk de rt rm jw cz ns stateless ot na'.split()
            if y in ['1921','1930'] and m=='N':keys[1]='cslo'
            if y>='1970':keys[3]='rua';keys[6]='cms'
        elif area=='uk':
            name,hist,sub,y,m,flag,total,values=r[4],[r[1],r[2]],'',r[12],r[13],r[14],r[18],r[19:30]
            keys='hu rua de sk ro jw ru rm ns stateless ot'.split()
            if y in ('1921','1930'):keys[3]='cslo'
            if y in ('1989','2001') and m=='N':problems['reconstruction']+=1;continue
        elif area=='va':
            name,hist,sub,y,m,flag,total,values=r[1],[r[7],r[8]],'',r[4],r[5],r[6],r[14],r[15:33]
            keys='hu de sr hr sc bu south sk ro rt jw rm yu ra ot ud na ns'.split()
            if y>='1971':keys[9]='rua'
            if y=='1931':keys[4]='southall'
        else:
            name,hist,sub,y,m,flag,total=r[15],[r[22],r[21]],'',r[25],r[24],r[23],r[17]
            values=[r[1]]+r[4:15]+[r[16]]
            keys='sl na ud ot ra yu jw rm south hr sr de hu'.split()
            if y in ('1921','1931'):keys[9]='sc'
        if y in ('1870','1880','1890','1910') or not m or flag:
            problems['base or flag']+=1;continue
        if not y.isdigit() or not total.isdigit() or not all(not v or v.isdigit() for v in values):
            problems['gap']+=1;continue
        typ={'Anyanyelv':'L','Nemzetiség':'N','A':'L','N':'N'}.get(m)
        if not typ:problems['type '+m]+=1;continue
        y=int(y);total=int(total)
        assert len(values)==len(keys)
        d=Counter({k:int(v) for k,v in zip(keys,values) if v and int(v)})
        if sum(d.values())!=total or not total:problems['total']+=1;continue
        i=lineage(area,name,hist,sub,y,total)
        if not i:problems['location']+=1;continue
        prev=next((x for x in index[i][5] if x[0]==y),None)
        if prev:
            if prev[3]!=total:
                problems['other denominator']+=1;continue
            if prev[1]==typ or any(x[0]==y and x[1]==typ for x in index[i][5]):
                problems['existing']+=1;continue
        desc=' · '.join(dict.fromkeys(n for n in (name,hist[0]) if n))
        records[i,y,typ].append([y,typ,'tk'+c,total,[v for k,n in d.most_common() for v in (k,n)],r[0],desc])
    print(c,len(data),dict(problems),flush=True)
for (i,y,m),rows in records.items():
    if len(rows)>1:continue
    if any(v[0]==y and v[3]!=rows[0][3] for v in index[i][5]):continue
    index[i][5].append(rows[0]);bydate[y,m]+=1;accepted[rows[0][2]]+=1
for p in places:p[5].sort(key=lambda row:(row[0],row[1]=='L'))
print('Added',sum(bydate.values()),sorted(bydate.items()),accepted)
json.dump(places,open('built/census.json','w'),separators=(',',':'),ensure_ascii=False)
json.dump(links,open('built/tklinks.json','w'),separators=(',',':'))
