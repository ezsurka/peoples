"""Publish the checked catalogue and the separate, on-demand source archive."""
import csv
from html import escape
from pathlib import Path
import shutil
if __package__:
    from .integrate import series
else:
    from integrate import series

HERE = Path(__file__).resolve().parent
CATALOGUE = 'additional-datasets.csv'
PRIORITY = {'Balkans', 'Eastern Europe'}


def link(url, label):
    if not url.startswith('https://'):
        raise ValueError(url)
    return f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(label)} ↗</a>'


def describe(r, mapped=None):
    n = lambda key: int(r[key])
    publisher = link(r['url'], r['publisher'])
    if r['reference']:
        publisher += ' &nbsp;·&nbsp; ' + link(r['reference'], 'Context')
    facts = [
        f"{n('groups')} categories",
        f"{n('population'):,} people in selected rows",
        f"{n('control'):,} in control",
    ]
    if n('difference'):
        facts.append(f"{n('difference'):+,} people relative to control")
    for field, label in [
        ('rows_with_blanks', 'rows with unpublished cells'),
        ('unequal_complete_rows', 'complete rows with a difference'),
        ('unequal_columns', 'category totals with a difference'),
        ('unavailable_columns', 'categories without a full comparison'),
        ('omitted_rows', 'rows omitted with no counts'),
    ]:
        if n(field):
            facts.append(f'{n(field):,} {label}')
    if r['atlas_matches']:
        facts.append(f"{n('atlas_matches'):,} of {n('rows'):,} places matched by name and population in the atlas")
    if r['register_matches']:
        facts.append(f"{n('register_matches'):,} of {n('rows'):,} places matched in the "
                     + link('https://github.com/hadjek/ru_emp_adm', '1897 administrative register'))
        facts.append('The 589 European Russia and Vistula county populations agree with the figures published by Demoscope Weekly. '
                     'This checks population totals only. '
                     '<a href="1897-provinces.csv" download>60 provincial checks (CSV)</a> · '
                     '<a href="1897-register-review.csv" download>35 register discrepancies (CSV)</a>')
    official = not r['file'].endswith('.htm')
    if r['check'] == 'Balanced' and (mapped is None or series(r) in mapped):
        publisher = f'<a class="open-map" href="/#table-{series(r)}">Open on map</a> &nbsp;·&nbsp; ' + publisher
    fields = {k: escape(v) for k, v in r.items()}
    return '''<details class="record" data-region="{region}" data-question="{question}" data-check="{check}"
 data-type="{contribution}" data-year="{year}" data-rows="{rows}" data-publisher="{origin}">
 <summary><span class="year">{year}</span>
 <span><strong>{place}</strong><small>{unit}</small></span>
 <span>{question}<small>{contribution}</small></span>
 <span class="num">{count}<small>rows</small></span>
 <span class="badge {status}">{check}</span></summary>
 <div class="more"><p>{note}</p><p class="facts">{facts}</p>
 <p>{links} &nbsp;·&nbsp; {locator}</p></div>
</details>'''.format(**fields,
        origin='Statistical office' if official else 'Transcription', count=f"{n('rows'):,}",
        status='ok' if r['check'] == 'Balanced' else '', facts=' &nbsp;·&nbsp; '.join(facts), links=publisher)


def publish(root, mapped=None):
    root.mkdir(exist_ok=True, parents=True)
    with (HERE / CATALOGUE).open(encoding='utf-8-sig') as file:
        rows = list(csv.DictReader(file))
    priority = [r for r in rows if r['region'] in PRIORITY]
    values = {
        'tables': len(rows),
        'rows': sum(int(r['rows']) for r in rows),
        'start': min(r['year'] for r in rows),
        'end': max(r['year'] for r in rows),
        'priority': len(priority),
        'balanced': sum(r['check'] == 'Balanced' for r in rows),
        'official': sum(not r['file'].endswith('.htm') for r in rows),
        'records': '\n'.join(describe(r, mapped) for r in rows),
    }
    page = (HERE / 'template.html').read_text(encoding='utf-8')
    for key, value in values.items():
        page = page.replace('{{' + key + '}}', f'{value:,}' if isinstance(value, int) else value)
    (root / 'additional-datasets.html').write_text(page, encoding='utf-8')
    for filename in (CATALOGUE, '1897-provinces.csv', '1897-register-review.csv'):
        shutil.copyfile(HERE / filename, root / filename)
    if mapped is not None:
        from . import rosters
        rosters.verify()
        for path in (rosters.INDEX, rosters.ARCHIVE):
            shutil.copyfile(path, root / path.name)


if __name__ == '__main__':
    import sys
    publish(Path(sys.argv[1]))
