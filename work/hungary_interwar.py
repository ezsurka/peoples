"""Checked settlement transcriptions from the Hungarian census volumes MSK 69 and 83."""
import csv
import json
from collections import Counter
from pathlib import Path

FIELDS = {
    1920: ('hu', 'de', 'sk', 'ro', 'rt', 'hr', 'sr', 'ot'),
    1930: ('hu', 'de', 'sk', 'ro', 'hr', 'sr', 'bss', 'ot'),
}
# Table, PDF page and printed page for cities with municipal rights.
CITIES = {1920: ('7a', 18, '29*'), 1930: ('11', 26, '23*')}
SOURCES = {1920: 'h20', 1930: 'h30'}


def interwar_rows():
    records = {}
    counts, population = Counter(), Counter()
    with open('hungary-interwar.csv', encoding='utf-8', newline='') as f:
        for x in csv.DictReader(f):
            year, key, page = int(x['year']), x['atlas_id'], int(x['pdf_page'])
            ref = x['printed_page']
            assert key.startswith('M') and (key, year) not in records
            table = x['table']
            if table == CITIES[year][0]:
                assert (table, page, ref) == CITIES[year]
            elif year == 1920:
                # The scan includes a duplicate spread on PDF page 36.
                assert table == '1' and 25 <= page <= 90 and page != 36
                assert int(ref) == 2*(page-24-(page >= 36))+1
            else:
                assert table == '2' and 67 <= page <= 146
                assert int(ref) == 2*(page-31)+1
            n = int(x['population'])
            values = {k:int(x[k]) for k in FIELDS[year]}
            assert not x['rt' if year == 1930 else 'bss']
            assert min(values.values()) >= 0 and n == sum(values.values()) > 0
            if x['read'] == 'scan':
                # Independent population checks. Table 1 of MSK 83 has both years.
                sex = bool(x['male'] and x['female'])
                census = bool(x['retrospective_pdf_page'])
                assert sex or census
                if sex:
                    assert int(x['male']) + int(x['female']) == n
                if census:
                    assert 32 <= int(x['retrospective_pdf_page']) <= 66
                    assert int(x['retrospective_total']) == n
                assert x['check'] == ('both' if sex and census else 'sex totals' if sex else 'retrospective')
            else:
                assert x['read'] == 'manual'
                if x['check']=='city subtotal':
                    # Page 161, Szentes. The Romanian cell is faint. The
                    # two-city subtotal minus Csongrád gives the whole row.
                    assert key=='M2404000' and year==1930 and page==111
                    csongrad=records['M2401002',1930]
                    other=dict(zip(csongrad[4][::2],csongrad[4][1::2]))
                    assert csongrad[3]+n==58907
                    assert [values[k]+other.get(k,0) for k in FIELDS[1930]]==[58683,76,36,6,4,3,0,99]
                else:
                    assert x['check'] == ('population table' if table == CITIES[year][0] else 'printed total')
                if x['male'] and x['female']:
                    assert int(x['male'])+int(x['female'])==n
            parts = [v for k,c in Counter(values).most_common() if c for v in (k,c)]
            records[key, year] = [year, 'L', SOURCES[year], n, parts, page, x['settlement_1910'], ref, table]
            counts[year] += 1
            population[year] += n
    assert counts == {1920:2955, 1930:2941}
    assert population == {1920:5989841, 1930:6403012}
    return records


if __name__ == '__main__':
    source = Path('built/census.json')
    places = json.loads(source.read_text())
    by_id = {p[6]:p for p in places}
    rows = interwar_rows()
    for place in places:
        place[5][:] = [r for r in place[5] if r[2] not in SOURCES.values()]
    for (key, year), row in rows.items():
        dest = by_id[key][5]
        assert any(r[2] == 'h10' for r in dest), key
        assert all(r[0] != year for r in dest), (key, year)
        dest.append(row)
        dest.sort(key=lambda r:(r[0], r[1] == 'L'))
    print('Hungary 1920 and 1930', len(rows), 'records for', len({k for k,y in rows}), 'settlements')
    source.write_text(json.dumps(places, ensure_ascii=False, separators=(',', ':')))
