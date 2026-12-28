"""Replay a read-only Statistics Finland PxWeb table query from the manifest."""
from pathlib import Path
import json

ENDPOINT='https://pxdata.stat.fi/PxWeb/api/v1/en/StatFin/vaerak/11rm.px'
ROOT=Path('v23/raw')
def blocks():
    for t in range(1990,2026,2):
        yield ROOT/f'fi{t}.json',ENDPOINT+f'#years={t},{t+1}'

def fetch(url):
    import requests
    base,years=url.split('#years=')
    assert base==ENDPOINT
    variables=json.loads((ROOT/'11rm.json').read_bytes())['variables']
    # Under the StatFin 100,000-cell limit per request. National and
    # foreign subtotals are redundant. Keep the published total per place.
    values=[variables[0]['values'],[k for k in variables[1]['values'] if k not in ('01','02')],
            ['SSS'],years.split(','),['vaerak-vaesto']]
    assert len(variables)==5
    request={'query':[{'code':v['code'],'selection':{'filter':'item','values':x}}
                     for v,x in zip(variables,values)],'response':{'format':'json-stat2'}}
    # 309*167*2 exceeds the limit, so use one year per call.
    result=[]
    for year in values[3]:
        request['query'][3]['selection']['values']=[year]
        r=requests.post(base,json=request,timeout=(15,75))
        r.raise_for_status()
        d=r.json()
        assert d['size']==[309,167,1,1,1] and d['id'][3]=='timeperiod_y'
        result.append(d)
    return json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')

if __name__=='__main__':
    import requests,time
    ROOT.mkdir(parents=True,exist_ok=True)
    file=ROOT/'11rm.json'
    if not file.exists():
        r=requests.get(ENDPOINT,timeout=30)
        r.raise_for_status();file.write_bytes(r.content)
    for f,url in blocks():
        if not f.exists():
            f.write_bytes(fetch(url))
            print(f,flush=True)
            time.sleep(.8)
