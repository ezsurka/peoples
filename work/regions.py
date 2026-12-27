from bs4 import BeautifulSoup
import re, json
from pathlib import Path
out=[]
def table(k,name,first,last,keys,note):
    f='tbl_'+k+'.html'
    doc=BeautifulSoup(Path('kk/'+f).read_text('cp1250'),'lxml')
    rows=doc.select('tr')
    series=[]
    for i in range(first,last+1):
        row=rows[i]
        vals=[''.join(c.stripped_strings).replace('.','').replace(' ','').replace('\xa0','') for c in row.select('td,th')]
        if not vals or not vals[0][:4].isdigit() or not vals[1].isdigit():continue
        y=int(vals[0][:4])
        if y==1720 and 'UKR' in k:continue
        total=int(vals[1])
        fields=keys.split()
        cells=vals[2:2+len(fields)] if 'ROM' in f else vals[3:3+2*len(fields):2]
        if any(c and not c.isdigit() for c in cells):print('missing',name,y,cells);continue
        data=[int(v or 0) for v in cells]
        if sum(data)>total or sum(data)==0:print('invalid',name,y,data);continue
        kind='Early estimate or enumeration' if y<1880 else 'Archive series'
        if 1880<=y<=1910 or y>=1880 and row.select('em,i') or 'SLO' in f and i==25:kind='Mother tongue'
        elif 'OST' in f and y>=1920:kind='Everyday language' if y>=1951 else 'Language / affiliation'
        elif y>1910 and ('ROM' in f or 'UKR' in f or 'SLV' in f):kind='Nationality'
        elif y>=1948:kind='Nationality'
        elif y in (1921,1931) and ('CRO' in f or 'SRB' in f):kind='Mother tongue'
        if 'SLO' in f and y<=1720:kind='Estimate · grouped Slovaks¹'
        if 'CRO' in f and y==1941:kind='Estimate'
        if 'SLV' in f and y==1948:kind='Question unclear'
        if 'SLO' in f and y in (1919,1921,1930):kind='Nationality'
        if 'SLO' in f and y==1991:kind='Mother tongue' if i==25 else 'Nationality'
        series.append([y,kind,total,[x for k,n in zip(fields+['rest'],data+[total-sum(data)]) if n for x in (k,n)]])
    out.append([name,f,note,series])
table('001_ROM','Historical Transylvania',2,12,'ro hu de','The medieval voivodeship. Its extent differs from the later series for the lands ceded to Romania.')
table('002_ROM','Transylvania and western Romania',2,12,'ro hu de jw rm','Historical Transylvania, Maramureș, Crișana and the Romanian Banat. Parallel rows distinguish nationality and mother tongue.')
table('001_SLO','Upper Hungary',4,12,'sk cz hu de','Fourteen historical counties. ¹ The early Slovak category includes Ruthenians and Goral Poles. The original 1720 row has no population total.')
table('001_SLO','Slovakia',14,25,'sk cz hu de','The present territory of Slovakia. The archive reports two measures in 1991.')
table('001_UKR','Northeastern Hungary',4,14,'rt hu de','Historical Ung, Bereg, Ugocsa and Máramaros counties. The 1720 household return is excluded.')
table('001_UKR','Transcarpathia',16,27,'rt hu de','Present-day Transcarpathia. The first column combines Ruthenians and Ukrainians.')
table('001_SRB','Vojvodina',3,21,'sr hu hr sk me ro rm rt de','The Croatian column includes Bunjevci and Šokci. The Slovak column includes Czechs in 1921 and 1931. Ruthenians include Ukrainians.')
table('001_CRO','Croatia-Slavonia',4,10,'hr sr hu de','Historical Croatia-Slavonia. The Croatian and Serbian columns are reported separately where available.')
table('001_CRO','Croatia',12,25,'hr sr hu de','Figures on the territory of modern Croatia. Several early years use language categories.')
table('001_OST','Burgenland',3,17,'de hr hu rm','Present-day Burgenland. The 1934 return used ethnic origin for Roma. The later series uses everyday language.')
table('001_SLV','Prekmurje',3,21,'sl hu de hr rm','Present-day Prekmurje. The 1948 row is italic for language, but the table notes say nationality. Later censuses include separate language rows.')
json.dump(out,open('built/regions.json','w'),ensure_ascii=False)
print('Rows:',sum(len(t[-1]) for t in out))
