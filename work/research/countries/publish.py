"""Publish the twenty-year index directly from the map's country records."""
import csv
from collections import defaultdict
from html import escape

from . import HERE, WINDOWS


def publish(root, roster, catalogue):
    cells = defaultdict(list)
    with (root / 'country-returns.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['series', 'year', 'basis', 'reporting_unit', 'question', 'denominator', 'publisher',
                         'source_url', 'source_location', 'limits', 'origin', 'map'])
        for code, year, basis, *fields, new in catalogue:
            url = f'/#country-{code}-{year}-{basis}'
            writer.writerow([code, year, basis, *fields, 'new table' if new else 'existing atlas series',
                             'https://peoples-of-europe.vercel.app' + url])
            cells[code, year // 20 * 20].append((year, basis, *fields, url))
    headings = [f'<th scope="col"><a href="/#countries-{t}">{t}<span>–{t+19 if t<2020 else "today"}</span></a></th>'
                for t in WINDOWS]
    html = []
    with (root / 'country-windows.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['series', 'name', 'start', 'end_exclusive', 'dates', 'reporting_units', 'records'])
        for code, country in sorted(roster.items(), key=lambda item: item[1]['name']):
            name = country['name']
            row = []
            filled = 0
            for t in WINDOWS:
                records = cells.get((code, t), [])
                dates = sorted({r[0] for r in records})
                writer.writerow([code, name, t, t+20, ' '.join(map(str, dates)),
                                 ' | '.join(sorted({r[2] for r in records})), len(records)])
                if not records:
                    row.append('<td class="empty" aria-label="No country return">·</td>')
                    continue
                filled += 1
                links = []
                for year, basis, unit, question, total, publisher, source, location, note, link in records:
                    title = escape(f'{unit} · {year} · {question}')
                    links.append(f'<a href="{link}" title="{title}" aria-label="{title}">{year} {basis}</a>')
                year, basis, unit, *_ = max(records)
                summary = f'{year} <small>{basis}</small>'
                if len(records) > 1:
                    summary = f'{len(dates)} dates' if len(dates) > 1 else f'{year} <small>×2</small>'
                title = escape(f"{name}, {t} to {t+19}. Choose a census")
                row.append(f'<td><details><summary aria-label="{title}">{summary}</summary>{"".join(links)}</details></td>')
            html.append(f'<tr data-count="{filled}"><th scope="row">{escape(name)} <small>{filled}/8</small></th>{"".join(row)}</tr>')
    totals = [sum((k, t) in cells for k in roster) for t in WINDOWS]
    page = (HERE / 'template.html').read_text()
    for key, value in {'ROWS': ''.join(html), 'HEADINGS': ''.join(headings), 'TOTALS': ''.join(f'<td>{x}</td>' for x in totals),
                       'COUNT': len(catalogue), 'CELLS': len(cells), 'SCOPE': len({k for k, t in cells}),
                       'LAST': max(r[1] for r in catalogue)}.items():
        page = page.replace('{' + key + '}', str(value))
    (root / 'country-coverage.html').write_text(page)
