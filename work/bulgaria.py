"""Link Bulgaria's census by municipality and preserve the finer 2011 table."""
from collections import Counter, defaultdict
from pathlib import Path
import re, zipfile

import shapefile
from shapely.geometry import Point, shape
from balkan_tables import composite
from city_returns import cells
from official_areas import LOCAL
from regional import outline
from settlement_repairs import record
from spatial import read

TABLES = {
    2011: ('bulgaria-ethnic-loc2011.htm','bg tr rm ot ud noans',(7364570,5664624,588318,325343,49304,53391,683590)),
    2021: ('bulgaria-ethnic2021.htm','bg tr rm ot cant refuse na',(6519789,5118494,508378,266720,79006,15746,63767,467678))
}
# The two municipalities of Byala have to be resolved by province. Dobrich
# city is distinct from the surrounding municipality in both enumerations.
CODES = {('ВАРНА','БЯЛА'):'VAR05',('РУСЕ','БЯЛА'):'RSE04',
         ('ДОБРИЧ','ДОБРИЧ-ГРАД'):'DOB28',('ДОБРИЧ','ДОБРИЧКА'):'DOB15',
         ('СОФИЯ (СТОЛИЧНА ОБЩИНА)','СОФИЯ (СТОЛИЧНА ОБЩИНА)'):'SOF46'}
VELINGRAD = ('UBG21_PAZ08','UBG21_PAZ39')


def norm(s):
    return re.sub(r'\W','',s.upper())


def counts(year,fields):
    keys = TABLES[year][1].split()
    v = Counter({k:int(n) for k,n in zip(keys,fields[1:],strict=True) if n not in ('0','-','…')})
    balance = int(fields[0])-sum(v.values())
    if balance:
        assert '…' in fields and balance>0,(year,fields)
        v['su'] = balance
    return v


def table(year,names):
    path,cols,expected = TABLES[year]
    headings = {}
    reported = defaultdict(Counter)
    towns = defaultdict(list)
    result = {}
    for i,line in enumerate((Path('bal')/path).read_text().splitlines(),1):
        if i<14 or not line.startswith(('<tr><th>','<tr><td>')):continue
        name,latin,*values = cells(line)
        if i==14:
            assert tuple(map(int,values))==expected
            continue
        heading = '<th>' in line
        if heading and (year==2021 or '<a>' in line):
            province = name.upper()
            headings[province] = counts(year,values)
            # Sofia is simultaneously a province and a municipality.
            if year!=2011 or i!=5569:continue
        if year==2011 and not heading:
            if '<b>' not in line and values[0].isdigit() and int(values[0]):
                towns[unit].append((i,name,latin,values))
            continue
        code = CODES.get((province,name.upper()))
        if not code:
            code, = names[norm(name)]
        unit = 'UBG21_'+code
        assert unit not in result
        v = counts(year,values)
        reported[province].update(v)
        result[unit] = i,name,province,v
    assert len(headings)==len(reported)==28 and len(result)==(264 if year==2011 else 265)
    for province,v in headings.items():
        # Suppression can hide different cells at each level. Verify the
        # population and all disclosed totals without assigning hidden counts.
        got = reported[province]
        assert sum(got.values())==sum(v.values()),(province,got,v)
        for k in cols.split():
            assert -v['su']<=v[k]-got[k]<=got['su'],(province,k,got,v)
    assert sum(headings.values(),Counter())==counts(year,list(map(str,expected)))
    if year==2011:
        for unit,rows in towns.items():
            assert sum(int(values[0]) for _,_,_,values in rows)==sum(result[unit][3].values()),unit
    return result,towns


def geography(year):
    file = 'v9/lau21.zip' if year==2021 else 'v11/raw/lau2011.zip'
    with shapefile.Reader(file) as src:
        for row in src.iterRecords():
            if row['CNTR_CODE']=='BG':
                yield row['LAU_ID'],row['LAU_NAME'],shape(src.shape(row.oid).__geo_interface__)


def gazetteer():
    with zipfile.ZipFile('BG.zip') as archive:
        for row in archive.open('BG.txt'):
            q = row.decode().split('\t')
            if q[7]=='ADM2' or q[6]=='P':
                yield 'BG'+q[0],q[1].removeprefix('Obshtina '),q[2],q[3],float(q[5]),float(q[4]),q[7],q[11]


def generate(data):
    official = read('official')
    tiles = official['tiles']
    names = defaultdict(list)
    regions = {}
    for code,name,g in geography(2021):
        names[norm(name)].append(code)
        regions[code] = g
        if 'UBG21_'+code not in tiles:
            new = outline('BG',2021,{code:(name,g)},{})
            data['tiles'].update(new)
            tiles.update(new)
    assert len(regions)==265
    uid,tile = composite(tiles,'BG','Велинград','Velingrad2011',VELINGRAD)
    data['tiles'][uid] = tiles[uid] = tile
    data['owners'].update({k:uid for k in VELINGRAD})
    src = 'wBG2011N'
    data['ext'][src]=['Population Statistics','Bulgaria','Municipality','https://pop-stat.mashke.org/'+TABLES[2011][0],
        'municipal','Municipality totals from the 2011 census. Each total includes all settlements. Suppressed cells remain grouped. Sarnitsa was then part of Velingrad.']
    units,towns = table(2011,names)
    assert set(units)=={'UBG21_'+k for k in regions}-{VELINGRAD[1]}
    for base,(line,name,province,values) in units.items():
        unit = uid if base==VELINGRAD[0] else base
        item = tiles[unit]
        pid = 'TOT'+unit
        data['municipal'][unit] = pid
        r = record(2011,'N',src,values,line,name+' · '+province)
        data['census'].append([item[0],'','Bulgaria',*item[1:3],[r],pid,''])
        data['links'][pid]={src:[unit,'municipality']}

    census = {p[6]:p for p in read('census') if p[6].startswith('BG')}
    src = '+BG2021N'
    current = {r[5]:(pid,r) for pid,p in census.items() for r in p[5] if r[2]==src}
    municipalities = {code:(pid,name,x,y) for pid,name,_,_,x,y,level,code in gazetteer() if level=='ADM2'}
    units,_ = table(2021,names)
    assert set(units)=={'UBG21_'+k for k in regions}
    for unit,(line,name,province,values) in units.items():
        if line in current:
            old,r = current.pop(line)
            assert dict(zip(r[4][::2],r[4][1::2]))==dict(values)
            if official['links'][old][src][0]==unit:continue
            assert old=='BG730873' and unit=='UBG21_PVN23'
            data['withdraw'].append([old,src,line])
        pid,label,x,y = municipalities[unit[6:]]
        assert regions[unit[6:]].covers(Point(LOCAL(x,y)))
        r = record(2021,'N',src,values,line,name+' · '+province)
        if pid in census:
            assert all(q[0]!=2021 for q in census[pid][5])
            data['amendments'].setdefault(pid,[]).append(r)
        else:
            data['census'].append([label,name,'Bulgaria',x,y,[r],pid,''])
        data['links'].setdefault(pid,{})[src]=[unit,'municipality']
        data['municipal'].setdefault(unit,pid)
    assert not current
    print('Bulgaria municipal tables, 264 in 2011 and 265 in 2021')
    # Byala in the 1956 table follows the Ruse province heading. The
    # seaside namesake in Varna retains its own 2011 and 2021 figures.
    byala = next(r for r in census['BG732721'][5] if r[2]=='+BG1956N')
    original = Path('bal/bulgaria-ethnic1956.htm').read_text().splitlines()
    assert byala[5]==217 and cells(original[214])[0]=='Русе'
    assert cells(original[216])[:3]==['гр. Бяла','gr. Bjala','7854']
    data['withdraw'].append(['BG732721',byala[2],217])
    data['amendments'].setdefault('BG732720',[]).append(byala)
    data['links'].setdefault('BG732720',{})[byala[2]]=['UBG11_07603','parent']
    settlements(data,official,regions,census,towns)

def settlements(data,official,regions,census,towns):
    import json
    from shapely import STRtree

    # EKATTE lists the municipality explicitly. Several same-named stations
    # and villages even share a municipality. The station codes start with 14.
    indexed = defaultdict(list)
    register = json.loads(Path('v26/bg-register.json').read_text())
    names = {norm(v[0]):k[6:] for k,v in official['tiles'].items() if k.startswith('UBG21_') and len(k)==11}
    for province,districts in register.items():
        for name,locations in districts.items():
            code = CODES.get((province.upper(),name.upper())) or names[norm(name)]
            base = 'UBG21_'+code
            if base==VELINGRAD[1]:base=VELINGRAD[0]
            for number,location in locations.items():
                indexed[base,norm(location['name'])].append((number.zfill(5),location))

    # Process the entire GISCO layer at once, keeping borders coincident.
    areas = {key:(name,g) for key,name,g in geography(2011)}
    keys = list(areas)
    index = STRtree([areas[k][1] for k in keys])
    src = '+BG2011N'
    old = {r[5]:(pid,r) for pid,p in census.items() for r in p[5] if r[2]==src}
    by_seat = defaultdict(list)
    matched = set()
    seen = set()
    relinked = 0
    missing = []
    for base,items in towns.items():
        for line,name,latin,fields in items:
            title = name.removeprefix('ГР. ').removeprefix('МАН.').split(' (')[0]
            options = indexed[base,norm(title.replace('ФЕЛТФЕБЕЛ','ФЕЛДФЕБЕЛ'))]
            if len(options)>1:
                if title in ('БОВ','ЛАКАТНИК','ОРЕШЕЦ') and any(k.startswith('14') for k,q in options):
                    options = [(k,q) for k,q in options if k.startswith('14')==('ГАРА ' in name)]
                else:
                    options = [(k,q) for k,q in options if (q['type']=='гр.')==name.startswith('ГР.')]
            entry = old.pop(line,None)
            point = None
            if len(options)==1:
                ek,q = options[0]
                x,y = q['longitude'],q['latitude']
                point = Point(LOCAL(x,y))
                if min(regions[s[6:]].distance(point) for s in (VELINGRAD if base==VELINGRAD[0] else [base]))>300:
                    raise ValueError((base,name,x,y))
                assert ek not in seen,(ek,name,base)
                seen.add(ek)
            elif entry:
                # Earlier names absent from the newer register retain the
                # existing point and its original reporting ID.
                x,y = census[entry[0]][3:5]
                point = Point(LOCAL(x,y))
                ek = None
            else:
                missing.append((line,base,name,int(fields[0])))
                continue
            if ek in areas:
                cell = ek
            else:
                hits = index.query(point,predicate='within')
                cell = keys[hits[0]] if len(hits)==1 else None
            uid = 'UBG11_'+cell if cell else None
            if entry and ek and Point(LOCAL(*census[entry[0]][3:5])).distance(point)>2500:
                # A distant namesake may have a plausible name. Transfer the
                # row to a new locality keyed by the national settlement code.
                assert len(census[entry[0]][5])==1
                data['withdraw'].append([entry[0],src,line])
                entry = None
                relinked+=1
            if entry:
                pid,r = entry
                assert r[3]==int(fields[0])
                ref = official['links'].get(pid,{}).get(src)
                if ref and uid and ref[0]!=uid:
                    data['relink'].append([pid,src,ref[0],uid])
                    relinked+=1
                elif not ref and uid:
                    data['links'].setdefault(pid,{})[src]=[uid,'inside']
            else:
                pid = 'BGE'+ek
                r = record(2011,'N',src,counts(2011,fields),line,name+' · '+latin+' · EKATTE '+ek)
                assert uid,(line,name)
                label = latin.removeprefix('GR. ').title()
                if title=='КОСТЕНЕЦ':
                    label = 'Kostenets ' + ('(town)' if name.startswith('ГР. ') else '(village)')
                if title=='КНЕЖА':label='Knezha'
                data['census'].append([label,name.title(),'Bulgaria',x,y,[r],pid,''])
                data['links'][pid]={src:[uid,'inside']}
            if uid:
                by_seat[cell].append(pid)
            matched.add(line)
    assert not old
    assert {i for i,*_ in missing}=={879,880,2734,2736,2738,2743,2760}
    assert len(matched)==5114 and sum(v[3] for v in missing)==95
    print('BG settlements',len(matched),'relinked',relinked,'without coordinates',len(missing))
    seats = {k:pids[0] for k,pids in by_seat.items() if len(pids)==1}
    tiles = outline('BG',2011,areas,seats)
    for k,tile in tiles.items():
        if tile!=official['tiles'].get(k):data['tiles'][k]=tile
