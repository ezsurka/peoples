"""Nationwide coverage for reviewed series. A country code alone never establishes scope."""
import csv
from collections import defaultdict
from html import escape

from . import HERE, WINDOWS

# Only reviewed series, markers and dates qualify. The count layer can have
# two questions in one year. Keep both links, then count the period once.
NAMES = ('AT', 'SI', 'UA', 'MK', 'BG')
REVIEWED = {
    'returns': {
        'AT': (1971, 1981, 1991, 2001),
        'SI': (1921, 1931, 1948, 1953, 1961, 1971, 1981, 1991, 2002),
        'UA': (1926, 1939, 1959, 1970, 1979, 1989, 2001),
        'MK': (1931, 1948, 1953, 1961, 1971, 1981, 1994, 2002, 2021),
        'BG': (1887, 1892, 1900, 1905, 1910, 1920, 1926, 1934, 1946, 1956, 1965, 1975, 1992, 2001, 2011, 2021),
    },
    'rates': {
        'AT-EST': (1910, 1934, 1951, 1959, 1961),
        'SI-EST': (1880, 1890, 1900, 1910),
        'UA-EST': (1900, 1914, 1926, 1941),
        'MK-NATIONAL-EST': (1900, 1921),
    },
    'surveys': {
        'AT': (1995, 2005, 2012, 2023),
        'SI': (2005, 2012, 2023),
        'UA': (1994, 1996, 1998, 2000, 2002, 2004, 2006, 2008, 2010, 2012, 2013),
        'UA-HOME': (2006,),
        'MK': (2011, 2018),
        'BG': (2005, 2012, 2023),
    },
}
KINDS = {'returns': 'Census', 'rates': 'Estimate', 'surveys': 'Survey'}


# The 30 December 2026 review (408060f). Keep map IDs, including the
# question for a census, so adding a second table cannot create a new period.
ADDITIONS = """
rate-AT-EST-1910 rate-AT-EST-1934 rate-AT-EST-1951 rate-AT-EST-1959
rate-SI-EST-1880 rate-SI-EST-1890 rate-SI-EST-1900 rate-SI-EST-1910
rate-UA-EST-1900 rate-UA-EST-1914 rate-UA-EST-1926 rate-UA-EST-1941
survey-UA-2000 survey-UA-2002 survey-UA-2004 survey-UA-HOME-2006
survey-UA-2008 survey-UA-2010 survey-UA-2012 survey-UA-2013
rate-MK-NATIONAL-EST-1900 rate-MK-NATIONAL-EST-1921
country-BG-1946-L country-BG-1975-L country-BG-1992-L country-BG-2011-N
""".split()


def data_index(roster, data):
    """Keep Sources and Coverage usable without downloading the settlement map."""
    census = data['census']
    counts = defaultdict(int)
    codes = defaultdict(dict)
    total = 0
    for place in census:
        seen = set()
        for year, _, source, *_ in place[5]:
            total += 1
            codes[year][source] = None
            if year not in seen:
                counts[year] += 1
                seen.add(year)
    names = {code: r['name'] for code, r in sorted(roster.items(), key=lambda p: p[1]['name'])
             if '-' not in code}
    return dict(records=total, places=len(census), namesakeKm=data['refinements']['namesakeKm'],
                years=[[year, counts[year], list(codes[year])] for year in sorted(counts)],
                names=names, windows=WINDOWS, national=NAMES, reviewed=REVIEWED, added=ADDITIONS)


def reviewed_rows(root, names=NAMES, reviewed=REVIEWED, additions=ADDITIONS):
    # Read the public inventories so a survey with many answers contributes
    # one source link and no headcounts. Exclude local and one-group rates.
    records = defaultdict(dict)
    for kind, markers in reviewed.items():
        required = {(marker, y) for marker, years in markers.items() for y in years}
        seen = set()
        with (root / f'country-{kind}.csv').open(encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                year = int(r['year'])
                pair = r['marker'], year
                if pair in required:
                    seen.add(pair)
                    link = r['map']
                    records[r['series']][link] = year, kind, r['question']
        assert seen == required, required - seen
    assert set(records) == set(names)
    links = {link.split('#')[-1] for group in records.values() for link in group}
    assert set(additions) <= links, set(additions) - links
    return records


def publish_national(root, roster, index=None):
    names = index['national'] if index is not None else NAMES
    records = reviewed_rows(root, names, index['reviewed'], index['added']) if index is not None else reviewed_rows(root)
    page = (HERE / 'national.html').read_text()
    if index is not None:
        page = page.replace('Five countries', f'{len(names)} countries')
        page = '\n'.join(line for line in page.splitlines()
                         if not line.startswith('<li><b>') or
                         any(line.startswith('<li><b>'+roster[k]['name']+'.') for k in names))
    with (root / 'national-windows.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['series', 'country', 'years', 'start', 'end_exclusive', 'census_dates',
                         'estimate_dates', 'survey_dates', 'covered', 'map_links'])
        for width in (20, 10):
            starts = range(WINDOWS[0], WINDOWS[-1] + 1, width)
            header = ''.join(f'<th scope="col">{t}<span>–{t+width-1 if t < WINDOWS[-1] else "today"}</span></th>'
                             for t in starts)
            body = []
            total = 0
            for code in names:
                name = roster[code]['name']
                cells = []
                filled = 0
                for start in starts:
                    rows = sorted((*values, link) for link, values in records[code].items()
                                  if start <= values[0] < start + width)
                    dates = [' '.join(str(y) for y in sorted({r[0] for r in rows if r[1] == kind}))
                             for kind in KINDS]
                    writer.writerow([code, name, width, start, start + width, *dates, int(bool(rows)),
                                     ' | '.join(r[-1] for r in rows)])
                    if not rows:
                        cells.append('<td class="gap">Gap</td>')
                        continue
                    filled += 1
                    primary = next(k for k, dates_found in zip(KINDS, dates) if dates_found)
                    latest = max(y for y, k, _, _ in rows if k == primary)
                    more = f' · +{len(rows)-1}' if len(rows) > 1 else ''
                    label = f'{name}, {start}, {KINDS[primary]} {latest}{more}'
                    links = ''.join(f'<a href="/#{link.split("#")[1]}">{year} · {KINDS[kind]}'
                                    f'<span>{escape(question)}</span></a>' for year, kind, question, link in rows)
                    cells.append(f'<td class="{primary}"><details><summary aria-label="{label}">'
                                 f'{KINDS[primary]}<span>{latest}{more}'
                                 f'</span></summary>{links}</details></td>')
                total += filled
                body.append(f'<tr><th scope="row">{escape(name)}<span>{filled} / {len(starts)}</span></th>'
                            f'{"".join(cells)}</tr>')
            page = page.replace(f'{{TOTAL{width}}}', f'{total} of {len(starts) * len(names)}')
            page = page.replace(f'{{TABLE{width}}}', f'<table><thead><tr><th scope="col">Country</th>{header}'
                                f'</tr></thead><tbody>{"".join(body)}</tbody></table>')
    (root / 'national-coverage.html').write_text(page)
