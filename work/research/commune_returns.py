"""Transcribe reviewed whole-area returns for the historic comparison only.

Run from work with the census downloads directory as argument. Varga's
Összesen headings are distinct from the numbered villages below them.
The 2011 Romanian table uses TH for commune totals and TD for villages.
"""
import html
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

OUTPUT = Path(__file__).parent / 'map' / 'commune-returns.json'
# County, name and census scope checked against the administrative links.
# Keep separate national returns for 1956 and 2021. These volumes give no
# basis for interpolating 1948 from the other years.
AREAS = {
    '85877': ('hr', 'Subcetate'), '86339': ('hr', 'Voșlăbeni'),
    '86133': ('hr', 'Tulgheș'), '83375': ('hr', 'Păuleni-Ciuc'),
    '84754': ('hr', 'Lunca de Sus'), '84656': ('hr', 'Lunca de Jos'),
    '83320': ('hr', 'Miercurea-Ciuc'), '64871': ('cv', 'Turia'),
    '115824': ('ms', 'Bogata'), '40303': ('bv', 'Predeal')
}


def norm(s):
    return ''.join(ch for ch in unicodedata.normalize('NFD', s.lower()) if ch.isalnum())


def wanted(code, year):
    if code == '40303':
        return year in (1930, 1941, 1966, 1977, 1992, 2002, 2011)
    if code == '83320':
        return year in (1850, 1900, 1920, 1930, 1941)
    if code == '64871':
        return year == 1850
    return year in (1850, 1880, 1890, 1900, 1910, 1920, 1930, 1941, 1966, 1977, 1992, 2002, 2011)


def varga(year, measure, values):
    # Reproduce the village transcription in census.py. The leading
    # "other" column includes the five groups that follow it.
    def number(token):
        return 0 if token in ('-', '–') else int(token.rstrip('*'))
    assert len(values) == 9, values
    counts = Counter()
    for key, cell in zip(('ro', 'hu', 'de', 'ot'), values):
        for i, token in enumerate(cell.split('+')):
            group = key
            if year == 1850 and '*' in token:
                group = {'hu': 'se', 'de': 'sx'}.get(key, key)
            if year == 1880 and key == 'ot' and i:
                group = 'ns'
            counts[group] += number(token)
    for key, token in zip(('yi' if measure == 'L' else 'jw', 'rm', 'ua', 'sr', 'sk'), values[4:]):
        if token not in ('.', '[.]', '·') and not token.startswith('['):
            counts[key] = number(token)
            counts['ot'] -= counts[key]
    return counts


def generate(root):
    output = {}

    def add(code, year, measure, source, total, counts, page):
        assert min(counts.values()) >= 0 and sum(counts.values()) == total > 0, (code, year, total, counts)
        flat = [v for k, n in counts.most_common() if n for v in (k, n)]
        rows = output.setdefault('URO21_' + code, {})
        key = str(year) + measure
        assert key not in rows
        rows[key] = [year, measure, source, total, flat, page, AREAS[code][1]]

    for co in sorted({s[0] for s in AREAS.values()}):
        names = {norm(name): code for code, (county, name) in AREAS.items() if co == county}
        code = None
        for page, block in enumerate((root/'pdf'/f'{co}.txt').read_text().split('\f'), 1):
            for line in block.splitlines():
                text = re.sub(r'\([a-z]\)', '', ' '.join(line.split()))
                title = re.match(r'^(?:Municipiul|Ora[șş]ul|Comuna) (.+)', text)
                if title:
                    code = names.get(norm(re.split(' [–-] ', title[1])[0]))
                if re.match(r'^\d+\. ', text):
                    code = None
                if code and re.match(r'^\d{4}[an] \d+ ', text):
                    date, n, *cells = text.split()
                    year, measure = int(date[:4]), 'L' if date[4] == 'a' else 'N'
                    if wanted(code, year):
                        add(code, year, measure, 'v'+co, int(n), varga(year, measure, cells), page)
    names = {norm(name): code for code, (_, name) in AREAS.items() if wanted(code, 2011)}
    for number, line in enumerate((root/'ro2011.html').read_text().splitlines(), 1):
        if not line.startswith('<tr><th>'):
            continue
        name, *values = [html.unescape(re.sub('<[^>]*>', '', v)).strip() for v in line.split('<th class=n>')]
        code = names.get(norm(re.sub(r'^(?:ORA[ȘSŞ](?:UL)?|MUNICIPIUL|COMUNA) ', '', name)))
        if not code or not values or not values[0].isdigit():
            continue
        keys = 'ro hu rm ua de tr rl ta sr sk bg hr gr jw it cz pl cn cs am mk ot na'.split()
        assert len(values) == len(keys)+1
        counts = Counter({k: int(v) for k, v in zip(keys, values[1:]) if v.isdigit()})
        total = int(values[0])
        if any(v != '-' and not v.isdigit() for v in values[1:]):
            counts['su'] = total - sum(counts.values())
        add(code, 2011, 'N', 'RO2011', total, counts, number)
    assert len(output) == len(AREAS)
    return output


def attach_communes(data):
    # Population Statistics, commune header and eight numbered villages.
    # Nationality 1992 line 1927, 2002 line 1918 (both questions), 2011
    # line 1935. Keep the individual entries when the totals reconcile.
    data['rosterChecks'] = {'URO21_21007': {
        'RO1992': [6530, 8], 'RO2002': [6668, 8], 'RO2002L': [6668, 8], 'RO2011': [5884, 8]
    }}
    census = data['communeReturns'] = json.loads(OUTPUT.read_text())
    for unit, rows in census.items():
        tile = data['official']['tiles'][unit]
        assert tile[4] == 'RO' and data['fixed']['units'][unit] == [unit]
        for key, (year, measure, source, total, cells, page, name) in rows.items():
            assert key == str(year)+measure and page > 0 and wanted(tile[5], year)
            assert total == sum(cells[1::2]) and min(cells[1::2]) > 0
            assert len(cells[::2]) == len(set(cells[::2]))
            county, expected = AREAS[tile[5]]
            assert source == ('RO2011' if year == 2011 else 'v'+county)
            assert norm(name) == norm(expected) == norm(re.sub(r'^(Municipiul|Ora[șş]) ', '', tile[0]))


if __name__ == '__main__':
    rows = generate(Path(sys.argv[1]))
    OUTPUT.write_text(json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':'))+'\n')
    print(sum(map(len, rows.values())), 'published totals')
