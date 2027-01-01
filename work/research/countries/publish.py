"""Publish the coverage index and both inventories from the map's country records."""
import csv
import re
from collections import defaultdict
from html import escape
from shutil import copyfile

from . import HERE, WINDOWS
from .estimates import publish_estimates
from .national import publish_national

ATLAS = 'https://peoples-of-europe.vercel.app'


def inventory(file):
    writer = csv.writer(file, lineterminator='\n')
    writer.writerow(['series', 'name', 'start', 'end_exclusive', 'dates', 'reporting_units', 'records',
                     'survey_dates', 'survey_records', 'rate_dates', 'rate_records'])
    return writer


def write_window(writer, code, name, start, years, records, waves, rates):
    def dates(entries):
        return ' '.join(map(str, sorted({r[0] for r in entries})))
    writer.writerow([code, name, start, start + years, dates(records),
                     ' | '.join(sorted({r[2] for r in records})), len(records),
                     dates(waves), len(waves), dates(rates), len(rates)])


def publish(root, roster, catalogue, surveys, rates, data=None):
    if data is not None:
        # Keep downloadable coverage tables in step with the map's own links.
        index = data['dataIndex']
        roster = {k:v for k,v in roster.items() if k.split('-')[0] in index['names']}
        sources = data['ext']
        catalogue = [r for r in catalogue if f'CT{r[0]}{r[1]}{r[2]}' in sources]
        surveys = [r for r in surveys if f'SV{r[0]}{r[1]}' in sources]
        rates = [r for r in rates if f'CR{r[0]}{r[1]}' in sources]
    for name in ('austrian-districts.csv', 'austria-1890.csv', 'ober-ost-districts.csv',
                 'balkan-districts-1916.csv', 'southern-serbia-1921.csv', 'hungary-1890.csv',
                 'vojvodina-1880.csv', 'zeeland-1933-35.csv', 'san-marino-pupils.csv'):
        copyfile(HERE / name, root / name)
    publish_estimates(root, ATLAS)
    cells, polls, percentages = defaultdict(list), defaultdict(list), defaultdict(list)
    with (root / 'country-returns.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['series', 'year', 'basis', 'reporting_unit', 'question', 'denominator', 'publisher',
                         'source_url', 'source_location', 'limits', 'origin', 'map', 'marker'])
        for code, year, basis, *fields, new in catalogue:
            url = f'/#country-{code}-{year}-{basis}'
            series = code.split('-')[0]
            writer.writerow([series, year, basis, *fields, 'new table' if new else 'existing atlas series', ATLAS + url, code])
            cells[series, year // 20 * 20].append((year, basis, fields[0], fields[1], url, code))
    with (root / 'country-surveys.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['series', 'year', 'survey', 'question', 'interviews', 'answer', 'share_percent', 'publisher',
                         'source_url', 'source_location', 'interviews_url', 'limits', 'map', 'marker'])
        for marker, year, title, question, n, publisher, source, location, sample, note, values in surveys:
            code = marker.split('-')[0]
            url = f'/#survey-{marker}-{year}'
            for label, share in values.items():
                writer.writerow([code, year, title, question, n, label, share, publisher, source, location,
                                 sample, note, ATLAS + url, marker])
            polls[code, year // 20 * 20].append((year, 'S', title, question, url, marker))
    with (root / 'country-rates.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['series', 'marker', 'year', 'reporting_unit', 'question', 'answer', 'share_percent',
                         'publisher', 'source_url', 'source_location', 'limits', 'map'])
        # A rate may have several language rows sharing a single map link.
        published = set()
        for marker, year, unit, question, *fields in rates:
            code = marker.split('-')[0]
            url = f'/#rate-{marker}-{year}'
            writer.writerow([code, marker, year, unit, question, *fields, ATLAS + url])
            if url in published:
                continue
            published.add(url)
            percentages[code, year // 20 * 20].append((year, '%', unit, question, url, marker))
    headings = [f'<th scope="col"><a href="/#countries-{t}">{t}<span>–{t+19 if t<2020 else "today"}</span></a></th>'
                for t in WINDOWS]
    html = []
    last = max(r[1] for r in catalogue)
    last_evidence = max(last, max(r[1] for r in surveys), max(r[1] for r in rates))
    decade_count = filled_decades = 0
    with ((root / 'country-windows.csv').open('w', encoding='utf-8-sig', newline='') as f,
          (root / 'country-decades.csv').open('w', encoding='utf-8-sig', newline='') as g):
        windows, decades = inventory(f), inventory(g)
        for code, country in sorted(roster.items(), key=lambda item: item[1]['name']):
            if '-' in code:
                continue  # Constituent markers share one row in the coverage index.
            name = country['name']
            row = []
            filled = 0
            for t in WINDOWS:
                records = cells.get((code, t), [])
                waves = polls.get((code, t), [])
                reported = percentages.get((code, t), [])
                sources = records, waves, reported
                write_window(windows, code, name, t, 20, *sources)
                for start in (t, t + 10):
                    if start > last_evidence:
                        continue
                    parts = [[r for r in group if start <= r[0] < start + 10] for group in sources]
                    write_window(decades, code, name, start, 10, *parts)
                    decade_count += 1
                    filled_decades += any(parts)
                entries = sorted(records + waves + reported)
                if not entries:
                    row.append('<td class="empty" aria-label="No country record">·</td>')
                    continue
                filled += 1
                links = []
                for year, basis, unit, question, link, marker in entries:
                    title = escape(f'{unit} · {year} · {question}')
                    if marker.endswith('-EST'):
                        place = '<br>Estimate'
                        if marker in roster:
                            place += ' · ' + escape(roster[marker]['name'])
                    else:
                        place = f'<br>{escape(roster[marker]["name"])}' if marker != code else ''
                    links.append(f'<a href="{link}" title="{title}" aria-label="{title}">{year} {basis}{place}</a>')
                year, basis = entries[-1][:2]
                summary = f'{year} <small>{basis}</small>'
                if len(entries) > 1:
                    n = len({r[0] for r in entries})
                    summary = f'{n} dates' if n > 1 else f'{year} <small>×{len(entries)}</small>'
                    if waves:
                        summary += ' <small>S</small>'
                    if reported:
                        summary += ' <small>%</small>'
                if records and all(r[-1].endswith('-EDU') for r in records):
                    scope = 'School counts' if waves or reported else 'Schools only'
                    summary += f'<br><small>{scope}</small>'
                elif all(r[-1] == 'VA-SG' for r in entries):
                    summary += '<br><small>Recruits only</small>'
                elif records and all(r[-1].startswith('GB-') for r in records):
                    scope = 'Nations + schools' if any(r[-1].endswith('-EDU') for r in records) else 'By nation'
                    summary += f'<br><small>{scope}</small>'
                elif any(r[-1] == 'PL-MIE' for r in entries):
                    scope = 'Class + estimate' if reported else 'One class'
                    summary += f'<br><small>{scope}</small>'
                elif all(r[-1] == 'AL-LIN' for r in entries):
                    summary = '1894–97 <small>%</small><br><small>Lin only</small>'
                elif all(r[-1] == 'YU-EST' for r in entries):
                    summary += '<br><small>Displaced only</small>'
                elif all(r[-1].endswith('-EST') for r in entries):
                    summary += '<br><small>Estimates only</small>'
                elif all(r[-1] in ('AD-USE', 'SM-USE') for r in entries):
                    summary += '<br><small>Language estimate</small>'
                elif any(r[-1] == 'AD-USE' for r in entries):
                    summary += '<br><small>Surveys + estimates</small>'
                elif all(r[-1] == 'NL-ZVL' for r in entries):
                    summary += '<br><small>Profiles only</small>'
                elif all(r[-1] == 'SM-EAST' for r in entries):
                    summary += '<br><small>Pupil writing</small>'
                elif not records and code == 'SM' and t == 2000:
                    summary += '<br><small>Pupils + speakers</small>'
                elif any(r[-1] == 'YU-REF' for r in entries):
                    summary += '<br><small>Census + refugees</small>'
                elif code == 'IT' and records and (waves or reported):
                    summary += '<br><small>Partial counts<br>National %</small>'
                elif any(r[-1] == 'MK-NATIONAL-EST' for r in entries):
                    summary += '<br><small>National + local</small>'
                elif any(r[-1] == 'UA-HOME' for r in entries):
                    summary += '<br><small>Two questions</small>'
                elif any(r[-1] != code and not r[-1].endswith('-EST') for r in entries):
                    summary += '<br><small>Partial</small>'
                elif not records and code == 'BY' and t == 2020:
                    summary += '<br><small>Urban only</small>'
                elif not records and code == 'NO' and t == 2020:
                    summary += '<br><small>Grade 5 only</small>'
                elif not records and code == 'SM' and t == 2020:
                    summary += '<br><small>Grades 2–4 only</small>'
                elif not records and code == 'NL' and t in (1940, 1960):
                    scope = 'Franeker pupils' if t == 1940 else 'National + regional'
                    summary += f'<br><small>{scope}</small>'
                elif not records and code == 'DE' and t == 1960:
                    summary += '<br><small>West Germany</small>'
                title = escape(f"{name}, {t} to {t+19}. Choose a record")
                style = '' if records else ' class="poll"'
                row.append(f'<td{style}><details><summary aria-label="{title}">{summary}</summary>{"".join(links)}</details></td>')
            html.append(f'<tr data-count="{filled}"><th scope="row">{escape(name)} <small>{filled}/8</small></th>{"".join(row)}</tr>')
    combined = cells.keys() | polls.keys() | percentages.keys()
    totals = ''.join(f'<td>{sum((k,t) in cells for k in roster)} / {sum((k,t) in combined for k in roster)}</td>'
                     for t in WINDOWS)
    page = (HERE / 'template.html').read_text()
    if data is not None:
        # Some notes in the archive link to returns outside this edition.
        available = {r[4] for group in (cells, polls, percentages)
                     for rows in group.values() for r in rows}
        page = '\n'.join(line for line in page.splitlines()
                         if all(url in available for url in
                                re.findall(r'href="(/#(?:country|rate|survey)-[^"]+)"', line)))
        page = page.replace('Slovenia, Ukraine, North Macedonia', 'Slovenia, North Macedonia')
    for key, value in {'ROWS': ''.join(html), 'HEADINGS': ''.join(headings), 'TOTALS': totals,
                       'COUNT': len(catalogue), 'CELLS': len(cells), 'SCOPE': len(html),
                       'WINDOWS': len(html) * len(WINDOWS), 'DECADES': decade_count, 'FILLED_DECADES': filled_decades,
                       'POLL_LINKS': ' · '.join(f'<a href="/#surveys-{t}">{t}–{t+19 if t<2020 else "today"}</a>'
                                               for t in sorted({t for _, t in polls.keys() | percentages.keys()})),
                       'SURVEYS': len(surveys), 'POLL_ONLY': len(polls.keys()-cells.keys()),
                       'RATE_ONLY': len(percentages.keys()-cells.keys()-polls.keys()), 'ALL': len(combined),
                       'LAST': last}.items():
        page = page.replace('{' + key + '}', str(value))
    (root / 'country-coverage.html').write_text(page)
    publish_national(root, roster, data['dataIndex'] if data is not None else None)
