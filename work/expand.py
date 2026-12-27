"""Add local returns for the Balkans and the Austrian lands. Run after budapest.py."""
import re, json, os, zipfile, html, io, statistics, csv, sys, unicodedata, math
from collections import Counter, defaultdict
from pathlib import Path
from functools import lru_cache
import pyproj, shapefile
from shapely.geometry import shape
folder=Path('built')
places=json.load(open(('v1' if '--baseline' in sys.argv else 'built')+'/census.json'))
assert not any(r[2].startswith('+') for p in places for r in p[5]),'Requires the base tables before expansion.'
existing={p[6]:p for p in places}
linked={p[7]:p for p in places if p[7]}
links=dict(csv.reader(open('sources.tsv'),delimiter='\t'))
pop=json.load(open(folder/'poplinks.json'))
ext={}
stats=defaultdict(Counter)
country=dict(HR='Croatia',RS='Serbia',ME='Montenegro',BA='Bosnia and Herzegovina',SI='Slovenia',MK='North Macedonia',XK='Kosovo',BG='Bulgaria',AL='Albania',CZ='Czechia',AT='Austria',IT='Italy',PL='Poland',UA='Ukraine',RO='Romania')
def src(code,co,unit,url,method='',collection='Population Statistics'):
    s='+'+code
    v=[collection,country.get(co,co),unit,url,method]
    assert ext.setdefault(s,v)==v
    return s
def dist(a,b):return math.hypot((a[0]-b[0])*76,(a[1]-b[1])*111)
special=str.maketrans({'ł':'l','đ':'dj','ß':'ss','ј':'j','ı':'i','ħ':'h','ø':'o','æ':'ae','œ':'oe'})
@lru_cache(maxsize=400000)
def norm(s):return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',s.lower().translate(special)))
def clean(t):
    return re.sub(r'^(?:(?:město|městys|okres|obvod|obec|vojenský újezd|opština|općina|grad|municipality of|občina|obshtina|komuna e|bashkia e|g\.|gr\.)\s+)+','',t.strip(),flags=re.I)
def one(lst):return lst[0] if len(lst)==1 else None
def center(a):
    if not a:return None
    return tuple(statistics.median(x) for x in zip(*a))
@lru_cache(None)
def gaz(co):
    # Coordinates only. No GeoNames population enters a census return.
    z=zipfile.ZipFile(('ro' if co=='RO' else co)+'.zip')
    main,other,anchors=(defaultdict(list) for i in range(3))
    admin={};rows=[]
    for line in z.open(co+'.txt'):
        r=line.decode().split('\t')
        if r[7] in ('ADM1','ADM2','ADM3'):
            a=clean(r[1]);admin[tuple(r[10:10+int(r[7][-1])])]=a
            anchors[norm(a)].append((float(r[5]),float(r[4])))
        if r[7] in ('PPL','PPLA','PPLA2','PPLA3','PPLA4','PPLC','PPLX','PPLG'):rows.append(r)
    for r in rows:
        names=tuple(admin.get(tuple(r[10:10+i]),'') for i in (1,2,3))
        v=(r[0],r[1],(float(r[5]),float(r[4])),co,tuple(map(norm,names)),r[7],next((u for u in names[::-1] if u),country[co]))
        k=norm(r[1])
        if k:main[k].append(v)
        for a in dict.fromkeys(map(norm,[r[2]]+r[3].split(','))):
            if a and a!=k and len(a)>=3:other[a].append(v)
    return main,other,anchors
def candidates(cos,keys,box=None):
    found={}
    for pos in (0,1):
        for co in cos.split():
            for n in keys:
                for g in gaz(co)[pos].get(n,()):
                    x,y=g[2]
                    if box and not(box[0]<=x<=box[2] and box[1]<=y<=box[3]):continue
                    found.setdefault(g[0],(g,pos))
    return list(found.values())
def resolution(arr,ref,par=(),maxd=32,old=False):
    if not arr:return None
    if ref:arr=[(g,i) for g,i in arr if dist(g[2],ref)<=maxd]
    if not arr:return None
    # Prefer the source's named parent where the modern administrative hierarchy still contains it.
    good=[(g,i) for g,i in arr if set(par).intersection(g[4])]
    if good:arr=good
    elif ref is None and (len(arr)!=1 or arr[0][1] or old):return None
    for pos in (0,1):
        opts=[g for g,i in arr if i==pos]
        if not opts:continue
        if len(opts)==1:return opts[0]
        if not ref:return None
        opts.sort(key=lambda g:dist(g[2],ref))
        a,b=[dist(q[2],ref) for q in opts[:2]]
        if a<2.5 and b>7 or a<maxd*.5 and b>a+maxd*.55:return opts[0]
        return None
def indexLocal():
    d=defaultdict(list)
    for p in places:
        if p[6][0] not in 'MH' or p[7]:continue
        for n in {p[0],p[1]}:
            if n:d[norm(n)].append(p)
    return d
unlinked=indexLocal()
def spot(g):
    i,name,xy,co,_,_,region=g
    if i in linked:return linked[i]
    p=one([q for q in unlinked.get(norm(name),[]) if not q[7] and dist(xy,q[3:5])<3])
    if not p:p=[name,'',region,*xy,[],co+i,i]
    p[7]=i;linked[i]=p
    return p
def add(p,s,y,m,total,d,row,where):
    if total<=0 or sum(d.values())!=total or not d or max(d.values())<=0 or min(d.values())<0 or d.get('su')==total:
        stats[s]['balance']+=1;return
    for r in p[5]:
        if r[0]!=y:continue
        if r[1]==m or r[3]!=total:
            stats[s]['overlap' if r[3]==total else 'conflict']+=1
            return
    pairs=[u for k,v in sorted(d.items(),key=lambda kv:-kv[1]) if v>0 for u in (k,v)]
    p[5].append([y,m,s,total,pairs,row,where])
    if p[6] not in existing:places.append(p);existing[p[6]]=p
    stats[s]['kept']+=1

specs=[]
def table(co,f,keys,unit='Settlement'):
    specs.append((co,f,keys.split(),unit))
for t in (1961,1971,1981):table('YU','yugoslavia-ethnic-loc'+str(t),'sr hr mu sl mk me al hu rm yu ot')
table('YU','yugoslavia-ethnic-loc1991','sr me mu hu rm hr sk al mk ro bg bu rt tr vl sl de ua cz ru so pl jw gr ot yu ra ud na')
table('BA','yugoslavia-ethnic-loc1991-bosnia','mu sr hr yu ot')
table('HR','yugoslavia-ethnic-loc1991-croatia','hr sr mu yu ot')
table('MK','yugoslavia-ethnic-loc1991-macedonia','mk tr rm sr al vl ot')
table('HR','yugoslavia-lang-loc1991-croatia','hr sc sr it hu sl al cz rm mk sk rt ua ot na')
table('RS','yugoslavia-lang-loc1991-serbia','sc hu rm vl sk al ro mk bg rt tr sl de ua ru cz gr ot na')
table('YU','yugoslavia-lang-oldcomm1921','sc sl de hu al roar tr cslo rt ru pl it fr en ou','Historic commune')
table('YU','yugoslavia-ethnic-oldcomm1948','sr hr sl mk um al hu me vl tr sk it rm ro bg de cz rua ru ou','Local committee')
for co,s,k in [('BA','bosnia','rua cz pl ru'),('HR','croatia','skcz it hu de'),('SI','slovenia','hu de it at'),('MK','macedonia','tr al rm vl'),('ME','montenegro','al ru it cz'),('RS','centralserbia','bg al vl tr'),('XK','kosovo','al tr')]:
    table(co,'yugoslavia-ethnic-oldcomm1953-'+s,'sr hr sl mk me yud '+k+' osl onsl','Historic commune')
table('ME','montenegro-ethnic-loc2003','me sr bs mu al hr rm mk sl hu ru eg it de yu ot ra ud na')
table('ME','montenegro-ethnic-loc2011','me sr bs mu al rm hr eg ru mk sl hu go it de tr sme mes mum mem mub bum bn yu ot ra ud')
table('ME','montenegro-ethnic-loc2023','me sr bs mu al ru rm hr ua tr eg mk by de go sl hu ta sme mes mem mum bn yu ra onat refuse ot')
table('ME','montenegro-lang-loc2011','sr me bn bs al rm hr ru mk hu en de sl ro scr hrs sme mes ot rlang native refuse')
table('ME','montenegro-lang-loc2023','sr me bn bs al ru rm ua hr tr mk en de by go scr hrs mes sme mefour bok yu olang native refuse ot')
table('MK','macedonia-ethnic-loc1994','mk al tr rm vl sr ot')
table('MK','macedonia-ethnic-loc2002','mk al tr rm vl sr bs ot')
table('MK','macedonia-lang-loc2002','mk al tr rm vl sr bs ot')
table('MK','macedonia-ethnic-loc2021','mk al tr rm vl sr bs ot ud na admin')
for y in [2011,2024]:table('XK','kosovo-ethnic-loc'+str(y),'al sr bs tr rm ash eg go ot '+('ud na' if y==2011 else 'refuse'))
table('XK','kosovo-lang-loc2011','al sr bs tr rm ot na')
table('BG','bulgaria-ethnic-loc2011','bg tr rm ot ud noans')
table('AL','albania-ethnic-comm2011','al gr rm ar mk eg me ot refuse na','Commune')
table('AL','albania-lang-comm2011','al gr mk rm ot na','Commune')
table('RS','serbia-lang-loc2002','sr hu bn rm al sk vl ro hr bg mk ot na')
table('RS','serbia-lang-loc2011','sr hu bn rm sk vl ro hr bg mk rt al bu ru me sl de ot ud na')
table('RS','serbia-lang-loc2022','sr hu bn rm al sk vl ro hr ru rt mk bg bu me ua de sl ot ud na')
table('SI','slovenia-ethnic2002','sl ot it hu rm ud refuse na','Municipality')
table('SI','slovenia-lang2002','sl al bn hr it hu mk de rm sr scr ot na','Municipality')
table('HR','croatia-ethnic2001','hr sr bs it hu al sl cz rm me sk mk de rt ua ru jw pl ro bg tr at vl ot ra ud na','Municipality')
table('HR','croatia-ethnic2021','hr sr bs rm al it hu cz sl sk mk me de ua ru rt pl jw tr at ro bg vl ot ra fa nc ud na','Municipality')
table('HR','croatia-lang-loc2011','hr sr it al bn rm hu sl scr cz sk mk hrs de ru rt ua ro me pl tr bg heb vl ot na')
table('BA','bosnia-lang-loc2013-fbih','bn sr hr ot na')
table('CZ','czechia-lang-loc2021','cz mo si sk ua ru vi pl en de hu cn rm combo na','Municipality')
for co,code,keys in [('BA','BA2013','bs sr hr bn mu bh yu me or rm al ua tr sl mk ot ud na'),('HR','HR2011','hr sr bs it al rm hu sl cz sk me mk de rt ua ru pl jw ro tr bg at vl ot ra fa nc ud na'),('RS','RS2002','sr hu bs rm hr me al sk vl ro mk bg bu mu rt ua sl go de ru cz yu ot ra ud na'),('RS','RS2011','sr hu rm bs hr sk me vl ro mk mu bg bu rt go al ua de sl ru yu ot ra ud na'),('RS','RS2022','sr hu bs rm al sk hr ro vl me mk mu bg rt bu ru go ua sl de yu ot ra ud na')]:
    table(co,pop[code].split('/')[-1][:-4],keys)


tag=re.compile('<[^>]+>')
def txt(t):return html.unescape(tag.sub('',t)).strip()
def numeric(v):return v.isdecimal()
def parse(vs,keys):
    if len(vs)!=len(keys)+1 or not numeric(vs[0]):return None
    n=int(vs[0])
    if not n:return None
    d={k:int(v) if numeric(v) else 0 for k,v in zip(keys,vs[1:])}
    if not sum(d.values()) or sum(d.values())>n:return None
    if sum(d.values())<n:
        if not any(w in ('…','...','z','Z','*') for w in vs[1:]):return None
        d['su']=n-sum(d.values())
    return n,d
def section(title,year,last):
    s=norm(title)
    if year==1921:
        if s in ('severnasrbija','srbija','okrugprijepolje','okrugraska'):return 'RS'
        if s in ('okrugberane','okrugbijelopolje','okrugplevlje','crnagora'):return 'ME'
        if s in ('okrugbitolj','okrugbregalnica','okrugkumanovo','okrugohrid','okrugskoplje','okrugtetovo','okrugtikves'):return 'MK'
        if s in ('okrugkosovo','okrugzvecane','okrugmetohija','okrugprizren'):return 'XK'
        if s=='bosnaihercegovina':return 'BA'
        if s=='dalmacija' or s.startswith('hrvatska') or s=='medjumurje':return 'HR'
        if s=='slovenijasaprekmurjem':return 'SI'
        if s in ('banatbackaibaranja','zemungrad','zupanijasrijem'):return ''
        return last
    if 'vojvodina' in s:return '' if year==1948 else 'RS'
    if 'kosov' in s or 'akmoblast' in s:return '' if year==1991 else 'XK'
    if 'slovenija' in s:return 'SI'
    if 'bosnaihercegovina' in s:return 'BA'
    if 'makedonija' in s:return 'MK'
    if 'hrvatska' in s:return 'HR'
    if 'crnagora' in s:return 'ME'
    if 'srbija' in s:return 'RS'
    return last
def tname(s):
    k=norm(clean(s))
    return {'beograd':'belgrade','praha':'prague','plzen':'pilsen','titograd':'podgorica','titovauzice':'uzice','titovouzice':'uzice','titovovelenje':'velenje','titovveles':'veles','titovavrbas':'vrbas','pristina':'pristina','tirane':'tirana','sofija':'sofia'}.get(k,k)
# Tables that explicitly split the same settlement into urban parts. Verify every component before summing.
capital=re.compile(r'^(Beograd|Zagreb|Skopje|Sarajevo|Ljubljana|Split|Rijeka)\s*[- /(]*(?:DIO|DEO|DEL|-(?= ))',re.I)
def parseTable(base,stem,keys,unit):
    link='https://pop-stat.mashke.org/'+stem+'.htm'
    f=next(k for k,u in links.items() if u==link)
    y=int(re.search(r'\d{4}',stem)[0]);m='L' if '-lang' in stem else 'N'
    multi=base=='YU'; co='' if multi else base
    groups=defaultdict(list); parent=''; block=0
    sums=defaultdict(list)
    skip=1 if stem.startswith('kosovo-') or stem in ('yugoslavia-ethnic-loc1981','yugoslavia-ethnic-loc1991','yugoslavia-lang-loc1991-croatia','yugoslavia-lang-loc1991-serbia') else 0
    for j,line in enumerate(open(f),1):
        if line.startswith('<tr><th>'):
            h=line.split('<th class=n>')[0]
            parent=clean(txt(h.split('<th>')[-1]))
            block+=1
            if (multi or stem=='yugoslavia-lang-loc1991-serbia') and '<a>' in h:co=section(parent,y,co)
            continue
        if not co or not line.startswith('<tr><td>'):continue
        row=line.split('<td class=n>')
        name=txt(row[0].split('<td>')[-1])
        if name.startswith('-') or not name:continue
        name=clean(name)
        if base=='HR' and unit=='Municipality' and norm(parent)=='zagreb':continue
        if co=='BG' and 'stolicnaobstina' in norm(parent) and '<b>' in row[0]:continue
        if co=='CZ' and re.search(r'^(Praha|Brno|Ostrava|Plzeň) [-0-9]',name):continue
        if co=='RS' and y==1991 and 'kosovo' in norm(parent):continue
        if co=='RS' and y in (2002,2011,2022) and name.startswith(('Beograd (','Novi Sad (','Niš (')):continue
        if co=='RS' and y==2002 and ' - deo' in name:continue
        if 'procena' in norm(name) or name.endswith(' P') or name.endswith(' (vlerësim)'):continue
        vals=[txt(q) for q in row[1+skip:]]
        num=parse(vals,keys)
        part=capital.match(name)
        if part and y>=1961 and (y<2000 or co=='MK' or co=='BA' and name=='SARAJEVO DIO'):
            sums[co,part[1].title()].append((num,j))
            continue
        if not num:continue
        n,d=num
        groups[co,block,parent].append((name,n,d,j,''))
    for (co,name),ls in sums.items():
        if len(ls)<2 or any(not v for v,j in ls):continue
        d=Counter()
        for (n,v),j in ls:d.update(v)
        groups[co,-1,name].append((name,sum(d.values()),dict(d),ls[0][1],f' · sum of {len(ls)} city parts'))
    pending=defaultdict(list);seen=Counter()
    for (co,block,par),rows in groups.items():
        s=src(co+str(y)+m,co,unit,link,'yu' if stem.startswith('yugoslavia') else 'pop')
        pkeys=[tname(par)]
        if '-' in par:pkeys.extend(tname(t) for t in par.split('-'))
        pkeys=[k for k in pkeys if k]
        opts=[];points=[]
        for name,n,d,j,desc in rows:
            ks=[tname(name)]
            if co=='BG':
                # The publisher uses scientific Latin transliteration. Also test the Bulgarian official romanization.
                ks.append(norm(name.lower().translate(str.maketrans({'č':'ch','š':'sh','ž':'zh','h':'h','ă':'a','j':'y','c':'ts'})).replace('iya','ia')))
            if co=='HR' and ' - ' in name and y==2011:ks.append(tname(name.split(' - ')[0]))
            a=candidates(co,ks)
            if n>30000:
                big=[q for q in a if q[0][5].startswith(('PPLA','PPLC'))]
                if big:a=big
            if len(a)==1 and not a[0][1]:points.append(a[0][0][2])
            opts.append((name,n,d,j,a,desc))
        ref=None
        if co!='SI' or y!=2002:
            if len(points)>=3:
                mid=center(points);near=[pt for pt in points if dist(pt,mid)<32]
                if len(near)>=3 and len(near)>len(points)/2:ref=center(near)
            if not ref and pkeys and not (co=='AL' or y==2002 and co=='SI'):
                ad=one(gaz(co)[2].get(pkeys[0],[]))
                pa=candidates(co,[pkeys[0]])
                cap=one([g[2] for g,i in pa if g[5].startswith(('PPLA','PPLC'))])
                if ad or cap:ref=ad or cap
                elif len(pa)==1 and not pa[0][1]:ref=pa[0][0][2]
        if co=='SI' and y==2002 or co=='AL' or co=='HR' and unit=='Municipality':ref=None
        for name,n,d,j,a,desc in opts:
            g=resolution(a,ref,pkeys,50 if unit!='Settlement' or y<=1953 else 37)
            if g is None:
                if n>50000:print('Not located',co,y,m,name,par,n)
                stats[s]['ambiguous or missing']+=1;continue
            if y==1991 and co=='RS' and not (g[2][1]>42.1):continue
            # Avoid historical Prekmurje municipalities overlapping the finer TK series.
            if co=='SI' and y in (1921,1948) and g[2][0]>16 and g[2][1]>46.49:continue
            pending[s,g[0]].append((g,n,d,j,(name+(' · '+par if par and norm(name)!=norm(par) else '')+desc)))
    for (s,i),lst in pending.items():
        if len(lst)!=1:stats[s]['nonunique']+=len(lst);continue
        g,n,d,j,txt1=lst[0]
        p=spot(g)
        add(p,s,y,m,n,d,j,txt1)
    print(stem,sum(stats[k]['kept'] for k in {q[0] for q in pending}),flush=True)
for spec in specs:parseTable(*spec)


# Southern Balkans. Each input has a distinct hierarchy and order of columns.
def greek_and_bulgarian():
    # Historical municipal names are often in the genitive. Use the named seats for
    # selected Greek towns and exact Greek administrative aliases elsewhere.
    grseats='''Athinéon 264371
Aharnón 265488
Lavreotikís 258543
Pireós 255274
Megaréon 257365
Elefsínos 262752
Salamínos 254144
Levadhéon 258463
Thivéon 252910
Mesolonġíu 257186
Agriníu 265560
Halkidhéon 260133
Lamiéon 258620
Pagasón 251833
Larísis 258576
Kardhítsis 260989
Trikkéon 252664
Zakinthíon 251280
Kerkiréon 2463679
Argíon 264670
Nafpliéon 256637
Tripóleos 252601
Egiéon 265500
Amaliádhos 265252
Letrínon 255229
Patréon 255683
Spartiatón 253394
Kalamón 261604
Dhrámas 736364
Verías 733905
Naúsis 735030
Thessaloníkis 734077
Kavállas 735861
Kozánis 735563
Giannitsón 733776
Edhéssis 736357
Serrón 734330
Florínis 736229
Poligíru 734517
Artéon 264559
Ioannitón 261779
Prevézis 254698
Mitilínis 256866
Vrondádhon 251606
Híu 259973
Iraklíu 261745
Rethímnu 254352
Haníon 260114
Aleksandhrupóleos 736928
Dhidhimotíhu 736447
Komotinís 735640
Ksánthis 733840'''
    seats={norm(a):b for a,b in (x.split()for x in grseats.splitlines())}
    def native(s):return ''.join(c for c in unicodedata.normalize('NFD',s.lower())if c.isalpha()).replace('ς','σ')
    for co,level,ser in [('GR','ADM3',[
        (1907,'gr al ar it tr ts wr ou'),(1920,'gr al ar tr it rm jes ru de fr en bg ro am sr ab mk hu nl pt cz sv jp ot ud'),(1928,'gr tr mk jes am ar al bg rm ru it en ot')]),
        ('BG','ADM2',[(1926,'bg ru sr osl tr rm ro jw am gr ta onsl ud'),(1956,'bg mk ru osl tr rm am gr jw ta ro onsl'),(2021,'bg tr rm ot cant refuse na')])]:
        country['GR']='Greece'
        unitIndex=defaultdict(dict);seatIndex=defaultdict(dict);ids={}
        for line in zipfile.ZipFile(co+'.zip').open(co+'.txt'):
            r=line.decode().split('\t')
            if r[7]==level:
                index=unitIndex
            elif r[7].startswith('PPL') and r[7]!='PPLX':index=seatIndex
            else:continue
            val=(r[0],re.sub(r'^(Dimos|Obshtina) ','',r[1]),(float(r[5]),float(r[4])),co,(),r[7],country[co])
            ids[r[0]]=val
            for nm in [r[1],r[2]]+r[3].split(','):
                k=native(re.sub(r'^(Δήμος|Община|Obshtina) ','',nm))
                if len(k)>=3:index[k][r[0]]=val
        for y,keys in ser:
            m='L' if co=='GR' else 'N'
            f='bal/'+('greece-lang' if co=='GR' else 'bulgaria-ethnic')+str(y)+'.htm'
            unit='City' if co=='BG' and y!=2021 else 'Municipality'
            s=src(co+str(y)+m,co,unit,links[f],'gr' if co=='GR' else 'pop')
            batch=defaultdict(list)
            for j,line in enumerate(open(f),1):
                if not line.startswith('<tr><td>'):continue
                row=line.split('<td class=n>')
                txts=[txt(t) for t in row[0].split('<td>')[1:]]
                if len(txts)!=2:continue
                local,name=txts
                if co=='GR':
                    if y==1907 and '<b>' in row[0] or y!=1907 and 'Dhímos ' not in name:continue
                    local=local.replace('- Δῆμος ','').split(' (')[0]
                    name=name.replace('- Dhímos ','').split(' (')[0]
                    g=ids.get(seats.get(norm(name))) or one(list(unitIndex[native(local)].values()))
                else:
                    if y!=2021 and not name.startswith('gr. '):continue
                    local,name=local.replace('гр. ',''),name.replace('gr. ','')
                    a=list(seatIndex[native(local)].values())
                    g=one([q for q in a if q[5].startswith(('PPLA','PPLC'))]) or one(a)
                    if y==2021:
                        if local=='Столична':g=ids['727011']
                        ad=one(list(unitIndex[native(local)].values()))
                        if not g or g[5]=='PPL' or ad and dist(ad[2],g[2])>30:g=ad
                    elif g and g[5]=='PPL':continue
                if not g:continue
                nd=parse([txt(q)for q in row[1:]],keys.split())
                if nd:batch[g[0]].append((g,j,nd,name))
            for ls in batch.values():
                if len(ls)!=1:continue
                g,j,nd,name=ls[0];p=spot(g)
                add(p,s,y,m,*nd,j,name+' · '+unit.lower())
            print(s,stats[s],flush=True)
greek_and_bulgarian()


# Transcriptions published by europeanpeoplesatlas.org, CC BY 4.0.
# Use the full enumeration and keep foreigners / people without a reported
# language separate. Never turn a religious affiliation into a language.
from shapely import STRtree, Point
districts=[]; districtIDs=[]
for r in shapefile.Reader('sh/District').iterShapeRecords():
    districts.append(shape(r.shape.__geo_interface__))
    districtIDs.append('A'+r.record[0])
atTree=STRtree(districts)
project=pyproj.Transformer.from_crs(4326,3857,always_xy=True).transform
def district(xy,lands):
    pt=Point(*project(*xy));ids=atTree.query(pt,predicate='intersects')
    matches=[districtIDs[i] for i in ids if districtIDs[i] in existing and existing[districtIDs[i]][2] in lands]
    return one(matches)
def shp(path,prefix,epsg):
    z=zipfile.ZipFile(path);prefix=next(k[:-4] for k in z.namelist() if prefix in k and k.endswith('.shp'))
    data=shapefile.Reader(**{ext:io.BytesIO(z.read(prefix+'.'+ext)) for ext in ('shp','dbf','shx')})
    ll=pyproj.Transformer.from_crs(z.read(prefix+'.prj').decode() if epsg==3035 else epsg,4326,always_xy=True).transform
    for r in data.iterShapeRecords():
        geom=shape(r.shape.__geo_interface__)
        pt=geom.representative_point()
        yield r.record.as_dict(),tuple(round(v,5) for v in ll(pt.x,pt.y)),geom.area
epa='Peoples of Europe · census transcription'
counts=defaultdict(Counter)
def remember(p,s,y,n,d,row,where,di=None):
    if any(r[0]==y for r in p[5]):stats[s]['overlap']+=1;return
    add(p,s,y,'U',n,d,row,where)
    if di and p[5] and any(r[2]==s for r in p[5]):counts[di][s]+=n
def czech(land,files):
    s=src(land[:3]+'10',land,'Municipality',links['east/'+files[-1]+'.zip'],'cz',epa)
    units=defaultdict(list)
    for f in files:
        for r,xy,area in shp('east/'+f+'.zip','cadastral',5514):
            if r['UNIT_ID']:units[r['UNIT_ID']].append((area,r,xy))
    z=zipfile.ZipFile('east/'+files[-1]+'.zip')
    rows={r['id_1910']:r for r in csv.DictReader(io.StringIO(z.read(next(t for t in z.namelist() if t.endswith('_municipalities.csv') and 'UNMATCHED' not in t)).decode('utf-8-sig')))}
    for code,vals in units.items():
        area,r,xy=max(vals,key=lambda it:it[0])
        if r['N_MUNI']!=1 or code not in rows or code not in ('BOH0001','MOR0001') and any(a['STATUS']!='assigned' or a['CONF'] not in ('A','B','C') for _,a,_ in vals):
            stats[s]['group or low confidence']+=1;continue
        row=rows[code]
        if row['check']!='ok' or r['CHECK']!='ok' or int(row['total'])!=r['TOTAL']:continue
        d={k:int(row[f]) for k,f in zip(('de','csm','ot','foreign'),('german','czech','other_lang','foreigners'))}
        if sum(d.values())!=r['TOTAL'] or r['TOTAL']<=0:continue
        names=list(dict.fromkeys([a['KU_NAZEV'] for _,a,_ in sorted(vals,key=lambda o:-o[0])]))
        ns=[r.get('NAME_TODAY') or '',row['name_cs'],row['name_de']]+names
        arr=candidates('CZ',list(map(norm,ns)))
        close=[g for g,i in arr if dist(g[2],xy)<3]
        best=one(close)
        if code=='BOH0001':best=next(g for g in gaz('CZ')[0]['prague'] if g[0]=='3067696')
        if code=='MOR0001':best=next(g for g in gaz('CZ')[0]['brno'] if g[0]=='3078610')
        name=names[0] if not r.get('NAME_TODAY') else r['NAME_TODAY']
        if code=='BOH0001':name='Praha'
        if code=='MOR0001':name='Brno'
        if not name or not (11.9<xy[0]<19 and 48.47<xy[1]<51.2):continue
        if best and best[0] in linked and not any(rr[0]==1910 for rr in linked[best[0]][5]):p=spot(best)
        else:p=[name,'',land,*xy,[],code,'']
        if not p[1] and row['name_de'] and norm(row['name_de'])!=norm(p[0]) and row['name_de']!='(name not read)' and row['name_de']!=row['name_cs']:p[1]=row['name_de']
        desc=code+' · '+(row['court_district'] or row['political_district'])
        remember(p,s,1910,r['TOTAL'],d,int(row['page_pdf']),desc,district(xy,[land]))
    print(land,stats[s],flush=True)
czech('Bohemia',['bohemia-1910-part1of2','bohemia-1910-part2of2'])
czech('Moravia',['moravia-1910'])
def lang(r):
    keys={'german':'de','polish':'pl','ruthenian':'rt','romanian':'ro','other':'ot','magyar':'hu','slovak_czech':'skcz','slovene':'sl','serbocroat':'sc','italian':'itl','czech':'csm'}
    if not r['total'].isdigit() or int(r['total'])<=0:return None
    n=int(r['total'])
    if re.search('flagged|uncertain|illegib|unresolved|mismatch|error|failed',r['note'],re.I):return None
    d={keys[k[5:]]:int(v) for k,v in r.items() if k.startswith('lang_') and v and v.isdigit()}
    if r.get('volume')=='bukowina':
        # The Polish and Magyar counts are footnotes breaking out 'other'.
        d['ot']=d.get('ot',0)-d.get('pl',0)-d.get('hu',0)
        if d['ot']<0:return None
    if not d or sum(d.values())<=0:return None
    if 'foreigners' in r:d['foreign']=int(r['foreigners'] or 0)
    elif n>sum(d.values()):d['unlang']=n-sum(d.values())
    if sum(d.values())!=n:return None
    return n,d
def variants(name):
    name=re.sub(r'^([IVX]+\. )?(GB\. |Stadt mit eigenem Statut: |Gerichtsbezirk )?','',name)
    vals=re.split(r', | / | \[|\]|\s+\(',name)
    keys=[]
    for q in vals:
        if q.endswith(')') or not q:continue
        x=norm(re.sub(r'^St\.\s*','Sankt ',q))
        if x and x not in keys:keys.append(x)
    return keys
def galicia():
    # 1910 cadastre is a locational aid for 1900. No demographic data are borrowed from 1910.
    courts={r['DC']:norm(r['N1910']) for r,_,_ in shp('east/gal8.zip','_DC',3035)}
    names=defaultdict(list);byCourt=defaultdict(list)
    for f in (9,10):
        for r,xy,area in shp(f'east/gal{f}.zip','_CmC_part',3035):
            for k in dict.fromkeys(norm(r[f'N1910_{i}']) for i in (1,2)):
                if k and k!='nonexist':names[k].append((xy,courts.get(r['DC']),r['CmC']))
            byCourt[courts.get(r['DC'])].append(xy)
    s=src('Gal00','Galicia','Municipality',links['east/galicia-1900.csv'],'gal',epa)
    rows=[r for r in csv.DictReader(open('east/galicia-1900.csv')) if r['level']=='gemeinde']
    refs=defaultdict(list);pending=defaultdict(list)
    for r in rows:
        a=names.get(variants(r['name'])[0],[])
        if len(a)==1:refs[r['court']].append(a[0][0])
    for j,r in enumerate(rows):
        if not lang(r):continue
        ks=variants(r['name']);par=variants(r['court'] or r['district'])
        arr=list({v[-1]:v for k in ks for v in names.get(k,[])}.values())
        ref=center(refs[r['court']]) if r['court'] and len(refs[r['court']])>=4 else next((center(byCourt[k]) for k in par if k in byCourt),None)
        loc=one([q for q in arr if q[1] in par])
        if not loc and ref:loc=one([q for q in arr if dist(q[0],ref)<28])
        if 'lemberg' in ks:
            xy=next(g[2] for g in gaz('UA')[0]['lviv'] if g[0]=='702550');id0='G702550'
        elif loc:xy,ct,id0=loc
        else:
            g=resolution(candidates('PL UA',ks,[18.8,47.55,26.8,50.9]),ref,par,25)
            if not g or not district(g[2],['Galicia']):continue
            xy=g[2];id0='G'+g[0]
        if not district(xy,['Galicia']):continue
        name,_,a=r['name'].partition(', ')
        if 'lemberg' in ks:name,a='Lviv','Lwów · Lemberg'
        if 'krakau' in ks:name,a='Kraków','Krakau'
        p=[name,a if a!=name else '','Galicia',*xy,[],'GAL'+id0,'']
        pending[xy].append((p,r))
    for lst in pending.values():
        if len(lst)!=1:continue
        p,r=lst[0]
        remember(p,s,1900,*lang(r),int(r['pdf_page']),r['name']+' · '+(r['court'] or r['district']))
    print('Galicia',stats[s],flush=True)
galicia()


def alpine(land,cos,lands,year=1910):
    file='east/'+land+'-'+str(year)+'.csv';geo=land.replace('-',' ').title().replace('Tyrol Vorarlberg','Tyrol and Vorarlberg').replace('Littoral','Austrian Littoral')
    def key(unit):
        code=''.join(w[:4]for w in land.split('-'))+str(year)[-2:]+unit[0]
        return src(code,geo,unit,links[file],'buk' if year==1900 else 'alps',epa)
    group=[];current=None
    for j,r in enumerate(csv.DictReader(open(file)),2):
        if r['level']=='gemeinde':
            current=[r,[]];group.append(current)
        elif r['level']=='ortschaft' and current and year==1910:current[1].append(r)
        else:current=None
    cache={}
    def cand(ks):
        k=tuple(ks)
        if k not in cache:
            inside=[]
            for g,i in candidates(cos,ks):
                di=district(g[2],lands)
                if di:inside.append((g,i))
            cache[k]=inside
        return cache[k]
    # Historical judicial district names and the spatial distribution of unambiguous rows
    # supply a local reference even after the modern spelling or state has changed.
    anchors=defaultdict(list);courts={}
    def ref(r):
        q=r['court'] or r['district']
        return courts.get(q)
    for r,small in group:
        court=r['court'] or r['district']
        for q in [r]+small:
            a=cand(variants(q['name']))
            if len(a)==1 and not a[0][1]:anchors[court].append(a[0][0][2])
        if court not in courts:
            aa=cand(variants(court))
            courts[court]=one([g[2] for g,i in aa if g[5].startswith(('PPLA','PPLC'))]) or one([g[2] for g,i in aa])
    for q,points in anchors.items():
        if len(points)<3:continue
        mid=center(points);ls=[pt for pt in points if dist(pt,mid)<30]
        if len(ls)>=3 and len(ls)>len(points)*.5:courts[q]=center(ls)
    pending=defaultdict(list)
    for r,small in group:
        mid=ref(r)
        a=cand(variants(r['name']))
        if int(r['total'] or 0)>6000:
            major=[(g,i)for g,i in a if g[5].startswith(('PPLA','PPLC'))]
            if major:a=major
        g=resolution(a,mid,variants(r['court']),33)
        if not g and len(a)==1 and a[0][0][5].startswith(('PPLA','PPLC')) and (not mid or dist(a[0][0][2],mid)<44):g=a[0][0]
        if year==1900 and r['name'].startswith('Czernowitz,'):g=next(v for v in gaz('UA')[0]['chernivtsi'] if v[0]=='710719')
        local=g[2] if g else mid
        # A statutory city's subdivisions must not replace its city total.
        sub=[]
        if small and 'Stadt' not in r['district'] and 'Statut' not in r['note'] and not any('Stadtteil' in t['note'] for t in small):
            for t in small:
                if not lang(t) or re.search('Militär|Stadtbezirk|Stadtteil',t['name']):continue
                h=resolution(cand(variants(t['name'])),local,variants(r['name']),17 if g else 30)
                if h:sub.append((h,t))
        if sub:
            for h,t in sub:pending[h[0]].append((h,t,'Settlement',r['name']))
        elif g and lang(r):pending[g[0]].append((g,r,'Municipality',r['court']))
    for i,ls in pending.items():
        if len(ls)!=1:continue
        g,r,unit,par=ls[0]
        n,d=lang(r);p=spot(g)
        if any(t[0]==year for t in p[5]):continue
        if not p[1] and ',' in r['name'] and norm(r['name'].split(',')[0])!=norm(p[0]):p[1]=r['name'].split(',')[0]
        page=int(re.search(r'\d+',r.get('pdf_page',r.get('page','0')))[0])
        where=r['name']+(' · '+par if par and par!=r['name'] else '')
        remember(p,key(unit),year,n,d,page,where,district(g[2],lands) if year==1910 else None)
    print(geo,[(key(t),stats[key(t)]) for t in ('Settlement','Municipality')],flush=True)
for nm,cos,lands in [
 ('carniola','SI IT',['Carniola']),('carinthia','AT SI IT',['Carinthia']),('dalmatia','HR ME',['Dalmatia']),
 ('littoral','SI HR IT',['Istria','Gorizia and Gradisca','Triest']),('lower-austria','AT CZ',['Lower Austria']),
 ('styria','AT SI',['Styria']),('tyrol-vorarlberg','IT AT',['Tyrol','Vorarlberg'])
]:alpine(nm,cos,lands)
alpine('bukovina','RO UA',['Bukovina'],1900)
# For areas without matched localities, a complete set of judicial districts
# can replace the coarser political district. Require a political total check.
def courts():
    inv=pyproj.Transformer.from_crs(3857,4326,always_xy=True).transform
    def normcourt(q):
        q=q.lower().replace('ä','ae').replace('ö','oe').replace('ü','ue').replace('st. ','sankt ')
        return norm(re.split(r'[/\[(]',q)[0].strip())
    gs=defaultdict(list);names=defaultdict(set)
    for r in shapefile.Reader('sh/gerichtsbezirk',encodingErrors='replace').iterShapeRecords():
        rec=r.record;di='A'+rec['ID_Distric']
        if di in counts or di not in existing:continue
        region=rec['ID_Region']
        if region not in ['101','102','103','104','107','108']:continue
        cid=str(int(rec['ID_1']))
        gs[di,cid].append(shape(r.shape.__geo_interface__))
        names[region,normcourt(rec['NAME'])].add((di,cid))
    for file,regions in [('upper-austria',['102']),('lower-austria',['101']),('salzburg',['103']),('tyrol-vorarlberg',['107','108']),('styria',['104'])]:
        link='east/'+file+'-1910.csv'
        hits=defaultdict(list)
        s=src(file+'10C',file.replace('-',' ').title(),'Judicial district',links[link],'court',epa)
        for r in csv.DictReader(open(link)):
            if r['level']!='court' or not lang(r):continue
            a=one([q for region in regions for q in names[region,normcourt(r['court'])]])
            if a:hits[a[0]].append((a[1],r))
        for di,ls in hits.items():
            if len(ls)<2 or len(set(i for i,r in ls))!=len(ls):continue
            if len(ls)!=sum(q==di for q,i in gs):continue
            if sum(int(r['total'])-int(r['foreigners'] or 0)for i,r in ls)!=existing[di][5][0][3]:continue
            for cid,r in ls:
                pt=max(gs[di,cid],key=lambda g:g.area).representative_point()
                xy=tuple(round(v,5) for v in inv(pt.x,pt.y))
                p=[r['court'],'',existing[di][2],*xy,[],'J'+cid,'']
                remember(p,s,1910,*lang(r),int(re.search(r'\d+',r['page'])[0]),r['district']+' · '+r['court'],di)
        print(s,stats[s],flush=True)
courts()


# In the detailed view suppress a district symbol whenever its interior contains local returns.
# A separate switch restores the original uniform district view.
print('District defaults',len(counts),'replaced')
used={s for s,v in stats.items()if v['kept']}
for p in places:p[5].sort(key=lambda r:(r[0],r[1]=='L'))
for key,v in [('census',places),('ext',{k:v for k,v in ext.items() if k in used}),('detailDistricts',sorted(counts))]:
    (folder/(key+'.json')).write_text(json.dumps(v,ensure_ascii=False,separators=(',',':')))
Path('crosscheck.json').write_text(json.dumps(stats,indent=2,sort_keys=True))
print('Added',sum(t['kept'] for t in stats.values()),'mapped',len(places))

