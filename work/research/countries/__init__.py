"""One map point per country or constituent. No national return enters a local sum."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
WINDOWS = tuple(range(1880, 2021, 20))

# One census with separate geographic returns and an unallocated balance.
# These are alternatives in the map, never additional catalogue totals.
PARTITIONS = {
    ('AT', 1880, 'U'): ('CZ', 'SI', 'PL-GAL', 'UA-GAL', 'RO-BUK', 'UA-BUK', 'IT-TRS', 'ME-KOT'),
    ('DE-SH', 1890, 'L'): ('DK-NS',),
    ('HU', 1890, 'L'): ('SK-DL', 'HU-DR', 'SK-TR', 'HU-TL', 'RO-TM', 'RO-TR'),
    ('RS', 1921, 'L'): ('XK', 'MK'),
    ('RU', 1897, 'L'): ('PL', 'MD', 'UA', 'LT', 'BY', 'EE', 'LV', 'GE', 'AM', 'AZ', 'KZ', 'TR-KAR'),
    ('RU', 1926, 'N'): ('KZ',),
    ('UA', 1926, 'N'): ('MD-MAS',),
}

# First row of each published yugoslavia-ethnicYYYY.htm table. Compare
# the federal breakdown with the seven sums, including the residual groups.
FEDERAL_COLUMNS = 'sr hr mu sl mk me al hu rm yu ot'
YUGOSLAV_CONTROLS = {
    1948: ('sr hr sl mk um al hu me vl tr sk it rm ro bg de cz rua ru ou',
           [6547117, 3784353, 1415432, 810126, 808921, 750431, 496492, 425703, 102953, 97954,
            83626, 79575, 72736, 64095, 61140, 55337, 39015, 37140, 20069, 19883]),
    1953: ('sr hr sl mk me yud ot', [7065923, 3975550, 1487100, 893247, 466093, 998698, 2049962]),
    1961: (FEDERAL_COLUMNS, [7806068, 4293773, 973094, 1589206, 1045497, 513832, 914732, 504369, 31674, 317102, 559786]),
    1971: (FEDERAL_COLUMNS, [8143051, 4526608, 1729932, 1678031, 1194784, 508843, 1309523, 477374, 78485, 273077, 602894]),
    1981: (FEDERAL_COLUMNS, [8140452, 4428005, 1999957, 1753554, 1339727, 579022, 1730364, 426867, 168099, 1291460, 567180]),
}

# Share the atlas colours where the historical categories permit it.
KNOWN = dict(pair.split('=') for pair in (
    'Albanian=al|Armenian=am|Austrian=at|Azerbaijani=az|Georgian=ka|Belarusian=by|Bosnian=bn|Bosniak=bs|Bulgarian=bg|'
    'Chinese=cn|Croatian=hr|Czech=cz|German=de|Greek=gr|Hungarian=hu|English=en|Dutch=nl|'
    'Estonian=et|Finnish=fi|French=fr|Italian=it|Irish=ie|Jewish=jw|Latvian=lv|Lithuanian=lt|'
    'Macedonian=mk|Moldovan=md|Montenegrin=me|Moravian=mo|Polish=pl|Portuguese=pt|Romanian=ro|'
    'Russian=ru|Ruthenian=rt|Serbian=sr|Serbo-Croatian=scr|Silesian=si|Slovak=sk|Slovene=sl|'
    'Spanish=es|Swedish=sv|Tatar=ta|Turkish=tr|Ukrainian=ua|Yiddish=yi|Yugoslav=yu|Vlach=vl|'
    'Muslim (nationality)=mu|Can speak Irish=iespeak|Cannot speak Irish=ieno|No Irish reported=ieblank|'
    'Sephardic=jwsep|Ashkenazi=jwash|Children of Walloon miners=bewmin|'
    'German-speaking pupils=depupils|Remaining pupils=restpupils|'
    'Roma=rm|Aromanian=ar|Arabic=ab|Bunjevci=bu|Unknown=na|Undeclared=ud|Other=ot|'
    'Declined to answer=refuse|Italian and Ladin=itl|Serbian and Croatian=sc|Remaining population=rest'
).split('|'))
ALIASES = dict(pair.split('=') for pair in (
    'Belorussian=Belarusian|Byelorussian=Belarusian|Moldavian=Moldovan|Slovenian=Slovene|'
    'Slovenians=Slovene|Croats=Croatian|Serbs=Serbian|Poles=Polish|Slovaks=Slovak|Turks=Turkish|'
    'Jews=Jewish|Swedes=Swedish|Finns=Finnish|Czechs=Czech|Germans=German|Romanies=Roma|'
    'Romani=Roma|Romany=Roma|Romani (Gypsy)=Roma|Bosniac=Bosniak|Montenegrian=Montenegrin|'
    'Not Stated=Not stated|Azeris=Azerbaijani|Kazak=Kazakh|Aromanians=Aromanian'
).split('|'))


def group_id(label, extra):
    label = ALIASES.get(label, label)
    if label.endswith('s') and label[:-1] in KNOWN:
        label = label[:-1]
    if label in KNOWN:
        return KNOWN[label]
    key = 'ct' + label.encode('utf-8').hex()
    extra[key] = label
    return key


def check_breakdown(key, groups, total):
    # Three Dutch school entries explicitly give the whole enrolment
    # as German-speaking. Do not invent a second group for those rows.
    full = {'NL-BUD-EDU': 78, 'NL-GLA-EDU': 36, 'NL-VLO-EDU': 205}
    code, year, basis = key
    assert groups and min(groups.values()) > 0 and sum(groups.values()) == total, key
    if year == 1967 and basis == 'L' and code in full:
        assert total == full[code] and groups == {'German-speaking pupils': total}, key
    else:
        assert len(groups) > 1, key


def country_rows(data):
    with (HERE / 'territories.csv').open() as f:
        roster = {r['code']: r for r in csv.DictReader(f)}
    records = {}

    def record(code, year, basis, title, question, n, publisher, url, locator, note, groups, new=False):
        key = code, year, basis
        assert code in roster and key not in records, key
        assert year // 20 * 20 in WINDOWS and url.startswith('https://'), key
        # Reviewed rows are checked before converting labels to atlas identifiers.
        if not new:
            check_breakdown(key, groups, n)
        ordered = [v for pair in sorted(groups.items(), key=lambda item: -item[1]) for v in pair]
        records[key] = [title, question, n, publisher, url, locator, note, ordered, new]

    with (HERE / 'returns.csv').open(encoding='utf8') as f:
        for r in csv.DictReader(f):
            original = json.loads(r['groups'])
            check_breakdown((r['code'], int(r['year']), r['basis']), original, int(r['total']))
            groups = {group_id(k, data['extraLabels']): n for k, n in original.items()}
            assert len(groups) == len(original), (r['code'], r['year'], r['basis'])
            record(r['code'], int(r['year']), r['basis'], r['territory'], r['question'], int(r['total']),
                   r['publisher'], r['url'], r['location'], r['note'], groups, True)

    # Reuse the published, already checked national series. The Hungarian
    # nationality and language questions remain independent. The Croatian
    # interwar table overlaps the kingdom, and 1880 Dalmatia is in Cisleithania.
    more = {(i, j): groups for i, j, _, _, groups in json.loads((WORK / 'regional-groups.json').read_text())}
    # Reuse the present-territory counts and preserve each census question.
    burgenland = {
        1920: (294849, 'Mother tongue', 'Hungarian census on the present territory of Burgenland.'),
        1923: (286179, 'Language affiliation', 'The census asked for the language spoken best and used for thinking.'),
        1934: (299447, 'Language affiliation', 'The Roma category used ethnic origin. '
               'The other categories used language affiliation.'),
        1951: (276136, 'Everyday language', 'The four counts sum to the Statistics Austria population total.'),
    }
    for idx, code in [(3, 'SK'), (5, 'UA-ZAK'), (7, 'HR'), (8, 'HR'), (9, 'AT-BGL'), (12, 'HU'), (13, 'HU')]:
        name, url, _, rows = data['regions'][idx]
        if not url.startswith('https://'):
            url = 'https://hungarian-geography.hu/konyvtar/kiadv/etnika/ethnicMAP/tables/' + url
        for j, (year, kind, n, groups) in enumerate(rows):
            if idx == 5:
                # Table 1 specifies mother tongue in 1941 despite the
                # generic heading in the condensed regional series.
                if year != 1941:
                    continue
                full = more[idx, j]
                assert n == 854772 and len(full) == 14
                record(code, year, 'L', 'Transcarpathia · Hungary', 'Mother tongue', n,
                       'Kocsis et al.', url, 'Table 1, present territory of Transcarpathia, 1941 and notes',
                       'Hungarian census on the present territory of Transcarpathia. Uzhhorod marks '
                       'the region. The source combines Ruthenians and Ukrainians and labels one '
                       'language group Jewish. The Ukrainian SSR did not include this area until after the war.',
                       dict(zip(full[::2], full[1::2], strict=True)))
                continue
            if idx == 9:
                if year not in burgenland:
                    continue
                total, question, scope = burgenland[year]
                assert n == total and len(groups) in (8, 10)
                record(code, year, 'U' if year == 1951 else 'L', 'Burgenland · present territory',
                       question, n, 'Kocsis et al.', url, f'Table 1, Burgenland, {year} and notes',
                       'Burgenland only. ' + scope, dict(zip(groups[::2], groups[1::2])))
                continue
            if year < 1880 or kind not in ('Nationality', 'Mother tongue'):
                continue
            if idx == 7 and year not in (1880, 1890):
                continue
            if idx == 8 and year not in (1900, 1910, 1991):
                continue
            groups = more.get((idx, j), groups)
            counts = {k: v for k, v in zip(groups[::2], groups[1::2]) if v}
            title = roster[code]['name'] + ' · present territory'
            note = 'Census retabulation on the present territory. Borders at enumeration could differ.'
            if idx == 7:
                assert n == {1880: 1892499, 1890: 2186410}[year] and len(counts) == 8
                title = name
                note = ('Historical Croatia-Slavonia includes part of present Serbia and excludes Dalmatia. '
                        'The retrospective table separates Croatian and Serbian.')
            record(code, year, 'N' if kind == 'Nationality' else 'L', title,
                   kind, n, 'KSH' if code == 'HU' else 'Kocsis et al.', url, name,
                   note, counts)

    # Only complete inventories with one row per reporting unit are eligible.
    from ..integrate import unpack
    for series, rows in unpack('returns').items():
        code, year, basis = series[1:3], int(series[3:7]), series[-1]
        if series == 'xBY2019U':
            continue  # Mother tongue is the default language. Home language stays in the source selector.
        if series == 'xES2021U':
            code = 'ES-PV'
        if code not in {'FI', 'CY', 'RS', 'YU', 'SI', 'AL', 'BY', 'HR', 'BG', 'LT', 'MK', 'ES-PV'}:
            continue
        meta = data['additions'][series]
        publisher, name, _, url = data['ext'][series][:4]
        parts = defaultdict(Counter)
        for _, marker, _, _, _, pairs in rows:
            unit = code
            if code == 'YU':
                # Kosovo is a separate component and Vojvodina is added to
                # central Serbia. Each row enters exactly one territory.
                parent = marker[2].upper()
                unit = next(k for s, k in [('BOSNA', 'BA'), ('CRNA GORA', 'ME'), ('HRVATSKA', 'HR'),
                            ('MAKEDONIJA', 'MK'), ('SLOVENIJA', 'SI'), ('KOSOV', 'XK'), ('AKM', 'XK'),
                            ('VOJVODINA', 'RS'), ('SRBIJA', 'RS')] if s in parent)
            for k, v in zip(pairs[::2], pairs[1::2]):
                parts[unit][k] += v
        assert sum(sum(c.values()) for c in parts.values()) == sum(r[4] for r in rows)
        if code == 'YU':
            assert set(parts) == {'BA', 'ME', 'HR', 'MK', 'SI', 'XK', 'RS'}
            columns, values = YUGOSLAV_CONTROLS[year]
            federal = dict(zip(columns.split(), values, strict=True))
            assert basis == 'N' and sum(parts.values(), Counter()) == federal, series
            title = ('Federal People’s Republic of Yugoslavia' if year < 1963
                     else 'Socialist Federal Republic of Yugoslavia')
            record(code, year, basis, title, meta['question'], sum(values), publisher, url,
                   'Federal total, first row of the ' + str(year) + ' ethnicity table.',
                   'The seven territorial returns reproduce each federal count. '
                   'Switching views replaces the entire set of markers.', federal)
        for unit, counts in parts.items():
            note = meta['note']
            if code == 'YU':
                name = roster[unit]['name'] + ' · Yugoslavia'
                note = 'Sum of the published district or municipal returns. Serbia includes Vojvodina. Kosovo is separate.'
            if code == 'CY' and year >= 2000:
                note = 'Only the territory covered by the Republic of Cyprus census.'
            if code == 'ES-PV':
                # Eustat table 0000490, language spoken at home, separate from first language.
                assert len(rows) == 251 and counts == {'extra429': 288382, 'es': 1568981,
                                                       'extra431': 261260, 'ot': 74576}
                name = 'Basque Country · Spain'
                note = ('Home language in 251 municipalities. People using both Basque and Spanish '
                        'form one group. The separate first-language answers are excluded.')
            record(unit, year, basis, name, meta['question'], sum(counts.values()), publisher, url,
                   'Atlas series ' + series, note, counts)

    # Whole Swiss, Finnish and Austrian returns are assembled from disjoint
    # published municipalities / districts, using exactly one question.
    series_rows = defaultdict(list)
    for p in data['census']:
        for r in p[5]:
            if r[2].startswith(('wCH', 'wAT01', 'wFI11rm')):
                series_rows[r[2][1:3], r[0]].append((p[6], r))
    for (code, year), entries in sorted(series_rows.items()):
        if code == 'CH' and year == 2000:
            continue  # The UN country row supplies this date.
        assert len(set(pid for pid, _ in entries)) == len(entries)
        counts = Counter()
        for _, r in entries:
            assert sum(r[4][1::2]) == r[3]
            counts.update(dict(zip(r[4][::2], r[4][1::2])))
        publisher, _, _, url = data['ext'][r[2]][:4]
        note = 'Sum of the complete municipal series in the atlas.'
        if code == 'AT':
            assert sum(counts.values()) == 8032926
            url = 'https://www.statistik.at/fileadmin/publications/Volkszaehlung_2001__Hauptergebnisse_I_-_OEsterreich.pdf'
            question = 'Language of daily use'
            note = 'All nine state tables combined. The national volume is linked for comparison.'
        elif code == 'FI':
            assert len(entries) == 308
            question = 'Registered language'
            note = 'Year-end population register. The atlas uses a common municipal geography.'
        else:
            question = 'Mother tongue' if year <= 1980 else 'Main language'
        record(code, year, r[1], roster[code]['name'], question, sum(counts.values()), publisher, url,
               f'{len(entries):,} reporting units', note, counts)
    return roster, records


def country_partitions(data, records):
    partitions = defaultdict(list)
    for (code, year, basis), members in PARTITIONS.items():
        source = f'CT{code}{year}{basis}'
        title, question, total, publisher, url, location, _, counts, _ = records[code, year, basis]
        rest = Counter(dict(zip(counts[::2], counts[1::2])))
        # The district table names only three single languages. Pool the
        # other responses before subtraction, keeping the full row intact.
        if (code, year) == ('DE-SH', 1890):
            keep = {group_id(k, data['extraLabels']) for k in ('German only', 'Danish', 'Frisian')}
            other = group_id('Other or bilingual', data['extraLabels'])
            rest[other] = sum(rest.pop(k) for k in rest.keys() - keep)
        names = []
        assert len(set(members)) == len(members) and code not in members
        for member in members:
            name, measure, n, *_, values, _ = records[member, year, basis]
            assert measure == question
            names.append(name.split(' · ')[0])
            total -= n
            rest.subtract(dict(zip(values[::2], values[1::2])))
        assert min(rest.values()) >= 0 and sum(rest.values()) == total > 0
        remainder = source + 'rest'
        unit = {('RU', 1897): 'Rest of the Russian Empire', ('AT', 1880): 'Rest of Cisleithania',
                ('DE-SH', 1890): 'Rest of Schleswig-Holstein', ('RS', 1921): 'Rest of the Serbian province',
                ('HU', 1890): 'Danube–Tisza · Hungary', ('RU', 1926): 'Rest of the Russian SFSR',
                ('UA', 1926): 'Rest of the Ukrainian SSR'}[code, year]
        if basis == 'N':
            note = f'{title} excluding the {names[0]}. Each nationality is subtracted separately.'
        else:
            note = f'{title} minus the following territories, subtracted separately for each language. ' + ' · '.join(names)
        if (code, year) == ('HU', 1890):
            note = ('The area between the Danube and Tisza includes Budapest and part of present Serbia. '
                    'The other six statistical regions appear separately. Civilian population only.')
            location = 'Magyar statisztikai évkönyv 1894, table 14, pp. 34–35, c) Duna-Tisza köze.'
            url = url.split('#')[0] + '#page=26'
        if (code, year) == ('RS', 1921):
            note = ('Northern Serbia plus Berane, Bijelo Polje, Plevlje, Prijepolje and Raška. '
                    'The other eleven southern districts appear separately in two groups. '
                    'Banat, Bačka and Baranja had their own provincial return.')
        if (code, year) == ('DE-SH', 1890):
            note = ('Schleswig-Holstein excluding Hadersleben, Apenrade and Sonderburg. The district table '
                    'names only German, Danish and Frisian separately. Switch to the full province for '
                    'the complete list of languages and bilingual responses.')
        data['ext'][remainder] = [publisher, unit, 'Country or constituent', url, 'country', note, location]
        values = [v for k, n in rest.most_common() if n for v in (k, n)]
        partitions[code].append([members, [year, basis, remainder, total, values, None, question]])
    return partitions


def attach_countries(data):
    roster, records = country_rows(data)
    data['countryPartitions'] = country_partitions(data, records)
    parents = {(member, t, b): records[code, t, b][0] for (code, t, b), members in PARTITIONS.items()
               for member in members}
    points = {}
    catalogue = []
    for (code, year, basis), (title, question, total, publisher, url, location, note, counts, new) in sorted(records.items()):
        country = roster[code]
        point = points.setdefault(code, [country['name'], float(country['longitude']), float(country['latitude']), []])
        source = f'CT{code}{year}{basis}'
        assert source not in data['ext']
        if (code, year, basis) in parents:
            note += f' Included in the {parents[code, year, basis]} total.'
        data['ext'][source] = [publisher, title, 'Country or constituent', url, 'country', note, location]
        point[3].append([year, basis, source, total, counts, None, question])
        catalogue.append([code, year, basis, title, question, total, publisher, url, location, note, new])
    for p in points.values():
        p[3].sort(key=lambda r: (r[0], r[1] != 'N', r[1] == 'U'))
    data['countryReturns'] = points
    return roster, catalogue
