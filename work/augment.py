"""Add local censuses to the atlas, after expand.py. See atlas-notes.md."""
from pathlib import Path
import math,unicodedata,re,html,json,zipfile,sys,csv,os,statistics
from collections import Counter,defaultdict,namedtuple
from functools import lru_cache
import numpy as np
from scipy.spatial import cKDTree

output=Path('built')
base=Path('v4/built') if '--baseline' in sys.argv else output
links=dict(csv.reader(open('sources.tsv'),delimiter='\t'))
if '--baseline' in sys.argv:
    links.update(csv.reader(open('v4/inputs.tsv'),delimiter='\t'))
    links.update(csv.reader(open('v5/obtained.tsv'),delimiter='\t'))
used=set()
def sourcepath(file):
    used.add(file)
    return links[file]
places=json.loads((base/'census.json').read_text())
ext=json.loads((base/'ext.json').read_text())
before=len(places)
byid={p[6]:p for p in places}
linked=defaultdict(list)
for p in places:
    if p[7]:linked[str(p[7])].append(p)
    if p[6].startswith('GALG'):linked[p[6][4:]].append(p)
stats=defaultdict(Counter)
catalog={}
def source(code,area,unit,file,year,measure='N',kind='table',publisher='Population Statistics',note='',url=''):
    assert code not in ext
    link=sourcepath(file)
    ext[code]=[publisher,area,unit,url or link,kind,note]
    catalog[code]=(year,measure,link)
    return code
def save(p,code,n,d,j,detail=''):
    p=byid.get(p[6],p)
    t,m,_=catalog[code]
    multi=(m=='X' or ext[code][4]=='manylang')
    shares=ext[code][4] in ('shares','rounded')
    invalid=(abs(sum(d.values())-10000)>(40 if ext[code][4]=='rounded' else 1) if shares else (not multi and sum(d.values())!=n) or d.get('su')==n)
    if n<=0 or not d or min(d.values())<0 or not 0<max(d.values())<=(10000 if shares else n) or invalid:
        stats[code]['balance']+=1;return False
    for r in p[5]:
        if r[0]==t and (r[1]==m or r[3]!=n):
            stats[code]['overlap' if r[3]==n else 'conflict']+=1;return False
    vals=[a for k,v in sorted(d.items(),key=lambda z:-z[1]) if v for a in (k,v)]
    p[5].append([t,m,code,n,vals,j,detail])
    if p[6] not in byid:
        places.append(p);byid[p[6]]=p
        if p[7]:linked[str(p[7])].append(p)
    stats[code]['kept']+=1
    return True
def tablerows(file):
    # The source puts one row on each physical line and omits HTML end tags.
    for j,l in enumerate(open(file,encoding='utf-8-sig'),1):
        if not l.lower().startswith('<tr>'):continue
        content=re.split(r'<t[dh](?: [^>]+)?>',l,flags=re.I)
        row=[re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]*>','',i)).strip()) for i in content[1:]]
        yield j,'data' if l.lower().startswith('<tr><td') else ('title' if 'class=bt' in l else 'parent' if '<a>' not in content[1] else 'region'),row
def count(v):return int(v) if v.isdecimal() else 0
def readcounts(v,keys,allow=False):
    if not v or not v[0].isdecimal() or int(v[0])<=0:return None
    if isinstance(keys,str):keys=keys.split()
    if len(v)!=len(keys)+1:return None
    n=int(v[0]);d=Counter()
    for x,k in zip(v[1:],keys):
        if k!='_':d[k]+=count(x)
    left=n-sum(d.values())
    if left<0 or not sum(d.values()):return None
    if left:
        if not allow and not any(w in ('…','...','*','x','X','z','Z','•') for w in v[1:]):return None
        d['su']=left
    return n,d

trans=str.maketrans({'ł':'l','đ':'dj','ß':'ss','ı':'i','ħ':'h','ø':'o','æ':'ae','þ':'th','ð':'d','œ':'oe'})
@lru_cache(350000)
def norm(s):return re.sub(r'[^a-z0-9а-яіїєґ]','',unicodedata.normalize('NFKD',s.lower().translate(trans)))
def short(s):
    return re.sub(r'^(?:(?:gmina|powiat|comuna|ora[şsș](?:ul)?|mun\.|municipiul|jude[tțţ]ul|okres|raionul|obec|opština|općina|grad|comune di|provincia di|kreis|or\.|s\.|com\.|m\.)\s+)+','',s,flags=re.I).strip()
def km(xy,p):
    return math.hypot((xy[0]-p[0])*111.32*math.cos(math.radians(p[1])),(xy[1]-p[1])*111.32)
Geo=namedtuple('Geo','id name x y co parents cls alias')
def pt(g):return (g.x,g.y)
@lru_cache(6)
def geos(co):
    fn=('ro' if co=='RO' else co)+'.zip'
    sourcepath(fn)
    with zipfile.ZipFile(fn) as z:
        a=[l.decode().split('\t')for l in z.open(co+'.txt')]
    adm={tuple(r[10:10+int(r[7][-1])]):short(r[1]) for r in a if r[7] in ('ADM1','ADM2','ADM3')}
    main=defaultdict(list);alt=defaultdict(list);allgeo=[]
    for r in a:
        if r[7] not in ('PPL','PPLC','PPLA','PPLA2','PPLA3','PPLA4','PPLX','ADM1','ADM2','ADM3'):continue
        name=short(r[1]) if r[7].startswith('ADM') else r[1]
        aliases=set(norm(short(k)) for k in (r[2]+','+r[3]).split(',') if k)
        parents=tuple(adm.get(tuple(r[10:10+i]),'')for i in [1,2,3])
        g=Geo(r[0],name,float(r[5]),float(r[4]),co,parents,r[7],frozenset(aliases))
        allgeo.append(g);main[norm(name)].append(g)
        for k in sorted(aliases):
            if k and k!=norm(name):alt[k].append(g)
    return main,alt,allgeo
def lookup(co,name,classes=None,box=None):
    if isinstance(name,str):name=(name,)
    a={}
    for pos in (0,1):
        for cc in co.split():
            data=geos(cc)[pos]
            for k in name:
                for g in data.get(norm(k),()):
                    if classes and g.cls not in classes or not classes and not g.cls.startswith('PPL'):continue
                    if box and not (box[0]<=g.x<=box[2] and box[1]<=g.y<=box[3]):continue
                    a.setdefault(g.id,(g,pos))
    return list(a.values())
def only(a):
    if len(a)==1:return a[0]
def resolve(opts,par=(),near=None,limit=35,require_parent=False,seat=False):
    # First narrow by administrative context or a known nearby reference.
    if near:opts=[(g,r) for g,r in opts if km(pt(g),near)<limit]
    par={norm(short(k)) for k in par if k}
    good=[(g,r)for g,r in opts if par.intersection(map(norm,g.parents))]
    if good or require_parent:opts=good
    exact=[g for g,r in opts if r==0]
    a=exact or [g for g,r in opts if (par and good) or near]
    if seat:
        preferred=[g for g in a if g.cls in ('PPLC','PPLA','PPLA2','PPLA3')]
        if preferred:a=preferred
    if len(a)==1:return a[0]
    if near and a:
        a.sort(key=lambda g:km(pt(g),near))
        d,e=[km(pt(g),near)for g in a[:2]]
        if d<2 and e>5 or d<limit*.35 and e>limit*.72:return a[0]
def place(g,original='',t=None):
    matches=linked[g.id]
    if len(matches)==1:return matches[0]
    if len(matches)>1:
        opt=only([p for p in matches if t and any(r[0]==t for r in p[5])])
        if opt:return opt
        return None
    i=g.co+g.id
    if i in byid:return byid[i]
    alias=original if norm(g.name)!=norm(original) else ''
    return [g.name,alias,next((a for a in g.parents[::-1] if a),''),g.x,g.y,[],i,g.id]
def save_pending(todo,code):
    for k,ls in todo.items():
        if len(ls)!=1:stats[code]['ambiguous']+=len(ls);continue
        p,n,d,j,where=ls[0]
        save(p,code,n,d,j,where)
    print(code,dict(stats[code]),flush=True)
def candidate(todo,code,g,values,j,detail='',alias=''):
    if not values:stats[code]['balance']+=1;return
    if not g:stats[code]['unlocated']+=1;return
    p=place(g,alias,catalog[code][0])
    if not p:stats[code]['ambiguous']+=1;return
    todo[p[6]].append((p,*values,j,detail))

def ukraine():
    fn='v5/uapoints.js'
    code=source('wUA01','Ukraine','Settlement',fn,2001,'L','datatowel','Datatowel', 'Ukrainian census of 2001. The source gives the population, Ukrainian, Russian and all other mother tongues together. The atlas keeps any unallocated remainder separate. It uses the supplied settlement coordinates and retains more detailed Transcarpathian returns where already available.', 'https://datatowel.in.ua/langlomerator')
    raw=Path(fn).read_text()
    assert raw.startswith('var json = [')
    a=json.loads(raw[raw.index('['):])
    assert len(a)==29793 and len(a)==len(raw.strip().splitlines())-2
    gs=[g for g in geos('UA')[2] if g.cls.startswith('PPL')]
    tree=cKDTree([(g.x*73,g.y*111) for g in gs])
    seen=set()
    for j,(y,x,name,_,typ,district,reg,n,u,r,o) in enumerate(a,2):
        if n<1 or u+r+o>n or not 22<=x<=41 or not 44<=y<=53:
            stats[code]['balance']+=1;continue
        opts=[gs[k] for k in tree.query_ball_point([x*73,y*111],3.2)]
        opts=[g for g in opts if norm(name) in g.alias or norm(name)==norm(g.name)]
        g=only(opts)
        if g and g.id in seen:g=None
        if g:seen.add(g.id)
        if 'Закарпатська' in reg and (not g or not linked.get(g.id)):
            stats[code]['reserved']+=1;continue
        loc=place(g,name,2001) if g else None
        if g and loc is None:stats[code]['ambiguous']+=1;continue
        if loc and loc[5]:
            if any(row[0]==2001 for row in loc[5]):stats[code]['overlap']+=1;continue
        else:
            if 'Закарпатська' in reg:
                # The dedicated Sebők table already covers this oblast at finer detail.
                stats[code]['reserved']+=1;continue
            i='UA'+g.id if g else 'DU'+str(j)
            loc=[g.name if g else name,name if g else '',reg,x,y,[],i,g.id if g else '']
        save(loc,code,n,dict(ua=u,ru=r,ot=o,su=n-u-r-o),j,' · '.join([typ+' '+name,district,reg]))
    print(code,stats[code],flush=True)

def romanian(s):
    k=norm(short(s))
    return {'bucuresti':'bucharest','dimbovita':'dambovita','vilcea':'valcea','carasseverin':'carasseverin'}.get(k,re.sub('^tirg','targ',k).replace('rimnic','ramnic'))
def romania():
    # Keep village and commune geography distinct. When adding a question at
    # commune scale, do not overwrite a village or add its parent above it.
    specs={
        'romania1992.html':(1992,'N','ro ar mr hu se de sx sw rm ua rt sr hr sl ot'),
        'romania2002.html':(2002,'N','ro hu rm ua de rl tr ta sr sk bg hr gr jw cz pl it cn am cs ot ud'),
        'ro2011.html':(2011,'N','ro hu rm ua de tr rl ta sr sk bg hr gr jw it cz pl cn cs am mk ot na'),
        'roLang.html':(2002,'L','ro hu rm ua de rl tr ta sr sk bg hr gr cz pl it cn yi am ot ud'),
        'ro2021.html':(2021,'N','ro hu rm ua de tr rl ta sr sk bg hr it jw pl gr cz am mk rt al ot na'),
        'v5/romania-lang-comm1992.htm':(1992,'L','ro hu rm de ua ru scr tr ta sk bg cz pl gr yi am ot ud'),
        'v5/romania-lang-comm2011.htm':(2011,'L','ro hu rm ua de tr ru ta sr sk bg hr it gr cz pl cn mk am yi ot na'),
        'v5/romania-lang-comm2021.htm':(2021,'L','ro hu rm ua tr de ru ta sr sk hr bg it pl cz gr yi rt am al mk ot na')}
    for file,(t,m,keys) in specs.items():
        local='comm' not in file and t!=2021
        code=source('wRO'+str(t)+m,'Romania','Settlement' if local else 'Municipality / commune',file,t,m,note='The language record uses the published municipal or commune total. For 1992 and 2011 this layer retains only matches to a single locality with the same population.' if not local and m=='L' else '')
        todo=defaultdict(list)
        parent=county=''
        for j,k,r in tablerows(file):
            name=romanian(r[0])
            if k=='title':continue
            if k=='region' or k=='parent' and not local:county=name
            if k=='parent':parent=name
            if k!='data' and not(k=='parent' and name=='bucharest' and t!=2021):continue
            if k=='parent' and name=='bucharest' and t==1992 and m=='L':continue
            if name.startswith('sectorul') or r[0].startswith('-'):continue
            vals=readcounts(r[1:],keys)
            if not vals:stats[code]['balance']+=1;continue
            if name=='bucharest':g=only([g for g,i in lookup('RO','Bucharest') if g.cls=='PPLC'])
            else:
                opts=[(g,i)for g,i in lookup('RO',name) if romanian(g.parents[0])==county]
                if local:
                    opts=[(g,i)for g,i in opts if parent==romanian(g.parents[1])]
                else:
                    opts=[(g,i)for g,i in opts if name==romanian(g.parents[1]) or g.cls in ('PPLA','PPLA2')]
                g=resolve(opts,[county],seat=not local or name==parent)
            if not g:stats[code]['unlocated']+=1;continue
            if not local and m=='L' and t!=2021:
                if not any(row[0]==t and row[3]==vals[0] for p in linked[g.id] for row in p[5]):continue
            candidate(todo,code,g,vals,j,r[0]+' · '+county)
        save_pending(todo,code)

def balkans():
    for t,keys in [(2004,'md ro ua ru gag bg rm jw pl ot'),(2014,'md ro ua gag ru bg rm ot ud'),(2024,'md ro ua gag ru bg rm ot ud')]:
        for m in 'N' if t==2004 else 'NL':
            file='v5/moldova-'+('ethnic-' if m=='N' else 'lang-')+('loc' if t==2004 else 'comm')+str(t)+('mt' if m=='L' else '')+'.htm'
            code=source('wMD'+str(t)+m,'Moldova','Settlement' if t==2004 else 'Commune / town',file,t,m,note='Moldovan and Romanian are separate answers in these tables. Territory outside the enumeration has no return here.')
            todo=defaultdict(list)
            for j,k,r in tablerows(file):
                if k=='parent':par=short(r[0].split(' (')[0])
                if k!='data' or r[0].startswith('-'):continue
                if t==2004 and not re.match(r'^(s\.|or\.|mun\.) ',r[0]):continue
                name=short(r[0])
                variants=[name,name.replace('â','î').replace('Â','Î')]
                vals=readcounts(r[1:],keys if m=='N' else 'md ro ru gag ua bg rm ot ud')
                g=resolve(lookup('MD',variants),[par])
                if g and g.parents[0] in ('Transnistria','Bender'):g=None
                candidate(todo,code,g,vals,j,r[0]+' · '+par,name)
            save_pending(todo,code)
    file='v5/pmr-ethnic-loc2004.htm'
    code=source('wPMR04','Transnistria','Settlement',file,2004,note='Separate 2004 enumeration. Localities are matched by the paired Romanian and Russian names where available. Source data credited to Călin Pantea.')
    todo=defaultdict(list)
    for j,k,r in tablerows(file):
        if k=='parent':par=r[0]
        if k!='data' or not re.match(r'^(с|г|пгт|пос)\. ',r[0]):continue
        name=short(r[1]);russian=r[0].split(' ',1)[1]
        opts=[(g,s)for g,s in lookup('MD',[name,russian]) if g.x>28.65 and (norm(russian) in g.alias or g.x>29.15)]
        g=resolve(opts,[],(29.35,47.5),145)
        candidate(todo,code,g,readcounts(r[2:],'md ru ua bg gag by de jw ot ud'),j,r[0]+' · '+par,name)
    save_pending(todo,code)
    file='v5/yugoslavia-ethnic-oldcomm1953-vojvodina.htm'
    code=source('wYV53','Vojvodina','Historic commune',file,1953,kind='yu',note='1953 Yugoslav census, commune returns for Vojvodina. The source combines Ruthenians and Ukrainians.')
    todo=defaultdict(list)
    for j,k,r in tablerows(file):
        if k=='parent':par=r[0]
        if k!='data' or r[0].startswith('-'):continue
        name=r[0].replace('Titov Vrbas','Vrbas')
        g=resolve(lookup('RS',name,box=(18.8,44.62,21.65,46.24)),['Vojvodina'])
        candidate(todo,code,g,readcounts(r[1:],'sr hr sl mk me yud sk hu ro rua osl onsl'),j,r[0]+' · '+par,name)
    save_pending(todo,code)
    file='v5/slovakia-lang-loc2011.htm'
    code=source('wSK11','Slovakia','Municipality',file,2011,'L')
    todo=defaultdict(list);par=''
    for j,k,r in tablerows(file):
        if k=='parent':par=short(r[0])
        if k!='data' or r[0].startswith(('Bratislava -','Košice -','-')):continue
        opts=lookup('SK',r[0]);g=resolve(opts,[par])
        candidate(todo,code,g,readcounts(r[1:],'sk hu rm rt cz ua de pl hr yi bg ot na'),j,r[0]+' · '+par)
    save_pending(todo,code)


morelabels={'lad':'Ladin','us':'American','ch':'Swiss','gag':'Gagauz','rmb':'Romani & Boyash','boy':'Boyash','tut':'Local (Tutejsi)','lem':'Lemko','kas':'Kashubian','lv':'Latvian','et':'Estonian','lt':'Lithuanian','fi':'Finnish','dk':'Danish','no':'Norwegian','ka':'Georgian','es':'Spanish','ie':'Irish','be':'Belgian','az':'Azerbaijani','wa':'Welsh','fl':'Flemish','ba':'Basque','psign':'Polish Sign Language','nonet':'Other than Estonian','nonlt':'Other than Lithuanian','gdes':'Silesian & German','polother':'Other non-Polish','thr':'Other declarations','unknown':'Not established'}
def hungary():
    for t,keys in [(2001,'hu _ rmb de hr sk ro ua sr sl pl gr bg rt am ot ud'),(2011,'hu _ rmb de ro hr sk sr ua pl bg gr sl rt am ot ud'),(2022,'hu _ de rm ua ro sk hr boy sr pl bg rt gr sl am ot ud')]:
        file='v5/hungary-lang-loc'+str(t)+'mt.htm'
        code=source('wHU'+str(t)+'L','Hungary','Municipality',file,t,'L','manylang',note='Multiple mother tongues were allowed. The subtotal for domestic minority languages is excluded. The 2001 and 2011 tables group Romani and Boyash. Each percentage uses the recorded population, and suppressed counts stay unavailable.')
        # Require a same-name same-year total from the paired nationality table.
        h=defaultdict(list)
        for p in places:
            for r in p[5]:
                if r[2]=='HU'+str(t):h[norm(p[0]),r[3]].append(p)
        todo=defaultdict(list)
        for j,k,r in tablerows(file):
            if k!='data' and not(k=='parent' and r[0]=='Budapest'):continue
            if r[0].endswith('kerület'):continue
            n=count(r[1]);p=only(h[norm(r[0]),n])
            if not p:stats[code]['unlocated']+=1;continue
            assert len(r)==len(keys.split())+2
            d={ky:count(v) for ky,v in zip(keys.split(),r[2:]) if ky!='_'}
            todo[p[6]].append((p,n,d,j,r[0]))
        save_pending(todo,code)

def historic_poland():
    # Keep only main commune rows in Poland's gazetteer. The indented rows
    # are included in those returns. Do not mix the Silesian "other" subtotal
    # with its listed subgroups.
    eastern='PL BY LT UA LV'
    limits=dict(bialostockie=(20.8,51.9,25.15,54.55),kieleckie=(18.8,49.8,22,52.1),lodzkie=(17.85,50.7,20.95,52.65),lubelskie=(20.9,50.1,24.3,52.65),nowogrodzkie=(23.8,52.55,27.7,54.55),poleskie=(22.8,50.8,28.35,53.35),warszawskie=(18.1,51.35,22.45,53.55),wolynskie=(23.55,49.65,27.35,52.1),slask=(18.5,49.4,19.28,50),ziemia=(25.6,53.8,28.3,56.15),east=(21.5,50.25,28.9,56.3))
    # Reuse documented alternative names to anchor ambiguous historic spellings.
    def key(s):return re.sub(r'\s+\(.*|\s+\[.*','',short(s)).strip()
    for part in ['bialostockie','kieleckie','lodzkie','lubelskie','nowogrodzkie','poleskie','slask-cieszynski','warszawskie','wolynskie','ziemia-wilenska','east']:
        file='v5/'+('pl-'+part if part!='east' else 'polish-belarus-ethnic-comm1919')+'.htm'
        t=1919 if part=='east' else 1921
        box=limits[part.split('-')[0]]
        areas=('PL' if part.split('-')[0] in ('kieleckie','lodzkie','lubelskie','warszawskie','slask') else eastern)
        code=source('wPL'+part.replace('-',''),'Poland · '+('Eastern lands' if t==1919 else part.replace('-',' ').title()),'Historic commune / town',file,t,note='The '+('December 1919 enumeration of the eastern lands' if t==1919 else '1921 Polish gazetteer')+' reports nationalities. Commune seats are locators. The atlas omits nested rows and places without a clear name and location match. The source distinguishes Jewish, Ruthenian and local identities.')
        groups=defaultdict(list);capital=False
        for j,k,r in tablerows(file):
            if k=='title':
                headers=r;continue
            if k=='region':
                capital=r[0]=='m. st. Warszawa'
                if capital:
                    par='Warszawa';r[0]=par;k='data'
                else:continue
            elif capital:continue
            if k=='parent':
                par=key(r[0]);continue
            if k!='data' or r[0].startswith(('-','Obwód')):continue
            if part=='east':
                # Russian is a subdivision of Other in this table.
                vals=readcounts(r[1:],'by pl jw tut lt rt ta lv ot _ ud')
            elif part.startswith('slask'):
                vals=readcounts(r[1:],'pl de jw ot _ _ _ _ _ _ _ na')
            else:
                assert headers[2:6]==['Polaków','Rusinów','Żydów','Białorusinów']
                keys='pl rt jw by de ru cz lt tut us en ot ab ot ot be ot bg ot cn hr rm me ot ot dk et fi fl fr gr ka es nl ot ie jp yu ot ot ot ot hr lv ot ot md mo no am ot ir pt ro sc sr sk sl ot ch sv ta tr hu it vl ot na ot'.split()
                assert len(keys)==len(headers)-2,(len(keys),headers)
                vals=readcounts(r[1:],keys[:len(r)-2])
            if not vals:stats[code]['balance']+=1;continue
            name=key(r[0]);opts=lookup(areas,name,box=box)
            groups[par].append((name,opts,vals,j))
        todo=defaultdict(list)
        for par,rows in groups.items():
            anchored=[pt(g) for k,opts,n,j in rows if (g:=only([g for g,i in opts if not i]))]
            med=tuple(statistics.median(v)for v in zip(*anchored)) if len(anchored)>=3 else None
            opts=lookup(areas,par,box=box)
            anchor=resolve(opts,[par],med,65,seat=True)
            if not anchor:anchor=only([g for g,i in opts if g.cls in ('PPLA2','PPLA','PPLC')])
            center=pt(anchor) if anchor else med
            for name,options,vals,j in rows:
                g=resolve(options,[],center,60 if part!='slask-cieszynski' else 28)
                if not g and not center and len(options)==1 and options[0][0].cls in ('PPLA2','PPLA','PPLC'):g=options[0][0]
                if g and g.co=='PL' and g.cls in ('PPLA','PPLC','PPLA2') and vals[0]>50000:
                    g=resolve(lookup('PL',name,('ADM3',)),[name],pt(g),6) or g
                candidate(todo,code,g,vals,j,name+' · '+par,name)
        save_pending(todo,code)

polwords={}
for group,words in {
 'pl':'polska polski','de':'niemiecka niemiecki','si':'śląska śląski','by':'białoruska białoruski','ua':'ukraińska ukraiński','rm':'romska romski','ru':'rosyjska rosyjski','lem':'łemkowska łemkowski','lt':'litewska litewski','kas':'kaszubska kaszubski','sk':'słowacka słowacki','vi':'wietnamska wietnamski','fr':'francuska francuski','us':'amerykańska','gr':'grecka grecki','it':'włoska włoski','jw':'żydowska','yi':'jidysz','heb':'hebrajski','bg':'bułgarska bułgarski','am':'ormiańska ormiański','cz':'czeska czeski','en':'angielska angielski','hu':'węgierska węgierski','nl':'holenderska niderlandzki','ca':'kanadyjska','ta':'tatarska tatarski','ab':'arabska arabski','sr':'serbska serbski','at':'austriacka','hr':'chorwacka chorwacki','ro':'rumuńska rumuński','mk':'macedońska macedoński','sv':'szwedzka szwedzki','be':'belgijska','es':'hiszpańska hiszpański','tr':'turecka turecki','cn':'chińska chiński','no':'norweska norweski','dk':'duńska duński','lv':'łotewska łotewski','jp':'japońska japoński','ka':'gruzińska gruziński','al':'albańska albański','az':'azerska azerski','sl':'słoweńska słoweński','ie':'irlandzka irlandzki','fi':'fińska fiński','rt':'rusińska rusiński','et':'estońska estoński','pt':'portugalska portugalski','na':'nieustalona nieustalony'}.items():
    for word in words.split():polwords[word]=group
polwords['polski język migowy']='psign'
def polish_gmina():
    import openpyxl
    units={}
    geo={g.id:g for g in geos('PL')[2] if g.cls=='ADM3'}
    for l in zipfile.ZipFile('PL.zip').open('PL.txt'):
        r=l.decode().split('\t')
        if r[7]=='ADM3':units[r[12]]=geo[r[0]]
    def plname(s):
        return re.sub(r'^(?:gm\. (?:m-w|m|w)\. |m\. |Gmina )','',s).strip()
    def locate(ter,name,par):
        g=units.get(ter[:6])
        target=plname(name)
        if g and norm(g.name)==norm(target):return g
        renamed={'221208':('Słupsk','Redzikowo'),'281205':('Nowe Miasto Lubawskie','Bratian'),'260207':('Słupia','Słupia (Jędrzejowska)')}
        if g and renamed.get(ter[:6])==(target,g.name):return g
        return resolve(lookup('PL',target,('ADM3',)),[short(par)],require_parent=True)
    for m in ['X','L']:
        file='v5/polGmina'+('L' if m=='L' else '')+'.xlsx'
        code=source('wPL21'+m,'Poland','Municipality',file,2021,m,'manylang' if m=='L' else 'gus','Statistics Poland','NSP 2021, table 5. Only categories reported by at least 10 people in the municipality are published. Several answers were possible. The atlas omits the combined non-Polish subtotal, which overlaps the individual entries. Some less frequent categories retain their Polish names.')
        rows=openpyxl.load_workbook(file,read_only=True,data_only=True)['TABL. 5']
        totals={}
        for j,r in enumerate(rows.values,1):
            if not r[4] or not re.fullmatch(r'\d{7}',str(r[4])) or not isinstance(r[6],int):continue
            ter=r[4];k=r[5].strip().lower();n=r[6]
            if k=='ogółem':
                par=r[2] or par
                totals[ter]=(r[3],par,n,{},j);continue
            if k.startswith(('inna niż polska','inny niż polski')):continue
            group=polwords.get(k)
            if group is None:
                group='pl'+m+norm(k);morelabels[group]=k[:1].upper()+k[1:]
            assert group not in totals[ter][3]
            totals[ter][3][group]=n
        assert len(totals)==2477
        todo=defaultdict(list)
        for ter,(name,par,n,d,j) in totals.items():
            g=locate(ter,name,par)
            candidate(todo,code,g,(n,d),j,f'TABL. 5 · {name} · {par} · TERYT {ter}',plname(name))
        save_pending(todo,code)
    # In 2002 two column labels disagree across the Polish and English headers.
    # Combine the Silesian and German cells, never guessing the suppressed split.
    file='v5/poland-ethnic-comm2002.htm'
    code=source('wPL02','Poland','Municipality',file,2002,note='2002 gminas. The English and Polish nationality headings disagree on Silesian and German column order. Their disclosed counts appear together. The non-Polish subtotal is not added to the groups. Undisclosed and undetermined categories stay in the balance.')
    todo=defaultdict(list)
    for j,k,r in tablerows(file):
        if k=='parent':par=short(r[0])
        if k!='data' or not r[2].isdecimal():continue
        if not r[1].isdecimal():continue
        n=int(r[1]);d=Counter(pl=count(r[2]),gdes=count(r[4])+count(r[5]))
        for ix,w in enumerate('by ua rm ru lem lt kas sk vi fr us gr it jw bg am cz en hu nl ca ta ab sr at hr ro'.split(),6):d[w]+=count(r[ix])
        d['su']=n-sum(d.values())
        name=plname(r[0])
        g=resolve(lookup('PL',name,('ADM3',)),[par],require_parent=True)
        candidate(todo,code,g,(n,d),j,r[0]+' · '+par,name)
    save_pending(todo,code)


def tyrol():
    import subprocess,xlrd,io
    # The denominator of valid group declarations differs from resident population.
    # Record published percentages in hundredths. The population sizes the disk only.
    counts=defaultdict(Counter)
    refs={}
    for t,fn in [(2001,'v5/cpa01.zip'),(2011,'v5/cpa11.zip'),(2024,'v5/bolzano24.zip')]:
        refs[t]=sourcepath(fn)
        with zipfile.ZipFile(fn) as z:
            if t==2001:
                b=xlrd.open_workbook(file_contents=z.read(next(x for x in z.namelist() if 'R04' in x)))
                sh=b.sheet_by_index(0)
                assert sh.row_values(0)[2:6]==['PRO_COM','SEZ2001','SEZIONE','P1']
                for j in range(1,sh.nrows):
                    if sh.cell_value(j,0)==21:counts[t][int(sh.cell_value(j,2))]+=int(sh.cell_value(j,5) or 0)
            elif t==2011:
                f=next(x for x in z.namelist() if 'R04' in x and 'sezioni.csv'in x)
                for r in csv.DictReader(io.TextIOWrapper(z.open(f),encoding='latin1'),delimiter=';'):
                    if r['CODPRO']=='21':counts[t][int(r['PROCOM'])]+=int(r['P1'] or 0)
            else:
                f=next(x for x in z.namelist() if x.lower().endswith('.csv'))
                for r in csv.reader(io.TextIOWrapper(z.open(f),encoding='utf-8-sig'),delimiter=';'):
                    if len(r)>3 and r[2]=='999':counts[t][int(r[0])]=int(r[-1])
        print('ISTAT',t,len(counts[t]),sum(counts[t].values()),counts[t][21008],flush=True)
        assert len(counts[t])==116
    # ASTAT Statistical Yearbook 2004, municipal population table 3.3.
    # Cross-check the repeated 2001 residents against census-section sums.
    old='v5/tyrol04.pdf'
    refs[1991]=sourcepath(old)+'#page=81'
    for page in subprocess.check_output(['pdftotext','-layout','-f','81','-l','83',old,'-']).decode().split('\f'):
        for no,series in re.findall(r'^(\d{3})\s+.+?\s+((?:[\d.]+\s+){4})',page,re.M):
            num=21000+int(no)
            n01,n91,_,_=[int(v.replace('.','')) for v in series.split()]
            assert n01==counts[2001][num]
            counts[1991][num]=n91
    assert len(counts[1991])==116 and sum(counts[1991].values())==440508
    geo={g.id:g for g in geos('IT')[2] if g.cls=='ADM3'}
    units={}
    for l in zipfile.ZipFile('IT.zip').open('IT.txt'):
        r=l.decode().split('\t')
        if r[7]=='ADM3' and r[12].startswith('021'):units[int(r[12])]=geo[r[0]]
    assert len(units)==116
    # Link by administrative code and the bilingual name of the municipality seat.
    pts={}
    for num,g in units.items():
        names=g.name.split('/')
        opts=lookup('IT',names,box=(10.2,46.19,12.6,47.13))
        h=resolve(opts,[g.name],pt(g),14,require_parent=True,seat=True)
        p=place(h or g)
        if p is None:p=place(g)
        if not p[5]:
            p[0]=names[0]
            p[1]=names[-1] if len(names)>1 else ''
            p[2]='South Tyrol'
        pts[num]=p
    assert len({p[6]for p in pts.values()})==116
    seen=defaultdict(dict)
    for file,dates in [('v5/itbolz11.pdf',(2001,2011)),('v5/astat24.pdf',(2011,2024)),(old,(1991,2001))]:
        first,pages=(110,['-f','110','-l','112']) if file==old else (1,[])
        tables=subprocess.check_output(['pdftotext','-layout',*pages,file,'-']).decode().split('\f')
        for idx,t in enumerate(dates):
            checkonly=t in seen
            if not checkonly:
                code=source('wIT'+str(t),'South Tyrol · Italy','Municipality',file,t,'L','shares','ASTAT' if t==1991 else 'ASTAT / ISTAT',
                   'Italian, German and Ladin as percentages of valid linguistic group declarations by eligible Italian citizens. '+('2024 is the survey cycle. Eligibility dates to 30 September 2023. ' if t==2024 else '')+'This measures group affiliation. The total used to size the disk is the separate resident population '+('in ASTAT yearbook table 3.3.' if t==1991 else 'on 1 January 2024.' if t==2024 else 'at the census, summed over census sections (P1).'))
                ext[code].append(refs[t])
            for j,page in enumerate(tables,first):
                for no,de,numbers,it in re.findall(r'^(\d{3})\s+(.+?)\s+((?:\d+,\d\d\s+){6})(.*)$',page,re.M):
                    num=21000+int(no)
                    if num not in units:continue
                    a=[int(s.replace(',','')) for s in numbers.split()][3*idx:3*idx+3]
                    if checkonly:
                        if a!=seen[t].get(num):print('ASTAT rounding comparison',num,seen[t].get(num),a)
                        continue
                    seen[t][num]=a
                    d=dict(zip(('it','de','lad'),a))
                    p=pts[num]
                    save(p,code,counts[t][num],d,j,f'{it} / {de} · ISTAT 0{num} · p. {j}')
            if not checkonly:
                print(code,stats[code],pts[21008][6],flush=True)
                assert stats[code]['kept']==116


def estonia():
    keys={2000:('et ru ot na','et ru ua by fi lv ot na'),2011:('et ru ot na','et ru ot na'),2021:('et ru ua by fi lv de lt ta jw pl am ot na','et ru ua fi en lv de by es lt fr az am ta ot na')}
    def seat(name,parent,area=''):
        name=name.replace(' vallasisene','').replace(' (alev)',' alev')
        name={'Tallinna linn':'Tallinn','Baltiski linn':'Paldiski linn'}.get(name,name)
        town=re.sub(' (linn|alev)$','',name)
        if name!=town or name=='Tallinn':
            g=resolve(lookup('EE',town),[parent,area],seat=True)
            if g:return g
        opts=lookup('EE',name,('ADM3',))
        if area:
            g=resolve(opts,[area],require_parent=True)
            if g:return g
        return resolve(opts,[parent],require_parent=True)
    for t in (1922,1934,2000,2011,2021):
        privacy=' Confidentiality adjustments can affect small places. Only additive rows are mapped.' if t==2021 else ''
        if t<2000:
            fn='v5/estonia-ethnic-comm'+str(t)+'.htm'
            code=source('wEE'+str(t),'Estonia','Historic commune / town',fn,t,note='Published census nationalities. Seto is already included under Estonian. Historic communes are located by their namesake settlements.')
            todo=defaultdict(list)
            for j,k,r in tablerows(fn):
                if k=='parent':county=r[0]+'maa'
                if k!='data' or r[0].startswith('-'):continue
                name=r[0]
                g=seat(name,county) if name.endswith((' linn',' alev')) else resolve(lookup('EE',name+' küla',('ADM3',)),[county],require_parent=True)
                if not g and not name.endswith((' linn',' alev')):
                    g=resolve(lookup('EE',name+' vald',('ADM2',)),[county],require_parent=True)
                candidate(todo,code,g,readcounts(r[1:],'et _ ru de sv '+('jw' if t==1922 else 'lv')+' ot na'),j,name+' · '+county,name)
            save_pending(todo,code);continue
        # The companion tables report more categories for towns. Require matching
        # name and population so a multi-settlement municipality cannot replace its seat.
        detailed=defaultdict(dict)
        for i,m in enumerate(['N','L']):
            fn='v5/estonia-'+('ethnic' if not i else 'lang')+'-comm'+str(t)+('a' if t==2011 and not i else '')+'.htm'
            code=source('wEE'+str(t)+m,'Estonia','Town',fn,t,m,note='A town is matched to the local table by name and population.'+privacy)
            for j,k,r in tablerows(fn):
                if k!='data':continue
                name=r[0].removeprefix('- ').replace(' vallasisene','')
                if name!='Tallinn' and not name.endswith((' linn',' alev')):continue
                vals=readcounts(r[1:],keys[t][i])
                if vals:detailed[name,vals[0]][m]=(code,vals,j)
        fn='v5/estonia-ethnic-loc'+str(t)+'.htm'
        code=source('wEE'+str(t)+'S','Estonia','Settlement',fn,t,note='The locality table distinguishes Estonians from all other residents together. The second category includes everyone outside the first group.'+privacy)
        county=area=''
        tasks=defaultdict(lambda:defaultdict(list))
        for j,k,r in tablerows(fn):
            name=r[0].replace(' vallasisene','')
            if name.endswith(' maakond'):
                county=name.replace(' maakond','maa');area='';continue
            if name.endswith(' vald') or k=='parent':area=name;continue
            if k!='data' or name.endswith(('linnaosa','teadmata')):continue
            vals=readcounts(r[1:],'et nonet')
            if not vals:stats[code]['balance']+=1;continue
            g=seat(name,county,area)
            detail=name+' · '+county
            extra=detailed.get((name,vals[0]),{})
            if not 'N' in extra:candidate(tasks[code],code,g,vals,j,detail,name)
            for m,(c,values,line) in extra.items():candidate(tasks[c],c,g,values,line,detail,name)
        for c,rows in tasks.items():save_pending(rows,c)

def latvia():
    towns=['Rīga','Jelgava','Jēkabpils','Rēzekne','Ventspils','Daugavpils','Liepāja','Jūrmala','Valmiera']
    for t,keys in [(1925,'lv ru jw de pl by lt et ot na'),(1930,'lv ru jw de pl by lt et ot na'),(1935,'lv ru jw de pl by lt et ot na'),(1989,'lv ru by ua pl lt et ot'),(2000,'lv ru by ua pl lt jw rm et ot'),(2011,'lv ru by ua pl lt ot'),(2011,'lv ru lt pl ua by ot na'),(2021,'lv ru ot')]:
        m='L' if keys.endswith('by ot na') else 'N'
        file='v5/latvia-'+('lang' if m=='L' else 'ethnic')+'-comm'+str(t)+'.htm'
        note='Town and parish returns. Historical units are located by modern namesakes. The names and limits of a parish may change.'
        if t==1989:note+=' The 1989 table reports rounded percentages and total population. Group counts are unavailable.'
        if m=='L':note+=' The language most often spoken at home is a different question from mother tongue. The 2011 official totals confirm the year despite an incorrect HTML page title.'
        code=source('wLV'+str(t)+m,'Latvia','Town / parish',file,t,m,'rounded' if t==1989 else 'table',note=note)
        todo=defaultdict(list);par='';is_city=False
        for j,k,r in tablerows(file):
            name=r[0]
            if k=='parent':
                par=name.split(' (')[0]
                is_city=name.endswith(' (pilsēta)') or name=='Rīga' or t==2021 and par in towns[:8] and par!='Jēkabpils'
                if not is_city:continue
                name=par
            elif k!='data' or is_city or name.startswith(('-','nezināma')):continue
            name=re.sub(r' \(.+?\)$','',name)
            town=name.endswith(' pilsēta') or is_city
            name=name.removesuffix(' pilsēta')
            g=None
            if not town:
                g=resolve(lookup('LV',name+' pagasts',('ADM2',)),[par+' novads'])
            if not g:
                # The town names in 2011 are in the genitive. Use the same
                # gazetteer ID for each town regardless of parish reorganisation.
                variants=[name]
                if town and not is_city and name.endswith('s'):variants+=[name[:-1],name[:-2]+'e',name[:-2]+'a']
                opts=lookup('LV',variants,('PPLC','PPLA','PPLA2'))
                if name=='Rīga':g=only([a for a,_ in opts if a.cls=='PPLC'])
                if not g:g=resolve(opts,[par+' novads'])
                if not g:g=resolve(lookup('LV',variants,('ADM2',)),[par+' novads'])
            if t==1989:
                a=[int(x.replace(',',''))*10 if re.fullmatch(r'\d+,\d',x) else 0 for x in r[2:]]
                vals=(count(r[1]),dict(zip(keys.split(),a))) if abs(sum(a)-10000)<=40 else None
            else:vals=readcounts(r[1:],keys)
            candidate(todo,code,g,vals,j,r[0]+(' · '+par if not is_city else ''),name)
        save_pending(todo,code)

def lithuania():
    file='v5/lithuania-ethnic-comm2021.htm'
    code=source('wLT2021','Lithuania','Eldership · sample survey',file,2021,note='Lithuania’s 2021 sample survey. Counts are estimates with confidentiality adjustments. The second group combines everyone outside the Lithuanian category. Municipality and county totals are omitted.')
    todo=defaultdict(list)
    for j,k,r in tablerows(file):
        if k=='parent':par=r[0]
        if k!='data' or 'nepriklauso' in r[0]:continue
        name=r[0].removeprefix('--- ')
        opts=lookup('LT',[name+' sen.',name+' seniūnija'],('ADM3',))
        g=resolve(opts,[par.replace(' rajono savivaldybė',' rajonas'),par])
        candidate(todo,code,g,readcounts(r[1:],'lt nonlt'),j,r[0]+' · '+par)
    save_pending(todo,code)


def belarus():
    fn='v5/belarus-ethnic-comm2009.htm'
    code=source('wBY09','Belarus','Town / urban settlement',fn,2009,note='The 2009 table includes urban places and rural councils. Only matched towns are mapped. Some smaller categories retain the original Russian wording.')
    provinces={'г Минск':'Horad Minsk','Брестская область':'Brest Oblast','Витебская область':'Vitebsk Oblast','Гомельская область':'Homyel’ Voblasc’','Гродненская область':'Grodno Oblast','Минская область':'Minsk Oblast','Могилевская область':'Mogilyov Oblast'}
    groups='by ru pl ua jw am ta rm az lt md tm de ka cn uz lv kz ab chu mor tj bg gr bsh vi os ko udm tr afg mari et'.split()
    morelabels.update(tm='Turkmen',uz='Uzbek',kz='Kazakh',chu='Chuvash',mor='Mordvin',tj='Tajik',bsh='Bashkir',os='Ossetian',udm='Udmurt',afg='Afghan',mari='Mari')
    known={'национальность не заполнена':'na','национальность не сообщил(а)':'noans','другая национальность':'ot','две и более национальности':'du','корейцы':'ko','норвежцы':'no','французы':'fr','итальянцы':'it','литвины':'litv','молдаване':'md','болгары':'bg','гагаузы':'gag','чехи':'cz','американцы':'us','шведы':'sv','датчане':'dk','австрийцы':'at','англичане':'en','румыны':'ro','мадьяры':'hu','испанцы':'es','голландцы':'nl','японцы':'jp','сербы':'sr','словаки':'sk','хорваты':'hr','венгры':'hu','финны':'fi','албанцы':'al'}
    morelabels['litv']='Litvin'
    todo=defaultdict(list)
    for j,k,r in tablerows(fn):
        if k=='title':
            if r[2]!='белорусы':continue
            keys=groups[:]
            for i,name in enumerate(r[2+len(groups):],len(groups)):
                k2=known.get(name,'by'+str(i))
                if k2=='by'+str(i):morelabels[k2]=name.capitalize()
                keys.append(k2)
        elif k=='region':province=provinces.get(r[0],'')
        elif k=='parent':par=r[0]
        elif k=='data' and re.match(r'^(г|гп|рп) ',r[0]):
            assert province
            name=r[0].split(' ',1)[1]
            opts=[(g,i)for g,i in lookup('BY',name) if g.cls!='PPLX']
            g=resolve(opts,[province],require_parent=True,seat=r[0].startswith('г '))
            candidate(todo,code,g,readcounts(r[1:],keys),j,r[0]+' · '+par,name)
    save_pending(todo,code)

def austria2001():
    """Table 5 reports language of everyday use, all residents, across all nine Länder."""
    import subprocess
    morelabels.update(wind='Windisch',bhr='Burgenland Croatian',romanes='Romanes')
    keys='de bhr hr romanes sk sl cz hu wind ot'.split()
    geo={g.id:g for g in geos('AT')[2] if g.cls in ('ADM3','ADM2')}
    adm={}
    for l in zipfile.ZipFile('AT.zip').open('AT.txt'):
        r=l.decode().split('\t')
        if r[0] in geo:adm[r[12] if r[7]=='ADM3' else r[11]]=geo[r[0]]
    def namekey(s):
        return norm(s.replace('St. ','Sankt ').replace(' - ','-')).replace('sankt','st').replace('amworthersee','').replace('amsee','')
    local=defaultdict(list)
    for p in places:
        if not (9.3<=p[3]<=17.2 and 46.25<=p[4]<=49.2):continue
        if not any(r[0]==1910 and (r[2]=='h10' or r[2].startswith('+') and r[1]=='U' and ext[r[2]][4]!='court')for r in p[5]):continue
        for n in {namekey(p[0]),namekey(p[1])}:
            if n:local[n].append(p)
    provinces=['Burgenland','Carinthia','Lower Austria','Upper Austria','Salzburg','Styria','Tyrol','Vorarlberg','Vienna']
    files=['Burgenland','Karnten','Niederoesterreich','Oberoesterreich','Salzburg','Steiermark','Tirol','Vorarlberg','Wien']
    # The 2001 codes of several Styrian districts and Wien-Umgebung have
    # since been retired. Locate those only by the contemporary district seat.
    legacy={'324':'Klosterneuburg','615':'Bad Radkersburg'}
    grand=0
    for i,(prov,file) in enumerate(zip(provinces,files),1):
        fn='v6/'+file+'.pdf'
        unit='Municipality' if i<=2 else 'Vienna city district' if i==9 else 'Political district / statutory city'
        code=source('wAT01'+str(i),prov+' · Austria',unit,fn,2001,'U','atmun' if i<3 else 'atdistrict','Statistics Austria',
              'Volkszählung 2001, Hauptergebnisse I, table 5. All residents, including foreign citizens. A German and non-German pair is counted under the non-German response. Burgenland Croatian, Croatian, Slovene and Windisch are distinct columns. '+('A municipality can include more villages than its historical namesake.' if i<=2 else 'These are districts within the city of Vienna.' if i==9 else 'These totals cover a whole district or statutory city. Retired districts are marked at their former seats.'))
        tables=subprocess.check_output(['pdftotext','-layout',fn,'-']).decode().split('\f')
        rows={}
        for j,page in enumerate(tables,1):
            if 'Bevölkerung nach Umgangssprache und Staatsangehörigkeit' not in page[:235]:continue
            section=page.split('Österreicher')[0]
            for k,name,num in re.findall(r'(?m)^ *(\d{1,5}) +(.+?) +((?:(?:\d+|-) +){10}(?:\d+|-)) *$',section):
                v=[count(a)for a in num.split()]
                assert v[0]==sum(v[1:]) and k not in rows and k[0]==str(i),(prov,k,j,v)
                rows[k]=(name,j,v)
            if 'Österreicher'in page:break
        province=rows.pop(str(i))[2]
        detail=Counter()
        for k,(n,j,v) in rows.items():
            city='(Stadt)' in n or n=='Innsbruck-Stadt'
            name=n.replace(' (Stadt)','').replace('Innsbruck-Stadt','Innsbruck')
            if i<=2 and len(k)==3 and not city:
                # The underlying municipality counts must explain every district total.
                children=[q for key,(_,_,q) in rows.items()if key.startswith(k) and len(key)==5]
                assert [sum(a) for a in zip(*children)]==v,(k,n)
                continue
            if len(k)==5 or i==9 or city:
                g=adm[k+'01' if city else k]
                if i==9:
                    assert namekey(n.split(', ')[1]) in namekey(g.name)
                    name='Wien · '+n.split(', ')[1]
                else:assert namekey(name) in namekey(g.name),(k,name,g.name)
                matches=[p for p in local[namekey(name)] if km(pt(g),p[3:5])<15]
                p=only(matches)
                if not p:
                    p=[name,'',prov,g.x,g.y,[],'AT01'+k,g.id]
            else:
                g=adm.get(k)
                if not g:
                    seat=legacy.get(k,n)
                    opts=lookup('AT',seat)
                    g=resolve(opts,[prov],seat=True)
                    if not g:g=only([a for a,z in opts if a.cls in ('PPLA2','PPLA3')])
                    assert g,(k,seat)
                else:assert namekey(n.replace(' (Land)','')) in namekey(g.name),(k,n,g.name)
                p=[name,'',prov,g.x,g.y,[],'AT01'+k,g.id]
            assert save(p,code,v[0],dict(zip(keys,v[1:])),j,'Table 5 · '+k+' '+n+' · p. '+str(j)),(p[0],code,k)
            detail.update(dict(enumerate(v)))
        assert [detail[k]for k in range(11)]==province,(prov,detail,province)
        grand+=province[0]
        print(code,prov,stats[code],province[0],flush=True)
    print('Austria total',grand,flush=True)

    assert grand==8032926

def finish():
    import hashlib
    for p in places:p[5].sort(key=lambda r:(r[0],r[1]=='L'))
    titles={}
    seen=Counter(r[2] for p in places for r in p[5])
    with open('additional-tables.csv','w',encoding='utf-8',newline='') as f:
        cols=['kept','balance','unlocated','ambiguous','conflict','overlap','reserved']
        w=csv.writer(f)
        w.writerow(['id','region','year','question','unit','publisher','raw_url','population_url',*cols,'notes'])
        for code,(t,m,link) in catalog.items():
            publisher,area,unit,url,kind,note,*other=ext[code]
            measure='Language group declaration' if kind=='shares' else 'Language at home' if code in ('wPL21L','wLV2011L') else {'N':'Ethnicity / nationality','X':'Ethnic affiliations','L':'Mother tongue','U':'Language of daily use'}[m]
            w.writerow([code,area,t,measure,unit,publisher,link,*[other[0] if other else ''],*(stats[code][k]for k in cols),note])
            assert seen[code]==stats[code]['kept'],code
            if seen[code]:titles[code]=str(t)+' · '+unit+' · '+measure
            else:del ext[code]
    for key,v in [('census',places),('ext',ext),('extraLabels',morelabels),('tableTitles',titles)]:
        (output/(key+'.json')).write_text(json.dumps(v,ensure_ascii=False,separators=(',',':')))
    if '--baseline' in sys.argv:
        original=dict(csv.reader(open('v4/inputs.tsv'),delimiter='\t'))
        hashes=dict(csv.reader(open('v4/inputs-sha256.tsv'),delimiter='\t'))
        for fn in sorted(used):
            if fn not in original:
                original[fn]=links[fn]
                with open(fn,'rb') as src:hashes[fn]=hashlib.file_digest(src,'sha256').hexdigest()
        assert set(hashes)==set(original)
        for f,v in [('inputs.tsv',original),('inputs-sha256.tsv',hashes)]:
            with open(f,'w') as stream:
                for k,s in sorted(v.items()):print(k,s,sep='\t',file=stream)
        print('Inputs',len(original),flush=True)
    print('New locations',len(places)-before,'more observations',sum(seen[c]for c in catalog),'tables',len(titles),flush=True)
if __name__=='__main__':
    ukraine();romania();balkans();hungary();polish_gmina();historic_poland();tyrol();estonia();latvia();lithuania();belarus();austria2001();finish()
