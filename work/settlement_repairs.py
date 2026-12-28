"""Traceable series corrections identified in the population change audit.

Read only the archived source files used for the base census. Check the
place, year, printed heading and line before using each observation.
"""
from collections import Counter, defaultdict
from pathlib import Path
import csv,json,re,zipfile
from balkan_tables import normal
from city_returns import cells, COLUMNS
from spatial import read

CODES={
    '+HR1921L':'sc sl de hu al roar tr cslo rt ru pl it fr en ou',
    '+RS1953N':COLUMNS[1953,'RS'],
    '+XK1953N':'sr hr sl mk me yud al tr osl onsl',
    '+SI1953N':'sr hr sl mk me yud hu de it at osl onsl',
    '+HR1991N':'hr sr mu yu ot',
    '+HR1991L':'hr sc sr it hu sl al cz rm mk sk rt ua ot na',
    'RO1992':'ro ar mr hu se de sx sw rm ua rt sr hr sl ot',
    'RO2002':'ro hu rm ua de rl tr ta sr sk bg hr gr jw cz pl it cn am cs ot ud',
    'RO2002L':'ro hu rm ua de rl tr ta sr sk bg hr gr cz pl it cn yi am ot ud',
    'RO2011':'ro hu rm ua de tr rl ta sr sk bg hr gr jw it cz pl cn cs am mk ot na'
}


def detail(keys,values):
    counts=Counter({k:int(n)for k,n in zip(keys.split(),values[1:],strict=True) if n not in ('-','0','*')})
    balance=int(values[0])-sum(counts.values())
    if balance:
        assert '*' in values and balance>0
        counts['su']=balance
    return counts


def record(year,measure,src,totals,line,note):
    pairs=[v for p in sorted(totals.items(),key=lambda z:(-z[1],z[0]))for v in p]
    return [year,measure,src,sum(totals.values()),pairs,line,note]


def former_settlements(add,census,folder=Path('pdf')):
    """Recover unnumbered sections of Varga's tables before incorporation.

    Check each 1910 fingerprint against GISta. Never copy a municipal
    subtotal or infer a split from the 1956 population-only rows.
    """
    arad=(folder/'ar.txt').read_text().split('\f')
    hunedoara=(folder/'hd.txt').read_text().split('\f')
    entries=[]
    dates=['1900a','1920n','1930a','1930n','1941n','1966a','1966n']
    for pid,unit,county,page,title,expected in [
        ('M5507012','87175','hd',34,'Jiu-Coroieşti - Zsilykorojesd(a)',['1850n',*dates]),
        ('M4709015','9262','ar',2,'Aradu Nou - Újarad',dates[:5]),
        ('M4401007','9262','ar',2,'Micălaca - Mikelaka',dates[:2]),
        ('M4401015','9262','ar',3,'Mureşel - Zsigmondháza',dates[:5]),
        ('M4709004','9262','ar',3,'Sânnicolaul Mic - Kisszentmiklós',dates[:5]),
        ('M4406002','11584','ar',68,'Rovine - Magyarpécska',dates)
    ]:
        place=census[pid]
        block=(arad if county=='ar' else hunedoara)[page-1]
        section=block.split(title+'\n')[1].split('\n\n')[0]
        rows={}
        for line in section.splitlines():
            date,*fields=re.sub(r'\([a-z]\)','',line).split()
            if date in (*dates,'1850n','1910a'):
                assert date not in rows
                rows[date]=[0 if x in ('.','-') else int(x) for x in fields]
        orig=next(r for r in place[5] if r[2]=='h10')
        values=dict(zip(orig[4][::2],orig[4][1::2]))
        assert [orig[3],values['ro'],values['hu'],values['de']]==rows.pop('1910a')[:4],pid
        assert list(rows)==expected,(pid,rows)
        if county=='hd':
            assert [v[0] for v in rows.values()]==[323,513,657,1238,1238,921,564,564]
        for date,(population,*values) in rows.items():
            measure='L' if date[-1]=='a' else 'N'
            groups=['ro','hu','de','ot','yi' if measure=='L' else 'jw','rm','ua','sr','sk']
            if county=='ar':groups.append('bg')
            counts=Counter(dict(zip(groups,values,strict=True)))
            counts['ot']-=sum(values[4:])
            assert min(counts.values())>=0 and sum(counts.values())==population
            name='Jiu-Coroiești' if county=='hd' else place[0]
            add(pid,'URO21_'+unit,record(int(date[:4]),measure,'v'+county,+counts,page,name))
        entries.append([place[0],place[1],pid,*place[3:5],orig[3],orig[3],rows['1920n'][0],'',
                        '1910 total and Romanian, Hungarian, German columns agree',
                        f'https://www.kia.hu/kiakonyvtar/konyvtar/erdely/erd2002/{county}etn02.pdf#page={page}'])

    comparison=Path('Transylvania-1910-1920.csv')
    with comparison.open(encoding='utf-8-sig',newline='') as stream:
        header,*report=csv.reader(stream)
    keys={row[2] for row in entries}
    report=[r for r in report if r[2] not in keys]
    assert len(report)==3942 and len(keys)==len(entries)
    with comparison.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(header)
        writer.writerows(sorted(report+entries))


def rediu(add):
    # Rediu and Horlești have several namesakes. The GeoNames parent
    # code for these two villages is Rediu, Iași, SIRUTA 95239.
    for year,src,f,i in [(1992,'RO1992','romania1992.html',9781),(2002,'RO2002','romania2002.html',9709),
                          (2002,'RO2002L','roLang.html',9709),(2011,'RO2011','ro2011.html',9932)]:
        lines=Path(f).read_text().splitlines()
        header=cells(lines[i-1])
        assert header[0]=='REDIU'
        types='L'if src.endswith('L')else'N'
        total=0
        for j in range(i+1,i+(5 if year==2011 else 6)):
            name,*values=cells(lines[j-1])
            total+=int(values[0])
            pid={'REDIU':'RO669013','HORLESTI':'RO675997','VALEA LUPULUI':'RO663651'}.get(name)
            if not pid:continue
            groups=detail(CODES[src],values)
            add(pid,'URO21_95239' if name!='VALEA LUPULUI' else None,
                record(year,types,src,groups,j,name+' · Rediu · Iași'))
        assert total==int(header[1])


def hunedoara(data,seat):
    # The town's 1956 return omits Hășdat and Peștișu Mare. Verify
    # their population in Varga, pp. 8–10. Only the commune table
    # publishes a breakdown for the whole area. Preserve both levels.
    section=Path('pdf/hd.txt').read_text().split('Municipiul Hunedoara - Vajdahunyad municípium')[1].split('Municipiul Orăştie')[0]
    extra=[int(n) for n in re.findall(r'(?m)^1956 +([0-9]+) +\.',section)]
    assert extra==[611,1221]
    core=next(r for r in seat[5]if r[:3]==[1956,'N','vhd'])
    full=next(line.split() for line in section.splitlines() if line.startswith('1956n'))
    name,*values=cells(Path('comm1956.html').read_text().splitlines()[1530])
    assert name=='HUNEDOARA' and int(values[0])==core[3]+sum(extra)==38330
    groups=detail('ro hu de jw rm ua ssr rl sk ta tr bg cz gr pl am ot ud',values)
    assert [int(n) for n in full[1:5]+full[6:11]]==[38330]+[groups[k]for k in 'ro hu de jw rm ua ssr sk'.split()]
    src='wRO1956N'
    unit='URO21_86810'
    pid='TOT'+unit
    data['ext'][src]=['Population Statistics','Romania','Municipality',
        'https://pop-stat.mashke.org/romania-ethnic-comm1956.htm','localTotal',
        'Hunedoara includes Hășdat and Peștișu Mare. The settlement series is separate.']
    data['links'][pid]={src:[unit,'municipality']}
    data['municipal'][unit]=pid
    data['census'].append([seat[0],seat[1],'Romania',*seat[3:5],
        [record(1956,'N',src,groups,1531,name)],pid,''])


def generate(data):
    census={p[6]:p for p in read('census')}
    hunedoara(data,census['M5514000'])
    official=read('official')
    regions=read('regional')
    tiles={**official['tiles'],**regions['tiles']}
    links=official['links']
    for k,v in regions['links'].items():links.setdefault(k,{}).update(v)
    # The 1953 Drenica entry had been attributed to the other Trstenik.
    for year,line in [(1948,7796),(1953,24)]:
        src=f'+XK{year}N'
        key='XK784874'
        old=next(r for r in census[key][5]if r[2]==src)
        assert old[5]==line and 'drenicki' in normal(old[6])
        census[key][5].remove(old)
        links[key].pop(src)
        data['withdraw'].append([key,src,line])
    new={}
    for country,required in [('RO',{'669013':'95239','675997':'95239'}),
                             ('XK',{'784875':'07','784365':'18','788977':'18','830188':'18'})]:
        with zipfile.ZipFile(('ro'if country=='RO' else country)+'.zip')as f:
            for row in f.open(country+'.txt'):
                k,name,_,_,lat,lon,level,_,co,_,_,admin,*_=row.decode().split('\t')
                if k not in required:continue
                pid=co+k
                assert country==co and level=='P' and required.pop(k)==admin and pid not in census
                new[pid]=[name,'',co,float(lon),float(lat),[],pid,'']
        assert not required
    census.update(new)
    data['census'].extend(new.values())
    # A previous cross-border polygon match linked a Slovenian settlement
    # to an Austrian district. Use the actual Slovenian commune in later
    # returns. The Hungarian census dates keep their native geometry.
    for pid,uid in [('M0905027','USI21_105'),('M0908007','USI21_033')]:
        assert not links.get(pid,{}).get('tksi')
        data['links'].setdefault(pid,{})['tksi']=[uid,'parent']

    raw_keys={(r[2],r[5]):p[6]for p in census.values()for r in p[5] if len(r)>5 and r[2].startswith('+')}
    added=set()
    def add(pid,unit,row):
        if not unit:
            keys={v[0] for v in links[pid].values()}
            assert len(keys)==1,(pid,keys)
            unit=keys.pop()
        assert unit in tiles
        previous=census[pid][5]
        if pid not in new:previous=previous+data['amendments'].get(pid,[])
        matching=next((r for r in previous if r[:2]==row[:2]),None)
        if matching:
            assert matching[2:4]==row[2:4] and matching[5]==row[5],(pid,matching,row)
            return
        src=row[2]
        if src.startswith('+'):
            key=(src,row[5])
            # The district heading and later municipal inventory
            # disambiguate these three previously mislocated names.
            other=raw_keys.get(key)
            if other:
                assert (other,pid) in {('XK788976','XK788977'),('HR3263713','HR3201132'),('HR3263850','HR3338858')}
                prior=next(r for r in census[other][5] if r[2]==src)
                assert prior[3]==row[3] and dict(zip(prior[4][::2],prior[4][1::2]))==dict(zip(row[4][::2],row[4][1::2]))
                data['withdraw'].append([other,src,row[5]])
            assert key not in added,(key,pid)
            added.add(key)
        if pid in new:new[pid][5].append(row)
        else:data['amendments'].setdefault(pid,[]).append(row)
        if src not in links.get(pid,{}):
            data['links'].setdefault(pid,{})[src]=[unit,'parent']
        else:assert links[pid][src][0]==unit
    former_settlements(add,census)
    rediu(add)
    refs=read('ext')
    cache={}
    def table(src):
        path=refs[src][3].split('/')[-1]
        if path not in cache:
            rows={}
            title=''
            for j,line in enumerate((Path('bal')/path).read_text().splitlines(),1):
                if line.startswith('<tr><th>'):title=cells(line)[0]
                elif line.startswith('<tr><td>'):rows[j]=(title,cells(line))
            cache[path]=rows
        return cache[path]
    def supply(pid,src,names,group,indices,unit=None):
        year=int(src[3:7])
        keys=CODES.get(src,COLUMNS.get((1961 if year==1971 else year,'*')))
        assert keys
        total=Counter()
        for i,name in zip(indices,names,strict=True):
            district,fields=table(src)[i]
            assert normal(district)==normal(group) and normal(fields[0])==normal(name),(src,i,district,fields[0])
            total.update(detail(keys,fields[2 if year==1981 or src=='+HR1991L'else 1:]))
        note=' + '.join(names)+' · '+group
        if len(indices)>1:note+=' · lines '+', '.join(map(str,indices))
        add(pid,unit,record(year,src[-1],src,total,indices[0],note))

    # GeoNames 3188498 has both names. The two returns are disjoint,
    # separate rows in each census. Use their sum at the common location.
    for src,group,i in [('+HR1961N','Umag',13662),('+HR1971N','Umag',13122),('+HR1981N','Buje',7706),
                         ('+HR1991N','Buje',336),('+HR1991L','Buje',336)]:
        supply('HR3188498',src,['Umag','Umag-Komunela'],group,[i,i+1],'UHR21_04685')
    for pid,name,group,unit,rows in [
        ('HR3201047','Dubrovnik','Dubrovnik','00981',{'1981N':8632,'1991N':1253,'1991L':1253}),
        ('H6802002','Daruvar','Daruvar','00671',{'1981N':8199}),
        ('H6808000','Slav. Požega','Slavonska Požega','03514',{'1981N':12669}),
        ('HR3203943','Blato','Korčula','00256',{'1971N':10041,'1981N':10095,'1991N':2749,'1991L':2735})]:
        for suffix,line in rows.items():
            supply(pid,'+HR'+suffix,[name],group,[line],'UHR21_'+unit)
    supply('BA3203653','+BA1981N',['Bos. Krupa'],'Bosanska Krupa',[424])
    supply('BA3202081','+BA1948N',['Dervernta'],'Grad Dervernta',[4227])
    for pid,i,name in [('SI3200379',106,'Gorenja Vas'),('SI3192813',112,'Poljane')]:
        supply(pid,'+SI1953N',[name],'Kranj',[i])
    # Senj had its own city line, followed separately by the three
    # communes of the surrounding district on the same reference footprint.
    supply('HR3191055','+HR1921L',['Senj'],'Senj, grad',[5506],'UHR21_03875')
    supply('H6609001','+HR1921L',['Jablanac'],'Kotar Senj',[5544],'UHR21_03875')
    supply('H6609003','+HR1921L',['Sveti Juraj'],'Kotar Senj',[5546],'UHR21_03875')
    supply('SI3191033','+SI1948N',['Št. Jernej'],'Novo mesto',[955],'USI21_119')
    supply('SI3199297','+SI1948N',['Hrastnik'],'Trbovlje',[1297],'USI21_034')
    supply('SI3199297','+SI1953N',['Hrastnik'],'TRBOVLJE',[421],'USI21_034')
    supply('RS789210','+RS1953N',['Kostolac-Grad'],'POŽAREVAČKI',[1239],'URS21_71340')
    supply('RS837140','+RS1953N',['Kostolac-Selo'],'POŽAREVAČKI',[1240],'URS21_71340')
    # Gruda's former settlements were reported under Dubrovnik. Match
    # only unique names under that heading, using confirmed 1961 IDs.
    for src in ('+HR1971N','+HR1981N','+HR1991N','+HR1991L'):
        lookup=defaultdict(list)
        for i,(district,fields) in table(src).items():
            if normal(district)=='dubrovnik':lookup[normal(fields[0])].append(i)
        for pid,refs_for_village in links.items():
            if refs_for_village.get('+HR1961N',[None])[0]!='UHR21_01988':continue
            r=next(r for r in census[pid][5]if r[2]=='+HR1961N')
            old=r[6].split(' · ')[0]
            key=normal(old)
            if len(lookup[key])!=1:continue
            supply(pid,src,[old],'Dubrovnik',lookup[key],'UHR21_01988')

    peja='UXK17_46174442B68655904469874'
    drenas='UXK17_46174442B74420704895761'
    supply('XK784875','+XK1948N',['Trstenik'],'Drenički',[7796],drenas)
    supply('XK784875','+XK1953N',['Trstenik'],'Drenički',[24],drenas)
    for i,gn,name in [(153,829536,'Donji Barani'),(154,791065,'Drelje'),(156,830188,'Glođane'),
                       (158,790546,'Goraždevac'),(159,788977,'Kruševac'),(161,787157,'Peć'),
                       (162,793238,'Stari Raušić'),(164,784874,'Trstenik'),(166,784365,'Vitomirica'),(167,784028,'Zahać')]:
        supply('XK'+str(gn),'+XK1953N',[name],'Pećki',[i],peja)
    for pid,name,indices in [('XK784875','Trstenik',[27639,26757,26881]),('XK784874','Trstenik',[28346,27641,27608]),
                             ('XK791065','Drelje',[28294,27592,27553]),('XK830188','Glođane',[28299,27588,27558]),
                             ('XK788977','Kruševac',[28310,27606,27569]),('XK784365','Vitomirica',[28350,27584,27612])]:
        for year,line in zip((1961,1971,1981),indices):
            in_drenas=pid=='XK784875'
            supply(pid,f'+XK{year}N',[name],'Glogovac'if in_drenas else 'Peć',[line],drenas if in_drenas else peja)
    # A unique alternative with the reported parent and the same
    # name exists for each of these Bosnia and Herzegovina settlements.
    # Preserve the entire series, including its 2013 village question.
    import shapely as geo
    from regional import ROOT
    areas={v['properties']['shapeName']:v for v in json.loads((ROOT/'BIH3.geojson').read_text())['features']}
    data['moves']={}
    with zipfile.ZipFile('BA.zip') as archive:
        gazetteer={a[0]:a for a in (line.decode().split('\t') for line in archive.open('BA.txt'))}
    for previous,k,district in [('BA3262889','3191624','Bosanski Petrovac'),('BA3278646','3277612','Velika Kladuša'),
                                ('BA3279075','3204730','Kostajnica')]:
        p=census[previous]
        q=gazetteer[k]
        x,y=float(q[5]),float(q[4])
        area=areas[district]
        assert q[1]==p[0] and 'BA'+k not in census and geo.geometry.shape(area['geometry']).contains(geo.Point(x,y))
        for r in p[5]:
            if r[2]=='BA2013':continue
            assert normal(district) in normal(r[6].replace('BOS. PETROVAC','BOSANSKI PETROVAC')),(r,district)
        data['moves'][previous]=['BA'+k,x,y,'UBA13_'+area['properties']['shapeID']]
    for p in new.values():p[5].sort(key=lambda r:(r[0],r[1]=='L'))
    print('Checked',len(added),'committee, commune and settlement returns from the Yugoslav census tables')
