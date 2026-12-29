"""Special Eurobarometer D48a. Run python3 -m research.countries.surveys CACHE
with pdftotext installed. The atlas build uses the resulting CSV offline.
"""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from . import HERE, group_id

PORTAL = 'https://europa.eu/eurobarometer/api/deliverable/download/file?deliverableId='
PUBLISHER = 'European Commission'
# Fieldwork year, not publication year. Column order within each PDF page.
WAVES = {
    2005: (243, 37732, 141, [
        'German|English|Arabic|Bulgarian|Catalan|Chinese|Croatian|Danish|Spanish|Estonian|Finnish|French|Greek|Hungarian|Italian',
        'Latvian|Lithuanian|Luxembourgish|Maltese|Dutch|Polish|Portuguese|Romanian|Russian|Slovak|Slovenian|Swedish|Czech|Turkish|Irish',
        "Basque|Galician|Other regional language|Other|Don't know"]),
    2012: (386, 40201, 54, [
        'Arabic|Basque|Bulgarian|Catalan|Chinese|Croatian|Czech',
        'Danish|Dutch|English|Estonian|Finnish|French|Galician',
        'German|Greek|Hindi|Hungarian|Irish|Italian|Japanese',
        'Korean|Latvian|Lithuanian|Luxembourgish|Maltese|Polish|Portuguese',
        'Romanian|Russian|Scottish Gaelic|Slovak|Slovenian|Spanish|Swedish',
        'Turkish|Urdu|Welsh|Other']),
    2023: (540, 92141, 26, [
        'Albanian|Arabic|Basque|Bulgarian|Catalan|Chinese|Croatian|Czech|Danish|Dutch|Estonian',
        'English|Finnish|French|Frisian|Friulian|Galician|Greek|German|Hungarian|Irish|Italian',
        'Japanese|Kurdish|Latvian|Lithuanian|Low German|Luxembourgish|Maltese|Occitan|Polish|Portuguese|Romanian',
        "Romany|Russian|Sámi|Sardinian|Serbian/Bosnian/Montenegrin|Slovak|Slovenian|Spanish|Swedish|Turkish|Ukrainian|Yiddish|Other|No mother tongue|Don't know"])
}
PDFS = {
    37732: '7b23f59b2d55ae857f1dade6266394eaad9976d2b102a53c41d59ef04282695d',
    40201: '763da091cfac7744d57a6e37a9b7814f60715ebfaade5db67eba6ebd3f04c07b',
    92141: '96ab745d24d2c98d9e950be527844b9734a2767d995de4f23198d7fdff66f94b',
    92148: '15f020e14b9bdf94a64b1717d86d35c929e76a6bb676fc9c5de29613621ce0f9'
}
SAMPLES = {2005: (29, 28694), 2012: (27, 26751), 2023: (27, 26523)}
CODES = {'EL': 'GR', 'UK': 'GB'}


def extract(cache):
    from .extract import read
    cache.mkdir(parents=True, exist_ok=True)
    pages = {}
    for doc, digest in PDFS.items():
        pdf = read(cache, f'euro-{doc}.pdf', PORTAL + str(doc))
        assert sha256(pdf).hexdigest() == digest, f'Recheck the column order in document {doc}'
        if doc != 92148:
            text = subprocess.check_output(['pdftotext', '-layout', '-', '-'], input=pdf)
            pages[doc] = [''] + text.decode().split('\f')

    # Special Eurobarometer 540, technical specifications TS2 (image, report p. 95).
    codes = 'BE BG CZ DK DE EE IE EL ES FR HR IT CY LV LT LU HU MT NL AT PL PT RO SI SK FI SE'.split()
    samples = {2023: dict(zip(codes, [
        1011, 1038, 1013, 1010, 1532, 1004, 1015, 1014, 1009, 1003, 1033, 1047, 504, 1000,
        1017, 508, 1020, 510, 1036, 1012, 1015, 1030, 1054, 1002, 1008, 1004, 1074], strict=True))}
    for year, doc, page in [(2005, 37732, 70), (2012, 40201, 4)]:
        sizes = re.findall(r'^ *([A-Z]{2})\s+.*?\s(\d[\d.]*)\s+\d{2}/\d{2}/' + str(year), pages[doc][page], re.M)
        samples[year] = {k: int(v.replace('.', '')) for k, v in sizes}
    samples[2012]['AT'] = 1031  # Austrian entry wraps onto a separate line on p. 4.
    rows = []
    for year, (_, doc, first, columns) in WAVES.items():
        sizes = samples[year]
        assert (len(sizes), sum(sizes.values())) == SAMPLES[year], (year, sizes)
        shares = {k: {} for k in sizes}
        for page, column in enumerate(columns, first):
            text = pages[doc][page]
            assert 'D48a' in text
            names = column.split('|')
            seen = set()
            for line in text.splitlines():
                words = line.split()
                if not words or words[0] not in sizes or not words[1].isdigit():
                    continue  # Exclude EU totals and German subdivisions.
                code = words[0]
                assert code not in seen
                seen.add(code)
                if year == 2005:
                    assert int(words[1]) == sizes[code] - (code == 'NL')
                    values = [None if x == '-' else int(x.removesuffix('%')) for x in words[2:]]
                else:
                    # Each percentage is followed by the change since the preceding survey.
                    assert len(words) == 1 + 2 * len(names), (page, words)
                    values = list(map(int, words[1::2]))
                shares[code].update(zip(names, values, strict=True))
            assert seen == sizes.keys(), (page, sizes.keys()-seen)
        for code, values in shares.items():
            rows.append([CODES.get(code, code), year, sizes[code],
                         json.dumps(values, ensure_ascii=False, separators=(',', ':'))])
    with (HERE / 'surveys.csv').open('w', encoding='utf8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['code', 'year', 'interviews', 'percentages'])
        writer.writerows(sorted(rows))


def attach_surveys(data, roster):
    points, catalogue = {}, []
    sample = {year: {} for year in WAVES}
    with (HERE / 'surveys.csv').open(encoding='utf8') as f:
        for row in csv.DictReader(f):
            code, year, n = row['code'], int(row['year']), int(row['interviews'])
            number, doc, first, columns = WAVES[year]
            values = json.loads(row['percentages'])
            assert list(values) == '|'.join(columns).split('|')
            assert all(v is None or type(v) is int and 0 <= v <= 100 for v in values.values())
            assert n > 0 and code not in sample[year]
            sample[year][code] = n
            name = 'Czechia' if code == 'CZ' else roster[code]['name']
            title = f'{name} · Special Eurobarometer {number}'
            url = f'{PORTAL}{doc}#page={first}'
            location = f'D48a, PDF pp. {first}–{first+len(columns)-1}'
            question = 'Mother tongue · multiple answers allowed' if year < 2023 else 'Mother tongue · first answer only'
            scope = 'Resident EU citizens aged 15 and over.'
            if year == 2005 and code in ('BG', 'RO', 'HR', 'TR'):
                scope = 'Resident national and EU citizens aged 15 and over.'
            if code == 'CY':
                scope += ' Republic of Cyprus survey area.'
            if code == 'NL' and year == 2005:
                scope += ' Fieldwork lists 1,032 interviews. The D48a table gives a base of 1,031.'
            note = scope + (' Answers can overlap.' if year < 2023 else ' The separate question about a second mother tongue is excluded.')
            source = f'SV{code}{year}'
            assert source not in data['ext']
            data['ext'][source] = [PUBLISHER, title, 'Language survey', url, 'survey', note, location]
            p = points.setdefault(code, [name, float(roster[code]['longitude']), float(roster[code]['latitude']), []])
            # Store positive whole percentages, never infer counts from the interview base.
            shares = [(group_id(k, data['extraLabels']), v) for k, v in values.items() if v]
            assert len(dict(shares)) == len(shares) and shares
            ordered = [v for pair in sorted(shares, key=lambda item: -item[1]) for v in pair]
            p[3].append([year, 'L', source, n, ordered, None, question])
            catalogue.append([code, year, title, question, n, PUBLISHER, url, location, note, values])
    for year, sizes in sample.items():
        assert (len(sizes), sum(sizes.values())) == SAMPLES[year]
    data['countrySurveys'] = points
    return catalogue


if __name__ == '__main__':
    extract(Path(sys.argv[1]))
