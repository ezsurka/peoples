"""Rebuild the observation layer. Run from work with the downloaded tables and extracted files."""
import os, re, glob, math, collections, csv, io, json, zipfile, html, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
import pyproj, shapefile, openpyxl, xlrd
from shapely.geometry import shape
toLL=pyproj.Transformer.from_crs(3857,4326,always_xy=True).transform
def tidy(s):
    return s.strip().translate(str.maketrans('ŞşŢţ','ȘșȚț'))
def norm(s):
    s=tidy(s).lower().replace('đ','d').replace('ł','l').replace('î','â')
    return re.sub('[^0-9a-z]','',unicodedata.normalize("NFD",s))
def distance(p,q):
    return math.hypot((p[0]-q[0])*75,(p[1]-q[1])*111)
def read(fn):
    return list(csv.reader(open(fn+'.csv')))[1:]
def parse(keys,values):
    keys=keys.split()
    assert len(keys)==len(values),(keys,values)
    return Counter({k:int(v or 0) for k,v in zip(keys,values) if v and k!='_'})
def new(n,m,r,x,y,i,g=''):
    n,m=tidy(n),tidy(m)
    places[i]=[n,m if m!=n else '',r,round(x,5),round(y,5),[],i,g]
    return places[i]
def save(p,year,measure,src,total,counts,page=0,detail=''):
    assert total>0 and (sum(counts.values())==total or measure=='X'), (p[:3],year,total,counts)
    assert min(counts.values())>=0
    if any((r[0],r[1])==(year,measure) for r in p[5]):return False
    row=[year,measure,src,total,[v for k,n in counts.most_common() if n for v in (k,n)]]
    if page or detail:row.append(page)
    if detail:row.append(detail)
    p[5].append(row)
    return True
places={}
country={'Szlovákia':'SK','Magyarország':'HU','Magyaroszág':'HU','Románia':'RO','Szlovénia':'SI','Horvátország':'HR','Szerbia':'RS','Ukrajna':'UA','Ausztria':'AT','Lengyelország':'PL'}
orig={r[0]:r for r in read('MAI_NEV_ES_ORSZAG')}
geo=defaultdict(list)
aliases=defaultdict(list)
for shapefileName,idcol,file,totalcol,start,extra,src in [('MOTel_KP',0,'MO_1910_TER_LAK_ETN_telepulesek',4,5,21,'h10'),('HRPolKoz_KP',2,'hr',3,17,33,'hr')]:
    byID={r.record[idcol]:r for r in shapefile.Reader('sh/'+shapefileName).iterShapeRecords()}
    for r in read(file):
        i=r[0]
        if i not in byID:continue
        point=byID[i]
        x,y=toLL(*point.shape.points[0])
        if i in orig:
            a=orig[i]
            name=a[10] if a[10] and ':' not in a[10] and ',' not in a[10] and '(' not in a[10] else r[1]
            region=a[5]
            co=country.get(a[-1],'')
        else:
            name=r[1];co='HR'
            region='Croatia-Slavonia'
        if src=='hr':name={'Zágráb':'Zagreb','Eszék':'Osijek','Varasd':'Varaždin','Károlyváros':'Karlovac','Zimony':'Zemun','Vukovár':'Vukovar','Pozsega':'Požega','Sziszek':'Sisak'}.get(name,name)
        p=new(name,r[1],region,x,y,i)
        geo[co,norm(name)].append(i)
        aliases[co,norm(r[1])].append(i)
        d=parse('hu de sk ro rt hr sr ot',r[start:start+8])
        parts=parse('bg bu rm cm il kr pl it so sl ot',r[extra:extra+11])
        if sum(parts.values())==d['ot'] and min(parts.values(),default=0)>=0:
            d.pop('ot',0);d.update(parts)
        save(p,1910,'L',src,int(r[totalcol]),d)
print('1910',len(places))
book=xlrd.open_workbook('hu1890.xls').sheet_by_index(0)
for y,rows,keys,idx,tot,indices in [
 (1880,read('MO_1880_etnika_vallas_NEM ÖSSZEVONT'),'hu de sk ro rt sc ot of ns',2,8,range(10,28,2)),
 (1890,[book.row_values(i) for i in range(1,book.nrows)],'hu de sk ro rt hr sr sl ot',0,9,range(10,19))]:
    group=defaultdict(list)
    for r in rows:
        if r[idx] in places and r[tot]:group[r[idx]].append((int(r[tot]),parse(keys,[r[k] for k in indices])))
    for i,rs in group.items():
        total=sum(v for v,d in rs)
        d=sum((d for v,d in rs),Counter())
        if sum(d.values())!=total or total<=0:continue
        save(places[i],y,'L','h'+str(y)[2:],total,d,0,'Combined '+str(len(rs))+' source rows on the 1910 settlement ID.' if len(rs)>1 else '')
at_geo=defaultdict(list)
for r in shapefile.Reader('sh/District').iterShapeRecords():at_geo[r.record[0]].append(shape(r.shape.__geo_interface__))
region={'BOEHMEN':'Bohemia','NIEDEROESTERREICH':'Lower Austria','OBEROESTERREICH':'Upper Austria','MAEHREN':'Moravia','STEIERMARK':'Styria','TIROL':'Tyrol','SCHLESIEN':'Austrian Silesia','KRAIN':'Carniola','KAERNTEN':'Carinthia','GOERZ & GRADISCA':'Gorizia and Gradisca','GALIZIEN':'Galicia','BUKOWINA':'Bukovina','DALMATIEN':'Dalmatia','ISTRIEN':'Istria'}
city={'Wien St.':'Vienna / Wien','Prag/Praha':'Prague / Praha','Triest':'Trieste','Lemberg':'Lviv / Lemberg','Krakau':'Kraków / Krakau','Czernowitz':'Chernivtsi / Czernowitz'}
district_rows=list(openpyxl.load_workbook('at/5.xlsx',read_only=True,data_only=True).worksheets[0].values)[1:]
for r in district_rows:
    i=r[0]
    if not r[8] or i not in at_geo:continue
    d=parse('de csm ot sl sc itl pl rt ro hu',r[5:8]+r[10:])
    if sum(d.values())!=r[8] or min(d.values())<0:continue
    center=max(at_geo[i],key=lambda g:g.area).representative_point()
    x,y=toLL(center.x,center.y)
    n=r[1].strip()
    name=re.sub(r'\s+',' ',city.get(n,n).replace('Statutarstadt','').replace('Stalutarstadt','')).strip()
    name={'301072':'Prague/Praha · Prag','302005':'Brno/Brünn','401036':'Lviv/Lwów · Lemberg','401032':'Kraków/Krakau','401031':'Kraków Land/Krakau Land','401035':'Lviv Land/Lemberg Land'}.get(i,name)
    a,_,b=name.partition('/')
    p=new(a,b,region.get(r[3],r[3].title()),x,y,'A'+i)
    save(p,1910,'U','at',int(r[8]),d,0,'Source district • '+n)
print('Austrian districts',sum(i[0]=='A' for i in places))
# GeoNames place and administrative hierarchy. No population data are taken from this file.
def clean(s):
    return re.sub(r'^(?:(?:město|městys|okres|obvod|obec|comuna|ora[şsș](?:ul)?|mun\.|municipiul|jude[tțţ]ul|opština|općina|grad|vojenský újezd)\s+)+','',tidy(s),flags=re.I)
anchors=defaultdict(list)
def gazetteer(co):
    path='ro' if co=='RO' else co
    rows=[r.decode().split('\t') for r in zipfile.ZipFile(path+'.zip').open(co+'.txt')]
    adm={}
    primary=defaultdict(list)
    for r in rows:
        if r[7] in ('ADM1','ADM2','ADM3'):
            level=int(r[7][-1])
            adm[tuple(r[10:10+level])]=clean(r[1])
            if level==3 and co in ('BA','RS') or level==2 and co=='HR':
                anchors[co,norm(clean(r[1]))].append((float(r[5]),float(r[4])))
    for r in rows:
        if r[7] not in ('PPL','PPLA','PPLA2','PPLA3','PPLC','PPLX'):continue
        code=r[10:13]
        name=tidy(r[1])
        parents=[adm.get(tuple(code[:i]),'') for i in (1,2,3)]
        primary[norm(name)].append([r[0],name,float(r[5]),float(r[4]),parents,r[7],r[10],int(r[14])])
    return primary
def match(name,parent='',county='',prefer=None,municipal=False):
    name={'București':'Bucharest','BUCUREȘTI':'Bucharest','Beograd':'Belgrade','Praha':'Prague','Plzeň':'Pilsen','RAMNICU VILCEA':'Râmnicu Vâlcea'}.get(name,name)
    a=gn.get(norm(name),[])
    if co in ('BA','HR','RS') and parent and len(anchors[co,norm(parent)])==1 and not municipal:
        ref=anchors[co,norm(parent)][0]
        a=[r for r in a if distance(ref,r[2:4])<=25]
        if len(a)==1:return a[0]
    if county:a=[r for r in a if norm(r[4][0])==norm(county) or r[6]==county]
    if not a:return
    if prefer:
        a=[r for r in a if distance(prefer,r[2:4])<=6]
        if len(a)>1:a=[min(a,key=lambda r:distance(prefer,r[2:4]))]
    if co in ('RO','RS','CZ','SK') and (norm(name) in ('belgrade','novisad','nis','prague','brno','pilsen','bucharest','bratislava','kosice','ostrava') and municipal):
        large=[r for r in a if r[5] in ('PPLC','PPLA','PPLA2') and r[7]>40000]
        if len(large)==1:return large[0]
    if parent:
        focus=[r for r in a if norm(parent) in [norm(x) for x in r[4]]]
        if focus:a=focus
        elif co=='RO' and parent_crit and not prefer and county and all(norm(parent)!=norm(r[4][1]) for r in a) and not municipal and any(r[5] in ('PPLA2','PPLA') for r in a):return
        elif co in ('RO','CZ','SK','HR','RS','BA') and not county and len(a)==1 and (r0:=a[0][4][1 if co in ('RO','HR','CZ','SK') else 2]) and parent_crit and norm(parent)!=norm(r0):return
    if len(a)>1:
        pool=[r for r in a if r[5].startswith('PPLA') or r[5]=='PPLC']
        if len(pool)==1 and (municipal or norm(parent)==norm(name)):a=pool
    if len(a)>1 and co in ['CZ','SK']:
        exact=[r for r in a if norm(r[4][2])==norm(name)]
        if len(exact)==1:a=exact
    if len(a)>1 and co=='HU':
        capitals=[r for r in a if r[7]>300]
        if len(capitals)==1:a=capitals
    if len(a)==1:return a[0]
linked={}
def locate(g,alias='',county='',gihint=None):
    if g[0] in linked:return places[linked[g[0]]]
    ids=[i for i in geo[co,norm(g[1])] if distance(places[i][3:5],g[2:4])<5 and not places[i][7]]
    if gihint and not places[gihint][7] and distance(places[gihint][3:5],g[2:4])<5:ids=[gihint]
    if len(ids)==1:
        p=places[ids[0]]
        p[7]=g[0]
        if not p[1] and p[0]!=g[1]:p[1]=p[0]
        p[0]=g[1]
        if p[1]==p[0]:p[1]=''
    else:
        p=new(g[1],alias,county or (g[4][1] if co in ('SK','CZ','RS') else g[4][0]) or co,g[2],g[3],co+g[0],g[0])
    linked[g[0]]=p[6]
    return p
# Varga county volumes. Anchor only on numbered settlements. Discard structural totals and unnumbered former subdivisions.
cids=dict(zip('ab ar bh bn bv cs cj cv hr hd mm ms sm sj sb tm'.split(),'01 02 05 06 09 12 13 15 20 21 25 27 32 31 33 36'.split()))
parent_crit=False
co='RO';gn=gazetteer('RO')
bad=Counter();matched=Counter()
logs=[]
# Alternate spellings and historical settlements no longer indexed by their name.
# Each additional link requires both the historical name and the 1910 population.
manual={(r['county'],int(r['page']),norm(r['Hungarian_name'])):(r['GISta_ID'],int(r['population_1910'])) for r in csv.DictReader(open('crosswalk.tsv'),delimiter='\t')}
recovered=set()
for county,cid in cids.items():
    text=Path('pdf/'+county+'.txt').read_text()
    parent='';p=None
    for page,block in enumerate(text.split('\f'),1):
        for line in block.splitlines():
            t=' '.join(line.split())
            if not t:continue
            if re.match('^(Municipiul|Ora[șş]ul|Comuna) ',t):
                parent=re.split(r' [–-] ',clean(t))[0];p=None;continue
            if t.lower() in ('összesen','megye összesen'):p=None;continue
            title=re.match(r'^(\d+)\.\s+([^0-9].*)',t)
            if title:
                label=re.sub(r'\([a-z]\)|\*','',title[2])
                rom,_,hu=re.sub(' [–-] ',' | ',label).partition(' | ')
                rom=rom.strip();hu=hu.strip()
                hit=aliases['RO',norm(hu)] if hu else []
                hint=hit[0] if len(hit)==1 else None
                near=places[hint][3:5] if hint else None
                g=match(rom,parent,cid)
                if g and norm(parent)==norm(g[4][1]):
                    if near and distance(near,g[2:4])>6:hint=None
                else:
                    g=match(rom,parent,cid,near) or g
                    if g and near and distance(near,g[2:4])>10:g=None
                p=None
                if g:
                    p=locate(g,hu,g[4][0],hint)

                cross=(county,page,norm(hu))
                if not p and cross in manual:
                    ident,pop=manual[cross]
                    check=places[ident]
                    assert cross[2]==norm(orig[ident][1]) and any(r[0]==1910 and r[3]==pop for r in check[5])
                    # Table location and spelling are pinned in crosswalk.tsv.
                    section=block+' '+text.split('\f')[page]
                    assert re.search(r'^1910a\s+'+str(pop)+r'\b',section,re.M), cross
                    p=check
                    if ident=='M5603007':p[0]=tidy(rom)
                    recovered.add(cross)
                if not p:logs.append((county,parent,rom,hu,page))
                else:matched[county]+=1
                continue
            if p is None:continue
            if norm(re.split(r' [–-] ',re.sub(r'\([a-z]\)','',t))[0])==norm(rom):continue
            if not re.match(r'^\d{4}[anb]?\s',t):
                if re.match(r'^[^\W\d_]',t) and not t.startswith(('Év ','összesen','jiddis','Zsidó','Cigány','Ukrán','Szerb','Szlovák','Román','Magyar','Egyéb','Német')):p=None
                continue
            tokens=re.sub(r'\([a-z]\)','',t).split()
            year=int(tokens[0][:4]);typ=tokens[0][4:]
            if typ not in ('a','n') or year not in (1850,1880,1890,1900,1910,1920,1930,1941,1948,1956,1966,1977,1992,2002):continue
            m='N' if typ=='n' else 'L'
            if year in (1880,1890,1910) or any(r[:2]==[year,m] for r in p[5]):continue
            if tokens[1].startswith('('):continue
            fields='jw rm ua sr '+('hr cz sk bg' if county in ('cs','tm') else 'sk bg' if county=='ar' else 'sk')
            if m=='L':fields=fields.replace('jw','yi')
            vals=tokens[1:]
            if len(vals)!=5+len(fields.split()):bad['shape']+=1;continue
            def number(s):
                if s in ('-','–'):return 0
                if re.fullmatch(r'\d+\*?',s):return int(s.strip('*'))
                raise ValueError(s)
            try:
                total=number(vals[0]);d=Counter()
                for key,s in zip(['ro','hu','de','ot'],vals[1:5]):
                    for part in s.split('+'):
                        target=key
                        if year==1850 and '*' in part:target={'hu':'se','de':'sx'}.get(key,key)
                        if year==1880 and key=='ot' and '+' in s and part is not None:
                            if len(s.split('+'))==2:break
                        d[target]+=number(part)
                    if year==1880 and key=='ot' and '+' in s:
                        a,b=s.split('+')
                        d['ot']=number(a);d['ns']=number(b)
                if total!=sum(d.values()) or not total:bad['sum']+=1;continue
                for k,v in zip(fields.split(),vals[5:]):
                    if v in ('.','[.]','·') or v.startswith('['):continue
                    d[k]=number(v)
                    d['ot']-=d[k]
                if min(d.values())<0:bad['part']+=1;continue
            except ValueError:bad['gap']+=1;continue
            save(p,year,m,'v'+county,total,d,page,tidy(rom))
print('Crosswalk',len(recovered),'of',len(manual))
print('Varga',sum(matched.values()),'no match',len(logs),'skip',bad)
Path('skipped.tsv').write_text('\n'.join('\t'.join(map(str,row)) for row in logs))
# Annual local tables transcribed by Population Statistics. Column order checked separately for each year.
tabs={
 'RO':{1977:'ro hu de rm ua sr sk bg jw hr cz rl gr pl am tr ta ot ud',1992:'ro ar mr hu se de sx sw rm ua rt sr hr sl ot',2002:'ro hu rm ua de rl tr ta sr sk bg hr gr jw cz pl it cn am cs ot ud',2011:'ro hu rm ua de tr rl ta sr sk bg hr gr jw it cz pl cn cs am mk ot na',2021:'ro hu rm ua de tr rl ta sr sk bg hr it jw pl gr cz am mk rt al ot na','2002L':'ro hu rm ua de rl tr ta sr sk bg hr gr cz pl it cn yi am ot ud'},
 'SK':{1991:'sk hu rm cz rt ua mo de pl si ou',2001:'sk hu rm cz rt ua de pl ru hr sr jw ou',2011:'sk hu rm rt cz ua de mo pl ru bg hr sr jw ot na',2021:'sk hu rm cz rt ua pl de ru vi ro it cn bg mo sr hr al jw fr en at tr gr ko ie ir si ca ot na','2021L':'sk hu rm rt cz ua ru en de pl vi it cn sr ab es ro hr bg fr al tr ko yh ir ss ot na'},
 'CZ':{2001:'cz mo si sk pl de ua vi rm ot',2011:'cz mo si sk ua pl vi de ru hu rm du na',2021:'cz mo sk ua vi pl ru si de mn bg hu rm by cn ro sr md gr hr jw al rt du na'},
 'HU':{2001:'hu _ rm de sk hr ro ua sr sl pl gr bg rt am ot ud',2011:'hu _ rm de sk ro hr sr pl ua gr bg rt am sl ot ud',2022:'hu _ rm de sk hr ua ro sr pl rt gr bg am sl ot ud'},
 'HR':{2011:'hr sr bs it al rm hu sl cz sk me mk de rt ua ru pl jw ro tr bg at vl ot ra fa nc ud na'},
 'RS':{2002:'sr hu bs rm hr me al sk vl ro mk bg bu mu rt ua sl go de ru cz yu ot ra ud na',2011:'sr hu rm bs hr sk me vl ro mk mu bg bu rt go al ua de sl ru yu ot ra ud na',2022:'sr hu bs rm al sk hr ro vl me mk mu bg rt bu ru go ua sl de yu ot ra ud na'},
 'BA':{2013:'bs sr hr bn mu bh yu me or rm al ua tr sl mk ot ud na'}
}
countries={'RO':'romania','HU':'hungary','SK':'slovakia','RS':'serbia','BA':'bosnia','CZ':'czechia','HR':'croatia'}
datafiles=dict(csv.reader(open('sources.tsv'),delimiter='\t'))
provenance={}
striptag=re.compile(r'<[^>]+>')
def txt(t):return html.unescape(striptag.sub('',t)).strip()
mismatches=Counter()
disc=Counter()
for year,cols in [(1930,'ro hu de jw rm bg skcz rl ssr ua tr gr pl ta am ot ud'),(1956,'ro hu de jw rm ua ssr rl sk ta tr bg cz gr pl am ot ud'),(1966,'ro hu de rm ua ssr jw rl sk ta tr bg cz gr pl am ot ud'),(1977,'ro hu de rm ua ssr rl jw tr ta sk bg cz gr pl am ot ud')]:
    src='RC'+str(year)
    name='comm'+str(year)+'.html'
    provenance[src]=datafiles[name]
    seen=set()
    for line in open(name):
        if line.startswith('<tr><th>'):
            county=clean(txt(line.split('<th class=n>')[0]))
            county={'DIMBOVITA':'DAMBOVITA','VILCEA':'VALCEA','BUCURESTI':'10'}.get(county,county)
        if not line.startswith('<tr><td>'):continue
        row=line.split('<td class=n>')
        n=txt(row[0]); n=re.sub(r'^TIRG','TARG',n).replace('RIMNIC','RAMNIC')
        n={'BUCURESTI':'Bucharest'}.get(n,n)
        g=match(n,'',county,municipal=True)
        if not g or g[5] not in ('PPLA','PPLA2','PPLC') or g[0] in seen:continue
        if g[6] in cids.values() and year!=1956:continue
        vals=[txt(c) for c in row[1:]]
        if not vals[0].isdigit() or not all(c.isdigit() or c=='-' for c in vals):continue
        tot=int(vals[0] or 0)
        d=parse(cols,[v if v.isdigit() else 0 for v in vals[1:]])
        if sum(d.values())!=tot or tot<1:continue
        seen.add(g[0])
        place=locate(g)
        save(place,year,'N',src,tot,d)
for co,series in tabs.items():
    if co!='RO':gn=gazetteer(co)
    parent_crit=True
    for date,keys in series.items():
        y=int(str(date)[:4])
        src=co+str(date)
        lang=isinstance(date,str)
        meas='X' if co=='HU' else 'L' if lang else 'N'
        fname=(co.lower()+'Lang' if lang else (countries[co]+str(y) if os.path.isfile(countries[co]+str(y)+'.html') else co.lower()+str(y)))+'.html'
        provenance[src]=datafiles[fname]
        county=parent=''
        counters=Counter()
        parent_crit=not (co=='SK' and y==1991)
        districts=defaultdict(list)
        for line in open(fname):
            if line.startswith('<tr><th>'):
                head=line.split('<th class=n>')[0]
                parent=clean(txt(head.split('<th>')[-1]))
                if co=='SK' and y<=2011 and re.fullmatch(r'(Bratislava|Košice) (I+|IV|V|- mesto)',parent):
                    districts[parent.split()[0]].append([int(txt(v).replace('-','0')) for v in line.split('<th class=n>')[1:]])
                if co=='RO' and '<a>' in head and y!=2021:county=parent
                if co=='RO' and y==2021:county=parent
                if co=='HU' and 'Budapest' in head and '<a>' not in head:
                    line=line.replace('<th','<td')
                else:continue
            if not line.startswith('<tr><td>'):continue
            cells=line.split('<td class=n>')
            name=txt(cells[0].split('<td>')[-1])
            if not name or name.startswith(('-','SECTORUL')) or name.endswith('kerület'):continue
            name=re.sub(r'^OR\. ','',clean(name))
            if co=='SK' and (re.fullmatch(r'(Bratislava|Košice) (I+|IV|V|- mesto)',parent) or name.startswith(('Bratislava -','Košice -'))) and name not in ('Bratislava','Košice'):continue
            if co=='RS' and name.startswith(('Beograd (','Novi Sad (','Niš (')):continue
            if co=='RO' and y<=1992:
                county={'DIMBOVITA':'DAMBOVITA','VILCEA':'VALCEA','BISTRITA-NASAUD':'BISTRITA-NASAUD'}.get(county,county)
                name=re.sub(r'^TIRG','TARG',name).replace('RIMNIC','RAMNIC')
            if co=='RO' and norm(name)=='bucuresti':county='10'
            if co=='RO' and norm(name)=='valeni' and norm(parent)=='acatari':name='Vălenii'
            if co=='RO' and y==2021:parent=''
            vals=[txt(v) for v in cells[1:]]
            if not vals[0].isdigit() or int(vals[0])<1:continue
            total=int(vals[0])
            assert len(vals)==len(keys.split())+1
            g=match(name,parent,county,municipal=(total>70000 or co in ['HU','SK','CZ'] or y==2021 and co=='RO'))
            if not g:
                counters['unmatched']+=1
                if total>85000:print('large omission',co,y,name,parent,county,total)
                continue
            d=parse(keys,[v if v.isdigit() else 0 for v in vals[1:]])
            supp=any(v not in ('-','0') and not v.isdigit() for v in vals[1:])
            if not d or total<max(d.values()):continue
            if meas!='X':
                if sum(d.values())>total or (sum(d.values())<total and not supp):
                    counters['invalid']+=1;continue
                if sum(d.values())<total:d['su']=total-sum(d.values())
            if co=='BA' and norm(parent)!=norm(g[4][2]) and len(anchors[co,norm(parent)])!=1:continue
            p=locate(g)
            prev=next((r for r in p[5] if r[0]==y and r[1]==meas),None)
            if prev:
                if prev[2].startswith('RC'):continue
                if prev[2]==src:
                    counters['same_id']+=1
                    p[5].remove(prev)
                    continue
                else:
                    counters['cross']+=1
                    if prev[3]!=total:
                        mismatches[src]+=1
                        if True:print('cross diff',p[0],prev[3],total,prev[2:3],prev[5:])
                    if y==1992 and prev[3]==total and prev[2].startswith('v'):
                        counts=dict(zip(prev[4][::2],prev[4][1::2]))
                        if (counts.get('ro',0)!=d['ro']+d['ar']+d['mr'] or counts.get('hu',0)!=d['hu']+d['se'] or counts.get('de',0)!=d['de']+d['sx']+d['sw']):disc[src]+=1;print('category check',p[0],prev[3])
                continue
            text=''
            if supp and meas=='X':text='Some groups are suppressed in the original table.'
            if save(p,y,meas,src,total,d,0,text):counters['added']+=1
        for town,rows in districts.items():
            n=len(rows)
            if n!=(5 if town=='Bratislava' else 1 if y==1991 else 4):continue
            values=[sum(ls) for ls in zip(*rows)]
            place=locate(match(town,municipal=True))
            save(place,y,meas,src,values[0],parse(keys,values[1:]),0,'City total from '+str(n)+' urban district row'+('s.' if n>1 else '.'))
        print(src,dict(counters),flush=True)
print('totals differing',mismatches,'1992 major groups differing',disc)
Path('built/poplinks.json').write_text(json.dumps(provenance))
def finalize():
    group=Counter()
    for i,p in list(places.items()):
        if not p[5]:del places[i];continue
        if p[6][0]=='M' and p[0]==p[1]:p[1]=''
        if p[6][0]=='M' and p[0] in ('Budapest','Bratislava','Košice','Cluj-Napoca','Oradea','Sibiu','Satu Mare','Timișoara','Brașov') and p[1] and p[6] not in ('M1900001','M2800001','M5700001','M3700001','M6007000','M4100001','M4700001','M5104000') and not p[7]:
            p[0],p[1]=p[1],p[0]
        p[5].sort(key=lambda row:(row[0],row[1]=='L'))
        for row in p[5]:group[row[0],row[1]]+=1
    print('coverage',len(places),sum(group.values()),sorted(group.items()))
    json.dump(list(places.values()),open('built/census.json','w'),separators=(',',':'),ensure_ascii=False)
finalize()
