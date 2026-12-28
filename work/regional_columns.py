"""Recover separately published counts in the regional summaries' residual column.

Run from work/ with the archive tables in kk/. The regional supplement is
independent of the larger, shared local census download.
"""
from pathlib import Path
import json
from bs4 import BeautifulSoup

# Series, table rows inclusive, previously unseparated categories.
columns={
    2:(9,12,'rua'),3:(14,25,'rua'),
    4:(11,14,'jw sk ro'),5:(16,27,'jw sk ro'),
    6:(8,21,'mk mu sl al bg cz yu ud ra na'),
    7:(6,10,'cz sk rua'),8:(12,25,'cz sk rua'),
    10:(6,21,'yu ud ra na')
}

def supplement():
    result=[]
    catalog=json.loads(Path('built/regions.json').read_text())
    for i,(start,end,fields) in columns.items():
        name,file,_,rows=catalog[i]
        raw=BeautifulSoup(Path('kk',file).read_text('cp1250'),'lxml').select('tr')
        series=[(k,r) for k,r in enumerate(rows) if r[0]>=1880]
        assert len(series)==end-start+1
        for line,(k,(year,kind,total,values)) in enumerate(series,start):
            cells=[''.join(t.stripped_strings).replace('.','').replace(' ','').replace('\xa0','')
                   for t in raw[line].select('td,th')]
            assert str(year)==cells[0][:4] and int(cells[1])==total
            if 'Estimate' in kind or i==5 and year==1946:
                continue
            # Six Vojvodina columns are counts only, with no percent cell.
            if i==6:
                parts=cells[21:27]+cells[27::2]
            else:
                first=11 if i in (2,3,7,8) else 13 if i==10 else 9
                parts=cells[first::2][:len(fields.split())]
            assert len(parts)==len(fields.split()) and all(x.isdigit() or not x for x in parts)
            old=dict(zip(values[::2],values[1::2]))
            extra={key:int(value) for key,value in zip(fields.split(),parts) if value and int(value)}
            if i in (4,5,6):
                old['rua']=old.pop('rt',0)
            if i in (4,5) and year in (1921,1930):
                extra['cslo']=extra.pop('sk')
            if i in (7,8) and year in (1921,1953):
                extra['skcz']=extra.pop('cz')
            if i==6 and year in (1921,1931):
                old['skcz']=old.pop('sk')
            remaining=old.pop('rest',0)-sum(extra.values())
            assert remaining>=0,(name,year,remaining)
            assert not set(old).intersection(extra)
            counts={**old,**extra,'rest':remaining}
            assert sum(counts.values())==total
            result.append([i,k,year,total,[v for key,n in counts.items() if n for v in (key,n)]])
    return result

if __name__=='__main__':
    data=supplement()
    Path('regional-groups.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    print(len(data),'regional rows checked against original counts.')
