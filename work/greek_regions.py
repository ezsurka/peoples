"""Crosswalk the printed Greek prefectures, preserving the reported geography.

Indices are zero-based HTML rows, including headings. A negative number
removes a province listed within the preceding prefecture. Rows with an
ellipsis are only used where the published counts still close exactly.
"""
import json
from pathlib import Path
import re
import numpy as np
from shapely.geometry import shape
from local_areas import merge
from regional import outline,ROOT

# NUTS 2010 suffixes | 1907 | 1920 published subset | 1928 | 1951.
# Keep the same set of proxy polygons for every date. Combine prefectures
# for changes such as Triphylia, which crosses modern Messinia and Ileia.
CROSSWALK=[
 ('Attica and Boeotia','300 241','3 24','4','15','10 11 13'),
 ('Aetolia, Acarnania and Evrytania','231 243','89 121','16','4','12 15'),
 ('Euboea','242','333','35','32','14'),
 ('Phthiotis and Phocis','244 245','41 70','27','39','16 17'),
 ('Argolis and Corinthia','251 253','172 198','102','101','22 26'),
 ('Arcadia','252','212','112','112','23'),
 ('Achaia, Elis and Messenia','232 233 255','133 160 253 275','119 136','119 138','24 25 28'),
 ('Laconia','254','293 316','129','131','27'),
 ('Zakynthos','221','461','84','71','33'),
 ('Corfu and Paxos','222','406','71 -75','75','34'),
 ('Kefalonia and Ithaca','223','440','77','80','35'),
 ('Lefkada','224','424','75','228','36'),
 ('Larissa and Magnesia','142 143','485 508','49','49','42 43'),
 ('Trikala and Karditsa','144 141','535 553','61','61','41 44'),
 ('Arta','211','474','44','214','67'),
 ('Epirus excluding Arta','212 213 214','','','218 227 -228','68 69 70'),
 ('Drama','114','','','150','50'),
 ('Thessaloniki, Imathia, Kilkis and Pieria','122 121 123 125','','','155','51 52 55 58'),
 ('Kavala','115','','','169','53'),
 ('Kozani and Grevena','133 131','','','176','56'),
 ('Pella','124','','','183','57'),
 ('Serres','126','','','191','59'),
 ('Florina and Kastoria','134 132','','','198','54 60'),
 ('Chalkidiki and Mount Athos','127','','','205 210','61 62'),
 ('Heraklion','431','','','257','75'),
 ('Lasithi','432','','','266','76'),
 ('Rethymno','433','','','274','77'),
 ('Chania','434','','','281','78'),
 ('Dodecanese','421','','','','83'),
 ('Cyclades','422','358','90','89','84'),
 ('Lesvos and Lemnos','411','','','236','85'),
 ('Samos and Ikaria','412','','','245','86'),
 ('Chios','413','','','250','87'),
 ('Evros','111','','','291','92'),
 ('Rodopi and Xanthi','113 112','','','303','93 94'),
]
COLUMNS={
 1907:'gr al ar it tr ts wr ou',
 1920:'gr al ar tr it rm jes ru de fr en bg ro am sr ab mk hu nl pt cz sv jp ot ud',
 1928:'gr tr mk jes am ar al bg rm ru it en ot',
 1951:'gr tr slav51 ar al pomak am rm ru fr ro en jes de it jwlang ot'
}
TOTALS=[2631952,2908272,6204684,7632801]


def table(y):
    f=ROOT/'greece-lang1951mt.htm' if y==1951 else Path('bal')/f'greece-lang{y}.htm'
    # The original HTML omits closing tags on cells and rows.
    text=re.split('</table>',f.read_text(),flags=re.I)[0]
    rows=re.split(r'<tr\b[^>]*>',text,flags=re.I)[1:]
    return [[re.sub('<[^>]+>','',s).strip()for s in re.split(r'<t[dh]\b[^>]*>',r,flags=re.I)[1:]]for r in rows]


def values(row):
    assert set(v for v in row[2:] if not v.isdecimal())<={'…','-','...'}
    numbers=np.array([int(v) if v.isdecimal() else 0 for v in row[2:]])
    assert numbers[0]==numbers[1:].sum(),row
    return numbers


def series():
    tables={t:table(t) for t in COLUMNS}
    sums={t:np.zeros(len(COLUMNS[t].split())+1,dtype=int)for t in tables}
    for name,codes,*groups in CROSSWALK:
        returns=[]
        for (t,cols),group in zip(COLUMNS.items(),groups,strict=True):
            if not group:continue
            tabledata=tables[t]
            ids=list(map(int,group.split()))
            n=sum((1 if j>0 else -1)*values(tabledata[abs(j)]) for j in ids)
            assert min(n)>=0 and n[1:].sum()==n[0] and n[0]>0
            sums[t]+=n
            data=sorted(((k,int(v))for k,v in zip(cols.split(),n[1:],strict=True) if v),key=lambda p:-p[1])
            note=' + '.join(('− ' if j<0 else '')+tabledata[abs(j)][1] for j in ids).replace(' + − ',' − ')
            returns.append([t,'L','wGR'+str(t),int(n[0]),[v for pair in data for v in pair],ids[0]+1,note])
        yield name,codes,returns
    for (t,n),expected in zip(sums.items(),TOTALS,strict=True):
        printed=values(tables[t][2])
        print('Greek regional counts',t,n[0],expected,'column differences',n-printed)
        assert n[0]==expected==printed[0]
        if t==1920:
            # The summary pools languages not detailed consistently in the
            # five sections. The two small named differences are published.
            assert (n-printed)[[1,2,4,5,-1]].tolist()==[0,-14,-8,0,0]
        else:assert (n==printed).all()


def generate(data):
    src=json.loads(Path('v14/raw/nut10').read_bytes())['features']
    shapes={f['properties']['NUTS_ID'][2:]:shape(f['geometry'])for f in src if f['properties']['CNTR_CODE']=='EL'}
    # Link a selected town to its published parent by its source row,
    # including changes to administrative groupings between censuses.
    from spatial import read
    parents={}
    for pos,t in enumerate([1907,1920,1928]):
        headings={int(j):'ELR'+codes.split()[0] for _,codes,*rr in CROSSWALK
                  for j in rr[pos].split() if int(j)>0}
        i=-1
        for line_num,line in enumerate(Path(f'bal/greece-lang{t}.htm').read_text().splitlines(),1):
            if line.lower().startswith('<tr'):i+=1
            if line.lower().startswith('<tr><td>') and i>2:
                parent=headings[max(j for j in headings if j<=i)]
                parents[t,line_num]=parent
    links={}
    for place in read('census'):
        for r in place[5]:
            if r[2].startswith('+GR'):
                links.setdefault(place[6],{})[r[0]]=parents[r[0],r[5]]
    data['greekParents']=links
    areas={};seats={};rows={}
    for name,codes,rr in series():
        k=codes.split()[0];pid='ELR'+k
        areas[k]=name,merge([shapes.pop(a)for a in codes.split()])
        seats[k]=pid;rows[k]=rr
    assert not shapes
    tiles=outline('EL',2010,areas,seats)
    for unit,(name,x,y,_,_,code,pid,_) in tiles.items():
        data['census'].append([name,'','Greece',x,y,rows[code],pid,''])
        data['links'][pid]={r[2]:[unit,'NUTS'] for r in rows[code]}
    data['tiles'].update(tiles)
    data['labels'].update(slav51='Slavic (1951 category)',pomak='Pomak',jwlang='Jewish (1951 language category)')
    for t in COLUMNS:
        url='https://pop-stat.mashke.org/greece-lang'+str(t)+('mt' if t==1951 else '')+'.htm'
        note='Published prefecture totals, combined on a common 2010 NUTS 3 reference. Borders are approximate. '
        if t==1920:note+='This table covers only the five published regional sections. '
        data['ext']['wGR'+str(t)]=['Population Statistics','Greece','Prefecture group',url,'prefecture',note+'Municipal subrows are excluded. The source place field lists the component headings.']


if __name__=='__main__':list(series())
