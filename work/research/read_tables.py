"""Read one disjoint reporting level per census. Never fill suppressed cells."""
import csv
import html
import re
from dataclasses import dataclass
from zipfile import ZipFile


@dataclass
class Entry:
    row: int
    parent: str
    place: str
    values: list
    alternate: str = ''
    code: str = ''
    part: str = ''


@dataclass
class Table:
    headings: list
    control: list
    entries: list
    locator: str
    omitted: int = 0


def count(value):
    if value in ('…', 'z', '..', ''):
        return None
    if value == '-':
        return 0
    if not str(value).isdigit():
        raise ValueError(f'Unrecognised count {value!r}')
    return int(value)


def total(rows):
    if not rows or len(set(map(len, rows))) != 1:
        raise ValueError('Missing or inconsistent records')
    return [sum(col) if None not in col else None for col in zip(*rows)]


def html_table(path):
    # These transcriptions use optional closing tags. Preserve the ordinal
    # of each TR (including headers) independently of HTML parser repairs.
    text = re.split('</table>', path.read_text(encoding='utf-8-sig'), flags=re.I)[0]
    for i, row in enumerate(re.split(r'<tr\b[^>]*>', text, flags=re.I)[1:], 1):
        cells = re.split(r'<t[hd]\b[^>]*>', row, flags=re.I)[1:]
        if len(cells) < 2:
            continue
        kind = 'h' if '<th' in row[:70].lower() else 'd'
        for tag in ('a', 'b', 'i', 'p'):
            if re.search('<' + tag + r'\b', cells[0], re.I):
                kind += tag
        yield i, kind, [' '.join(html.unescape(re.sub('<[^>]+>', '', cell)).split()) for cell in cells]


def transcription(path, selection):
    rows = list(html_table(path))
    controls = [v for i, kind, v in rows if kind == 'hap']
    # Select one header language and preserve its categories and ordering.
    head = [v for i, kind, v in rows if kind == 'h' and i < 4][-1]
    limit = next(j for j, v in enumerate(controls[0]) if v.isdigit())
    first = limit + int(selection == 'malta')
    values = lambda v: [count(x) for x in v[first:]]
    control = values(controls[0])
    entry_rows = []
    parent = section = ''
    if selection == 'empire':
        # Five mutually exclusive territorial sections. The separately
        # printed supplement is outside the census denominator.
        sections = {v[0]: values(v) for v in controls[1:-1]}
        assert len(sections) == 5 and controls[-1][0] == 'Сверх того'
        assert total(list(sections.values())) == control
        checked = {section: [] for section in sections}
    if selection == 'malta':
        control = values(next(v for _, k, v in rows if k == 'dab' and v[0] == '- Maltese citizens:'))
    for i, kind, cells in rows:
        name = cells[0]
        if kind == 'hap':
            section = name
        if kind == 'hp' or (selection == 'estonia' and kind == 'db'):
            parent = name
        keep = kind in selection.split()
        part = ''
        if selection == 'empire':
            keep = kind == 'db' and section in sections
            if keep:
                checked[section].append(values(cells))
        elif selection == 'soviet':
            keep = kind in ('d', 'da')
            part = 'urban' if kind == 'da' else 'rural district portion'
        elif selection == 'estonia':
            keep = kind in ('d', 'da') and bool(name)
            part = 'town' if kind == 'da' else 'rural remainder'
        elif selection == 'latvia':
            keep = kind == 'd' and not name.startswith('karavīri ')
        elif selection == 'malta':
            keep = kind == 'd'
        elif selection in ('zagreb', 'sofia'):
            # Retain the city aggregate, excluding its own district rows.
            city = 'Grad Zagreb' if selection == 'zagreb' else 'София (столица)'
            keep = kind == ('hp' if parent == city else 'd')
        if not keep:
            continue
        entry_rows.append(Entry(i, parent, name, values(cells), cells[1] if limit == 2 else '', part=part))
    if selection == 'empire':
        assert len(entry_rows)==764 and all(total(checked[k])==v for k,v in sections.items())
    return Table(head[first+1:], control, entry_rows, 'HTML table 1')


def croatia(path):
    from openpyxl import load_workbook
    book = load_workbook(path, read_only=True, data_only=True)
    rows = list(book['4.'].values)
    book.close()
    assert 'MOTHER TONGUE' in rows[2][0]
    names = [s.split('\n')[-1].strip() for s in rows[7][7::2]]
    values = lambda row: [count(v) for v in row[5::2]]
    districts, entries, counties = [], [], {}
    for i, r in enumerate(rows[9:], 10):
        if not r[0]:
            continue
        if r[3] == 'District':
            assert r[0] == 'Grad Zagreb'
            districts.append(values(r))
        elif r[3] is None and r[0] != 'Grad Zagreb':
            counties[r[0]] = values(r)
        else:
            entries.append(Entry(i, r[0], r[4] or r[0], values(r)))
    assert len(districts) == 17 and len(counties) == 20
    assert total(districts) == next(e.values for e in entries if e.place == 'Grad Zagreb')
    for county, control in counties.items():
        assert total([e.values for e in entries if e.parent == county]) == control
    return Table(names, values(rows[8]), entries, 'Workbook sheet 4.')


def basque_country(path):
    with path.open(encoding='utf-8-sig') as file:
        rows = list(csv.reader(file, delimiter=';'))
    assert '01/01/2021' in rows[0][0] and rows[6][0] == 'Total'
    entries = []
    for i, row in enumerate(rows[8:], 9):
        if len(row) < 16 or not row[0]:
            continue
        values = list(map(count, row[1:6]))
        assert values == total([list(map(count, row[j:j+5])) for j in (6, 11)])
        entries.append(Entry(i, '', row[0], values))
    return Table(rows[4][2:6], list(map(count, rows[6][1:6])), entries, 'CSV total block')


def northern_ireland(path):
    from openpyxl import load_workbook
    book = load_workbook(path, read_only=True, data_only=True)
    rows = list(book['Ward'].values)
    control = list(book['NI'].values)[9][2:]
    book.close()
    assert '(count)' in rows[7][0]
    entries = []
    for i, row in enumerate(rows[9:], 10):
        if row[0] is None:
            break
        assert row[1].startswith('N08')
        entries.append(Entry(i, '', row[0], list(row[2:]), code=row[1]))
    return Table([' '.join(h.split()) for h in rows[8][3:]], list(control), entries, 'Ward sheet, counts')


def england_wales(path, selection):
    def read(suffix):
        name, = [k for k in archive.namelist() if k.endswith(suffix)]
        return list(csv.reader(archive.read(name).decode('utf-8-sig').splitlines()))

    with ZipFile(path) as archive:
        if selection == 'EW11':
            records = read('QS204EWDATA.CSV')
            desc = read('QS204EWDESC0.CSV')
            assert records[0][1:] == [d[0] for d in desc[1:]]
            names = [d[3] for d in desc[1:]]
            control = next(r for r in records if r[0] == 'K04000001')[1:]
            locator = 'QS204EWDATA.CSV'
        else:
            locator = 'census2021-ts024-ltla.csv'
            records = read(locator)
            names = [h.removeprefix('Main language (detailed): ') for h in records[0][3:]]
            countries = read('census2021-ts024-ctry.csv')
            control = next(r for r in countries if r[1] == 'England and Wales')[3:]
    # The 2011 release labels family totals explicitly. In 2021 they are
    # the parent column of one or more detailed language labels.
    keep = [i for i, h in enumerate(names) if not h.endswith(': Total') and
            not any(child.lower().startswith(h.lower() + ':') for child in names)]
    assert len(names) - len(keep) == 11 and keep[0] == 0
    values = lambda row: [count(row[i]) for i in keep]
    entries, omitted = [], 0
    for i, r in enumerate(records[1:], 2):
        if selection == 'EW11':
            if r[0][:3] not in ('E05', 'W05'):
                continue
            if r[1] == '..':
                assert set(r[1:]) == {'..'}
                omitted += 1
                continue
            entries.append(Entry(i, '', r[0], values(r[1:]), code=r[0]))
        else:
            entries.append(Entry(i, '', r[1], values(r[3:]), code=r[2]))
    return Table([names[i] for i in keep[1:]], values(control), entries, locator, omitted)


def read_table(path, selection):
    if selection == 'HR':
        return croatia(path)
    if selection == 'EUS':
        return basque_country(path)
    if selection == 'NI':
        return northern_ireland(path)
    if selection in ('EW11', 'EW21'):
        return england_wales(path, selection)
    return transcription(path, selection)
