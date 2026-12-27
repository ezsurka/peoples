"""KSH 2001 territorial series, Table 1.1.9, with dated NUTS 3 references."""
from collections import Counter
import html
import json
from pathlib import Path
import re

RAW = Path('v14/raw')
ROOT = Path('built')
# The KSH volumes are numbered in Hungarian county order. Budapest uses the
# full metropolitan municipality, already in the official local-unit layer.
UNITS = '101 231 331 332 311 333 211 221 321 312 212 313 102 232 323 322 233 222 213 223'.split()
COLS = {2:(1960,'L'), 3:(1970,'L'), 4:(1980,'L'), 5:(1990,'L'),
        7:(1960,'N'), 8:(1980,'N'), 9:(1990,'N')}
FIELDS = 'hu afr ab bg rm gr hr cn pl mhj de am ro rt sr sk sl ua'.split()
NATIONAL = 'https://www.ksh.hu/docs/hun/xftp/idoszaki/nepsz2011/nepsz_09_2011.pdf'
TITLES = {'L':'Hungary · mother tongue', 'N':'Hungary · nationality'}


def count(cell):
    if cell in ('..','–'):  # unavailable, or printed zero
        return 0
    return int(cell.replace(' ',''))


def section(code):
    text = (RAW/f'ksh2001_{code:02d}.html').read_bytes().decode('iso8859-2')
    def clean(t):
        return html.unescape(re.sub('<.*?>','',t)).replace('\xa0',' ').strip()
    table = [[clean(td) for td in re.findall('<t[dh][^>]*>(.*?)</t[dh]>', tr, re.S|re.I)]
             for tr in re.findall('<tr.*?>(.*?)</tr>', text, re.S|re.I)]
    assert table[1] == '1930 1960 1970 1980 1990 2001 1960 1980 1990 2001'.split()
    assert [r[0] for r in table[2:21]] == [
        'Népesség','Magyar','Afrikai','Arab','Bolgár','Cigány, romani, beás','Görög','Horvát',
        'Kínai','Lengyel','Modern héber, zsidó','Német','Örmény','Román','Ruszin','Szerb',
        'Szlovák','Szlovén, vend','Ukrán']
    out = {}
    for j in COLS:
        vals = {i:count(table[i][j] or '–') for start in (2,24,46) for i in range(start,start+19)}
        for i in range(2,21):
            assert vals[i] == vals[i+22]+vals[i+44], (code,j,i)
        out[j] = dict(zip(['total',*FIELDS], [vals[i] for i in range(2,21)]))
    return out


def column_values(counties):
    for col,(year,measure) in COLS.items():
        total = counties[0][col]
        for k in total:
            regional = sum(row[col][k] for row in counties[1:])
            if year == 1970 and k == 'sr':
                assert (total[k],regional)==(11177,7989)
            else:
                assert total[k] == regional, (year,measure,k)
        for i,row in enumerate(counties[1:],1):
            values = row[col].copy()
            n = values.pop('total')
            if year == 1970:
                # The independent national count for Serbian disagrees. In
                # Győr-Moson-Sopron and Zala the printed shares exceed 100%.
                # Remove the unresolved pair consistently across this edition.
                assert (sum(values.values()) > n) == (i in (8,20))
                del values['hr'], values['sr']
            parts = mixture(n,values,'k70' if year == 1970 else 'ot')
            code = 'ksh%02d' % i
            uid = 'M2700001' if i == 1 else 'KHU'+UNITS[i-1]
            yield uid, [year,measure,code,n,parts,col,'KSH · Table 1.1.9 · '+('Budapest' if i==1 else 'County')]


def mixture(n,values,other='ot'):
    balance = n-sum(values.values())
    assert balance >= 0
    result = Counter(values)
    result[other] = balance
    return [v for k,c in result.most_common() if c for v in (k,c)]


def national_series(country):
    # KSH 2011 volume 9, printed pages 16–18. Only published categories enter
    # these national series. No national share is assigned to any municipality.
    language = [
        (1900,6854415,5890999,5662,68161,604751,26975,24254,192227,7922),
        (1910,7612114,6730299,9799,62018,553179,28491,26248,165317,6915),
        (1920,7986875,7155979,6989,58931,550062,23695,17132,141877,6087),
        (1930,8685109,8000335,7841,47332,477153,16221,7031,104786,5464),
        (1941,9316074,8655798,18640,37885,475491,14142,5442,75877,4816),
        (1949,9204799,9076041,21387,20423,22455,14713,5158,25988,4473)]
    nationality = [(1941,9316074,8918868,27033,4177,302198,7565,3629,16677),
                   (1949,9204799,9104640,37598,4106,2617,8500,4190,7808)]
    extra = {1930:dict(bg=2816,gr=82,pl=5160,am=122,rt=996)}
    for m,early,page in [('L',language,18),('N',nationality,17)]:
        rows = []
        question = 'Mother tongue' if m=='L' else 'Nationality'
        for t,n,*parts in early:
            values = dict(zip('hu rm hr de ro sr sk sl'.split(),parts))
            values.update(extra.get(t,{}))
            rows.append([t,question,n,mixture(n,values)])
        for col,(t,kind) in COLS.items():
            if kind!=m:
                continue
            values = country[col].copy()
            n = values.pop('total')
            values = {k:v for k,v in values.items() if k not in ('afr','ab','cn','mhj')}
            rows.append([t,question,n,mixture(n,values)])
        yield [TITLES[m],NATIONAL+f'#page={page}',
               'KSH, 2011 census, volume 9, tables 1.2 and 1.3. These totals use the territory of modern Hungary. '
               'Earlier state borders and the questions asked changed over time. Other includes groups without '
               'a separate column in the national table.',rows]


def generate():
    from local_areas import pack
    from shapely.geometry import shape
    from shapely import point_on_surface
    from pyproj import Transformer
    transform = Transformer.from_crs(3035,4326,always_xy=True).transform
    features = json.loads((RAW/'nut10').read_text())['features']
    nuts = {p['properties']['NUTS_ID']:(p['properties']['NUTS_NAME'],shape(p['geometry']))
            for p in features if p['properties']['NUTS_ID'].startswith('HU')}
    assert set(nuts) == {'HU'+k for k in UNITS}
    def read(name):
        return json.loads((ROOT/(name+'.json')).read_text())
    places = [p for p in read('census') if not p[6].startswith('KHU')]
    bud = next(p for p in places if p[6]=='M2700001')
    bud[5] = [r for r in bud[5] if r[2]!='bg' and not r[2].startswith('ksh')]
    index = {bud[6]:bud}
    groups = {}
    for num in UNITS[1:]:
        uid = 'KHU'+num
        name,g = nuts['HU'+num]
        assert g.is_valid
        pin = g.centroid
        if not g.covers(pin):
            pin = point_on_surface(g)
        x,y = transform(pin.x,pin.y)
        p = [name+' County','Csongrád-Csanád' if num=='333' else '', 'Hungary',round(x,5),round(y,5),[],uid,'']
        places.append(p)
        groups[uid] = [g]
        index[uid] = p
    counties = [section(i) for i in range(21)]
    for key,r in column_values(counties):
        index[key][5].append(r)
    for p in index.values():
        p[5].sort(key=lambda r:(r[0],r[1]=='L'))
    local = read('localAreas')
    local['counties'] = pack(groups,3035,index)
    regions = [reg for reg in read('regions') if reg[0] not in TITLES.values()]
    regions.extend(national_series(counties[0]))
    for k,data in [('regions',regions),('localAreas',local),('census',places)]:
        (ROOT/(k+'.json')).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
    print('KSH county series',len(index),'units and',len(COLS),'census columns per unit')


if __name__ == '__main__':
    generate()
