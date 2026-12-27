"""Cross-check Romanian village identities against independent census tables.

Run after the general equal-area crosswalk. All reassignments affect comparison
statistics only. The historical map still shows each published settlement.
"""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from compare_areas import equal_area
from link_places import norm
from spatial import read

COUNTIES = dict(zip('ab ar bh bn bv cs cj cv hr hd mm ms sm sj sb tm'.split(),
                    'Alba Arad Bihor Bistrița-Năsăud Brașov Caraș-Severin Cluj Covasna Harghita Hunedoara Maramureș Mureș Satu-Mare Sălaj Sibiu Timiș'.split()))


def clean(text):
    return norm(re.sub(r'^(?:JUDETUL|MUNICIPIUL|ORAS|COMUNA) ', '', text))


def source_rows():
    # Keep one numbered locality only. Parentheses surrounding a whole
    # number mark a component already in its parent, so never add it again.
    for path in sorted(Path('pdf').glob('??.txt')):
        village = parent = None
        for page, block in enumerate(path.read_text().split('\f'), 1):
            for line in block.splitlines():
                t = re.sub(r'\([a-z]\)|\*', '', ' '.join(line.split()))
                title = re.match(r'^(?:Municipiul|Ora[șş]ul|Comuna) (.+)', t)
                if title:
                    parent = re.split(' [–-] ', title[1])[0]
                    village = None
                if t.lower() in ('összesen', 'megye összesen'):
                    village = None
                label = re.match(r'^\d+\. ([^0-9].+)', t)
                if label:
                    village, _, hu = re.sub(' [–-] ', '|', label[1]).partition('|')
                if not village or not parent:
                    continue
                if re.match(r'^(?:1910a|2002[an]) \d+ ', t):
                    date, n, *cells = t.split()
                    yield path.stem, page, parent, village.strip(), hu.strip(), date, int(n), cells


def index_villages(places):
    index = defaultdict(set)
    for k, p in places.items():
        for r in p[5]:
            if r[2].startswith('v') and len(r[2]) == 3:
                index[r[2][1:], norm(r[6])].add((r[5], k))
    return index


def published_2002():
    # Population Statistics retains the contemporary commune on each table.
    # A withheld cell is not evidence that the whole village is missing.
    seen = defaultdict(list)
    for m, file, codes in [
        ('2002n', 'romania2002.html', 'ro hu rm ua de rl tr ta sr sk bg hr gr jw cz pl it cn am cs ot ud'),
        ('2002a', 'roLang.html', 'ro hu rm ua de rl tr ta sr sk bg hr gr cz pl it cn yi am ot ud')
    ]:
        parent = county = ''
        for line_num, line in enumerate(open(file), 1):
            if line.startswith('<tr><th>'):
                head = line.split('<th class=n>')[0]
                parent = clean(re.sub('<[^>]+>', '', head).strip())
                if '<a>' in head:
                    county = parent
                continue
            if not line.startswith('<tr><td>'):
                continue
            name, number, *vals = [re.sub('<[^>]+>', '', x).strip() for x in line.split('<td class=n>')]
            if not number.isdigit() or '*' not in vals or len(vals) != len(codes.split()):
                continue
            if not all(v.isdigit() or v in ('-', '*') for v in vals):
                continue
            d = {k:int(v) for k,v in zip(codes.split(), vals) if v.isdigit() and int(v)}
            if not d or sum(d.values()) > int(number):
                continue
            if sum(d.values()) < int(number):
                d['su'] = int(number) - sum(d.values())
            seen[county, parent, clean(name), m, int(number)].append((d,line_num))
    return seen


def recover(places, links, index):
    table = published_2002()
    added = {}
    for co, page, parent, village, hu, date, n, values in source_rows():
        if date == '1910a':
            continue
        candidates = {k for pn,k in index[co,norm(village)] if abs(pn-page)<=1}
        if len(candidates)!=1:
            continue
        k, = candidates
        p = places[k]
        m = 'N' if date.endswith('n') else 'L'
        if any(r[:2]==[2002,m] for r in p[5]):
            continue
        if norm(p[0])!=norm(village) or not links.get(k,{}).get('v'+co):
            continue
        matched = table.get((norm(COUNTIES[co]),norm(parent),norm(village),date,n))
        if not matched or len(matched)!=1:
            continue
        d, line = matched[0]
        # Verify readable counts across sources, including Roma when printed.
        if len(values)<6 or not any(c.isdigit() for c in values[:3]):
            continue
        if any(v.isdigit() and int(v)!=d.get(g,0) for g,v in
               zip(['ro','hu','de','rm'],values[:3]+[values[5]])):
            continue
        if any(r[0]==2002 and r[3]!=n for r in p[5]):
            continue
        source = 'RO2002' if m=='N' else 'RO2002L'
        categories = [x for item in sorted(d.items(),key=lambda z:-z[1]) for x in item]
        note = f'{village} · {parent} · row {line}'
        row = [2002, m, source, n, categories, line, note]
        assert (k,m) not in added
        added[k,m] = [row,co,page]
    for (k,m),(row,co,page) in added.items():
        places[k][5].append(row)
        places[k][5].sort(key=lambda r:(r[0],r[1]=='L'))
        links[k][row[2]] = links[k]['v'+co]
    return added


def verified_ids(places, links, index):
    # Source-specific check. A name match or point alone is insufficient to
    # override the largest intersection. Require the modern administrative
    # crosswalk AND the independently transcribed 1910 return.
    for co, page, parent, village, hu, date, n, values in source_rows():
        if date!='1910a' or len(values)<3:
            continue
        candidates = {k for pn,k in index[co,norm(village)] if abs(pn-page)<=1}
        if len(candidates)!=1:
            continue
        k, = candidates
        p = places[k]
        unit, reason = links.get(k, {}).get('v'+co, (None,None))
        if reason not in ('SIRUTA','parent') or norm(p[0])!=norm(village):
            continue
        if not hu or norm(hu)!=norm(p[1]):
            continue
        historic = next((r for r in p[5] if r[2]=='h10'),None)
        if not historic or historic[3]!=n:
            continue
        counts = dict(zip(historic[4][::2],historic[4][1::2]))
        if all(str(counts.get(c,0)) == ('0' if v=='-' else v)
               for c,v in zip(('ro','hu','de'),values)):
            yield k,unit,reason,co,page


def reconcile(places, official, index, groups):
    owner = {k:unit for unit,ids in groups.items() for k in ids}
    candidates = {}
    for k,unit,reason,co,page in verified_ids(places,official['links'],index):
        current = owner.get(k,'')
        if not current.startswith('URO') or current==unit or unit in owner:
            continue
        assert k not in candidates
        candidates[k] = (unit,reason,co,page)
    pieces = defaultdict(list)
    for k,rings in read('detail'):
        if k in candidates:
            pieces[k].append(rings)
    for target,*_ in candidates.values():
        pieces[target] = official['tiles'][target][7]
    metric = dict(zip(pieces,equal_area(pieces.values())))
    changes = {}
    for k,(unit,reason,co,page) in sorted(candidates.items()):
        before = owner[k]
        shape = metric[k]
        common = shape.intersection(metric[unit]).area
        if not common:
            continue
        fraction = round(100*common/shape.area,2)
        changes[k] = [unit,reason,co,page,before,groups[before].pop(k)]
        groups.setdefault(unit,{})[k] = fraction
    for uid in list(groups):
        if not groups[uid]:
            del groups[uid]
    assert set(owner)==set(k for ids in groups.values() for k in ids)
    assert len(owner)==sum(map(len,groups.values()))
    return changes


def write(name,data):
    Path('built',name+'.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))


def generate():
    data = read('census')
    places = {p[6]:p for p in data}
    official = read('official')
    groups = read('comparisons')
    index = index_villages(places)
    added = recover(places, official['links'],index)
    changes = reconcile(places,official,index,groups)
    for (k,m),(row,co,page) in sorted(added.items()):
        print('restored',k,m,row[3],co,page,row[6])
    print('2002',Counter(m for k,m in added),len({k for k,m in added}),sum(row[3] for (k,m),(row,*_) in added.items() if m=='N'))
    for k,(unit,reason,co,page,before,old) in changes.items():
        print('linked',k,places[k][0],reason,old,before,groups[unit][k],unit,official['tiles'][unit][0])
    print('1910',len(changes),len(groups),Counter(r[1] for r in changes.values()))
    print('Tămășeu',added.get(('M3714021','N')))
    assert changes['M3709006'][0]=='URO21_26653'
    assert all(added['M3714021',m][0][3]==1020 for m in ['L','N'])
    write('census',data)
    write('official',official)
    write('comparisons',groups)
    write('villageRefs',dict(owners=changes,returns={k+m:[co,page] for (k,m),(_,co,page) in added.items()}))


if __name__=='__main__':
    generate()
