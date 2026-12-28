"""Whole municipal census returns for dates with uneven settlement coverage."""
from collections import defaultdict, Counter
import json,re,unicodedata
from pathlib import Path
from regional import ROOT
from spatial import read,polygon
from local_areas import merge,parts
import numpy as np
from math import atan,exp,pi

# Use the enumerated subrow where Kosovo also reports an estimated population.
COLUMNS={
 'bosnia-ethnic2013':'bs sr hr bn mu bh yu me or rm al ua tr sl mk ot ud na',
 'bosnia-lang2013':'bn sr hr scr bchs hrs bs bsch bchr bh rm al tr ua de ot na',
 'kosovo-ethnic2011':'al sr bs tr rm ash eg go ot refuse na',
 'kosovo-ethnic2024':'al sr bs tr rm ash eg go ot refuse',
 'kosovo-lang2011':'al sr bs tr rm ot na',
 'kosovo-lang2024':'al sr bs tr rm ot',
 'montenegro-ethnic2003':'me sr bs mu al hr rm mk sl hu ru eg it de yu ot ra ud na',
 'montenegro-ethnic2011':'me sr bs mu al rm hr eg ru mk sl hu go it de tr sme mes mum mem mub bum bn yu ot ra ud',
 'montenegro-ethnic2023':'me sr bs mu al ru rm hr ua tr eg mk by de go sl hu ta sme mes mem mum bn yu ra onat refuse otherans',
 'montenegro-lang2003':'sr me al bs bn hr rm mk hu sl de ot ou',
 'montenegro-lang2011':'sr me bn bs al rm hr ru mk hu en de sl ro scr hrs sme mes ot rlang native refuse',
 'montenegro-lang2023mt':'sr me bn bs al ru rm ua hr tr mk en de by go scr hrs mes sme mefour bok yu olang native refuse otherans'
}
COUNTRIES={'bosnia':('BA','Bosnia and Herzegovina'),'kosovo':('XK','Kosovo'),'montenegro':('ME','Montenegro')}
EXPECTED={('BA',2013):3531159,('XK',2011):1739825,('XK',2024):1585566,('ME',2003):620145,('ME',2011):620029,('ME',2023):623633}


def rows(f):
    table=re.split('</table>',f.read_text(),flags=re.I)[0]
    for num,row in enumerate(re.split(r'<tr\b[^>]*>',table,flags=re.I)[1:]):
        yield num,[re.sub('<[^>]+>','',s).strip()for s in re.split(r'<t[dh]\b[^>]*>',row,flags=re.I)[1:]]


def normal(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.lower().replace('đ','dj')) if c.isalnum())


def table(key):
    co,country=COUNTRIES[key.split('-')[0]]
    year=int(re.search(r'\d+',key)[0])
    method='N' if 'ethnic' in key else 'L'
    src=f'w{co}{year}{method}'
    cols=COLUMNS[key].split()
    content=dict(rows(ROOT/(key+'.htm')))
    header=2 if co=='XK' else 1
    offset=1 if co=='BA' else 2
    assert len(content[header])==len(cols)+offset+1
    totals=Counter()
    for i,raw in content.items():
        if i<header+2 or not raw[offset].isdigit() or raw[0].startswith('-'):continue
        if co=='BA' and i in {3,4,13,17,32,45,49,63,73,78,88,96,159}:continue
        if co=='XK' and year==2024 and content.get(i+1,[''])[0].startswith('-'):
            assert 'regjistruar' in content[i+1][0]
            raw=raw[:2]+content[i+1][2:];i+=1
        counts=Counter()
        for code,value in zip(cols,raw[offset+1:],strict=True):
            if value.isdecimal():
                if int(value):counts[code]=int(value)
            else:assert value in ('-','z'),(key,i,value)
        balance=int(raw[offset])-sum(counts.values())
        if balance:
            assert year==2023 and balance>0 and 'z' in raw,(key,i,balance)
            counts['su']=balance
        totals.update(counts)
        yield co,year,method,src,raw[:offset],i+1,counts
    reference=content[4 if co=='XK' and year==2024 else header+1]
    assert sum(totals.values())==EXPECTED[co,year]==int(reference[offset]),(key,sum(totals.values()))
    if year!=2023:
        assert all(totals[k]==int(v if v!='-' else 0)for k,v in zip(cols,reference[offset+1:],strict=True)),key


def composite(tiles,co,label,code,members):
    unit=f'U{co}'+members[0][3:5]+'_'+code
    g=merge([polygon(poly)for k in members for poly in tiles[k][-1]])
    point=max(parts(g),key=lambda q:q.area).representative_point()
    x,y=point.x/1e4,(2*atan(exp(-point.y*pi/1800000))-pi/2)*180/pi
    # Retain exactly the shared vertices of the tiles being dissolved.
    rings=[[np.rint(np.asarray(r.coords)).astype(int).ravel().tolist()for r in [q.exterior,*q.interiors]]for q in parts(g)]
    return unit,[label,round(x,5),round(y,5),tiles[members[0]][3],co,code,None,rings]


def moldova(data,series,tiles):
    # The commune and settlement tables include district headings. Use
    # those exact returns instead of adding an incomplete list of places.
    names={normal(v[0]):k for k,v in tiles.items() if v[4]=='MD'}
    data['amendments']={'MD618426':[]}
    data['links']['MD618426']={}
    for year,total in [(2004,3383332),(2014,2804801),(2024,2409207)]:
        for method in ('N' if year==2004 else 'NL'):
            key=('moldova-'+('ethnic-' if method=='N' else 'lang-')+
                 ('loc' if year==2004 else 'comm')+str(year)+('mt' if method=='L' else '')+'.htm')
            path=Path('v5')/key
            columns=('md ro ua ru gag bg rm jw pl ot' if year==2004 else
                     'md ro ua gag ru bg rm ot ud' if method=='N' else 'md ro ru gag ua bg rm ot ud').split()
            def parse(r):
                values={}
                n=int(r[1])
                for code,s in zip(columns,r[2:],strict=True):
                    if s.isdecimal() and int(s):values[code]=int(s)
                    else:assert s in ('-','*','0'),(key,s)
                delta=n-sum(values.values())
                if delta:
                    assert delta>0 and '*' in r
                    values['su']=delta
                return [v for pair in sorted(values.items(),key=lambda z:(-z[1],z[0]))for v in pair]
            src=f'wMD{year}D{method}'
            original=f'wMD{year}{method}'
            summed=Counter()
            found=set()
            tags=re.split(r'<tr\b[^>]*>',path.read_text(),flags=re.I)[1:]
            for (i,r),tr in zip(rows(path),tags):
                if len(r)<2 or not r[1].isdecimal():continue
                if year==2014 and r[0]=='or. Chișinău (populația recenzată)':
                    assert int(r[1])==339079
                    data['amendments']['MD618426'].append([year,method,original,int(r[1]),parse(r),i+1,r[0]])
                    data['links']['MD618426'][original]=[names['chisinau'],'exact']
                if not tr.startswith('<th'):continue
                if r[0]=='Moldova':
                    ref=parse(r)
                    assert int(r[1])==total
                    continue
                label=re.sub(r'^(mun\. |municipiul |raionul |UTA )','',r[0]).split(' (')[0]
                unit=names[normal(label)]
                assert unit not in found
                found.add(unit)
                data['unitNames'][unit]=label
                pairs=parse(r)
                summed.update(dict(zip(pairs[::2],pairs[1::2])))
                series[unit].append([year,method,src,int(r[1]),pairs,i+1,r[0]])
            assert len(found)==35 and sum(summed.values())==total
            national=dict(zip(ref[::2],ref[1::2]))
            assert sum(max(0,n-summed[k]) for k,n in national.items())==summed['su'],(src,summed,national)
            note='Published district or municipal return. Moldovan and Romanian remain separate. Transnistrian returns are a separate source.'
            if year==2014:note+=' Chișinău reports only residents enumerated in 2014.'
            data['ext'][src]=['Population Statistics','Moldova','District or municipality','https://pop-stat.mashke.org/'+key,'municipal',note]
            print(key,len(found),total)



def generate(data):
    base=read('regional')
    tiles=base['tiles']
    for k,item in tiles.items():
        if k.startswith('UBA13_'):
            # Both Novi Grads and both Trnovos are different municipalities.
            overrides={'43093233B94913651340481':'Novi Grad Sarajevo','43093233B37160773543814':'Višegrad'}
            item[0]=overrides.get(item[5],item[0])
    names={(v[4],normal(v[0])):k for k,v in tiles.items() if v[4] in ('BA','XK','ME')}
    assert len(names)==142+38+23
    def code(co,name):return names[co,normal(name)]
    owners={}
    # The Sarajevo city returns in earlier volumes pool parts in these
    # five municipalities. Plav and Berane also split after the 2011 census.
    for country,label,key,children in [
        ('BA','Sarajevo','sarajevo',['Centar','Ilidža','Novi Grad Sarajevo','Novo Sarajevo','Stari Grad']),
        ('ME','Berane','berane',['Berane','Petnjica']),('ME','Plav','plav',['Plav','Gusinje'])]:
        origin=[code(country,name) for name in children]
        unit,value=composite(tiles,country,label,key,origin)
        data['tiles'][unit]=value
        for k in origin:owners[k]=unit
    aliases={
        'BA':{'Doboj-Istok':'Doboj East','Foča - FBiH':'Foča-Ustikolina','Pale - FBiH':'Pale-Prača',
              'Grad Mostar':'Mostar','Prozor':'Prozor-Rama','Centar Sarajevo':'Centar','Stari Grad Sarajevo':'Stari Grad',
              'Trnovo - FBiH':'Trnovo (BiH)','Kupres - FBiH':'Kupres (BiH)','Kupres - RS':'Kupres',
              'Foča - RS':'Foča','Krupa na Uni':'Kupra na Uni','Novo Goražde':'Ustiprača',
              'Pale - RS':'Pale','Brčko':'Brcko District'},
        'XK':{'Mitrovicë':'Mitrovica','Gjakovë':'Gjakova','Gllogoc':'Drenas','Pejë':'Peja','Podujevë':'Podujeva',
              'Suharekë':'Suhareka','Malishevë':'Malisheva','Mamushë':'Mamusha','Mitrovicë Veriore':'North Mitrovica'},
        'ME':{'Tuzi':'Podgorica','Zeta':'Podgorica'}
    }
    mapping={(co,normal(k)):code(co,v) for co,n in aliases.items() for k,v in n.items()}
    for key,unit in mapping.items():names[key]=unit
    data['owners']=owners
    data['labels'].update(bchs='Bosnian–Croatian–Serbian',bsch='Bosnian–Serbian–Croatian',bchr='Bosnian–Croatian',otherans='Other answers')
    data['municipal']={}
    series=defaultdict(list)
    for key in COLUMNS:
        count=defaultdict(Counter);lines={};source_names=defaultdict(list)
        for co,t,m,src,local,line,counts in table(key):
            possible={names[co,normal(n)] for n in local if (co,normal(n)) in names}
            assert len(possible)==1,(key,line,local,possible)
            k=possible.pop()
            if co=='ME' and t<2013:k=owners.get(k,k)
            if k in count:assert co=='ME' and t==2023 and k==code('ME','Podgorica')
            count[k].update(counts)
            source_names[k].append(local[0] if co=='XK' else local[-1])
            lines.setdefault(k,line)
        assert len(count)=={('ME',2003):21,('ME',2011):21,('ME',2023):23,('BA',2013):142,('XK',2011):34,('XK',2024):38}[co,t]
        for k,values in count.items():
            n=sum(values.values())
            pairs=[v for pair in sorted(values.items(),key=lambda z:(-z[1],z[0])) for v in pair]
            series[k].append([t,m,src,n,pairs,lines[k],' + '.join(source_names[k])])
        country=COUNTRIES[key.split('-')[0]][1]
        note='Published municipal total. Settlement subrows are excluded.'
        if co=='XK' and t==2024:note+=' Only enumerated residents are included, omitting separate estimates for the north.'
        if co=='ME' and t==2023:note+=' Tuzi and Zeta are counted with Podgorica on the 2017 reference map. Suppressed counts remain in the balance.'
        data['ext'][src]=['Population Statistics',country,'Municipality','https://pop-stat.mashke.org/'+key+'.htm','municipal',note]
        print(key,len(count),sum(map(lambda c:sum(c.values()),count.values())))
    data['unitNames']={}
    moldova(data,series,tiles)
    for unit,rr in sorted(series.items()):
        tile=data['tiles'].get(unit) or tiles[unit]
        name,x,y,_,co,_,_,_=tile
        pid='TOT'+unit
        rr.sort(key=lambda r:(r[0],r[1]=='L'))
        data['census'].append([name,'',co,x,y,rr,pid,''])
        data['links'][pid]={r[2]:[unit,'municipality']for r in rr}
        data['municipal'][unit]=pid
    # Use the same normalized labels in the table, map and source notes.
    data['unitNames'].update({k:tile[0]for k,tile in tiles.items() if tile[4]=='BA'})
    data['unitNames'][code('BA','Krupa na Uni')]='Krupa na Uni'
    for k,pid in data['municipal'].items():
        if k in data['unitNames']:
            next(p for p in data['census'] if p[6]==pid)[0]=data['unitNames'][k]


if __name__=='__main__':generate({'tiles':{},'labels':{},'census':[],'ext':{},'links':{}})
