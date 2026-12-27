"""Reconcile reviewed historical names after all main imports. Run after geo.py."""
import csv
import json
import math
import re
import unicodedata
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from shapely.geometry import Point, Polygon

MAX_KM=10.0
root=Path('built')


def km(a,b):
    x,y,u,v=map(math.radians,[*a[3:5],*b[3:5]])
    return 12742.02*math.asin(math.sqrt(math.sin((y-v)*.5)**2+math.cos(y)*math.cos(v)*math.sin((x-u)*.5)**2))


def norm(s):
    return re.sub(r'[^a-z0-9]','',unicodedata.normalize("NFD",s.lower().replace("đ","d").replace("ł","l").replace('î','â')))


def comparison_rows():
    # Keep only a numbered locality, exclude commune subtotals. Consecutive
    # languages ro, hu and de are printed separately in both source systems.
    raw=defaultdict(list)
    for file in sorted(Path('pdf').glob('??.txt')):
        header=None
        for page,block in enumerate(file.read_text().split('\f'),1):
            for line in block.splitlines():
                t=re.sub(r'\([a-z]\)','', ' '.join(line.split()))
                if re.match('^(Municipiul|Ora[șş]ul|Comuna) ',t) or t.lower() in ('összesen','megye összesen'):
                    header=None
                    continue
                title=re.match(r'^(\d+)\.\s+([^0-9].*)',t)
                if title:
                    header=re.sub(' [–-] ',' | ',title[2].replace('*','')).partition(' | ')
                    earlier=None
                if not header:
                    continue
                if t.startswith('1910a '):
                    v=t.split()[1:5]
                    if all(i.isdecimal() or i=='-' for i in v):
                        earlier=tuple(0 if i=='-' else int(i) for i in v)
                if t.startswith('1920n '):
                    raw[file.stem,page,norm(header[0]),t.split()[1]].append((header[2],earlier))
                    header=None
    return raw


def paired(a,b):
    viewed=[]
    for i,r in a.items():
        p=b[i]
        h=next((x for x in p[5] if x[2]=='h10'),None)
        viewed.append((p,r,h))
    return viewed


def main():
    records=json.loads((root/'census.json').read_text())
    places={p[6]:p for p in records}
    orig=list(csv.reader(open('MAI_NEV_ES_ORSZAG.csv')))[1:]
    names={r[0]:r for r in orig}
    contours=json.loads((root/'detail.json').read_text())
    links=list(csv.DictReader(open('place-links.tsv'),delimiter='\t'))
    assert len(links)==len({r['to_id'] for r in links})==len({r['from_id'] for r in links})
    # Two neighbouring labels are transposed in the location file. Both
    # gazetteer points lie in the other's polygon. Validate that explicitly,
    # then correct the geometry association, keeping the census IDs intact.
    swap={'M4903011':'M4903012','M4903012':'M4903011'}
    for old,new in swap.items():
        point=places[next(r['from_id'] for r in links if r['to_id']==new)]
        pt=Point(point[3]*10000,-math.degrees(math.asinh(math.tan(math.radians(point[4]))))*10000)
        assert any(Polygon(list(zip(g[0][::2],g[0][1::2]))).contains(pt) for i,g in contours if i==old)
    for entry in contours:
        entry[0]=swap.get(entry[0],entry[0])
    x,y=(places[n] for n in swap)
    x[3:5],y[3:5]=y[3:5],x[3:5]

    # Varga identifies these as later offshoots. Return each its own record
    # and keep the early boundary with the settlement named in the older table.
    detached={'M3701029':'676441','M6104005':'669679','M6204003':'678935'}
    newloc={}
    for line in zipfile.ZipFile('ro.zip').open('RO.txt'):
        row=line.decode().split('\t')
        if row[0] in detached.values():
            newloc[row[0]]=[float(row[5]),float(row[4])]
    for k,i in detached.items():
        p=places[k]
        assert p[7]==i and 'RO'+i not in places
        later=[r for r in p[5] if r[0]>1910]
        assert min(r[0]for r in later)==1966
        places['RO'+i]=[p[0],'',p[2],*newloc[i],later,'RO'+i,i]
        p[5]=[r for r in p[5] if r[0]<=1910]
        p[7]=''

    distances={}
    for link in links:
        k,i=link['from_id'],link['to_id']
        old,ref=places[k],places[i]
        assert old[0]==link['place'] and not ref[7] and old[7]
        distance=km(old,ref)
        assert distance<=MAX_KM,(k,i,distance)
        assert not {r[0]for r in old[5]} & {r[0]for r in ref[5]},(k,i)
        if link['match'] in ('name','historical city name'):
            assert norm(old[0]) in {norm(ref[0]),norm(ref[1]),norm(names[i][1]),norm(names[i][10])},link
        distances[i]=distance
        ref[0]=old[0]
        ref[1]=names[i][1] if names[i][1]!=ref[0] else old[1]
        ref[5]=sorted(ref[5]+old[5],key=lambda r:(r[0],r[1]=='L'))
        ref[7]=old[7]
        del places[k]
    print('Checked place links',len(links),'from 5 to 10 km',sum(5<=v<=10 for v in distances.values()))

    write_comparison(places,distances)
    for key,content in [('census',list(places.values())),('detail',contours)]:
        (root/(key+'.json')).write_text(json.dumps(content,ensure_ascii=False,separators=(',',':')))



def restore_footnoted_returns(places):
    """Use both numbers only when the author confirms the discrepancy in this village."""
    ids=defaultdict(set)
    for k,p in places.items():
        for r in p[5]:
            if r[2].startswith('v') and len(r[2])==3 and r[0]!=1920:
                ids[r[2],norm(r[6])].add((r[5],k))
    recovered=set()
    for file in sorted(Path('pdf').glob('??.txt')):
        source='v'+file.stem
        village=None
        pending={}
        for page,block in enumerate(file.read_text().split('\f'),1):
            for line in block.splitlines():
                t=' '.join(line.split())
                title=re.match(r'^\d+\.\s+([^0-9].*)',t)
                if title or re.match('^(Municipiul|Ora[șş]ul|Comuna) ',t) or t.lower() in ('összesen','megye összesen'):
                    village=re.split(' [–-] ',title[1])[0] if title else None
                    pending.clear()
                if not village:
                    continue
                m=re.fullmatch(r'1920n (\d+)\(([a-z])\) ((?:\d+|[-.])(?: (?:\d+|[-.]))+)',t)
                if m:
                    # Only these rows have an explicit Jewish subset of Other
                    # followed by unreported columns. Never infer a correction.
                    vals=m[3].split()
                    if len(vals)<6 or set(vals[5:])!={'.'} or '.' in vals[:5]:continue
                    ro,hu,de,ot,jw=[0 if x=='-' else int(x) for x in vals[:5]]
                    pop=int(m[1])
                    subtotal=ro+hu+de+ot
                    if not pop or not subtotal or pop==subtotal or jw>ot:continue
                    keys={k for pn,k in ids[source,norm(village)] if abs(pn-page)<=1}
                    if len(keys)!=1:continue
                    key,=keys
                    groups=Counter(ro=ro,hu=hu,de=de,ot=ot-jw,jw=jw)
                    parts=[v for k,n in groups.most_common() if n for v in (k,n)]
                    name=village.translate(str.maketrans('ŞşŢţ','ȘșȚț'))
                    pending[m[2]]=(key,[1920,'N',source,pop,parts,page,name,subtotal])
                note=re.fullmatch(r'\(([a-z])\) A nemzetiségi részadatok összege (\d+)(?: fő)?\.',t)
                if not note or note[1] not in pending:continue
                k,row=pending.pop(note[1])
                assert int(note[2])==row[7] and k not in recovered
                old=places[k][5]
                assert not any(v[0]==1920 for v in old), k
                old.append(row)
                old.sort(key=lambda r:(r[0],r[1]=='L'))
                recovered.add(k)
    print('Varga 1920 footnoted village counts',len(recovered))
    assert len(recovered)==27 and 'M4203032' in recovered


def write_comparison(places,distances):
    restore_footnoted_returns(places)
    returns={p[6]:r for p in places.values()for r in p[5] if r[0]==1920 and r[2].startswith('v')}
    printed=comparison_rows()
    methods=Counter()
    exclusions={'RO662134':'Zorile became separate in 1914','RO668549':'Rovinița Mică became separate in 1915',
                'RO665362':'Teceu Mic was only part of Técső','RO674396':'Lunca la Tisa was part of Lonka',
                'RO684496':'Bocicoiu Mare represents only the Romanian part of Nagybocskó'}
    # Check every mapped return, including the original match set, against
    # 1910 in the independent volume. Different territorial bases are flagged.
    report=[]
    for p,r,h in paired(returns,places):
        k=p[6]
        county=r[2][1:]
        (alias,earlier),=printed[county,r[5],norm(r[6]),str(r[3])]
        if h:
            values=dict(zip(h[4][::2],h[4][1::2]))
            if earlier==(h[3],values.get('ro',0),values.get('hu',0),values.get('de',0)):
                method='1910 total and Romanian, Hungarian, German columns agree'
            elif earlier:
                assert k in {'M3704007','M3712009','M4107002','M4107025','M4404008','M4404009','M4504003','M4808012','M4803011'},(k,earlier,h)
                method='Same named settlement, different 1910 population base'
            else:
                method='Existing place link, no standalone 1910 comparison'
        else:
            assert k in exclusions,k
            method=exclusions[k]
        methods[method]+=1
        report.append([r[6],alias,k if h else '',p[3],p[4],h[3] if h else '',earlier[0] if earlier else '',r[3],round(distances[k],2) if k in distances else '',method,
                       'https://www.kia.hu/kiakonyvtar/konyvtar/erdely/erd2002/'+county+'etn02.pdf#page='+str(r[5])])
    print('Transylvania',len(report),'1920 records',len(report)-len(exclusions),'matched',methods)
    assert len(report)==3940 and all(k in returns for k in exclusions)
    with open('Transylvania-1910-1920.csv','w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['locality_1920','historical_name','GISta_1910_ID','longitude','latitude','GISta_1910_population','Varga_1910_population','Varga_1920_population','new_link_distance_km','comparison','Varga_PDF'])
        writer.writerows(sorted(report))


if __name__=='__main__':
    main()
