"""Countrywide tables that use their own reference divisions."""
import json
from pathlib import Path
from collections import defaultdict
import shapefile
from shapely.geometry import shape
from local_areas import merge
from regional import outline
import greek_regions,statfin,balkan_tables,city_returns,croatia,settlement_repairs,local_returns,croatia_1900,bulgaria,albania


def languages(raw,labels):
    # StatFin uses ISO 639-1. Several of the atlas's legacy codes (e.g. se,
    # sk, sl, ab, ar, so, fa and ua) do not follow that convention.
    mapping=dict(fi='fi',sv='sv',se='sami',de='de',ru='ru',fr='fr',uk='ua',et='et',sk='sk',sl='sl',
                 cs='cz',lt='lt',lv='lv',pl='pl',ro='ro',hu='hu',ar='ab',el='gr',sq='al',sr='sr',hr='hr',
                 bs='bn',sh='scr',it='it',en='en',ja='jp',nl='nl',es='es',pt='pt',tr='tr',he='heb',
                 yi='yi',zh='cn',ko='ko',vi='vi',no='no',da='dk',hy='am',bg='bg',be='by',mk='mk',
                 ga='ie',fa='ir',mn='mn',ka='ka',az='az',cy='wa',tt='ta',X='na')
    mapping['98']='olang'
    labels['sami']='Sámi'
    labels['fiBalance']='Languages without published detail'
    result={}
    for k,label in raw.items():
        if k=='SSS':continue
        if k not in mapping:
            mapping[k]='fi_'+k
            labels[mapping[k]]=label
        result[k]=mapping[k]
    assert len(set(result.values()))==len(result)
    return result


def finland(data):
    areas=defaultdict(list)
    with shapefile.Reader('v9/lau21.zip')as src:
        for a in src.iterRecords():
            if a['CNTR_CODE']!='FI':continue
            k=a['LAU_ID']
            # The 2021 GISCO file still lists Honkajoki separately.
            k={'099':'214','588':'507'}.get(k,k)
            areas[k].append(shape(src.shape(a.oid).__geo_interface__))
    times=defaultdict(list)
    url='https://pxdata.stat.fi/PxWeb/pxweb/en/StatFin/StatFin__vaerak/11rm.px/'
    data['ext']['wFI11rm']=['Statistics Finland','Finland','Municipality',url,'statfin',
        'StatFin 11rm, registered language on 31 December. The 1 January 2026 municipal division applies to the whole series. Small or unavailable language cells remain in an undetailed balance.']
    for f,_ in statfin.blocks():
        for d in json.loads(f.read_bytes()):
            loc,col,sex,date,info=[d['dimension'][k]['category']for k in d['id']]
            assert sex['index']=={'SSS':0} and info['index']=={'vaerak-vaesto':0}
            t=int(next(iter(date['index'])))
            assert len(d['value'])==309*167 and d['size']==[309,167,1,1,1]
            assert loc['index']['SSS']==0 and col['index']['SSS']==0
            keys=languages(col['label'],data['labels'])
            names={key[2:]:s for key,s in loc['label'].items() if key!='SSS'}
            assert set(names)==set(areas)
            total=0
            for k,name in names.items():
                i=loc['index']['KU'+k]
                row=d['value'][167*i:167*i+167]
                counts={target:row[col['index'][source]] for source,target in keys.items() if row[col['index'][source]]}
                n=row[0]
                delta=n-sum(counts.values())
                assert delta>=0 and n and all(v>0 for v in counts.values())
                if delta:counts['fiBalance']=delta
                values=[v for pair in sorted(counts.items(), key=lambda p:(-p[1],p[0]))for v in pair]
                times[k].append([t,'L','wFI11rm',n,values,i+1,name+' · KU'+k])
                total+=n
            assert total==d['value'][0],(total,d['value'][0])
    seats={k:'FIKU'+k for k in areas}
    tiles=outline('FI',2021,{k:(names[k],merge(gs))for k,gs in areas.items()},seats)
    for unit,(name,x,y,_,_,code,pid,_) in tiles.items():
        rows=times[code]
        assert [r[0]for r in rows]==list(range(1990,2026))
        data['census'].append([name,'','Finland',x,y,rows,pid,''])
        data['links'][pid]={'wFI11rm':[unit,'KU']}
    data['tiles'].update(tiles)
    print('Finland',len(areas),'municipalities. Yearly populations verified',len(times['091']),'Helsinki',times['091'][-1][3])


if __name__=='__main__':
    data={k:{}for k in ['tiles','ext','labels','links']}
    data['census']=[]
    greek_regions.generate(data)
    finland(data)
    balkan_tables.generate(data)
    city_returns.generate(data)
    data.update(withdraw=[],relink=[])
    croatia.generate(data)
    settlement_repairs.generate(data)
    local_returns.generate(data)
    croatia_1900.generate(data)
    bulgaria.generate(data)
    albania.generate(data)
    Path('built/new_tables.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
