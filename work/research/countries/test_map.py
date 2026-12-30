"""Verify the hosted coverage index, the country selector and the actual map.

Run from work with python3 research/countries/test_map.py http://localhost:8000/
"""
from collections import Counter, defaultdict
import csv
import io
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from atlas_browser import atlas_page


def rows(response):
    assert response.ok, (response.status, response.url)
    return list(csv.DictReader(io.StringIO(response.body().decode('utf-8-sig'))))


def check(pw, base):
    page = atlas_page(pw, base, viewport={'width': 1440, 'height': 940}, reduced_motion='reduce')
    context = page.context
    errors = []
    page.on('pageerror', lambda e: (errors.append(str(e)), print(e, flush=True)))
    page.set_default_timeout(120000)
    assert page.goto(base + 'national-coverage.html').ok
    national = rows(context.request.get(base + 'national-windows.csv'))
    national_maps = set()
    for width, n, filled in [(20, 40, 36), (10, 75, 62)]:
        page.click(f'button[data-width="{width}"]')
        assert page.inner_text('#score') == f'{filled} of {n}'
        block = [r for r in national if int(r['years']) == width]
        assert len(block) == len({(r['series'], r['start']) for r in block}) == n
        assert sum(int(r['covered']) for r in block) == filled
        assert page.locator('.scroll:visible td.gap').count() == n - filled
        visited = set()
        for row in block:
            assert int(row['end_exclusive']) == int(row['start']) + width
            assert bool(row['map_links']) == bool(int(row['covered']))
            for link in row['map_links'].split(' | ') if row['map_links'] else []:
                key = urlsplit(link).fragment
                kind, code, *suffix = key.split('-')
                date = int(suffix[-2] if kind == 'country' else suffix[-1])
                assert code == row['series'] and int(row['start']) <= date < int(row['end_exclusive'])
                assert key not in visited
                visited.add(key)
        assert sorted(visited) == sorted(page.locator('.scroll:visible tbody a').evaluate_all(
            'as=>as.map(a=>a.hash.slice(1))'))
        assert len(visited) == 96 and (not national_maps or national_maps == visited)
        national_maps = visited
    assert {'rate-MK-NATIONAL-EST-1900', 'survey-UA-2013', 'country-BG-2011-N'} <= national_maps
    assert not {'rate-MK-EST-1900', 'country-AT-1910-U', 'country-SI-1900-U', 'country-UA-1897-L',
                'survey-UA-1992', 'survey-UA-2015', 'survey-UA-2024', 'rate-BG-EST-1989'} & national_maps
    assert page.goto(base + 'country-coverage.html').ok
    index = rows(context.request.get(base + 'country-windows.csv'))
    decades = rows(context.request.get(base + 'country-decades.csv'))
    assert page.locator('a[download][href="/country-decades.csv"]').count() == 1
    tables = rows(context.request.get(base + 'country-returns.csv'))
    districts = rows(context.request.get(base + 'austrian-districts.csv'))
    lands = rows(context.request.get(base + 'austria-1890.csv'))
    hungary = rows(context.request.get(base + 'hungary-1890.csv'))
    towns = rows(context.request.get(base + 'vojvodina-1880.csv'))
    ober_ost = rows(context.request.get(base + 'ober-ost-districts.csv'))
    balkans = rows(context.request.get(base + 'balkan-districts-1916.csv'))
    south = rows(context.request.get(base + 'southern-serbia-1921.csv'))
    surveys = rows(context.request.get(base + 'country-surveys.csv'))
    rates = rows(context.request.get(base + 'country-rates.csv'))
    by_window = defaultdict(dict)
    counts, dates = Counter(), defaultdict(set)
    links = {}
    for r in tables:
        code, year, basis = r['series'], int(r['year']), r['basis']
        start = year // 20 * 20
        counts[code, start] += 1
        dates[code, start].add(year)
        marker = r['marker']
        assert marker.split('-')[0] == code
        key = f'country-{marker}-{year}-{basis}'
        assert urlsplit(r['map']).fragment == key and key not in links
        links[key] = [r['reporting_unit'], r['question'], int(r['denominator']), r['source_url']]
        option = (year, {'N': 2, 'L': 1, 'U': 0}[basis], f'CT{marker}{year}{basis}')
        by_window[start][marker] = max(option, by_window[start].get(marker, ()))
    survey_links = {}
    survey_dates = defaultdict(set)
    survey_markers = defaultdict(set)
    no_sample = {'survey-DK-1950', 'survey-LV-RIG-EDU-1905', 'survey-CH-2015'}
    no_sample.update(f'survey-IT-{y}' for y in (1974, 1982, 1988))
    no_sample.update(f'survey-IT-HOME-{y}' for y in (1988, 1995, 2000, 2006, 2015, 2024))
    monitoring = {f'survey-UA-{y}' for y in (1992, 1994, 1996, 1998, 2000, 2002, 2004, 2008, 2010, 2012, 2013)}
    monitoring.add('survey-UA-HOME-2006')
    aliases = {'Slovenian': 'Slovene', 'Romany': 'Romani'}
    for r in surveys:
        code, year, marker = r['series'], int(r['year']), r['marker']
        assert marker.split('-')[0] == code
        survey_dates[code, year // 20 * 20].add(year)
        survey_markers[marker, year // 20 * 20].add(year)
        key = f'survey-{marker}-{year}'
        assert urlsplit(r['map']).fragment == key
        if key in no_sample or key in monitoring or key == 'survey-RU-1994':
            assert r['interviews'] == ''
            assert r['interviews_url'].startswith('https://') == (key not in no_sample)
            n = None
        else:
            n = int(r['interviews'])
            assert n > 0 and r['interviews_url'].startswith('https://')
        meta = [r['survey'], r['question'], n, r['source_url']]
        metadata, shares = survey_links.setdefault(key, [meta, {}])
        assert meta == metadata
        name = aliases.get(r['answer'], r['answer'])
        assert name not in shares
        shares[name] = float(r['share_percent']) if r['share_percent'] else None
    assert len(survey_links) == 204 and len(survey_dates) == 118
    assert survey_links['survey-IT-1974'][1] == {
        'Dialect with everyone': 51.3, 'Italian with everyone': 25, 'Depends on the relative': 23.7}
    assert [survey_links[f'survey-IT-HOME-{y}'][1]['Only or mostly Italian']
            for y in (1988, 1995, 2000, 2006, 2015, 2024)] == [41.5, 44.4, 44.1, 45.5, 45.9, 53.6]
    assert survey_links['survey-IT-1988'][1]['Italian with everyone'] == 34.4
    assert survey_links['survey-IT-1995'][1]['Italian'] == 99
    assert survey_links['survey-IT-HOME-2024'][1] == {
        'Only or mostly Italian': 53.6, 'Only or mostly dialect': 9.6,
        'Both Italian and dialect': 28.4, 'Another language': 7.7}
    for code, n, page_no, shares in [
        ('AL', 1005, 113, {'Albanian': 99, 'Italian': 29, 'English': 22, 'French': 7, 'Greek': 6}),
        ('EE', 1000, 113, {'Russian': 83, 'Estonian': 77, 'English': 22, 'Finnish': 14, 'German': 11}),
        ('AM', 1000, 114, {'Armenian': 99, 'Russian': 78, 'English': 13, 'Azerbaijani': 5, 'French / German': 3}),
        ('GE', 1059, 114, {'Georgian': 88, 'Russian': 65, 'Armenian': 6, 'German': 5, 'Azerbaijani': 5}),
    ]:
        meta, answers = survey_links[f'survey-{code}-1995']
        assert answers == shares and meta[2] == n and meta[3].endswith(f'#page={page_no}')
        assert meta[1] == 'Conversational languages including mother tongue' and sum(answers.values()) > 100
    assert survey_links['survey-LV-RIG-EDU-1905'][1] == {'Latvian': 68, 'German': 17, 'Russian': 15}
    swiss = survey_links['survey-CH-2015'][1]
    assert swiss['Romansh'] == 0.5 and round(sum(swiss.values()), 1) == 115.8
    assert survey_links['survey-NO-2015'][0][2] == 4329
    assert survey_links['survey-NO-2015'][1] == {'Always': 69, 'Almost always': 16, 'Sometimes': 14, 'Never': 2}
    assert page.locator('a[download][href="/san-marino-pupils.csv"]').count() == 1
    writing = rows(context.request.get(base + 'san-marino-pupils.csv'))
    numbers = [int(i) for r in writing for k in ('italian_entries', 'dialect_entries') for i in r[k].split()]
    assert len(numbers) == 59 and set(numbers) == set(range(57, 119)) - {111, 112, 113}
    assert page.locator('td.poll:has(a[href="/#survey-SM-EAST-1927"]) summary:has-text("Pupil writing")').count() == 1
    for year, pupils, language_counts in [(1927, 37, [18, 19, 0]), (1929, 17, [6, 10, 1])]:
        group = [r for r in writing if int(r['year']) == year]
        assert len(group) == pupils
        assert Counter((bool(r['italian_entries']), bool(r['dialect_entries'])) for r in group) == Counter({
            (True, False): language_counts[0], (False, True): language_counts[1], (True, True): language_counts[2]})
        meta, values = survey_links[f'survey-SM-EAST-{year}']
        assert meta[2] == pupils
        labels = ('Italian', 'Sammarinese dialect', 'Both across texts')
        assert values == {label: round(100 * n / pupils, 2) for label, n in zip(labels, language_counts) if n}
    assert survey_links['survey-SE-TOR-1956'][0][2] == 838
    assert survey_links['survey-SE-TOR-1956'][1] == {
        'Swedish only': 7.3, 'Finnish and Swedish': 36.1, 'Finnish only': 28.2, 'Finnish with limited Swedish': 28.4}
    assert [links[f'country-BE-{t}-L'][2] for t in (1880, 1910, 1920)] == [5236951, 7423784, 7465782]
    universities = {'RU': 1496097, 'UA': 417748, 'BY': 59296, 'KZ': 77135, 'GE': 56322, 'AZ': 36017,
                    'LT': 26713, 'MD': 19217, 'LV': 21568, 'AM': 20165, 'EE': 13507}
    for code, total in universities.items():
        row = links[f'country-{code}-UNI-1960-N']
        assert row[1:3] == ['Student nationality', total]
        assert row[3].endswith('page=246' if code in ('AM', 'EE') else 'page=245')
    assert sum(universities.values()) == 2243785
    assert survey_dates['KZ', 2000] == {2010, 2015}
    for year, question, n, values in [
        (2010, 'Mother tongue', 15800, {'Kazakh': 53.8, 'Russian': 32.6, 'Other': 13.5}),
        (2015, 'Ethnicity', 16500, {'Kazakh': 55.3, 'Russian': 29.2, 'Other': 15.5, 'Missing or unknown': 0}),
    ]:
        meta, shares = survey_links[f'survey-KZ-{year}']
        assert meta[1:3] == [question + ' of the household head', n] and shares == values
    assert survey_links['survey-SM-2017'][0][2:] == [17, 'https://doi.org/10.1515/dialect-2018-0004']
    assert survey_links['survey-SM-2017'][1] == {
        'Northeastern Sammarinese': 41.2, 'Southwestern Sammarinese': 58.8}
    assert page.locator('td.poll:has(a[href="/#survey-SM-2017"]) summary:has-text("Pupils + speakers")').count() == 1
    for code, pupils, often, sometimes, never in [('LV', 2873, 92, 6, 2), ('LT', 2361, 99, 1, 0),
                                                 ('MD', 3711, 89, 10, 1)]:
        meta, shares = survey_links[f'survey-{code}-1999']
        assert meta[2] == pupils and meta[3].endswith('T99i_Sci_All.pdf#page=133')
        assert shares == {'Always or almost always': often, 'Sometimes': sometimes, 'Never': never}
        assert survey_dates[code, 1980] == {1999} and (code, 1980) in counts
    assert survey_dates['UA', 1980] == {1992, 1994, 1996, 1998}
    for year, both in [(1992, 32), (1994, 29.4), (1996, 29.6), (1998, 28.4)]:
        meta, shares = survey_links[f'survey-UA-{year}']
        assert meta[1] == 'Usual language at home' and shares['Ukrainian and Russian'] == both
        assert round(sum(shares.values()), 1) == 100
    micro = survey_links['survey-RU-1994'][1]
    assert micro['Kazakh'] == 0.387 and micro['Remaining population'] == 2.396
    assert len(micro) == 24 and round(sum(micro.values()), 3) == 100
    english = {key: value for key, value in survey_links.items() if key.endswith('-1987')}
    assert len(english) == 10 and sum(meta[2] for meta, _ in english.values()) == 9278
    assert english['survey-DK-1987'][0][2] == 1002 and english['survey-ES-1987'][0][2] == 1016
    assert english['survey-NL-1987'][1] == {'English': 60}
    assert english['survey-DE-1987'][1] == {'English': 35}
    assert survey_links['survey-BA-2003'][1] == {'Bosniak': 39, 'Croatian': 25, 'Serbian': 31, 'Other': 5}
    assert survey_links['survey-AL-2008'][1]['Roma'] == 1.3
    assert survey_links['survey-XK-2009'][1]['Declined to answer'] == 0.02
    assert survey_dates['MK', 2000] == {2011, 2018}
    assert survey_links['survey-MK-2011'][1]['Albanian'] == 19.5
    assert survey_links['survey-MK-2018'][1]['Albanian'] == 15.3
    assert survey_links['survey-DK-1950'][1] == {'Yes': 20, 'Partly': 12, 'No': 68}
    assert survey_dates['DK', 1960] == {1971} and dates['DK', 1960] == {1967}
    assert survey_links['survey-DK-TON-1971'][0][2] == 637
    assert survey_links['survey-DK-TON-1971'][1] == {'Used German': 6, 'Did not use German': 94}
    assert page.locator('td:has(a[href="/#survey-DK-TON-1971"]) summary:has-text("School counts")').count() == 1
    # Recompute the published shares from the source units. These estimates
    # never contribute either their rounded headcounts or interview counts.
    controls = {
        1880: {'SI': 1172918},
        1890: {'SI': 1223439},
        1897: {'MK': 34260},
        1900: {'MK': 37000, 'MK-NATIONAL': 909000, 'UA': 29397.4, 'SI': 1254708},
        1910: {'SI': 1291913, 'AT': 6645253},
        1914: {'UA': 37000000},
        1921: {'MK-NATIONAL': 797841},
        1926: {'UA': 38569},
        1930: {'IT': 41177},
        1934: {'AT': 6760},
        1941: {'UA': 41149316},
        1951: {'AT': 6934},
        1955: {'HU': 9749},
        1959: {'AT': 7049, 'PL': 29257, 'HU': 9953, 'MC': 23, 'MT': 325, 'FR': 45097, 'BE': 9104,
               'LU': 324, 'IS': 172, 'CY': 558, 'IT': 49052},
        1961: {'AT': 7067, 'IS': 180, 'MT': 329, 'MC': 24, 'NO': 3611, 'PL': 29965, 'IT': 49455},
        1978: {'CY': 620, 'FR': 53302, 'DE': 59400, 'GR': 9360, 'IT': 56697, 'MT': 336, 'NL': 13936, 'PT': 9800, 'TR': 43210},
        1980: {'TR': 44736957},
        1988: {'CY': 687500},
        1989: {'BG': 8949618},
        1991: {'XK': 1956196},
        2000: {'YU': 228500},
    }
    estimates = defaultdict(dict)
    estimate_sums = Counter()
    assert page.locator('.links a[download][href="/country-estimates.csv"]').count() == 1
    for r in rows(context.request.get(base + 'country-estimates.csv')):
        code, year = r['series'], int(r['year'])
        key = urlsplit(r['map']).fragment
        marker = key.removeprefix('rate-').removesuffix(f'-EST-{year}')
        assert marker.split('-')[0] == code and key == f'rate-{marker}-EST-{year}'
        total = float(r['total'])
        assert total == controls[year][marker]
        assert r['group'] not in estimates[key] and r['source_location'] and r['source_url'].startswith('https://')
        if code == 'SI' or year == 1914:
            assert r['unit'] == 'percent' and not r['estimated'] and r['scope'] == 'full estimate'
            estimates[key][r['group']] = float(r['share_percent'])
            estimate_sums[key] += estimates[key][r['group']]
            continue
        value = float(r['estimated'])
        assert value > 0
        printed = year in (1980, 1988, 1989)
        people = printed or code in ('MK', 'XK', 'YU') or year in (1910, 1941)
        assert r['unit'] == ('people' if people else 'thousands of people')
        assert r['scope'] == ('one category' if year in (1980, 1989) else 'full estimate')
        estimate_sums[key] += value
        estimates[key][r['group']] = float(r['share_percent'])
        raw = 100 * value / total
        precision = 1 if printed else 3 if raw < .01 else 2
        if year == 1980:
            assert round(raw, 2) == 23.87 and '23.87%' in r['limits']
        else:
            assert estimates[key][r['group']] == round(raw, precision) > 0
    partial = {('BG', 1989): 847584, ('TR', 1980): 10680000}
    assert estimates['rate-TR-EST-1980'] == {'Kurdish': 23.8}
    assert {k: round(v, 3) for k, v in estimate_sums.items()} == {
        f'rate-{key}-EST-{y}': 100 if key == 'SI' or y == 1914 else partial.get((key, y), n)
        for y, block in controls.items() for key, n in block.items()}
    assert estimates['rate-SI-EST-1880']['Slovene'] == 89.1
    assert estimates['rate-UA-EST-1914']['Remaining population'] == 4.7
    assert estimates['rate-MK-NATIONAL-EST-1900']['Macedonian'] == 58.75
    assert estimates['rate-AT-EST-1910']['German'] == round(6002183 * 100 / 6645253, 2)
    assert [links[k][2] for k in ('country-BG-1946-L', 'country-BG-1975-L', 'country-BG-1992-L',
                                  'country-BG-2011-N')] == [7029349, 8727771, 8487317, 7364570]
    assert estimates['rate-CY-EST-1988'] == {'Greek Cypriot': 80.1, 'Turkish Cypriot': 18.6, 'Other groups': 1.3}
    assert estimates['rate-BG-EST-1989'] == {'Turkish': 9.5}
    assert estimates['rate-YU-EST-2000'] == {
        'Serbian': 77.24, 'Roma': 12.47, 'Unknown': 5.82, 'Muslim Slavs': 3.76, 'Albanian': 0.7}
    assert estimates['rate-XK-EST-1991'] == {
        'Albanian': 81.59, 'Serbian': 9.93, 'Muslim (nationality)': 3.38, 'Roma': 2.34,
        'Other': 1.12, 'Montenegrin': 1.04, 'Croatian': 0.41, 'Yugoslav': 0.18,
        'Hungarian': 0.007, 'Slovak': 0.001, 'Romanian': 0.001}
    rate_links, rate_dates = {}, defaultdict(list)
    speakers = {
        'rate-AD-USE-1986': {'Spanish': 60, 'French': 6},
        'rate-MC-1988': {'French': 58, 'Ligurian': 17, 'Provençal': 15},
        'rate-SM-USE-1993': {'Sammarinese': 83},
    }
    languages = defaultdict(dict)
    for r in rates:
        year, marker = int(r['year']), r['marker']
        key = f'rate-{marker}-{year}'
        assert urlsplit(r['map']).fragment == key and (key not in rate_links or key in speakers)
        assert marker.split('-')[0] == r['series']
        assert 'interviews' not in r and 'denominator' not in r
        if key in speakers:
            assert 'Languages.kif#L' in r['source_url'] and 'Ethnologue' in r['publisher']
            assert r['answer'] not in languages[key]
            languages[key][r['answer']] = float(r['share_percent'])
            if key in rate_links:
                assert [r['reporting_unit'], r['question'], None, r['source_url']] == rate_links[key][:4]
                continue
        elif marker.endswith('-EST'):
            assert key in estimates and r['answer'] == next(iter(estimates[key]))
            assert float(r['share_percent']) == max(estimates[key].values())
        elif marker == 'IT-USE':
            amounts = {1881: (83508, 28459628), 1894: (98798, 30913663),
                       1901: (58982, 7027524), 1911: (60016, 7572760), 1921: (801923, 38710576)}
            if year == 1948:
                assert float(r['share_percent']) == 5.3 and 'around' in r['limits']
            else:
                n, total = amounts[year]
                assert float(r['share_percent']) == round(100 * n / total, 2)
                assert f'{total:,}' in r['limits']
        elif marker == 'AD-USE':
            assert year == 1975 and r['answer'] == 'Catalan' and float(r['share_percent']) == 55
            assert 'note 207' in r['limits'] and r['source_url'].endswith('#page=101')
        elif marker == 'SM-PRI':
            assert year == 2002 and float(r['share_percent']) == 2 and '2001–02' in r['limits']
        elif marker == 'LT-KLA':
            assert year == 1932 and r['answer'] == 'Lithuanian' and float(r['share_percent']) == 58.5
            assert '81,800' in r['limits'] and r['source_url'].endswith('#page=79')
        elif marker == 'LV-REG':
            assert year == 1943 and r['answer'] == 'Latvian' and float(r['share_percent']) == 80.1
            assert 'Jewish residents excluded' in r['question'] and '1,803,104' in r['limits']
        elif marker == 'MC' and year == 1991:
            assert float(r['share_percent']) == 100 * 27000 / 30000 and 'regular users' in r['question']
            assert 'fieldwork' in r['limits'] and r['source_url'].endswith('#page=38')
        elif marker == 'MC' and year == 2008:
            assert r['question'] == 'French as mother tongue' and float(r['share_percent']) == 57.2
            assert '17,808' in r['limits'] and r['source_url'].endswith('#page=16')
        elif marker == 'MC':
            assert year == 2016 and r['answer'] == 'French speakers'
            assert r['source_url'].endswith('/odsef-lfdm-2022.pdf#page=100')
            assert float(r['share_percent']) == round(100 * 37308 / 38499, 2)
        elif marker == 'ES-NAV':
            assert float(r['share_percent']) == {1884: 28, 1935: 17, 1975: 11}[year]
            assert ('native language' in r['question']) == (year == 1884)
            assert ('60,724' in r['limits']) == (year == 1935)
            assert ('53,340' in r['limits']) == (year == 1975)
        elif marker == 'PT-MIR':
            assert year == 1890 and float(r['share_percent']) == round(100 * 8635 / (8635 + 385 + 800))
            assert '8,635' in r['limits'] and r['source_url'].endswith('#page=81')
        elif marker == 'NL-FRY':
            assert year == 1890 and float(r['share_percent']) == round(100 * 100000 / 336000)
            assert 'living outside' in r['question'] and 'cannot tell us' in r['limits']
        elif marker.startswith('IE-'):
            assert year == 1956 and float(r['share_percent']) == {'IE-BAL': 11, 'IE-BEL': 19, 'IE-CAS': 58}[marker]
            assert r['question'].startswith('Households') == (marker != 'IE-CAS')
            assert 'Inspectors' in r['limits'] and r['source_url'].endswith('#page=30')
        elif marker == 'AL-LIN':
            assert year == 1897 and r['answer'] == 'Classified as Albanian'
            assert '1894–1897' in r['question'] and float(r['share_percent']) == 50
            assert r['source_url'].endswith('Albania.pdf#page=219')
        elif marker == 'LU-DON':
            assert year in (1880, 1980) and r['answer'] == 'Local bilingual Walloons'
            assert r['source_url'].endswith('/S44.pdf#page=10')
            assert 'reconstructed' in r['limits'] and '3 of 182' in r['limits']
        elif marker == 'XK-PZR':
            assert year == 1887 and r['answer'] == 'Aromanian houses'
            assert r['source_url'].endswith('0x003bbdc1.pdf#page=85')
            assert '200 Aromanian and 800 Serbian-speaking' in r['limits']
        elif marker == 'DK-AAB':
            assert year == 1925 and r['answer'] == 'German-speaking families'
            assert r['source_url'].endswith('943061.pdf#page=158')
        elif marker == 'FR-FIN':
            assert year == 1890 and r['answer'] == 'Requested an interpreter'
            assert r['source_url'].endswith('2021_12.pdf#page=6')
        elif marker == 'PL-RUM':
            assert year == 1988 and r['answer'] == 'Kashubian' and float(r['share_percent']) == 54.9
            assert '1987–88' in r['limits'] and r['source_url'].endswith('#page=70')
        elif marker == 'PT-POR-EDU':
            assert year == 1955 and r['answer'] == 'Portuguese'
            assert r['source_url'].endswith('12240/datei/#page=160')
        else:
            assert r['series'] == 'FR' and r['answer'] == 'Can speak French' and r['source_url'].endswith('#page=12')
        rate_dates[r['series'], year // 20 * 20].append(year)
        rate_links[key] = [r['reporting_unit'], r['question'], None, r['source_url'], float(r['share_percent'])]
    assert page.locator('td.poll:has(a[href="/#rate-AD-USE-1975"]) summary:has-text("Language estimate")').count() == 1
    assert languages == speakers
    assert len(rate_links) == 41 + len(estimates) and estimates.keys() <= rate_links.keys()
    assert rate_links['rate-DK-AAB-1925'][-1] == 20
    assert page.locator('summary:has-text("Estimates only")').count() == 6
    assert page.locator('td.poll:has(a[href="/#rate-AL-LIN-1897"]) summary:has-text("Lin only")').count() == 1
    assert [rate_links[f'rate-LU-DON-{year}'][-1] for year in (1880, 1980)] == [62.2, 1.6]
    assert rate_links['rate-XK-PZR-1887'][-1] == 20
    assert rate_links['rate-FR-FIN-1890'][-1] == 57 and rate_links['rate-PT-POR-EDU-1955'][-1] == 75
    for key in ('rate-FR-FIN-1890', 'rate-PT-POR-EDU-1955', 'rate-XK-PZR-1887', 'rate-LU-DON-1880'):
        assert page.locator(f'td.poll:has(a[href="/#{key}"]) summary:has-text("Partial")').count() == 1
    assert page.locator('td.poll:has(a[href="/#rate-DK-AAB-1925"]) summary:has-text("Partial")').count() == 1
    for marker, values in [('FR-BR', [50.2, 57.4, 65.2]), ('FR-HR', [54.6, 61, 68.2]),
                           ('FR-MOS', [64.7, 74.4, 80.8])]:
        assert [rate_links[f'rate-{marker}-{t}'][-1] for t in (1931, 1936, 1946)] == values
    assert page.locator('td.poll:has(a[href="/#rate-FR-BR-1946"]) summary:has-text("Partial")').count() == 1
    assert sum(survey_links[f'survey-{k}-1962'][0][2] for k in ('BE', 'DE', 'FR', 'LU', 'NL')) == 4774
    assert survey_links['survey-DE-1962'][1] == {
        'English': 16.8, 'French': 10.7, 'Italian': 2.8, 'Dutch': 2.2, 'Other': 6,
        'No foreign language': 71.8, 'No answer': 1.7}
    assert survey_links['survey-BE-1970'][1] == {'Flemish': 56.5, 'French': 43.5}
    assert survey_links['survey-BE-1973'][1]['Both'] == 0.2
    assert survey_links['survey-LU-1973'][1]['Luxembourgish'] == 96.4
    assert survey_links['survey-IE-1973'][1]['Irish'] == 4.3
    assert survey_dates['NL', 1920] == {1935} and ('NL', 1920) not in counts
    assert page.locator('td.poll:has(a[href="/#survey-NL-ZVL-1935"]) summary:has-text("Profiles only")').count() == 1
    assert page.locator('a[download][href="/zeeland-1933-35.csv"]').count() == 1
    sites = rows(context.request.get(base + 'zeeland-1933-35.csv'))
    assert len({r['atlas_id'] for r in sites}) == len({r['source_url'] for r in sites}) == len(sites) == 30
    columns = ('local_dialect', 'specific_setting', 'dutch_or_standard', 'mixed', 'unclear')
    assert all(sum(int(r[k]) for k in columns) == int(r['profiles']) for r in sites)
    assert [sum(int(r[k]) for r in sites) for k in columns] == [75, 10, 7, 1, 7]
    assert survey_links['survey-NL-ZVL-1935'][0][2] == sum(int(r['profiles']) for r in sites) == 100
    assert survey_links['survey-NL-ZVL-1935'][1] == {
        'Usual local dialect': 75, 'Dialect in a specific setting': 10, 'Dutch or standard speech': 7,
        'Mixed dialect and Dutch': 1, 'Usual speech unclear': 7}
    assert survey_links['survey-NL-1955'][0][2] == 1064
    assert survey_links['survey-NL-1955'][1] == {'Town Frisian': 83, 'Frisian': 33, 'Dutch': 12}
    assert survey_links['survey-NL-1967'][0][2] == 800
    assert survey_links['survey-NL-1967'][1] == {'Frisian': 71, 'Dutch only': 13, 'Regional language': 16}
    assert survey_dates['NL', 1960] == {1962, 1967}
    assert page.locator('td.poll:has(a[href="/#survey-NL-1955"]) summary:has-text("Franeker pupils")').count() == 1
    assert page.locator('td:has(a[href="/#survey-NL-1967"]) summary:has-text("School counts")').count() == 1
    assert survey_dates['PL', 1960] == {1977} and ('PL', 1960) not in counts
    assert survey_links['survey-PL-MIE-1977'][0][2] == 38
    assert survey_links['survey-PL-MIE-1977'][1] == {
        'Spoke Kashubian at home': 89.5, 'Did not speak it at home': 10.5}
    assert page.locator('td.poll:has(a[href="/#survey-PL-MIE-1977"]) summary:has-text("Class + estimate")').count() == 1
    assert survey_dates['PL', 1980] == {1995} and ('PL', 1980) not in counts
    assert survey_links['survey-PL-1995'][0][2] == 1598
    assert survey_links['survey-PL-1995'][1] == {
        'Polish': 99.2, 'Other': .5, 'Belarusian': .1, 'Ukrainian': .1, 'Russian': .1}
    assert survey_links['survey-AZ-2023'][0][2] == 1012
    assert survey_links['survey-AZ-2023'][1] == {'Azerbaijani': 98.66, 'Other recorded answers': 1.34}
    assert survey_links['survey-NO-2021'][0][2] == 5382
    assert survey_links['survey-NO-2021'][1] == {'Always': 59, 'Almost always': 22, 'Sometimes': 16, 'Never': 3}
    assert page.locator('td.poll:has(a[href="/#survey-NO-2021"]) summary:has-text("Grade 5 only")').count() == 1
    assert survey_links['survey-SM-2023'][0][2:] == [384, 'https://doi.org/10.1449/120423']
    assert survey_links['survey-SM-2023'][1] == {'Italian': 95.6, 'Remaining pupils': 4.4}
    assert ('SM', 2020) not in counts and survey_dates['SM', 2020] == {2023}
    assert page.locator('td.poll:has(a[href="/#survey-SM-2023"]) summary:has-text("Grades 2–4 only")').count() == 1
    assert survey_links['survey-BA-2023'][0][2] == 3000
    assert survey_links['survey-BA-2023'][1] == {
        'Bosniak': 57, 'Croatian': 12, 'Serbian': 28, 'Other or undeclared': 3}
    assert survey_links['survey-CH-2024'][0][2] == 14528
    assert survey_links['survey-CH-2024'][1]['German'] == 71.9
    assert survey_links['survey-CH-2024'][1]['Swiss German'] == 63.1
    assert survey_dates['BY', 2020] == {2020, 2023, 2024} and ('BY', 2020) not in counts
    assert all('urban survey' in survey_links[f'survey-BY-{t}'][0][1] for t in survey_dates['BY', 2020])
    assert survey_links['survey-BY-2020'][1] == {'Russian': 47, 'Belarusian and Russian': 41, 'Belarusian': 12}
    assert survey_links['survey-BY-2023'][1] == {
        'Russian': 73, 'Belarusian': 56, 'Ukrainian': 1, 'Polish': 1, 'English': None}
    assert survey_links['survey-BY-2024'][1] == {
        'Russian': 71, 'Belarusian': 63, 'Ukrainian': 2, 'Polish': 2, 'English': None}
    assert page.locator('td.poll:has(a[href="/#survey-BY-2024"]) summary:has-text("Urban only")').count() == 1
    assert survey_dates['TR', 1980] == {1993}
    assert survey_dates['TR', 2000] == {2003, 2005, 2016}
    assert survey_dates['TR', 2020] == {2020}
    assert survey_links['survey-TR-1993'][1] == {'Turkish': 82.7, 'Kurdish': 13, 'Arabic': 1.7, 'Other': 2.6}
    assert survey_links['survey-TR-2020'][1] == {'Turkish': 86, 'Kurdish': 10, 'Arabic': None, 'Other': None}
    assert survey_dates['UA', 2000] == {2000, 2002, 2004, 2006, 2008, 2010, 2012, 2013, 2015, 2017}
    assert all(survey_links[k][0][1] == 'Usual language at home' and
               99.9 <= round(sum(survey_links[k][1].values()), 1) <= 100.1 for k in monitoring)
    assert survey_links['survey-UA-HOME-2006'][1]['Ukrainian and Russian'] == 22.6
    assert survey_dates['UA', 2020] == {2023, 2024}
    assert survey_links['survey-UA-2006'][0][2] == 11216
    assert survey_links['survey-UA-2024'][1] == {
        'Ukrainian': 78.4, 'Russian': 6.4, 'Ukrainian and Russian equally': 13.1, 'Other': 1, 'Not sure': 1.2}
    assert survey_links['survey-IS-2009'][1] == {'Icelandic': 97.1, 'Other': 2.9}
    assert survey_links['survey-DE-1994'][0][2] == 2086 and survey_links['survey-DE-1994'][1]['German'] == 97
    assert survey_links['survey-GB-1995'][0][2] == 1358 and survey_links['survey-GB-1995'][1]['English'] == 97
    assert survey_links['survey-FI-1995'][1]['Swedish'] == 6 and survey_links['survey-SE-1995'][1]['Finnish'] == 2
    assert sum(survey_links['survey-BE-1994'][1].values()) == 101
    assert sum(survey_links['survey-IE-1995'][1].values()) == 98
    assert survey_links['survey-AD-1995'][1]['Catalan'] == 42.7
    assert survey_links['survey-AD-2022'][1]['Portuguese'] == 13.5
    assert survey_links['survey-IE-2005'][1]['Irish'] == 11
    assert survey_links['survey-BE-2005'][1]['Hungarian'] == 0
    assert survey_links['survey-BE-2005'][1]['Dutch'] == 56
    assert survey_links['survey-BE-2005'][1]['Bulgarian'] is None
    assert survey_links['survey-DE-2023'][1]['German'] == 88
    assert survey_links['survey-ES-2012'][1]['Catalan'] == 8
    windows = list(range(1880, 2021, 20))
    assert sorted(by_window) == windows
    assert all(('IE', start) in counts for start in windows)
    assert links['country-IE-1926-L'][1:3] == ['Ability to speak Irish · ages 3+', 2802452]
    assert links['country-IE-2016-L'][2] == 4569261 and links['country-IE-2016-N'][2] == 4689921
    assert by_window[2000]['IE'][2] == 'CTIE2016N'
    assert by_window[1920]['DE'][2] == 'CTDE1925L' and by_window[1940]['PL'][2] == 'CTPL1946N'
    assert by_window[1920]['MD'][2] == 'CTMD1930N'
    german_districts = {'DE-OS': 1456364, 'DE-NSL': 143818, 'DE-GL': 177949, 'DE-GM': 335392,
                        'DE-WP': 176213, 'DE-OP': 89461, 'DE-ALL': 587100, 'DE-SME': 261607,
                        'DE-LAU': 844724, 'DE-MSH': 205806}
    assert sum(german_districts.values()) == 4278434
    for code, total in german_districts.items():
        assert links[f'country-{code}-1933-L'][1:3] == ['Mother tongue · citizens only', total]
    assert links['country-LT-1942-N'][2] == 746434 + 2051406
    assert 'Jewish residents excluded' in links['country-LT-1942-N'][1]
    assert links['country-HU-1880-L'][2] == 5343364
    assert len(towns) == len({row['town'] for row in towns}) == 9
    ids = [key for row in towns for key in row['settlement_rows'].split(' + ')]
    assert len(ids) == len(set(ids)) == 10 and not {'911', '942'}.intersection(ids)
    assert sum(int(r['denominator']) for r in towns) == links['country-RS-VOJ-1880-L'][2] == 145204
    hu_parts = {r['marker']: int(r['denominator']) for r in hungary}
    assert len(hungary) == len(hu_parts) == 7 and hu_parts['HU'] == 2754812
    assert sum(hu_parts.values()) == links['country-HU-1890-L'][2] == 15133494
    for r in [*towns, *hungary]:
        fields = list(r)[list(r).index('denominator') + 1:]
        assert sum(int(r[k]) for k in fields) == int(r['denominator'])
    assert links['country-CY-1946-L'][1:3] == ['Knowledge of English', 450114]
    assert by_window[1940]['CY'][2] == 'CTCY1946L' and all(('CY', t) in counts for t in windows)
    assert links['country-CY-1992-N'][1:3] == ['Ethnic or religious group', 576519]
    assert links['country-CY-2001-N'][2] == 624755 and links['country-CY-2001-L'][2] == 689565
    assert links['country-GB-WLS-1891-L'][1:3] == ['Welsh language · ages 2+', 1685614]
    assert links['country-GB-WLS-1951-L'][1:3] == ['Welsh language · ages 3+', 2472429]
    assert links['country-GB-SCT-1911-L'][2] == 4760904
    assert all(('GB', t) in counts for t in windows)
    assert page.locator('summary:has-text("Nations + schools")').count() == 2
    assert links['country-GB-CAE-EDU-1943-L'][2] == 11718 + 3895
    assert [links[f'country-GB-CGN-EDU-{t}-L'][2] for t in (1928, 1932, 1945, 1949)] == [7611, 6905, 5778, 4770]
    for row in tables:
        if row['marker'].startswith('GB-') and row['marker'].endswith('-EDU'):
            pdf_page = {1928: 173, 1932: 173, 1943: 184, 1945: 177, 1949: 188}[int(row['year'])]
            assert row['source_url'].endswith(f'350910.pdf#page={pdf_page}')
            assert f'p. {pdf_page - 16},' in row['source_location']
    assert [links[f'country-GB-{name}-{year}-N'][2] for name, year in
            [('ENG', 2021), ('WLS', 2021), ('NIR', 2021), ('SCT', 2022)]] == [56490048, 3107494, 1903179, 5439838]
    assert links['country-SI-1900-U'][2] == 504332
    assert links['country-SI-1910-U'][2] == 520327 and links['country-AT-1910-U'][2] == 7146662
    assert by_window[1900]['SI'][2] == 'CTSI1910U'
    assert len({(r['year'], r['land'], r['district']) for r in districts}) == len(districts) == 204
    assert page.locator('a[href="/austrian-districts.csv"]').count() == 1
    assert page.locator('a[href="/ober-ost-districts.csv"]').count() == 1
    assert len({r['district'] for r in ober_ost}) == len(ober_ost) == 16
    by_district = defaultdict(Counter)
    for r in ober_ost:
        counts_by_group = {k: int(r[k]) for k in list(r)[5:] if int(r[k])}
        assert r['year'] == '1916' and min(counts_by_group.values()) > 0
        assert sum(counts_by_group.values()) == int(r['denominator'])
        by_district[r['marker']].update(counts_by_group)
    school = {(r['series'], int(r['year']) // 20 * 20) for r in tables if r['marker'].endswith('-EDU')}
    school -= {(r['series'], int(r['year']) // 20 * 20) for r in tables if not r['marker'].endswith('-EDU')}
    assert school == {('MK', 1880), ('IS', 1980), ('IS', 2000), ('IS', 2020), ('NO', 1980), ('NO', 2000), ('MD', 1900),
                      ('AM', 1900), ('TR', 1900), ('NL', 1900), ('SE', 1960), ('SE', 1980),
                      ('GR', 1880), ('GR', 1960), ('PT', 1960), ('ES', 1900), ('ES', 1940),
                      ('DK', 1960), ('LU', 1960), ('BE', 1960), ('NL', 1960), ('DE', 1960)}
    salonica = {1897: 202, 1901: 187, 1903: 162, 1904: 160, 1905: 152, 1906: 160, 1907: 162}
    assert dates['GR', 1880] == {1897} and counts['GR', 1880] == 1
    assert dates['GR', 1900] == salonica.keys() - {1897} and counts['GR', 1900] == 7
    assert page.locator('td:has(a[href="/#country-GR-TH-EDU-1897-L"]) summary:has-text("Schools only")').count() == 1
    assert page.locator('td:has(a[href="/#country-GR-TH-EDU-1907-L"]) summary:has-text("Partial")').count() == 1
    assert dates['ES', 1900] == {1908} and counts['ES', 1900] == 1
    malaga_link = 'country-ES-MAL-EDU-1908-L'
    assert links[malaga_link][2] == 42 and links[malaga_link][3].endswith('/1-845x472.jpg.webp')
    assert page.locator(f'td:has(a[href="/#{malaga_link}"]) summary:has-text("Schools only")').count() == 1
    seville = {1928: (57, 24), 1955: (32, 2), 1958: (120, 15), 1971: (322, 31)}
    assert dates['ES', 1940] == {1955, 1958} and counts['ES', 1940] == 2
    assert dates['ES', 1960] == {1967, 1971, 1975}
    assert page.locator('td:has(a[href="/#country-ES-SEV-EDU-1958-L"]) summary:has-text("Schools only")').count() == 1
    for code in ('GR', 'PT'):
        assert dates[code, 1960] == {1967} and counts[code, 1960] == 2
    german_schools = {
        'GR-ATH-EDU': (684, 125), 'GR-TH-EDU': (318, 15),
        'PT-LIS-EDU': (626, 202), 'PT-POR-EDU': (309, 26),
    }
    for marker, (total, _) in german_schools.items():
        key = f'country-{marker}-1967-L'
        page_no = 4 if marker.startswith('GR-') else 7
        assert links[key][2] == total and links[key][3].endswith(f'0502121.pdf#page={page_no}')
        assert page.locator(f'td:has(a[href="/#{key}"]) summary:has-text("School counts")').count() == 1
    assert dates['NL', 1900] == {1918} and counts['NL', 1900] == 1
    assert page.locator('td:has(a[href="/#country-NL-SPK-EDU-1918-N"]) summary:has-text("Schools only")').count() == 1
    assert dates['SE', 1940] == {1945} and dates['SE', 1960] == {1967, 1978, 1979}
    assert dates['SE', 1980] == {1980, 1981, 1982}
    assert [links[f'country-SE-EDU-{t}-U'][2] for t in range(1978, 1983)] == [81214, 85449, 86596, 87002, 86718]
    assert dates['AM', 1900] == {1908, 1914} and all(('AM', t) in counts for t in windows)
    assert dates['TR', 1880] == {1884, 1897, 1898}
    assert dates['TR', 1900] == {1900, 1908, 1909, 1910, 1911, 1912, 1914}
    assert dates['MD', 1900] == {1918, 1919} and counts['MD', 1900] == 3
    mixed = school & (survey_dates.keys() | rate_dates.keys())
    assert page.locator('summary:has-text("Schools only")').count() == len(school - mixed)
    assert page.locator('summary:has-text("School counts")').count() == len(mixed)
    assert dates['NO', 1980] | dates['NO', 2000] == set(range(1992, 2002))
    recruits = {('VA', t) for t in (1980, 2000, 2020)}
    assert {key for key in counts if key[0] == 'VA'} == recruits
    assert dates['VA', 1980] == {1996} and dates['VA', 2000] == {2007, 2016, 2019}
    assert dates['VA', 2020] == set(range(2020, 2025))
    assert page.locator('summary:has-text("Recruits only")').count() == len(recruits)
    partial = {(r['series'], int(r['year']) // 20 * 20) for r in tables + rates + surveys
               if r['marker'] != r['series'] and r['series'] != 'GB'
               and not r['marker'].endswith('-EST') and r['marker'] not in ('PL-MIE', 'AL-LIN', 'NL-ZVL', 'SM-EAST', 'SM-PRI', 'SM-USE', 'AD-USE', 'YU-REF', 'UA-HOME')} - school - recruits
    partial.remove(('MK', 1900))
    assert page.locator('td:has(a[href="/#rate-MK-NATIONAL-EST-1900"]) summary:has-text("National + local")').count() == 1
    assert page.locator('summary:has-text("Partial")').count() == len(partial)
    assert {('SE', 1940), ('BA', 1880), ('LU', 1940)} <= partial
    assert counts['LU', 1940] == 1 and dates['LU', 1940] == {1941}
    dudelange = links['country-LU-DUD-1941-N']
    assert dudelange[2] == 1945 and dudelange[3].endswith('Blasen_Scuto.pdf#page=4')
    assert page.locator('td:has(a[href="/#country-LU-DUD-1941-N"]) summary:has-text("Partial")').count() == 1
    assert counts['BA', 1880] == 1 and dates['BA', 1880] == {1895}
    assert links['country-BA-JC-1895-N'][2] == 8213
    assert page.locator('td:has(a[href="/#country-BA-JC-1895-N"]) summary:has-text("Partial")').count() == 1
    assert {(k, 1900) for k in ('AZ', 'BY', 'EE', 'LT', 'LV', 'PL')} | {('NO', 1940), ('NO', 1960)} <= partial
    assert {('DE', 1880), ('DE', 1940)} <= partial
    assert {('DK', 1880), ('DK', 1900), ('TR', 1880), ('FR', 1960)} <= partial
    assert {('AL', 1900), ('FR', 1900), ('FR', 1920), ('RU', 1900), ('KZ', 1900)} <= partial
    assert dates['DK', 1900] == {1905, 1910}
    assert dates['DK', 1880] == {1890}
    assert [links[f'country-MT-{t}-L'][2] for t in (1891, 1911, 1921, 1931)] == [
        165037, 211564, 212258, 241621]
    assert dates['DE', 1940] == {1946, 1950} and counts['DE', 1940] == 3
    assert links['country-MT-1901-L'][1:3] == ['Spoken English and Italian · ages 5+', 158767]
    assert links['country-MT-1995-L'][1:3] == ['Conversational Maltese · ages 10+', 324386]
    assert ('GE', 1900) in partial and all(('GE', t) in counts for t in windows)
    assert {t for code, t in partial if code == 'ES'} == {1880, 1920, 1960, 1980, 2000, 2020}
    assert dates['ES', 1920] == {1920, 1928} and links['country-ES-BIL-1920-L'][2] == 103886
    assert dates['ES', 1980] == {1981, 1986, 1991, 1996} and dates['ES', 2000] == {2001}
    assert dates['FI', 1980] == set(range(1980, 2000)) and counts['FI', 1980] == 20
    assert [links[f'country-FI-{t}-L'][2] for t in (1980, 1985, 1989, 1990)] == [
        4787778, 4910664, 4974383, 4998478]
    for code in ('FI', 'HR', 'GB', 'ME'):
        assert {year // 10 for (k, _), years in dates.items() if k == code for year in years} == set(range(188, 203))
    # Slovenia has survey evidence only in the two latest decades.
    assert {year // 10 for (k, _), years in dates.items() if k == 'SI' for year in years} == set(range(188, 201))
    assert {201, 202} <= {year // 10 for (k, _), years in survey_dates.items() if k == 'SI' for year in years}
    assert [links[f'country-ES-CAT-{t}-L'][2] for t in (1981, 1986, 1991, 1996, 2001)] == [
        5782455, 5856435, 5949177, 5984334, 6176751]
    assert [links[f'country-{k}-1913-N'][2] for k in ('AZ-BAK', 'EE-TAL', 'LV-RIG')] == [214679, 116132, 507635]
    assert links['country-NO-NOR-1950-U'][2] == 347427
    assert links['country-NO-NOR-1970-L'][2] == links['country-NO-NOR-1970-N'][2] == 113874
    assert by_window[1960]['NO-NOR'][2] == 'CTNO-NOR1970N'
    assert dates['AT', 1920] == {1920, 1923, 1934, 1939} and dates['AT', 1940] == {1949, 1951}
    assert counts['AT', 1920] == 6 and counts['AT', 1940] == 3
    assert links['country-AT-KTN-1951-U'][2] == 474764 and links['country-AT-BGL-1951-U'][2] == 276136
    assert links['country-ME-KOT-1900-U'][2] == 33689 and links['country-ME-KOT-1910-U'][2] == 36014
    assert links['country-ME-KOT-1890-U'][2] == 16657
    assert links['country-IT-TRS-1890-U'][2] == 135415 and links['country-IT-TRS-1900-U'][2] == 151010
    assert links['country-AT-KTN-1900-U'][2] == 360800
    assert links['country-AT-KTN-EDU-1949-L'][2] == 12868
    assert page.locator('a[href="/austria-1890.csv"]').count() == 1
    assert len(lands) == len({row['crown_lands'] for row in lands}) == 14
    crown_groups = defaultdict(Counter)
    for row in lands:
        counts_by_language = {k: int(row[k]) for k in list(row)[3:] if int(row[k])}
        assert sum(counts_by_language.values()) == int(row['denominator'])
        crown_groups[row['marker']].update(counts_by_language)
    assert [sum(c.values()) for c in (crown_groups['AT'], crown_groups['CZ'], crown_groups['SI'])] == [
        5920772, 8654903, 495654]
    assert sum(sum(c.values()) for c in crown_groups.values()) == 23473056
    assert {('XK', 1900), ('IT', 1940)} <= partial
    assert dates['MK', 1880] == {1885} and all(('MK', t) in counts for t in windows)
    assert links['country-MK-BIT-EDU-1885-N'][2] == 42
    assert page.locator('td:has(a[href="/#country-MK-BIT-EDU-1885-N"]) summary:has-text("School counts")').count() == 1
    assert dates['MK', 1900] == dates['XK', 1900] == {1916} and dates['IT', 1940] == {1943, 1953}
    assert len(balkans) == len({row['district'] for row in balkans}) == 6
    balkan_totals = defaultdict(Counter)
    for row in balkans:
        groups = {k: int(row[k]) for k in list(row)[3:] if int(row[k])}
        assert min(groups.values()) > 0 and sum(groups.values()) == int(row['denominator'])
        for label, n in groups.items():
            balkan_totals[row['marker']]['Albanian' if label.endswith(' Albanian') else label] += n
    assert balkan_totals['MK-KP'] == {'Bulgarian': 53686, 'Turkish': 6701, 'Roma': 759}
    assert balkan_totals['XK-PRI'] == {'Albanian': 133006, 'Serbian': 50951, 'Jewish': 328, 'Roma': 2081}
    assert links['country-IT-TRS-1910-U'][2] == 190913 and links['country-IT-TRS-1921-L'][2] == 238655
    assert links['country-IT-BOL-1943-L'][2] == 291698 and links['country-IT-BOL-1953-L'][2] == 341521
    assert links['country-IT-BOL-1961-U'][2] == 373863 and links['country-IT-BOL-2024-L'][2] == 450373
    district_totals = defaultdict(Counter)
    for r in districts:
        counts_by_language = {k: int(r[k]) for k in list(r)[6:] if r[k]}
        assert min(counts_by_language.values()) >= 0 and sum(counts_by_language.values()) == int(r['denominator'])
        district_totals[int(r['year']), r['marker']].update(counts_by_language)
    assert len(district_totals) == 12
    for (t, marker), values in district_totals.items():
        assert links[f'country-{marker}-{t}-U'][2] == sum(values.values())
    assert all((code, t) in counts for code in ('RO', 'ME') for t in windows)
    partitions = [
        ('HU', 1890, 'L', 15133494, hu_parts),
        ('DE-SH', 1890, 'L', 1219523, {'DE-SH': 1104048, 'DK-NS': 115475}),
        ('AT', 1880, 'U', 21794231, {'AT': 6437855, 'CZ': 8218745, 'SI': 477607, 'IT-TRS': 120515, 'ME-KOT': 32595,
                                     'PL-GAL': 2595978, 'UA-GAL': 3342483, 'RO-BUK': 244440, 'UA-BUK': 324013}),
        ('RU', 1897, 'L', 125640021, {'RU': 70034811, 'PL': 9402253, 'MD': 1935412, 'UA': 23430407,
                                     'LT': 3135771, 'BY': 6425417, 'EE': 958351, 'LV': 1929387,
                                     'GE': 2109273, 'AM': 829556, 'AZ': 1705131, 'KZ': 3453598, 'TR-KAR': 290654}),
    ]
    assert links['country-RO-1930-N'][:3] == ['Romania · present territory', 'Ethnic affiliation', 14280729]
    transylvania = {'RO-LB': 1168544, 'RO-TM': 1310962, 'RO-TR': 2634618}
    assert dates['RO', 1920] == {1920, 1930} and dates['RO', 1980] == {1989, 1992}
    assert {('RO', 1920), ('RO', 1980)} <= partial
    for code, n in transylvania.items():
        assert links[f'country-{code}-1920-N'][1:3] == ['Nationality by origin', n]
    for basis, question in [('N', 'Ethnic affiliation'), ('L', 'Mother tongue')]:
        assert links[f'country-MD-1930-{basis}'][:3] == ['Bessarabia · Kingdom of Romania', question, 2864402]
    provinces = {'RS': 4133478, 'ME': 199227, 'BA': 1890440, 'YU-DAL': 620432,
                 'HR': 2739888, 'SI': 1054919, 'YU-BBB': 1346527}
    assert sum(provinces.values()) == links['country-YU-1921-L'][2] == 11984911
    for code, total in provinces.items():
        assert links[f'country-{code}-1921-L'][1:3] == ['Mother tongue', total]
    assert dates['XK', 1920] == dates['MK', 1920] == {1921, 1931}
    assert page.locator('a[href="/southern-serbia-1921.csv"]').count() == 1
    assert len(south) == len({row['district'] for row in south}) == 16
    southern = defaultdict(Counter)
    for row in south:
        groups = {k: int(row[k]) for k in list(row)[3:] if int(row[k])}
        assert sum(groups.values()) == int(row['denominator'])
        southern[row['marker']].update(groups)
    assert sum(sum(c.values()) for c in southern.values()) == 1476747
    split = dict(provinces, RS=2848227, MK=856968, XK=428283)
    assert sum(split.values()) == sum(provinces.values())
    for marker in ('XK', 'MK'):
        assert sum(southern[marker].values()) == links[f'country-{marker}-1921-L'][2] == split[marker]
    assert links['country-AL-1923-N'][2] == 803959 and links['country-AL-1945-N'][2] == 1122044
    assert links['country-IT-VG-1936-U'][2] == 1001719
    assert {year // 10 for (k, _), years in dates.items() if k == 'IT' for year in years} == set(range(188, 203))
    assert {year for (k, _), years in dates.items() if k == 'IS' for year in years if year >= 2013} == set(range(2013, 2025))
    yugoslav = {'BA': 2323555, 'ME': 360044, 'HR': 3443144, 'MK': 949958,
                'SI': 1144298, 'RS': 5160975, 'XK': 552064}
    assert sum(yugoslav.values()) == links['country-YU-1931-L'][2] == 13934038
    for code, total in yugoslav.items():
        assert links[f'country-{code}-1931-L'][2] == total
    federal = {1948: (15772098, 20), 1953: (16936573, 7), 1961: (18549133, 11),
               1971: (20522602, 11), 1981: (22424687, 11)}
    for t, (total, _) in federal.items():
        assert links[f'country-YU-{t}-N'][2] == total == sum(links[f'country-{k}-{t}-N'][2] for k in yugoslav)
    assert {start for code, start in counts if code == 'YU'} == {1920, 1940, 1960, 1980}
    for code in ('BA', 'ME', 'RS'):
        assert dates[code, 1980] == {1981, 1991}
    assert dates['YU', 1980] == {1981, 1996} and rate_dates['YU', 2000] == [2000]
    assert links['country-YU-REF-1996-N'][2] == 537937 + 28338 == 566275
    assert page.locator('td:has(a[href="/#country-YU-REF-1996-N"]) summary:has-text("Census + refugees")').count() == 1
    assert page.locator('td:has(a[href="/#rate-YU-EST-2000"]) summary:has-text("Displaced only")').count() == 1
    assert counts['BA', 1980] == 3 and ('RS', 1980) in partial
    assert links['country-BA-1991-N'][1:3] == ['Ethnic affiliation', 4377033]
    assert links['country-BA-1991-L'][1:3] == ['Mother tongue', 4377033]
    assert links['country-ME-1991-N'][2] == 615035
    assert links['country-RS-ENUM-1991-N'][2] == 9778991 - estimate_sums['rate-XK-EST-1991'] - 49238 - 38943
    assert dates['XK', 1980] == {1981} and rate_dates['XK', 1980] == [1991]
    assert ('AD', 1960) not in counts and rate_dates['AD', 1960] == [1975]
    assert len(index) == len({(r['series'], r['start']) for r in index}) == len(set(r['series'] for r in index))*8
    for row in index:
        key = row['series'], int(row['start'])
        assert key[1] in windows and int(row['end_exclusive']) == key[1] + 20
        assert int(row['records']) == counts[key] and list(map(int, row['dates'].split())) == sorted(dates[key])
        expected = sorted(survey_dates.get(key, ()))
        n = sum(len(dates) for (k,t),dates in survey_markers.items() if (k.split('-')[0],t) == key)
        assert int(row['survey_records']) == n and list(map(int, row['survey_dates'].split())) == expected
        years = rate_dates.get(key, [])
        assert int(row['rate_records']) == len(years) and list(map(int, row['rate_dates'].split())) == sorted(set(years))
    combined = counts.keys() | survey_dates.keys() | rate_dates.keys()
    # One survey can have many answer rows. Count its unique map link once.
    by_decade = defaultdict(dict)
    for data, field in [(tables, 'dates'), (surveys, 'survey_dates'), (rates, 'rate_dates')]:
        for r in data:
            year = int(r['year'])
            by_decade[r['series'], year // 10 * 10, field][r['map']] = year
    all_decades = {(r['series'], int(r['start'])) for r in decades}
    assert len(decades) == len(all_decades) == 780
    assert all_decades == {(r['series'], d) for r in index for d in range(1880, 2021, 10)}
    for row in decades:
        start = int(row['start'])
        assert int(row['end_exclusive']) == start + 10
        for field in ('dates', 'survey_dates', 'rate_dates'):
            observations = by_decade[row['series'], start, field]
            assert int(row[field.replace('dates', 'records')]) == len(observations)
            assert list(map(int, row[field].split())) == sorted(set(observations.values()))
    assert sum(bool(row['dates']) for row in decades) == 512
    model_decades = {(k[:2], y // 10 * 10) for y, block in controls.items() for k in block}
    assert len(model_decades) == 46
    italy = [r for r in decades if r['series'] == 'IT']
    assert len(italy) == 15 and all(r['survey_dates'] or r['rate_dates'] for r in italy)
    assert page.locator('summary:has-text("National %")').count() == 8
    assert {r['marker'] for r in tables if r['series'] == 'IT'} == {'IT-TRS', 'IT-VG', 'IT-BOL'}
    assert sum(bool(row['dates'] or row['survey_dates'] or row['rate_dates']) for row in decades) == 662
    assert all(row['dates'] or row['survey_dates'] or row['rate_dates']
               for row in decades if int(row['start']) in (1990, 2000))
    assert rate_dates['SM', 1980] == [1993] and rate_dates['AD', 1980] == [1986]
    assert rate_dates['MC', 1980] == [1988, 1991]
    assert '662 of 780' in page.inner_text('.intro') and '387 of 416' in page.inner_text('.intro')
    assert all(r['dates'] for r in decades if r['series'] in ('RS', 'RO', 'CZ', 'SK'))
    for code in ('DE', 'LV', 'MK'):
        assert all(r['dates'] or r['survey_dates'] or r['rate_dates'] for r in decades if r['series'] == code)
    assert [links['country-' + code][2] for code in (
        'CZ-BOH-1900-U', 'CZ-BOR-1945-N', 'SK-1900-L', 'SK-WAR-1940-N',
        'SK-S-1941-L', 'UA-ZAK-1941-L')] == [6271012, 3649137, 2792569, 2591368, 857347, 854772]
    assert {t for code, t in combined if code == 'MC'} == {1940, 1960, 1980, 2000}
    new_rate_windows = {(key[:2], y // 20 * 20) for y, block in controls.items() for key in block}
    assert len(combined) == 387 and rate_dates.keys() - counts.keys() == (new_rate_windows - counts.keys()) | {
        ('ES', 1880), ('PT', 1880), ('NL', 1880),
        ('MC', 1980), ('MC', 2000), ('AL', 1880),
        ('FR', 1880), ('FR', 1940), ('DK', 1920), ('PT', 1940), ('XK', 1880), ('LU', 1880), ('LU', 1980), ('PL', 1980), ('SM', 2000),
        ('AD', 1960), ('AD', 1980), ('SM', 1980)}
    assert set(rate_dates) & set(survey_dates) == {('LU', 1980), ('PL', 1980), ('SM', 2000), ('AD', 1980)} | (new_rate_windows & survey_dates.keys())
    assert all((code, t) in combined for code in ('AL', 'BA', 'PL', 'DK', 'GR', 'FR', 'XK', 'ES', 'NL') for t in windows)
    assert [links[k][2] for k in ('country-EE-1881-U', 'country-EE-1941-N', 'country-LV-RIG-1881-U',
                                  'country-GR-DOD-1947-L')] == [881455, 999884 + 17927, 169320, 115343]
    assert sorted(page.locator('tbody a').evaluate_all('a=>a.map(x=>x.hash.slice(1))')) == sorted(links | survey_links | rate_links)
    assert page.locator('tbody details').count() == len(combined)
    assert page.locator('td.poll').count() == len(combined)-len(counts)
    assert page.locator('tfoot td').all_inner_texts() == [
        f'{sum(t == y for _, t in counts)} / {sum(t == y for _, t in combined)}' for y in windows]
    page.fill('#search', 'United Kingdom')
    assert page.locator('tbody tr:visible td details').count() == 8
    assert 'Wales' in page.locator('a[href="/#country-GB-WLS-1911-L"]').text_content()
    assert 'Scotland' in page.locator('a[href="/#country-GB-SCT-1911-L"]').text_content()
    page.fill('#search', 'Bulgaria')
    assert page.locator('tbody tr:visible').count() == 1
    page.check('#gaps')
    assert not page.locator('tbody tr:visible').count()
    page.uncheck('#gaps')
    page.locator('tbody tr:visible summary').first.click()
    page.locator('a[href="/#country-BG-1887-L"]').click()
    page.wait_for_function('document.getElementById("loading")?.hidden && !drawId && !dirty')
    ev = page.evaluate
    assert ev("""countryView()&&!grouped&&year===1887&&selected.region==='BG'&&basis==='lang'&&
        choose(selected,year)[3]===3154375&&$('source').textContent.includes('Table 23')""")
    # Exercise the actual URL handler for every question, including two
    # questions for the same country and year. Compare to the published CSV.
    for i in range(0, len(links), 25):
        failures = ev("""batch=>{
          const bad=[];
          for(const [hash,expected] of batch){
            openFeatured(hash);
            const r=choose(selected,year);
            if(!r||!mapped.some(a=>a.r===r&&a.p===selected)||grouped||
                hash!=='country-'+selected.region+'-'+r[0]+'-'+r[1]||
                (selected.region.endsWith('-UNI')&&!$('detail').textContent.includes('Enrolled students'))||
                (selected.region.endsWith('-EDU')&&(!regionLabel(selected).toLowerCase().includes('school')||
                  !$('detail').textContent.includes('Enrolled children')))||
                JSON.stringify([db.ext[r[2]][1],question(r),r[3],source(r)[1]])!==JSON.stringify(expected)||
                responseTotal(r[4])!==r[3]||pairs(r[4]).some(([k,n])=>!labels[k]||n<=0)||
                new Set(pairs(r[4]).map(([k])=>k)).size!==pairs(r[4]).length)
              bad.push([hash,r?.[2],r&&pairs(r[4]).filter(([k,n])=>!labels[k]||n<=0)]);
          }
          return bad
        }""", list(links.items())[i:i+25])
        assert not failures, failures
    print(len(links), 'census and register questions match the public source index and balance')
    assert ev('currentRegions().flatMap(p=>p[5]).length') == len(links)
    ev("openFeatured('country-GB-ENG-2021-N')")
    assert ev("""selected.region==='GB-ENG'&&$('detail').textContent.includes('England · United Kingdom')&&
        !$('detail').textContent.includes('2021–2021')""")
    # Controls independent of the catalogue. In particular, Czechia's
    # combinations column mentions each respondent twice.
    assert ev("""()=>{
        const count=(code,t,name,b)=>pairs(countryPoints.get(code)[5].find(r=>r[0]===t&&(!b||r[1]===b))[4])
          .find(([k])=>labels[k]===name)?.[1];
        return count('NO',1930,'Sámi and Kven')===3192&&count('AL',1960,'Yugoslav (1960 census grouping)')===4235&&
          count('NO-NOR',1950,'Sámi and Norwegian')===962&&count('NO-NOR',1950,'Remaining population')===336886&&
          count('NO-NOR',1970,'Sámi','N')===9175&&count('NO-NOR',1970,'Sámi','L')===10535&&
          count('FI',1980,'Finnish')===4476807&&count('FI',1985,'Swedish')===299098&&
          count('FI',1989,'Sámi')===1730&&count('FI',1989,'Other languages')===19488&&
          count('EE',1881,'Estonian')===790455&&count('EE',1881,'Unknown / unavailable')===732&&
          count('EE',1941,'Separately registered')===17927&&count('EE',1941,'Unknown / unavailable')===1313&&
          count('LV-RIG',1881,'German')===66775&&count('GR-DOD',1947,'Greek')===108031&&
          count('CZ-BOH',1900,'Czech')===3930093&&count('CZ-BOH',1900,'Other')===3906&&
          count('CZ-BOR',1945,'German')===1918181&&count('CZ-BOR',1945,'Czechs and other Slavs')===1730956&&
          count('SK',1900,'Slovak')===1700842&&count('SK-WAR',1940,'Slovak and Czech')===2244264&&
          count('SK-WAR',1940,'Ukrainian')===61270&&count('SK-S',1941,'Hungarian')===728904&&
          count('UA-ZAK',1941,'Ruthenian / Ukrainian')===502329&&count('UA-ZAK',1941,'Hungarian')===233840&&
          count('EE-TAL',1913,'Estonian')===83133&&count('LV-RIG',1913,'German')===68728&&
          count('AZ-BAK',1913,'Armenian')===41685&&count('LT-VIL',1916,'Polish')===127261&&
          count('AM-ERI',1880,'Georgian')===26&&count('AM-ERI',1886,'Armenian')===7142&&
          count('AZ-RUR',1886,'Tat')===118165&&count('AZ-RUR',1886,'Tatar')===303470&&
          count('GE-AKH',1886,'Georgian')===9771&&count('GE-AKH',1886,'Kurdish')===689&&
          count('PL',1921,'Tutejsi (local)')===38943&&count('PL',1921,'Unknown / unavailable')===631&&
          count('KZ',1999,'Kazakh')===8011452&&count('KZ',1999,'Tat')===51&&
          count('KZ',1926,'Kazakh (1926)')===3713394&&count('KZ',1926,'Russian')===1279979&&
          count('MD-MAS',1926,'Moldovan')===172419&&count('MD-MAS',1926,'Ukrainian')===277515&&
          count('MD-MAS',1926,'Georgian')===18&&
          count('GE-TIF',1917,'German')===6830&&count('GE-TIF',1917,'Ossetian')===89119&&
          count('ES-CAT',1981,'Not recorded')===80758&&count('ES-CAT',1986,'Not recorded')===20481&&
          count('ES-CAT',1991,'Understands Catalan')===5577855&&
          count('MD-CH-EDU',1918,'Romanian')===195&&count('MD-CH-EDU',1918,'Other origins')===111&&
          count('MD-CH-EDU',1919,'Romanian')===198&&count('MD-CH-EDU',1919,'Other origins')===87&&
          count('MD-BD-EDU',1919,'Romanian')===41&&count('MD-BD-EDU',1919,'Other origins')===154&&
          count('AL',1923,'Greek')===33706&&count('AL',1945,'Greek')===26535&&
          count('AL',1930,'Greek')===37271&&count('AL',1930,'Remaining population')===965826&&
          count('NO-EDU',1992,'Other than Norwegian or Sámi')===19978&&
          count('NO-EDU',1999,'Other than Norwegian or Sámi')===39464&&
          count('NO-EDU',2001,'Remaining pupils')===558660&&
          count('IS-EDU',1997,'Other than Icelandic')===520&&
          count('IS-EDU',2006,'Polish')===343&&count('IS-EDU',2006,'Undisclosed')===31&&
          count('IS-EDU',2013,'Other than Icelandic')===2775&&count('IS-EDU',2017,'Other than Icelandic')===4470&&
          count('IS-EDU',2019,'Other than Icelandic')===5343&&count('IS-EDU',2023,'Other than Icelandic')===7361&&
          count('IS-EDU',2021,'Other than Icelandic')===5810&&
          count('IS-EDU',2024,'Other than Icelandic')===7661&&
          count('DK-NS',1905,'Danish or Norwegian')===98712&&count('DK-NS',1910,'Danish')===103070&&
          count('SE',1880,'Remaining population')===4542288&&count('SE',1930,'Sámi')===6481&&
          [39104,40338,39737,38661,37067].every((n,i)=>count('SE-EDU',1978+i,'Finnish')===n)&&
          count('HR',1880,'German')===83139&&count('HR',1890,'Serbian')===560000&&
          count('HU',1880,'Hungarian')===4402364&&count('HU',1880,'Slovak')===199778&&
          count('CZ',1880,'Polish')===159273&&count('SI',1880,'Slovene')===447366&&
          count('ME-KOT',1900,'Serbo-Croatian')===31087&&count('ME-KOT',1910,'Serbo-Croatian')===32475&&
          count('IT-TRS',1921,'Slovene and Italian')===16483&&count('IT-TRS',1921,'Slovene alone')===1667&&
          count('IT-BOL',1943,'German')===176297&&count('IT-BOL',1943,'Ladin')===10635&&
          count('IT-BOL',1953,'German')===214257&&count('IT-BOL',1953,'Ladin')===12696&&
          count('IT-BOL',1981,'German')===279544&&count('IT-BOL',2024,'Ladin')===19853&&
          count('SI',1900,'Slovene and Serbo-Croatian')===475477&&count('SI',1910,'Slovene')===490978&&
          count('SI',1910,'Serbo-Croatian')===205&&count('AT',1910,'German')===6118557&&
          count('AT',1910,'Slovene in Styria and Carinthia')===491896&&
          count('AT',1910,'Italian and Ladin in Tyrol and Vorarlberg')===391563&&
          count('AT-KTN',1923,'Slovene')===37292&&count('AT-KTN',1934,'German')===376930&&
          count('AT-KTN',1939,'Windisch (source category)')===21478&&
          count('AT-KTN-EDU',1949,'Slovene')===6247&&count('AT-KTN-EDU',1949,'Remaining pupils')===6621&&
          count('AT-KTN',1951,'Slovene')===22329&&count('AT-KTN',1951,'Other or unknown')===3885&&
          count('AT-BGL',1920,'Hungarian')===24867&&count('AT-BGL',1923,'Croatian')===42011&&
          count('AT-BGL',1934,'Roma')===6507&&count('AT-BGL',1951,'Remaining population')===599&&
          count('EE',1897,'Estonian')===867794&&count('LV',1897,'Latvian')===1318617&&
          count('TR-KAR',1897,'Armenian')===73406&&count('TR-KAR',1897,'Turkish')===63547&&
          count('TR-KAR',1897,'Kurdish languages')===42968&&count('TR-KAR',1897,'Karapapakh')===29879&&
          count('TR-KAR-EDU',1884,'Armenian')===90&&count('TR-KAR-EDU',1908,'Russian')===1139&&
          count('AM-EDU',1908,'Armenian')===948&&count('AM-EDU',1914,'Armenian')===1204&&
          count('UA',1897,'Little Russian')===17005688&&count('BY',1897,'Belarusian')===4450069&&
          count('MD',1897,'Moldovan and Romanian')===920919&&count('PL',1897,'Polish')===6755503&&
          count('AT',1971,'German only')===7195090&&count('AT',1991,'Slovak')===1015&&
          count('CY',1946,'English mother tongue')===1057&&count('CY',1946,'No English or unspecified')===407568&&
          count('CY',1960,'Unidentified column')===30&&count('CY',1960,'Other')===2921&&
          count('CY',1992,'Greek Cypriot')===572311&&count('CY',1992,'Turkish Cypriot')===163&&
          count('CY',2001,'Maronite','N')===3658&&count('CY',2001,'Not stated','N')===661&&
          count('GB-SCT',1881,'Gaelic speaker')===231594&&count('GB-SCT',1911,'Gaelic and English')===183998&&
          count('GB-SCT',1921,'Gaelic speaker')===158761&&count('GB-SCT',1931,'Gaelic speaker')===136130&&
          count('GB-SCT',1951,'Gaelic without English')===2178&&count('GB-SCT',1991,'Gaelic speaker')===65978&&
          count('GB-WLS',1921,'Not stated')===98437&&count('GB-WLS',1951,'English and Welsh')===673531&&
          count('GB-WLS',1961,'Welsh only')===26223&&count('GB-WLS',1991,'Can speak Welsh')===508098&&
          count('GB-CGN-EDU',1928,'Understands but cannot speak Welsh')===339&&
          count('GB-CGN-EDU',1932,'Can speak Welsh')===5918&&count('GB-CAE-EDU',1943,'Welsh')===11718&&
          count('GB-CGN-EDU',1945,'Can speak Welsh')===4189&&count('GB-CGN-EDU',1949,'Welsh-speaking pupils')===3664&&
          count('GB-ENG',2021,'Indian')===1843248&&count('GB-WLS',2021,'White Irish')===13214&&
          count('GB-NIR',2021,'Irish Traveller')===2609&&count('GB-SCT',2022,'White Polish')===90736&&
          count('RS',1890,'Vlach')===143684&&count('RS',1895,'Serbian')===2083482&&
          count('CZ',1910,'Polish')===251689&&count('IE',1881,'Can speak Irish')===924781&&
          count('IE',1926,'Can speak Irish')===540802&&count('IE',1996,'Not stated')===191273&&
          count('IE',2016,'White Irish','N')===3854226&&count('IE',2016,'Not stated','L')===139896&&
          count('IE',2022,'Can speak Irish','L')===1873997&&
          count('CZ',2021,'Two ethnicities')===420101&&count('PL',2021,'Polish')===37499700&&
          count('PL',1946,'Polish')===20520178&&count('PL',1946,'Outside the nationality breakdown')===304322&&
          count('DE',1925,'German only')===61131222&&count('DE',1925,'Polish')===356314&&
          count('DE',1925,'German and Polish')===545698&&
          count('DE-SH',1890,'Danish')===36564&&count('DK-NS',1890,'Danish')===98568&&
          count('DK-NS',1890,'Other or bilingual')===1578&&
          count('MT',1891,'English recorded')===13604&&count('MT',1911,'English recorded')===27811&&
          count('MT',1921,'English recorded')===36774&&count('MT',1931,'English recorded')===54700&&
          count('DE-SH',1946,'German only')===2557345&&count('DE-SH',1950,'Non-German mother tongue')===18642&&
          count('DE-NW',1946,'German')===11684399&&count('DE-NW',1946,'Remaining population')===125676&&
          count('MD',1930,'Romanian','N')===1610757&&count('MD',1930,'Romanian','L')===1598573&&
          count('MD',1930,'Gagauz','N')===98172&&count('MD',1930,'Turkish or Tatar','L')===101356&&
          count('BA',1910,'Slovak')===482&&count('LI',1980,'German')===22892&&
          count('LI',2010,'Serbian & Croatian')===244&&count('LI',2015,'Serbian & Croatian')===325&&
          count('LI',2020,'Serbian & Croatian')===288&&count('LI',2020,'Ukrainian')===17&&
          count('LI',2020,'Russian')===67&&count('LI',2020,'Other')===540&&
          count('LU',2011,'Luxembourgish')===265731&&
          count('DE-ALL',1933,'German and Masurian')===24103&&count('DE-OP',1933,'Kashubian')===976&&
          count('DE-OS',1933,'Polish')===99193&&count('DE-LAU',1933,'Sorbian')===23964&&
          count('DE-MSH',1933,'German and Danish')===1301&&count('LT',1942,'Polish')===356070&&
          count('LT',1923,'Latvian')===14883&&count('LT',1923,'Foreigners (ethnicity unclassified)')===7179&&
          count('LV',2021,'Latvian')===1187891&&count('KZ',2009,'Kazakh')===10096763&&
          count('KZ',2021,'Tatar')===218653&&count('KZ',2021,'Tat')===57
    }""")
    def mapped_groups(codes, expected):
        observations = ev("""codes=>mapped.filter(({p})=>codes.includes(p.region))
            .map(({p,r})=>[p.region,r[3],pairs(r[4]).map(([k,n])=>[labels[k],n])])""", list(codes))
        assert len(observations) == len(expected) and {k: n for k, n, _ in observations} == expected
        result = Counter()
        for _, n, groups in observations:
            assert sum(v for _, v in groups) == n and all(v > 0 for _, v in groups)
            result.update(dict(groups))
        return result

    def display_groups(counts):
        names = {'Ruthenian': 'Ruthenian / Rusyn', 'Italian and Ladin': 'Italian & Ladin',
                 'Serbian and Croatian': 'Serbian & Croatian'}
        return Counter({names.get(k, k): v for k, v in counts.items() if v})

    ev("openFeatured('country-RO-TR-1920-N')")
    assert mapped_groups(['RO', *transylvania], transylvania) == {
        'Romanian': 2930120, 'Hungarian': 1305753, 'German': 539427, 'Jewish': 181340, 'Other': 157484}
    ev("openFeatured('country-UA-UNI-1960-N')")
    assert mapped_groups(universities.keys() | {k+'-UNI' for k in universities},
                         {k+'-UNI': v for k, v in universities.items()})['Russian'] == 1438300
    assert mapped_groups(['UA-UNI'], {'UA-UNI': 417748}) == {
        'Ukrainian': 260945, 'Russian': 125464, 'Other nationalities': 31339}
    ev("openFeatured('country-RO-UNI-1989-N')")
    assert 'Enrolled students' in page.inner_text('#detail')
    assert mapped_groups(['RO', 'RO-UNI'], {'RO-UNI': 164507}) == {'Hungarian': 7100, 'Remaining students': 157407}
    ev("openFeatured('country-ME-KOT-1890-U')")
    assert ev("regionLabel(selected)==='Inner Bay of Kotor'")
    assert mapped_groups(['ME-KOT'], {'ME-KOT': 16657}) == {
        'Serbo-Croatian': 14189, 'German': 534, 'Italian': 836, 'Other': 1098}
    for marker in ('AT', 'CZ', 'SI'):
        values = display_groups(crown_groups[marker])
        assert mapped_groups([marker], {marker: sum(values.values())}) == values
    assert mapped_groups(['IT-TRS'], {'IT-TRS': 135415})['Slovene'] == 27725
    ev("openFeatured('country-AT-KTN-1900-U')")
    assert mapped_groups(['AT', 'AT-KTN'], {'AT-KTN': 360800})['Slovene'] == 90495
    assert mapped_groups(['IT-TRS'], {'IT-TRS': 151010})['Slovene'] == 24679

    for t, expected in {
        1996: (19, 5, 3, 1), 2007: (22, 11, 3, 2), 2016: (11, 10, 1, 1), 2019: (12, 4, 5, 2),
        2020: (22, 12, 3, 1), 2021: (23, 8, 2, 1), 2022: (22, 12, 2, 0), 2023: (12, 7, 2, 2),
        2024: (16, 16, 2, 0),
    }.items():
        ev(f"openFeatured('country-VA-SG-{t}-U')")
        assert ev("""regionLabel(selected)==='Swiss Guard recruits'&&
            $('detail').textContent.includes('Recruits sworn in')&&$('detail').textContent.includes('9 ceremonies')&&
            $('source').textContent.includes('Only new recruits')""")
        languages = mapped_groups(['VA', 'VA-SG'], {'VA-SG': sum(expected)})
        assert tuple(languages[k] for k in ('German', 'French', 'Italian', 'Romansh')) == expected

    ev("openFeatured('country-MK-BIT-EDU-1885-N')")
    assert ev("""selected[3]===21.34&&selected[4]===41.03&&
        $('detail').textContent.includes('Monastir (Bitola)')&&$('source').textContent.includes('printed 41')""")
    bitola = mapped_groups(['MK-BIT-EDU', 'MK', 'MK-KP'], {'MK-BIT-EDU': 42})
    assert bitola == {'Bulgarian': 25, 'American': 4, 'Albanian': 4, 'Greek': 3, 'Roma': 3, 'Vlach': 3}
    # A subpixel count must have visible ink, without inflating the data disk
    # or changing how settlement pies and survey rings are drawn.
    assert ev("""()=>{
        const a=markerLayout().find(m=>m.p===selected);
        const c=document.createElement('canvas').getContext('2d');
        // Centre the diamond on a pixel so the sample misses antialiased edges.
        drawMarker(c,{...a,x:10.5,y:10.5});
        const alpha=(x,y)=>c.getImageData(x,y,1,1).data[3];
        return countryLocator(a)&&a.radius===populationRadius(42,circleUnit())&&
            alpha(10,6)>100&&alpha(10,10)<10&&
            !countryLocator({...a,radius:diskOutlineRadius})&&
            !countryLocator({...a,p:{layout:'surveys'}})&&!countryLocator({...a,p:{}})
    }""")

    def check_two_colours():
        assert ev("""()=>{
            const [a,b]=pairs(choose(selected,year)[4]).map(([k])=>rgb(k));
            return Math.hypot(...Array.from(a,(v,i)=>v-b[i]))>100
        }""")

    for t, total in salonica.items():
        ev(f"openFeatured('country-GR-TH-EDU-{t}-L')")
        assert ev("""selected[3]===22.935&&selected[4]===40.641&&
            question(choose(selected,year))==='Mother tongue · pupils only'&&
            $('source').textContent.includes('Ottoman Salonica')""")
        groups = mapped_groups(['GR-TH-EDU'], {'GR-TH-EDU': total})
        assert groups['Sephardic (mother tongue)'] == {1897: 38, 1901: 59, 1903: 54, 1904: 44,
                                                      1905: 40, 1906: 45, 1907: 48}[t]
        assert groups.get('Serbian or Russian', 0) == int(t in (1904, 1906, 1907))
        assert groups.get('Russian', 0) == int(t == 1905)
        assert groups.get('Serbian', 0) == {1897: 1, 1901: 3, 1903: 4}.get(t, 0)
    ev("openFeatured('country-GR-ATH-EDU-1967-L')")
    assert ev("""$('detail').textContent.includes('Pupils recorded as German-speaking')&&
        $('source').textContent.includes('One school only')&&$('source').textContent.includes('report date')""")
    for marker, (total, german) in german_schools.items():
        assert mapped_groups([marker], {marker: total}) == {
            'German-speaking pupils': german, 'Remaining pupils': total - german}
    check_two_colours()

    for size in (dict(width=390, height=844), page.viewport_size):
        page.set_viewport_size(size)
        page.wait_for_function("W===$('map').getBoundingClientRect().width&&!dirty&&!drawId&&!motion&&!timeTween")
        assert ev("hit.length===28&&hit.every(m=>at(m.x,m.y)?.p===m.p)")
        assert ev("mapped.reduce((n,a)=>n+a.r[3],0)===11528")
    # V/2121 lists enrolment first, then the German-speaking subset.
    # Brussels has two locations and Steyl's two entries share a town.
    school_1967 = {
        'BE-BRU': (264, 248), 'BE-UCC': (1709, 382), 'BE-MOL': (611, 82), 'DK-CPH': (263, 68),
        'DE-KAR': (260, 104), 'LU-EUR': (1324, 200), 'RU-MOS': (27, 23), 'SE-STO': (283, 92),
        'NL-HAG': (163, 136), 'NL-ROT': (46, 41), 'NL-BUD': (78, 78), 'NL-BER': (93, 9),
        'NL-GLA': (36, 36), 'NL-STY': (326, 325), 'NL-VLO': (205, 205),
        'ES-MAD': (1079, 388), 'ES-BCN': (899, 393), 'ES-BIL': (346, 108),
        'ES-SS': (299, 41), 'ES-TFE': (251, 70), 'ES-LPA': (243, 79), 'ES-SEV': (177, 27),
        'ES-VAL': (438, 33), 'ES-VIG': (171, 13)}
    for name, (total, german) in school_1967.items():
        marker = name + '-EDU'
        groups = mapped_groups([marker], {marker: total})
        assert groups == Counter({'German-speaking pupils': german, 'Remaining pupils': total - german})
    assert {r['marker'] for r in tables if '0502121.pdf#' in r['source_url']} == (
        set(german_schools) | {k + '-EDU' for k in school_1967})
    ev("openFeatured('country-ES-MAL-EDU-1908-L')")
    assert ev("""selected[3]===-4.42&&selected[4]===36.72&&
        $('detail').textContent.includes('Mother tongue · pupils only')&&
        $('source').textContent.includes('1 November 1908')""")
    malaga = mapped_groups(['ES-MAL-EDU'], {'ES-MAL-EDU': 42})
    assert malaga == {'German': 19, 'Non-German mother tongue': 23}
    check_two_colours()

    for t, (total, german) in seville.items():
        ev(f"openFeatured('country-ES-SEV-EDU-{t}-L')")
        assert ev("selected[3]===-5.97&&selected[4]===37.38&&question(choose(selected,year))==='Mother tongue · pupils only'")
        assert mapped_groups(['ES-SEV-EDU'], {'ES-SEV-EDU': total}) == {
            'German': german, 'Remaining pupils': total - german}
        check_two_colours()

    ev("openFeatured('country-NL-SPK-EDU-1918-N')")
    assert ev("""selected[3]===6.02&&selected[4]===50.86&&
        $('detail').textContent.includes('Recorded family background')&&
        $('source').textContent.includes('19 spoke French better')""")
    kerkrade = mapped_groups(['NL', 'NL-SPK-EDU'], {'NL-SPK-EDU': 281})
    assert kerkrade == {'Flemish': 29, 'Children of Walloon miners': 252}
    check_two_colours()

    ev("openFeatured('country-LU-DUD-1941-N')")
    assert ev("""selected[3]===6.08&&selected[4]===49.48&&
        $('detail').textContent.includes('Surviving cards')&&$('detail').textContent.includes('Nazi occupation')&&
        $('source').textContent.includes('12,998 residents')&&$('source').textContent.includes('altered')""")
    cards = mapped_groups(['LU', 'LU-DUD'], {'LU-DUD': 1945})
    assert cards == {'Luxembourgish': 578, 'German': 708, 'Remaining cards': 659}
    # Tooltip hit testing uses the last rendered frame.
    page.wait_for_function('!dirty&&!drawId&&!motion&&!sliding')
    assert ev("""()=>{
        const m=markerLayout().find(a=>a.p===selected);
        tooltip(m.x,m.y);
        return $('hint').textContent.includes('1,945 surviving cards')
    }""")

    ev("openFeatured('country-BA-JC-1895-N')")
    assert ev("""$('detail').textContent.includes('Jewish communities')&&
        $('source').textContent.includes('Only civilians recorded as Jewish')""")
    assert mapped_groups(['BA', 'BA-JC'], {'BA-JC': 8213}) == {'Sephardic': 5729, 'Ashkenazi': 2484}
    check_two_colours()
    ev("openFeatured('country-MT-1901-L')")
    malta = mapped_groups(['MT'], {'MT': 158767})
    both = malta['Speaks English and Italian']
    assert len(malta) == 4 and both == 13402
    assert malta['Speaks English but not Italian'] + both == 18922
    assert malta['Speaks Italian but not English'] + both == 21027
    # The 1900 Alsace-Lorraine marker replaces the German Empire. The
    # same selection must work from a link and the 1926 history bar.
    germany = ['DE', 'FR-AL', 'DK-NS', 'DE-SH']
    ev("openFeatured('country-FR-AL-1900-L')")
    alsace = mapped_groups(germany, {'FR-AL': 1719470})
    assert alsace['Other'] == 1160 and alsace['French'] == 198318
    page.click('#censusDetail')
    mapped_groups(germany, {'DE': 56367178})
    page.click('#censusDetail')
    assert mapped_groups(germany, {'FR-AL': 1719470}) == alsace
    ev("openFeatured('country-FR-AL-1926-U')")
    assert mapped_groups(germany, {'FR-AL': 1601206})['French only'] == 318165
    page.click('#plot [aria-label^="1900 "]')
    assert mapped_groups(germany, {'FR-AL': 1719470}) == alsace

    balances = {}
    for start in windows:
        page.goto(base + '#countries-' + str(start))
        page.wait_for_function('t=>grouped&&windowSize===20&&firstYear(year)===t&&!dirty&&!drawId', arg=start)
        got = ev("""mapped.map(({p,r,outline,parts})=>p.layout==='countries'&&!outline&&!parts?r[2]:'unexpected')""")
        expected = dict(by_window[start])
        if start == 1880:
            assert expected.pop('TR-KAR-EDU')[2] == 'CTTR-KAR-EDU1898N'
            assert expected.pop('LV-RIG')[2] == 'CTLV-RIG1881U'
            for local in ('AM-ERI', 'AZ-RUR', 'GE-AKH'):
                assert expected.pop(local)[2] == f'CT{local}1886N'
            assert expected.pop('SK')[2] == 'CTSK1880L'
            assert expected.pop('RS-VOJ')[2] == 'CTRS-VOJ1880L'
            for parent, t, basis, total, parts in partitions:
                if parent == 'AT':
                    for code in parts:
                        expected[code] = (t, 0, f'CT{code}{t}{basis}')
                expected[parent] = (t, 0, f'CT{parent}{t}{basis}rest')
                balances[parent] = mapped_groups(parts, parts)
                assert sum(balances[parent].values()) == total
        union = {1920: 'CTYU1931L', 1940: 'CTYU1953N', 1960: 'CTYU1971N', 1980: 'CTYU1981N'}.get(start)
        if union:
            assert expected.pop('YU')[2] == union
        if start == 1880:
            for record in hungary:
                marker = record['marker']
                shown = mapped_groups([marker], {marker: hu_parts[marker]})
                source_counts = display_groups({k: int(record[k]) for k in list(record)[5:]})
                assert shown == source_counts, (marker, shown, source_counts)
            assert mapped_groups(['DE-SAX'], {'DE-SAX': 2972805}) == {'German': 2921395, 'Sorbian': 51410}
            assert balances['DE-SH'] == {'German only': 1051237, 'Danish': 135132, 'Frisian': 19690,
                                         'Other or bilingual': 13464}
            mapped_groups(['BA', 'BA-JC'], {'BA-JC': 8213})
            assert mapped_groups(['MK-BIT-EDU', 'MK', 'MK-KP'], {'MK-BIT-EDU': 42}) == bitola
            mapped_groups(['MT'], {'MT': 165037})
            mapped_groups(['GR', 'GR-TH-EDU'], {'GR-TH-EDU': 202})
        if start == 1920:
            for code in german_districts:
                assert expected.pop(code)[2] == f'CT{code}1933L'
            mapped_groups(['DE', *german_districts], {'DE': 62410619})
            for code in transylvania:
                assert expected.pop(code)[2] == f'CT{code}1920N'
            assert expected['RO'][2] == 'CTRO1930N'
            assert expected.pop('MD-MAS')[2] == 'CTMD-MAS1926N'
            assert expected.pop('IT-TRS')[2] == 'CTIT-TRS1921L'
            vg = mapped_groups(['IT-VG', 'IT-TRS'], {'IT-VG': 1001719})
            assert len(vg) == 10 and vg['Italian'] == 606623 and vg['Slovene'] == 251760
            assert expected.pop('GB-CGN-EDU')[2] == 'CTGB-CGN-EDU1932L'
            assert expected.pop('YU-DAL')[2] == 'CTYU-DAL1921L'
            assert expected.pop('YU-BBB')[2] == 'CTYU-BBB1921L'
            assert mapped_groups(['ES-BIL', 'ES-PV'], {'ES-BIL': 103886}) == {
                'Some Basque or learning': 21578, 'Remaining population': 82308}
            mapped_groups(['MT'], {'MT': 241621})
            mapped_groups(['AL', 'AL-NC'], {'AL': 1003097})
            mapped_groups(['MD', 'MD-CH-EDU', 'MD-BD-EDU'], {'MD': 2864402})
        if start == 1940:
            for code, suffix in [('CZ-BOR', '1945N'), ('SK-WAR', '1940N'), ('SK-S', '1941L'), ('UA-ZAK', '1941L')]:
                assert expected.pop(code)[2] == 'CT' + code + suffix
            mapped_groups(['CZ', 'CZ-BOR', 'SK', 'SK-S', 'SK-WAR', 'UA', 'UA-ZAK', 'PL'],
                          {'CZ': 8896133, 'SK': 3442317, 'UA': 41869046, 'PL': 23929757})
            assert expected.pop('AT-KTN-EDU')[2] == 'CTAT-KTN-EDU1949L'
            mapped_groups(['AT-KTN-EDU', 'AT-KTN'], {'AT-KTN': 474764})
            assert expected.pop('GB-CGN-EDU')[2] == 'CTGB-CGN-EDU1949L'
            assert expected.pop('GB-CAE-EDU')[2] == 'CTGB-CAE-EDU1943L'
            assert expected.pop('GR-DOD')[2] == 'CTGR-DOD1947L'
            mapped_groups(['GR', 'GR-DOD'], {'GR': 7632801})
            assert mapped_groups(['ES-SEV-EDU'], {'ES-SEV-EDU': 120}) == {'German': 15, 'Remaining pupils': 105}
            assert mapped_groups(['LU', 'LU-DUD'], {'LU-DUD': 1945}) == cards
            assert ev("regionLabel(countryPoints.get('SE-SAM'))") == 'Sámi census supplement'
            assert mapped_groups(['SE', 'SE-SAM'], {'SE-SAM': 10193}) == {
                'Sámi in both homes': 4125, 'Sámi only in parental home': 1138,
                'Sámi only in current home': 15, 'No Sámi recorded at home': 4915}
            assert mapped_groups(['IT-BOL'], {'IT-BOL': 341521}) == {
                'German': 214257, 'Italian': 114568, 'Ladin': 12696}
            mapped_groups(['DE', 'DE-SH', 'DE-NW'], {'DE-SH': 2594648, 'DE-NW': 11810075})
            cyprus = mapped_groups(['CY'], {'CY': 450114})
            assert cyprus.pop('No English or unspecified') == 407568
            assert sum(cyprus.values()) == 42546 and cyprus['English mother tongue'] == 1057
        if start == 1900:
            assert expected.pop('CZ-BOH')[2] == 'CTCZ-BOH1900U'
            mapped_groups(['CZ', 'CZ-BOH', 'SK'], {'CZ': 10059257, 'SK': 2935139})
            assert expected.pop('AT-KTN')[2] == 'CTAT-KTN1900U'
            mapped_groups(['GR', 'GR-TH-EDU'], {'GR': 2631952, 'GR-TH-EDU': 162})
            assert expected.pop('FR-AL')[2] == 'CTFR-AL1900L'
            assert mapped_groups(['ES-MAL-EDU', 'ES-BIL'], {'ES-MAL-EDU': 42}) == malaga
            assert mapped_groups(['NL', 'NL-SPK-EDU'], {'NL-SPK-EDU': 281}) == kerkrade
            for marker, groups in balkan_totals.items():
                assert mapped_groups([marker, marker.split('-')[0], 'YU'], {marker: sum(groups.values())}) == groups
            assert mapped_groups(['AM-EDU', 'AM'], {'AM-EDU': 1908})['Armenian'] == 1204
            assert mapped_groups(['TR-KAR-EDU', 'TR-KAR', 'TR'], {'TR-KAR-EDU': 12704})['Armenian'] == 6481
            petersburg = mapped_groups(['RU-SPB'], {'RU-SPB': 1439613})
            assert len(petersburg) == 38 and petersburg['Russian'] == 1260541
            assert petersburg['German'] == 48465 and petersburg['Polish'] == 45033
            assert mapped_groups(['KZ-AKM'], {'KZ-AKM': 1201833})['Kazakh'] == 531113
            assert mapped_groups(['AL-NC'], {'AL-NC': 259689})['Albanian'] == 252587
            schools = mapped_groups(['MD', 'MD-CH-EDU', 'MD-BD-EDU'], {'MD-CH-EDU': 285, 'MD-BD-EDU': 195})
            assert schools == {'Romanian': 239, 'Other origins': 241}
            assert expected.pop('DK-NS')[2] == 'CTDK-NS1910L'
            assert expected.pop('DE-SH')[2] == 'CTDE-SH1910L'
            mapped_groups(['DE', 'DK-NS', 'DE-SH'], {'DE': 56367178})
            assert len(mapped_groups(['GE-TIF', 'GE'], {'GE-TIF': 834361})) == 15
            mapped_groups(['MT'], {'MT': 211564})
            for marker, groups in by_district.items():
                assert mapped_groups([marker], {marker: sum(groups.values())}) == groups
            parts = {'PL-BIA': 305188, 'BY-GRO': 394294}
            assert mapped_groups(parts, parts) == Counter(
                Latvian=397, Lithuanian=10919, Polish=367592, Jewish=145639,
                Russian=19524, Belarusian=152192, German=3099, Other=120)
            assert sum(mapped_groups(['LT-VIL'], {'LT-VIL': 203916}).values()) == 203916
        spain = ['ES-BCN', 'ES-CAT', 'ES-PV', 'ES-BIL']
        guard = {1980: 28, 2000: 23, 2020: 34}.get(start)
        mapped_groups(['VA', 'VA-SG'], {'VA-SG': guard} if guard else {})
        if start == 1960:
            for code in universities:
                assert expected.pop(code + '-UNI')[0] == 1960 and expected[code][0] == 1979
            for marker in ('ES-BCN-EDU', 'SE-STO-EDU', 'RU-MOS-EDU'):
                assert expected.pop(marker)[0] == 1967
            assert mapped_groups(['GR', 'PT', *german_schools], {k: v[0] for k, v in german_schools.items()}) == {
                'German-speaking pupils': 368, 'Remaining pupils': 1569}
            assert mapped_groups(['SE-EDU'], {'SE-EDU': 85449}) == {
                'Finnish': 40338, 'Other non-Swedish home languages': 45111}
            assert mapped_groups(['FR-AL'], {'FR-AL': 1209340}) == {
                'Speaks French': 987700, 'French not reported': 206900, 'No answer': 14740}
            assert mapped_groups(spain, {'ES-BCN': 2962654}) == {
                'Understands Catalan': 2133246, 'Does not understand Catalan': 764339, 'Not recorded': 65069}
        if start == 1980:
            assert expected.pop('YU-REF')[2] == 'CTYU-REF1996N'
            assert expected.pop('RO-UNI')[2] == 'CTRO-UNI1989N'
            assert expected['RO'][2] == 'CTRO1992N'
            assert expected.pop('RS')[2] == 'CTRS1981N'
            assert mapped_groups(['BA'], {'BA': 4377033})['Serbian'] == 1366104
            assert mapped_groups(['ME'], {'ME': 615035})['Montenegrin'] == 380467
            serbia = mapped_groups(['RS', 'RS-ENUM', 'YU'], {'RS-ENUM': 7734614})
            assert serbia['Serbian'] == 6234539 and serbia['Albanian'] == 13701
            swedish_schools = mapped_groups(['SE-EDU'], {'SE-EDU': 86718})
            assert len(swedish_schools) == 23 and swedish_schools['Sámi'] == 335
            assert swedish_schools['Assyrian/Syriac group'] == 2640 and swedish_schools['Yugoslav languages'] == 8043
            mapped_groups(['NO-EDU', 'IS-EDU'], {'NO-EDU': 580261, 'IS-EDU': 14857})
            assert mapped_groups(spain, {'ES-CAT': 5984334})['Understands Catalan'] == 5683237
            assert mapped_groups(['MT'], {'MT': 324386}) == {
                'Can speak Maltese': 317311, 'Maltese not reported': 7075}
        if start == 2000:
            mapped_groups(['NO-EDU', 'IS-EDU'], {'NO-EDU': 599468, 'IS-EDU': 46254})
            assert mapped_groups(spain, {'ES-CAT': 6176751})['Understands Catalan'] == 5837874
        if start == 2020:
            mapped_groups(['IS-EDU'], {'IS-EDU': 47162})
            assert mapped_groups(spain, {'ES-PV': 2193199}) == {
                'Basque': 288382, 'Spanish': 1568981, 'Basque and Spanish': 261260, 'Other': 74576}
        assert sorted(got) == sorted(v[2] for v in expected.values()), (start, got)
        assert ev("!activeTable&&mapStyle==='pie'&&tileByPlace.size===0&&steps.length===8")
        if start == 1880:
            assert ev("""mapped.some(({r})=>r[2]==='CTRS1895N'&&r[3]===2312484)&&
                mapped.some(({r})=>r[2]==='CTHU1890Lrest'&&r[3]===2754812)&&
                mapped.some(({r})=>r[2]==='CTHR1890L'&&r[3]===2186410&&db.ext[r[2]][1]==='Croatia-Slavonia')""")
        markers = {1880: ['MK-BIT-EDU', 'GR-TH-EDU'], 1900: ['NL-SPK-EDU', 'ES-MAL-EDU', 'GR-TH-EDU'],
                   1920: ['ES-BIL', 'ES-SEV-EDU'],
                   1940: ['LU-DUD', 'ES-SEV-EDU'], 1960: [*german_schools, 'ES-SEV-EDU']}.get(start, ['VA-SG'])
        for marker in markers:
            assert ev("""code=>{
                const a=markerLayout().find(m=>m.p.region===code);
                return a&&countryLocator(a)&&at(a.x,a.y)?.p===a.p
            }""", marker), (start, marker)
        print(start, len(got), 'distinct map points')
    # A selected label can cover a different marker even when every
    # record is present in the map data and CSV.
    page.goto(base + '#countries-1900')
    page.wait_for_function('grouped&&firstYear(year)===1900&&!dirty&&!drawId&&!motion&&!sliding')
    for marker in ('LT-VIL', 'PL-BIA', 'BY-GRO', 'EE-TAL', 'LV-RIG', 'AZ-BAK', 'GE-TIF',
                   'RU-SPB', 'KZ-AKM', 'AL-NC'):
        x, y = ev("""code=>{
            const p=countryPoints.get(code),[x,y]=screen(p.x,p.y);
            const b=$('symbols').getBoundingClientRect();
            return [x+b.left,y+b.top]
        }""", marker)
        page.mouse.click(x, y)
        page.wait_for_function('!dirty&&!drawId&&!motion&&!sliding')
        assert ev('selected?.region') == marker, marker
    for t, gal, buk in [(1880, 5938461, 568453), (1900, 7284703, 723504), (1910, 7980477, 794929)]:
        page.goto(base + f'#country-UA-GAL-{t}-U')
        page.wait_for_function("t=>!grouped&&year===t&&selected?.region==='UA-GAL'&&!dirty&&!drawId", arg=t)
        for suffix, total in [('GAL', gal), ('BUK', buk)]:
            parts = {k: sum(v.values()) for (year, k), v in district_totals.items() if year == t and k.endswith(suffix)}
            assert len(parts) == 2 and sum(parts.values()) == total
            for marker, n in parts.items():
                expected = display_groups(district_totals[t, marker])
                assert mapped_groups([marker], {marker: n}) == expected
    ev("openFeatured('countries-2020')")
    page.wait_for_function('grouped&&windowSize===20&&firstYear(year)===2020&&!dirty&&!drawId')
    assert ev("""()=>{
        const codes=['AT','CZ','SI','IT-TRS','ME-KOT'];
        try{
            for(windowSize of [5,10,20])for(let t=1880;t<=1900;t++){
                offsetYear=t%windowSize;
                const date=k=>choose(countryPoints.get(k),t)?.[0];
                for(preferredYear of [null,1880,1890,1900,1910]){
                    if(date('AT')&&date('AT-KTN'))return false;
                    if(t===1880){
                        const wanted=windowSize===20&&preferredYear===1890?1890:1880;
                        if(codes.some(k=>date(k)!==wanted))return false
                    }
                    if(t===1890&&windowSize===10&&codes.some(k=>date(k)!==1890))return false
                }
            }
            return true
        }finally{windowSize=20;offsetYear=0;preferredYear=null}
    }""")
    # Every window containing 1890 uses one geography. Croatia-Slavonia
    # is separate from the seven regions, unlike present Croatian territory.
    assert ev("""()=>{
        const codes=['HU',...db.countryPartitions.HU[0][0],'RS-VOJ','SK','HR'];
        try{
            for(windowSize of [5,10,20])for(let t=1880;t<=1890;t++){
                if(t+windowSize<=1890)continue;
                offsetYear=t%windowSize;
                for(preferredYear of [null,1880,1890,1897,1900])for(basis of ['auto','lang','eth']){
                    const rows=codes.map(k=>choose(countryPoints.get(k),t)).filter(Boolean);
                    if(basis==='eth'){
                        if(rows.length)return false;
                        continue
                    }
                    const expected=preferredYear===1880&&t===1880?1880:
                        preferredYear===1900&&t+windowSize>1900?1900:1890;
                    if(rows.some(r=>r[0]!==expected)||rows.length!==({1880:4,1890:8,1900:3})[expected])return false
                }
            }
            return true
        }finally{windowSize=20;offsetYear=0;preferredYear=null;basis='auto'}
    }""")
    # Check shifted windows across changes in geography and census dates.
    # A pinned year can make the earlier map the preferred one.
    assert ev("""()=>{
        const codes=['GB','GB-ENG','GB-NIR','GB-SCT','GB-WLS','GB-CAE-EDU','GB-CGN-EDU'];
        const view=(start,t,measure)=>{
            offsetYear=(start+20)%20;preferredYear=t;basis=measure;
            return codes.filter(k=>choose(countryPoints.get(k),start)).join(' ')
        }
        try{
            if(view(1920,null,'auto')!=='GB-SCT GB-WLS'||view(1920,1932,'auto')!=='GB-SCT GB-CGN-EDU'||
               view(1930,null,'lang')!=='GB-SCT GB-WLS'||view(1940,1945,'lang')!=='GB-SCT GB-CAE-EDU GB-CGN-EDU')
                return false;
            windowSize=10;
            if(view(1940,null,'auto')!=='GB-CAE-EDU GB-CGN-EDU'||view(1940,null,'eth')!=='')return false;
            windowSize=20;
            return view(1990,null,'auto')==='GB'&&view(1990,1991,'auto')==='GB-SCT GB-WLS'&&
                view(1990,null,'lang')==='GB-SCT GB-WLS'&&
                view(2002,null,'auto')==='GB-ENG GB-NIR GB-WLS'&&
                view(2003,null,'auto')==='GB-ENG GB-NIR GB-SCT GB-WLS'&&
                view(2003,2011,'auto')==='GB'&&view(2003,null,'lang')==='GB'&&
                view(2003,2021,'eth')==='GB-ENG GB-NIR GB-SCT GB-WLS'
        }finally{offsetYear=0;preferredYear=null;basis='auto';windowSize=20}
    }""")
    # Check every language at the level the two geographies have in common.
    def full_groups(parent, parts, total):
        groups = mapped_groups(parts, {parent: total})
        if parent == 'DE-SH':
            assert groups['German and Danish'] == 2033 and len(groups) == 9
            groups['Other or bilingual'] = sum(groups.pop(k) for k in (
                'German and Danish', 'German and Frisian', 'German and another language (other)',
                'Swedish', 'Polish', 'Other'))
        return groups

    for parent, t, basis, total, parts in partitions:
        page.goto(base + f'#country-{parent}-{t}-{basis}')
        page.wait_for_function('t=>!grouped&&year===t&&!dirty&&!drawId', arg=t)
        assert full_groups(parent, parts, total) == balances[parent]
        page.click('#censusDetail')
        assert mapped_groups(parts, parts) == balances[parent]
        page.click('#censusDetail')
        assert full_groups(parent, parts, total) == balances[parent]
    for parent, child, total, part in [('RU', 'KZ', 100891244, 6503006), ('UA', 'MD-MAS', 29018187, 572339)]:
        ev(f"openFeatured('country-{parent}-1926-N')")
        codes = [parent, child]
        whole = mapped_groups(codes, {parent: total})
        page.click('#censusDetail')
        assert mapped_groups(codes, {parent: total - part, child: part}) == whole
        page.click('#censusDetail')
        assert mapped_groups(codes, {parent: total}) == whole
    page.goto(base + '#country-RS-VOJ-1880-L')
    page.wait_for_function("selected?.region==='RS-VOJ'&&year===1880&&!grouped&&!dirty&&!drawId")
    assert mapped_groups(['RS-VOJ', 'RS'], {'RS-VOJ': 145204}) == {
        k: sum(int(row[k]) for row in towns) for k in list(towns[0])[4:]}
    page.goto(base + '#country-YU-REF-1996-N')
    page.wait_for_function("selected?.region==='YU-REF'&&year===1996&&!grouped&&!dirty&&!drawId")
    assert mapped_groups(['YU-REF', 'RS', 'RS-ENUM', 'ME', 'XK', 'YU'], {'YU-REF': 566275}) == {
        'Serbian': 515946, 'Montenegrin': 5751, 'Croatian': 4750, 'Muslim': 6609,
        'Yugoslav': 8895, 'Other': 20138, 'No reply': 4186}
    assert 'Registered refugees' in page.inner_text('#detail') and '79,791' in page.inner_text('#source')
    assert not page.locator('#yugoslavDetail').count()
    # The FRY register covers just two republics, including Kosovo in Serbia.
    # Check every aligned and shifted period containing the register date.
    assert ev("""()=>{
        const overlap=['YU','RS','RS-ENUM','ME','XK'].map(k=>countryPoints.get(k));
        const other=['SI','HR','MK','BA'].map(k=>countryPoints.get(k));
        const register=countryPoints.get('YU-REF');
        try{
          for(windowSize of [5,10,20])for(let t=1997-windowSize;t<=1996;t++){
            offsetYear=t%windowSize;
            for(basis of ['auto','lang','eth'])for(preferredYear of [null,1981,1991,1996,2002]){
              const available=p=>p[5].some(r=>r[0]>=t&&r[0]<t+windowSize&&matchMeasure(r));
              const use=available(register)&&(preferredYear===1996||!overlap.some(available));
              if(!!choose(register,t,true)!==use)return false;
              if(use&&overlap.some(p=>choose(p,t,true)))return false;
              if(use&&other.some(p=>available(p)&&!choose(p,t,true)))return false;
              if(!use&&overlap.some(available)&&!overlap.some(p=>choose(p,t,true)))return false
            }
          }
          return true
        }finally{windowSize=20;offsetYear=0;basis='auto';preferredYear=null}
    }""")
    page.goto(base + '#country-BA-1991-L')
    page.wait_for_function("selected?.region==='BA'&&year===1991&&!grouped&&!dirty&&!drawId")
    language = mapped_groups(['BA', 'YU'], {'BA': 4377033})
    assert len(language) == 24 and language['Serbo-Croatian'] == 1165129 and language['Croato-Serbian'] == 61597
    assert language['Turkish'] == 395 and language['Unknown / unavailable'] == 41743
    assert not page.locator('#yugoslavDetail').count()
    # Check the displayed groups, not just the population. Both directions
    # must replace the entire set, including the two points in Belgrade.
    def yugoslav_groups(expected):
        return mapped_groups([*yugoslav, 'RS-ENUM', 'YU', 'YU-DAL', 'YU-BBB'], expected)

    page.goto(base + '#country-YU-DAL-1921-L')
    page.wait_for_function("selected?.region==='YU-DAL'&&year===1921&&!grouped&&!dirty&&!drawId")
    original = yugoslav_groups(split)
    assert len(original) == 15 and original['German'] == 505790 and original['Polish'] == 14764
    for marker in ('XK', 'MK'):
        page.goto(base + f'#country-{marker}-1921-L')
        page.wait_for_function('m=>selected?.region===m&&year===1921&&!grouped&&!dirty&&!drawId', arg=marker)
        assert original == yugoslav_groups(split)
        assert mapped_groups([marker], {marker: split[marker]}) == display_groups(southern[marker])
        page.click('#censusDetail')
        assert original == yugoslav_groups(provinces)
        page.click('#censusDetail')
        assert original == yugoslav_groups(split)
    assert 'kingdom total' in page.locator('#yugoslavDetail').text_content()
    page.click('#yugoslavDetail')
    assert original == yugoslav_groups({'YU': 11984911})
    page.click('#yugoslavDetail')
    assert original == yugoslav_groups(provinces)
    page.click('#period')
    page.click('#ten')
    assert ev('grouped&&windowSize===10&&firstYear(year)===1920')
    assert original == yugoslav_groups(provinces)
    page.click('#periodPopup [data-close]')
    page.goto(base + '#country-BA-1931-L')
    page.wait_for_function("selected?.region==='BA'&&year===1931&&!grouped&&!dirty&&!drawId")
    parts = yugoslav_groups(yugoslav)
    assert len(parts) == 6 and sum(parts.values()) == 13934038
    page.click('#yugoslavDetail')
    assert parts == yugoslav_groups({'YU': 13934038})
    page.click('#yugoslavDetail')
    assert parts == yugoslav_groups(yugoslav)
    for t, (total, size) in federal.items():
        territories = {k: links[f'country-{k}-{t}-N'][2] for k in yugoslav}
        page.goto(base + f'#country-YU-{t}-N')
        page.wait_for_function("t=>selected?.region==='YU'&&year===t&&!grouped&&!dirty&&!drawId", arg=t)
        whole = yugoslav_groups({'YU': total})
        assert len(whole) == size
        page.click('#yugoslavDetail')
        assert whole == yugoslav_groups(territories)
        assert 'federal total' in page.locator('#yugoslavDetail').text_content()
        page.click('#yugoslavDetail')
        assert whole == yugoslav_groups({'YU': total})
    page.goto(base + '#countries-1920')
    page.wait_for_function("grouped&&firstYear(year)===1920&&!dirty&&!drawId")
    assert parts == yugoslav_groups(yugoslav)
    page.click('#layers')
    for measure, source in [('lang', 'CTMD1930L'), ('auto', 'CTMD1930N')]:
        page.select_option('#basis', measure)
        assert ev("mapped.filter(a=>a.p.region==='MD').map(a=>a.r[2])") == [source]
    page.click('#settings [data-close]')
    # The ten districts replace the 1925 total as one set. Check the
    # shifted windows on both sides of the changes of border as well.
    assert ev('''districts=>{
        try{
          for(windowSize of [5,10,20])for(let t=1914;t<=1942;t++){
            offsetYear=t%windowSize;
            const has=y=>t<=y&&y<t+windowSize;
            const at=code=>choose(countryPoints.get(code),t)?.[0];
            for(basis of ['auto','lang','eth'])for(preferredYear of
              [null,...[1925,1931,1933,1940,1942,1946,1959].filter(has)]){
              const d=districts.filter(k=>at(k)===1933);
              if(d.length&&at('DE')===1925)return false;
              if(has(1933)&&basis!=='eth'){
                if(preferredYear===1933&&d.length!==10)return false;
                if(!has(1925)&&!has(1946)&&d.length!==10)return false;
                if(has(1925)&&preferredYear!==1933&&(d.length||at('DE')!==1925))return false;
                if(has(1946)&&preferredYear!==1933){
                  if(!(at('DE-SH')>=1946))return false;
                  if(d.length!==(at('PL')===1946?0:9))return false
                }
              }else if(d.length)return false;
              if(d.includes('DE-MSH')&&at('DE-SH')>=1946)return false;
              if(d.some(k=>k!=='DE-MSH')&&at('PL')===1946)return false;
              if(at('LT')===1942&&(at('PL')===1931||at('BY')===1959))return false;
              if(preferredYear===1942&&basis!=='lang'&&at('LT')!==1942)return false;
            }
          }
          return true
        }finally{windowSize=20;offsetYear=0;basis='auto';preferredYear=null}
    }''', list(german_districts))
    # A single choice of level applies to all overlapping units. In
    # 1980–1999, more recent national returns can displace the federation
    # even with the federal tie-break selected. Keep all other territories.
    assert ev("""()=>{
        const families=[['DE','DE-NW','DE-SH'],['YU','BA','HR','ME','MK','RS','SI','XK','ME-KOT','MK-KP','XK-PRI','RS-ENUM','YU-BBB','YU-DAL'],
          ['ES-CAT','ES-BCN'],['GE','GE-TIF'],['AL','AL-NC'],['MD','MD-CH-EDU','MD-BD-EDU'],
          ['SE','SE-SAM','SE-EDU'],['BA','BA-JC'],['GR','GR-ATH-EDU','GR-TH-EDU']];
        const points=codes=>codes.map(k=>countryPoints.get(k));
        try{
          for(const [parent,...units] of families){
            const [whole,...parts]=points([parent,...units]);
            for(windowSize of [5,10,20])for(let t=1880;t<=2020;t++){
              offsetYear=t%windowSize;
              const rows=p=>p[5].filter(r=>r[0]>=t&&r[0]<t+windowSize&&matchMeasure(r));
              for(basis of ['auto','lang','eth']){
                if(!rows(whole).length||!parts.some(p=>rows(p).length))continue;
                const dates=new Set([whole,...parts].flatMap(p=>rows(p).map(r=>r[0])));
                for(preferredYear of [null,...dates])for(preferYugoslavTotal of [false,true]){
                  const best=preferredYear??(parent==='DE'&&dates.has(1900)?1900:Math.max(...dates));
                  if(parent==='DE'){
                    const alsace=choose(countryPoints.get('FR-AL'),t);
                    if(dates.has(1900)&&!!alsace!==(best!==1900))return false;
                    const north=choose(countryPoints.get('DK-NS'),t);
                    const hasNorth=dates.has(1890)||dates.has(1905)||dates.has(1910);
                    if(hasNorth&&best!==1900){
                      const districtDate=best===1925?1910:best;
                      if(north?.[0]!==districtDate)return false
                    }else if(north)return false
                  }
                  // Ottoman Salonica and the kingdom occupied separate areas.
                  if(parent==='GR'&&dates.has(1907)){
                    const school=countryPoints.get('GR-TH-EDU');
                    const expected=rows(school).find(r=>r[0]===preferredYear)||rows(school).at(-1);
                    if(choose(whole,t)?.[0]!==1907||choose(school,t)?.[0]!==expected[0])return false;
                    continue
                  }
                  const useTotal=rows(whole).some(r=>r[0]===best)&&
                    (parent==='YU'&&preferYugoslavTotal||!parts.some(p=>rows(p).some(r=>r[0]===best)));
                  const chosen=choose(whole,t);
                  if(useTotal?chosen?.[0]!==best:!!chosen)return false;
                  for(const p of parts){
                    const row=choose(p,t),available=rows(p);
                    if(useTotal||!available.length){if(row)return false;continue}
                    const expected=available.find(r=>r[0]===preferredYear)||available.at(-1);
                    if(parent==='YU'&&dates.has(1921)&&((best===1921)!==(expected[0]===1921))){
                      if(row)return false;
                      continue
                    }
                    // The partial 1991 return replaces the wider Serbian
                    // marker only when it wins on date for this measure.
                    if(parent==='YU'&&['RS','RS-ENUM'].includes(p.region)){
                      const years=points(['RS','RS-ENUM']).flatMap(q=>rows(q).map(r=>r[0]));
                      const date=years.includes(preferredYear)?preferredYear:Math.max(...years);
                      if((date===1991)!==(p.region==='RS-ENUM')){
                        if(row)return false;
                        continue
                      }
                    }
                    // A 1916 focus replaces just the two overlapping
                    // territories in a window that also reaches 1931.
                    if(parent==='YU'&&dates.has(1916)&&dates.has(1931)){
                      const district=['MK-KP','XK-PRI'].includes(p.region);
                      const territory=['MK','XK'].includes(p.region);
                      if((district&&best!==1916)||(territory&&best===1916)){
                        if(row)return false;
                        continue
                      }
                    }
                    if(row?.[0]!==expected[0])return false
                  }
                }
              }
            }
          }
          return true
        }finally{windowSize=20;offsetYear=0;basis='auto';preferredYear=null;preferYugoslavTotal=false}
    }""")
    # Trieste is inside the 1936 return. The 1931 kingdom is outside it,
    # while postwar Croatia and Slovenia each include part of it.
    assert ev("""()=>{
        try{
          for(windowSize of [5,10,20])for(let t=1937-windowSize;t<=1936;t++){
            offsetYear=t%windowSize;
            const date=k=>choose(countryPoints.get(k),t)?.[0];
            for(basis of ['auto','lang','eth'])for(preferYugoslavTotal of [false,true])
              for(preferredYear of [null,1921,1931,1936,1948,1953]){
                const vg=date('IT-VG'),trieste=date('IT-TRS');
                const other=['HR','SI','YU'].map(date).filter(Boolean);
                if(vg&&(trieste||other.some(y=>y>=1948)))return false;
                if(basis==='eth'){if(vg||trieste)return false;continue}
                if(preferredYear===1936&&vg!==1936)return false;
                if(preferredYear===1921&&t<=1921&&trieste!==1921)return false;
                if(t<=1931&&preferredYear===1931&&(!vg||!other.includes(1931)))return false;
                if(!preferredYear&&!!vg!==(basis==='lang'||t+windowSize<=1948))return false
              }
          }
          return true
        }finally{windowSize=20;offsetYear=0;basis='auto';preferredYear=null;preferYugoslavTotal=false}
    }""")
    # Check every shift where the city or the four districts could meet
    # their 1897 or 1926 parent, including an explicit focus on either.
    assert ev("""()=>{
        for(const full of [false,true]){
          setCountryDetail(full?'RU':null,1897);
          for(windowSize of [5,10,20])for(let t=1880;t<=1915;t++){
            offsetYear=t%windowSize;
            const date=k=>choose(countryPoints.get(k),t)?.[0];
            for(basis of ['auto','lang','eth'])for(preferredYear of [null,1880,1886,1897,1900,1913,1915,1916,1926]){
              const spb=date('RU-SPB'),akm=date('KZ-AKM'),ru=date('RU'),kz=date('KZ');
              for(const [district,parent] of [['AM-ERI','AM'],['AZ-RUR','AZ'],['GE-AKH','GE']]){
                const child=date(district);
                if(child&&(date(parent)||full&&ru===1897||basis==='lang'))return false;
                if(t<=1886&&1886<t+windowSize&&preferredYear===1886&&basis!=='lang'&&child!==1886)
                  return false
              }
              if(spb&&(ru||basis==='eth'))return false;
              if(akm&&(kz||ru===1926||full&&ru===1897||basis==='lang'))return false;
              if(t<=1900&&1900<t+windowSize&&preferredYear===1900&&basis!=='eth'&&!spb)return false;
              if(t<=1915&&1915<t+windowSize&&preferredYear===1915&&basis!=='lang'&&!akm)return false;
              if(t<=1926&&1926<t+windowSize&&preferredYear===1926&&basis!=='lang'&&ru!==1926)return false;
            }
          }
        }
        setCountryDetail(null);
        windowSize=20;basis='auto';preferredYear=null;
        return true
    }""")
    # Kars and Erivan school returns can meet imperial or later census
    # totals. A focus on 1900 also selects St Petersburg under Language,
    # but must leave the Kars census visible when the school is filtered out.
    assert ev("""()=>{
        for(const full of [false,true]){
          setCountryDetail(full?'RU':null,1897);
          for(windowSize of [5,10,20])for(let t=1880;t<=1914;t++){
            offsetYear=t%windowSize;
            const date=k=>choose(countryPoints.get(k),t)?.[0];
            const inside=y=>t<=y&&y<t+windowSize;
            for(basis of ['auto','lang','eth'])
              for(preferredYear of [null,1884,1897,1898,1900,1908,1909,1910,1911,1912,1914,1926,1927]){
                const kars=date('TR-KAR-EDU'),erivan=date('AM-EDU'),empire=full&&date('RU')===1897;
                if(kars&&(empire||date('TR-KAR')||date('TR')||date('AM')===1926||date('GE')===1926))return false;
                if(erivan&&(empire||date('AM')))return false;
                if(basis==='lang'){
                  if(kars||erivan||!full&&inside(1897)&&!date('TR-KAR'))return false;
                }else if(inside(preferredYear)){
                  if([1884,1898,1900,1908,1909,1910,1911,1912,1914].includes(preferredYear)&&kars!==preferredYear)
                    return false;
                  if([1908,1914].includes(preferredYear)&&erivan!==preferredYear)return false;
                }
              }
          }
        }
        setCountryDetail(null);
        windowSize=20;offsetYear=0;basis='auto';preferredYear=null;
        return true
    }""")
    # A shifted window can include Poland's interwar or postwar totals,
    # wartime Slovakia, its disjoint southern strip, and the 1950 census.
    assert ev("""()=>{
        try{
          for(windowSize of [5,10,20])for(let t=1881;t<=1945;t++){
            offsetYear=t%windowSize;
            const date=k=>choose(countryPoints.get(k),t)?.[0];
            const inside=y=>t<=y&&y<t+windowSize;
            for(basis of ['auto','lang','eth'])for(preferredYear of [null,1900,1930,1939,1940,1941,1945,1946,1950,1959]){
              if(date('CZ')&&(date('CZ-BOH')||date('CZ-BOR')))return false;
              if(inside(1900)&&basis!=='eth'&&preferredYear===1900&&
                 (date('CZ-BOH')!==1900||date('SK')!==1900))return false;
              if(inside(1945)&&basis!=='lang'&&preferredYear===1945&&date('CZ-BOR')!==1945)return false;
              if(date('SK')&&(date('SK-WAR')||date('SK-S'))||date('SK-WAR')&&date('PL'))return false;
              if(date('UA-ZAK')&&date('UA')>=1945)return false;
              if(inside(1940)&&preferredYear===1940&&basis!=='lang'&&date('SK-WAR')!==1940)return false;
              if(inside(1941)&&preferredYear===1941&&basis!=='eth'&&
                 (date('SK-S')!==1941||date('UA-ZAK')!==1941))return false;
              if(t===1940&&windowSize===10&&basis==='auto'&&preferredYear===null&&
                 (date('PL')!==1946||date('SK-S')!==1941||date('UA-ZAK')!==1941||date('CZ-BOR')!==1945))return false;
              if(t===1930&&windowSize===20&&basis==='auto'&&preferredYear===null&&
                 (date('UA')!==1939||date('UA-ZAK')!==1941))return false
            }
          }
          return true
        }finally{basis='auto';preferredYear=null;offsetYear=0;windowSize=20}
    }""")
    # Riga and the 1881 Estonian counties can displace the overlapping
    # Russian return. Check the empire and constituent versions.
    assert ev("""()=>{
        try{
          for(const full of [false,true]){
            setCountryDetail(full?'RU':null,1897);
            for(windowSize of [5,10,20])for(let t=1880;t<=1881;t++){
              offsetYear=t%windowSize;
              const date=k=>choose(countryPoints.get(k),t)?.[0];
              for(basis of ['auto','lang'])for(preferredYear of [null,1881,1897]){
                const early=windowSize<20||preferredYear===1881;
                if(early){
                  if(date('LV-RIG')!==1881||date('EE')!==1881||date('LV')||full&&date('RU'))return false
                }else if(date('LV-RIG')||date('EE')===1881||date('RU')!==1897||
                         !full&&(date('LV')!==1897||date('EE')!==1897))return false
              }
            }
          }
          return true
        }finally{setCountryDetail(null);basis='auto';preferredYear=null;offsetYear=0;windowSize=20}
    }""")
    # Students fill the missing decade. A population census takes precedence
    # unless the academic year is selected. Moscow has a more local register.
    assert ev("""codes=>{
        try{
          for(windowSize of [5,10,20])for(let t=1961-windowSize;t<=1960;t++){
            offsetYear=t%windowSize;
            for(basis of ['auto','lang','eth'])for(const code of codes){
              const points=[countryPoints.get(code),countryPoints.get(code+'-UNI')];
              if(code==='RU')points.push(countryPoints.get('RU-MOS-EDU'));
              const dates=points.flatMap(p=>p[5].filter(r=>r[0]>=t&&r[0]<t+windowSize&&matchMeasure(r)).map(r=>r[0]));
              for(preferredYear of [null,...dates]){
                const rows=points.map(p=>choose(p,t)).filter(Boolean);
                const censuses=dates.filter(y=>y!==1960&&y!==1967);
                const expected=preferredYear??(censuses.length?Math.max(...censuses):dates[0]);
                if(rows.length!==Number(!!dates.length)||rows[0]?.[0]!==expected)return false
              }
            }
          }
          return true
        }finally{basis='auto';preferredYear=null;offsetYear=0;windowSize=20}
    }""", list(universities))
    # No school can appear with an enclosing register. Check all shifts
    # containing 1967, including those with two wider Barcelona returns.
    assert ev("""()=>{
        try{
          const sets=[['ES-BCN-EDU','ES-BCN','ES-CAT'],['SE-STO-EDU','SE-EDU'],['RU-MOS-EDU','RU-UNI','RU']];
          for(windowSize of [5,10,20])for(let t=1968-windowSize;t<=1967;t++){
            offsetYear=t%windowSize;
            for(basis of ['auto','lang','eth'])for(const codes of sets){
              const points=codes.map(k=>countryPoints.get(k));
              const eligible=points.map(p=>p[5].filter(r=>r[0]>=t&&r[0]<t+windowSize&&matchMeasure(r)));
              const dates=eligible.flat().map(r=>r[0]);
              for(preferredYear of [null,...dates]){
                const rows=points.map(p=>choose(p,t)).filter(Boolean);
                if(!dates.length){if(rows.length)return false;continue}
                const wider=eligible.slice(1).flat().map(r=>r[0]);
                const best=preferredYear??(codes[0]==='RU-MOS-EDU'&&eligible[2].length?
                  Math.max(...eligible[2].map(r=>r[0])):wider.length?Math.max(...wider):1967);
                if(rows.length!==1||rows[0][0]!==best)return false;
                if(basis!=='eth'&&choose(countryPoints.get('ES-MAD-EDU'),t)?.[0]!==1967)return false
              }
            }
          }
          return true
        }finally{basis='auto';preferredYear=null;offsetYear=0;windowSize=20}
    }""")
    # A Greek census before the transfer excludes the islands. A later
    # one must replace them. Check the eastern Estonian border as well.
    assert ev("""()=>{
        try{
          for(windowSize of [5,10,20])for(let t=1928;t<=1947;t++){
            offsetYear=t%windowSize;
            const date=k=>choose(countryPoints.get(k),t)?.[0];
            const inside=y=>t<=y&&y<t+windowSize;
            for(basis of ['auto','lang','eth'])for(preferredYear of [null,1928,1941,1947,1951,1959]){
              if(inside(1947)&&basis!=='eth'){
                const national=inside(1951)&&preferredYear!==1947;
                if(date('GR-DOD')!==(national?undefined:1947))return false;
                if(date('GR')!==(national?1951:inside(1928)?1928:undefined))return false
              }
              if(inside(1941)&&inside(1959)&&basis!=='lang'){
                if(preferredYear===1941){
                  if(date('EE')!==1941||date('RU'))return false
                }else if(date('EE')!==1959||date('RU')!==1959)return false
              }
            }
          }
          return true
        }finally{basis='auto';preferredYear=null;offsetYear=0;windowSize=20}
    }""")
    # Test all shifted 20-year windows that cross a change in reporting unit.
    assert ev("""()=>{
        const towns=['AZ-BAK','EE-TAL','LV-RIG'],districts=['BY-GRO','LT-VIL','PL-BIA'];
        for(const full of [false,true]){
          setCountryDetail(full?'RU':null,1897);
          for(let start=1894;start<=1916;start++){
            offsetYear=start%20;
            const observed=code=>choose(countryPoints.get(code),start)?.[0];
            for(basis of ['auto','lang','eth'])for(preferredYear of [null,1897,1910,1913,1916,1920,1921,1922,1926,1931]){
              const empire=observed('RU')===1897&&full;
              if(observed('PL')===1921&&['PL-GAL','UA-GAL',...districts].some(observed))return false;
              if(start>=1902&&preferredYear===1921&&basis!=='lang'&&observed('PL')!==1921)return false;
              for(const [town,unit] of [['AZ-BAK','AZ'],['EE-TAL','EE'],['LV-RIG','LV']]){
                if(observed(town)&&(empire||observed(unit)))return false;
              }
              const local=districts.filter(observed).length;
              if(local&&(local!==3||empire||observed('LT')===1897||observed('BY')===1897||observed('PL')===1931))
                return false;
              if(basis==='lang'&&(towns.some(observed)||local))return false;
              if(basis!=='lang'&&preferredYear===1916&&start>=1897&&local!==3)return false;
              if(basis!=='lang'&&preferredYear===1913&&start<=1913&&!towns.every(observed))return false;
              if(basis==='auto'&&start===1912&&!preferredYear&&(local||towns.some(observed)||observed('PL')!==1931))
                return false;
            }
          }
        }
        setCountryDetail(null);
        basis='auto';
        return true
    }""")
    # Banat was divided differently on opposite sides of the border.
    # Keep both unaffected regions when the later return wins the overlap.
    assert ev("""()=>{
        try{
          for(windowSize of [5,10,20])for(const date of [1920,1989]){
            for(let t=date+1-windowSize;t<=date;t++){
              offsetYear=t%windowSize;
              const row=k=>choose(countryPoints.get(k),t)?.[0];
              for(basis of ['auto','lang','eth'])for(preferYugoslavTotal of [false,true])
                for(preferredYear of [null,1920,1921,1930,1931,1977,1989,1992]){
                  if(date===1989){
                    const census=row('RO'),students=row('RO-UNI');
                    if(students&&census)return false;
                    if(basis!=='lang'&&(!census||preferredYear===1989)&&students!==1989)return false;
                    if(students&&preferredYear!==1989&&(t<=1977||t+windowSize>1992))return false;
                    continue
                  }
                  const ro=row('RO'),west=row('RO-LB'),south=row('RO-TM'),east=row('RO-TR');
                  const banat=row('YU')||row('YU-BBB')||row('RS')===1931;
                  if(south&&banat||ro&&(west||south||east)||east!==west)return false;
                  if(basis!=='lang'&&(!ro||preferredYear===1920)){
                    if(east!==1920||!(south||banat))return false;
                    if(preferredYear===1920&&south!==1920)return false
                  }
                }
            }
          }
          return true
        }finally{windowSize=20;offsetYear=0;basis='auto';preferredYear=null;preferYugoslavTotal=false}
    }""")
    # A full republic hides its child. A remainder must always have its
    # counterpart, even across a competing 1915 district or 1939 census.
    assert ev("""()=>{
        for(const full of [null,'RU','UA']){
          setCountryDetail(full,1926);
          for(windowSize of [5,10,20])for(let t=1927-windowSize;t<=1926;t++){
            offsetYear=t%windowSize;
            const row=k=>choose(countryPoints.get(k),t);
            for(basis of ['auto','lang','eth'])for(preferredYear of [null,1915,1926,1930,1939]){
              for(const [parent,child] of [['RU','KZ'],['UA','MD-MAS']]){
                const big=row(parent),small=row(child);
                if((small?.[0]===1926)!==(big?.[2]==='CT'+parent+'1926Nrest'))return false;
                if(big?.[0]===1926&&(parent===full?small:small?.[0]!==1926))return false;
                if(preferredYear===1926&&basis!=='lang'&&big?.[0]!==1926)return false;
              }
              if(t+windowSize>1930&&preferredYear===1926&&basis!=='lang'&&row('MD')?.[0]!==1930)return false;
            }
          }
        }
        setCountryDetail(null);
        windowSize=20;basis='auto';preferredYear=null;
        return true
    }""")
    assert ev("""()=>{
        for(let start=1902;start<=1931;start++){
          offsetYear=start%20;
          for(const focus of [null,1910,1921,1923,1926,1931,1948]){
            preferredYear=focus;
            const used=new Map(currentRegions().map(p=>[p.region,choose(p,start)]));
            if(used.get('YU')&&territorialReturns.YU.some(k=>used.get(k)))return false;
            if(used.get('AT')&&used.get('AT-KTN'))return false;
            if(start===1905&&(!used.get('AT-BGL')||!(focus===1910?used.get('AT'):used.get('AT-KTN'))))return false;
            if(start===1905&&focus===1910&&(!used.get('ME-KOT')||used.get('YU')))return false;
            if((start===1905||start===1920)&&focus===1921){
              if(used.get('YU')||used.get('ME-KOT'))return false;
              if([...kingdomUnits].some(k=>used.get(k)?.[0]!==1921))return false;
              if([...kingdomUnits].reduce((n,k)=>n+used.get(k)[3],0)!==11984911)return false;
            }
            if(start===1920&&focus===1931&&[...yugoslavUnits].some(k=>used.get(k)?.[0]!==1931))return false;
            if(used.get('RU')?.[0]===1926&&used.get('KZ')?.[0]!==1926)return false;
            if(start===1920&&focus===1926&&used.get('RU')?.[0]!==1926)return false;
          }
        }
        openFeatured('countries-1940');
        return true
    }""")
    page.click('[data-layout=modern]')
    assert ev("regionalView()&&!countryView()&&mapped.length>0&&mapped.every(a=>a.r[2].startsWith('RG'))")
    assert ev("""()=>{
        const regional=regionPoints[9][5];
        return countryPoints.get('AT-BGL')[5].every(r=>{
          const local=regional.find(x=>x[0]===r[0]);
          const groups=x=>JSON.stringify(pairs(x[4]).sort());
          return local&&r[1]===local[1]&&r[3]===local[3]&&groups(r)===groups(local);
        })
    }""")
    page.click('[data-layout=countries]')
    assert ev("countryView()&&mapped.length>0&&mapped.every(a=>a.r[2].startsWith('CT'))")
    # There are provincial returns on both sides of the school year.
    assert ev("""()=>{
        const province=countryPoints.get('AT-KTN'),schools=countryPoints.get('AT-KTN-EDU');
        const prior=[grouped,windowSize,offsetYear,preferredYear,basis];
        try{
          grouped=true;
          for(windowSize of [5,10,20])for(let t=1950-windowSize;t<=1949;t++){
            offsetYear=t%windowSize;
            for(basis of ['auto','lang','eth'])for(preferredYear of [null,1939,1949,1951]){
              const census=province[5].some(r=>r[0]>=t&&r[0]<t+windowSize&&matchMeasure(r));
              const school=basis!=='eth'&&(!census||preferredYear===1949);
              if(!!choose(schools,t)!==school||!!choose(province,t)!==(census&&!school))return false
            }
          }
          return true
        }finally{[grouped,windowSize,offsetYear,preferredYear,basis]=prior}
    }""")
    page.click('#pies')
    page.wait_for_selector('#loading',state='hidden',timeout=150000)
    assert ev("!regionalView()&&mapped.length>0&&mapped.every(a=>!a.r[2].startsWith('CT'))")
    page.click('#regional')
    ev("openFeatured('country-AT-1880-U')")
    page.click('#download')
    with page.expect_download() as save:
        page.click('#saveHistory')
    with open(save.value.path(), encoding='utf-8-sig') as file:
        exported = list(csv.DictReader(file))
    assert all(r['unit'] == 'Country or constituent' and r['atlas_id'] == 'country-AT' for r in exported)
    assert sum(int(r['count']) for r in exported if r['place'].startswith('Cisleithania')) == 21794231
    page.click('[data-evidence=surveys]')
    assert ev("surveyView()&&selected.region==='AT'&&$('samples').hidden&&$('sizeRow').hidden")
    for start in windows:
        page.goto(base + '#surveys-' + str(start))
        page.wait_for_function('t=>surveyView()&&grouped&&windowSize===20&&firstYear(year)===t&&!dirty&&!drawId', arg=start)
        got = ev("mapped.map(({p,r,outline,parts})=>p.layout==='surveys'&&!outline&&!parts?r[2]:'unexpected')")
        expected = [f'SV{k}{max(v)}' for (k,t),v in survey_markers.items() if t == start]
        if start < 1960:
            expected.append('CRIT-USE' + str({1880: 1894, 1900: 1911, 1920: 1921, 1940: 1948}[start]))
        elif start >= 1980:
            expected.remove({1980: 'SVIT1995', 2000: 'SVIT2012', 2020: 'SVIT2023'}[start])
        if start in (1920, 1940):
            expected += [f'CRFR-{area}{1936 if start == 1920 else 1946}' for area in ('BR', 'HR', 'MOS')]
        if start == 1920:
            expected += ['CRDK-AAB1925', 'CRES-NAV1935', 'CRLT-KLA1932']
        if start == 1880:
            expected += ['CRES-NAV1884', 'CRPT-MIR1890', 'CRNL-FRY1890', 'CRFR-FIN1890', 'CRXK-PZR1887', 'CRLU-DON1880', 'CRAL-LIN1897']
        if start == 1940:
            expected += ['CRLV-REG1943', 'CRPT-POR-EDU1955', 'CRIE-BEL1956', 'CRIE-BAL1956', 'CRIE-CAS1956']
        if start == 1960:
            expected += ['CRES-NAV1975', 'CRAD-USE1975']
        if start == 2000:
            expected.remove('SVUA-HOME2006')
            expected.append('CRMC2016')
        if start == 1980:
            expected += ['CRMC1991', 'CRSM-USE1993']
        active_models = {}
        for y, block in controls.items():
            for code in block:
                if start <= y < start + 20 and not any(s[2:4] == code[:2] for s in expected):
                    active_models[code[:2]] = max((y, code), active_models.get(code[:2], (0, '')))
        expected += [f'CR{k}-EST{y}' for y, k in active_models.values()]
        assert sorted(got) == sorted(expected), (start, got, expected)
        assert ev("tileByPlace.size===0&&mapped.length===new Set(mapped.map(a=>a.p.region)).size")
        # A nearby label or an overlapping ring must not take another
        # survey's click. Check the same view at phone width as well.
        desktop = page.viewport_size
        for size in (desktop, {'width': 390, 'height': 844}):
            page.set_viewport_size(size)
            page.wait_for_function("W===$('map').getBoundingClientRect().width&&!dirty&&!drawId&&!motion&&!timeTween")
            assert ev("hit.length") == len(expected)
            assert ev("hit.filter(a=>at(a.x,a.y)?.p!==a.p).map(a=>a.p.region)") == []
        page.set_viewport_size(desktop)
        page.wait_for_function("W===$('map').getBoundingClientRect().width&&!dirty&&!drawId")
    for i in range(0, len(survey_links), 20):
        failures = ev("""batch=>{
          const bad=[];
          for(const [hash,[meta,shares]] of batch){
            openFeatured(hash);
            const r=choose(selected,year);
            const shown=pairs(r[4]).map(([k,v])=>[label(k,r[1]),v]);
            if(!surveyView()||grouped||hash!=='survey-'+selected.region+'-'+r[0]||
               !mapped.some(a=>a.r===r&&a.p===selected)||shareBase(r)!==100||
               JSON.stringify([db.ext[r[2]][1],question(r),r[3],source(r)[1]])!==JSON.stringify(meta)||
               shown.length!==Object.values(shares).filter(v=>v>0).length||
               shown.length!==document.querySelectorAll('.surveyBar').length||
               shown.some(([k,v])=>shares[k]!==v))
              bad.push([hash,shown.filter(([k,v])=>shares[k]!==v)]);
          }
          return bad
        }""", list(survey_links.items())[i:i+20])
        assert not failures, failures
    assert ev("""entries=>entries.every(([hash,meta])=>{
        openFeatured(hash);
        const r=choose(selected,year);
        const [n,kind,scope]=({
          'IT-USE':year<1900?[1,'Language estimate','Kingdom of Italy · one language group']:
            year===1948?[1,'Language estimate','Italy · around 1948']:
            [1,'Census percentage',year===1921?'Kingdom of Italy · people present':'Kingdom of Italy · census households'],
          'AD-USE':year===1975?[2,'Language estimate','Andorra · 1975 estimate']:
            [1,'Language estimates','Andorra · 1986 estimates'],
          'SM-USE':[1,'Language estimate','San Marino · 1993 estimate'],
          'ES-NAV':{1884:[1,'Historical estimate','Navarre · historical estimate'],
                    1935:[1,'Historical reconstruction','Navarre · historical reconstruction'],
                    1975:[2,'Published survey result','Navarre · regional survey result']}[year],
          'PT-MIR':[3,'Historical estimate','Miranda · locally born residents'],
          'NL-FRY':[3,'Language area estimate','Friesland · residence only'],
          'SM-PRI':[1,'School report','Primary pupils · 2001–02'],
          'PL-RUM':[2,'Local survey','Rumia · 1987–88 study'],
          'IE-BEL':[3,'Household inquiry','Belmullet · Gaeltacht portion only'],
          'IE-BAL':[3,'Household inquiry','Ballina · Gaeltacht portion only'],
          'IE-CAS':[3,'Household inquiry','Castlebar · Gaeltacht portion only'],
          'MC':{1988:[2,'Language estimates','Monaco · 1988 estimates'],
                1991:[1,'Language estimate','Monaco · 1991 estimate'],
                2008:[1,'Census percentage','Monaco · 2008 census'],
                2016:[1,'OIF questionnaire','Monaco · national estimate']}[year],
          'LT-KLA':[1,'Regional estimate','Klaipėda region · 1932'],
          'LV-REG':[1,'Wartime registration','Latvia · 1943 register'],
          'AL-LIN':[1,'Village estimate','Lin · 1894–1897'],
          'LU-DON':[1,'Local language study','Luxembourg · two villages'],
          'XK-PZR':[1,'Household comparison','Prizren · two Orthodox house counts'],
          'DK-AAB':[1,'Family language count','Denmark · families in one town'],
          'FR-FIN':[3,'Court records','Finistère · 300 court participants'],
          'PT-POR-EDU':[1,'School report','Porto · 181 pupils']
        })[selected.region]||[3,'Census percentage','France · departmental census'];
        return surveyView()&&!grouped&&hash===selected[6]+'-'+year&&censusRate(r[2])&&
          JSON.stringify([db.ext[r[2]][1],question(r),r[3],source(r)[1],r[4][1]])===JSON.stringify(meta)&&
          mapped.filter(a=>censusRate(a.r[2])&&!a.p.region.endsWith('-EST')).length===n&&mapped.every(a=>shareBase(a.r)===100)&&
          mapped.filter(a=>!censusRate(a.r[2])).map(a=>a.r[2]).join()===({1988:'SVIT-HOME1988',1935:'SVNL-ZVL1935',1955:'SVNL1955',1956:'SVSE-TOR1956',1993:'SVTR1993',2002:'SVUA2002',2008:'SVAL2008,SVUA2008',2016:'SVTR2016'}[year]||'')&&
          document.querySelector('.surveyBar i').style.width===meta[4]+'%'&&
          $('detail').textContent.includes(kind)&&$('detail').textContent.includes(scope)&&
          !/interviews|survey percentages|NaN|null/.test($('detail').textContent)
    })""", [(k, v) for k, v in rate_links.items() if k not in estimates])
    assert ev("""entries=>entries.every(([hash,meta,values])=>{
        openFeatured(hash);
        const r=choose(selected,year);
        return surveyView()&&!grouped&&hash===selected[6]+'-'+year&&censusRate(r[2])&&
          JSON.stringify([db.ext[r[2]][1],question(r),r[3],source(r)[1],r[4][1]])===JSON.stringify(meta)&&
          JSON.stringify(pairs(r[4]).map(pair=>pair[1]))===JSON.stringify(values)&&
          document.querySelectorAll('.surveyBar').length===values.length&&
          $('detail').textContent.includes(year===1989?'Administrative estimate':
            selected.region==='YU-EST'?'Displacement estimate':
            selected.region==='MK-EST'?'Local demographic estimate':'Demographic estimate')&&
          !/interviews|NaN|null/.test($('detail').textContent)
    })""", [(k, rate_links[k], list(shares.values())) for k, shares in estimates.items()])
    page.goto(base + '#surveys-1980')
    page.wait_for_function('surveyView()&&grouped&&firstYear(year)===1980&&!dirty&&!drawId')
    # A model and a direct observation can never share the map. Test
    # shifted periods too, including a preferred survey or estimate date.
    assert ev("""()=>{
        try{
          const all=currentRegions();
          for(const [code,models] of percentageModels){
            const direct=all.filter(p=>!models.includes(p)&&p.region.split('-')[0]===code);
            for(const [date] of models.flatMap(p=>p[5]))for(windowSize of [5,10,20])
              for(let start=date-windowSize+1;start<=date;start++){
                offsetYear=start%windowSize;
                for(basis of ['auto','lang','eth']){
                  const dates=p=>p[5].filter(r=>r[0]>=start&&r[0]<start+windowSize&&matchMeasure(r)).map(r=>r[0]);
                  const reported=direct.flatMap(dates),estimates=models.flatMap(dates);
                  for(preferredYear of [null,...estimates,...reported]){
                    const chosen=models.map(p=>choose(p,start)).filter(Boolean),other=direct.some(p=>choose(p,start));
                    const use=estimates.includes(preferredYear)||!reported.length&&estimates.length>0;
                    if(chosen.length!==Number(use)||other!==(!use&&!!reported.length))return false;
                    if(use&&chosen[0][0]!==(preferredYear??Math.max(...estimates)))return false;
                    if(use&&code==='MK'&&chosen[0][0]===1900&&chosen[0][2]!=='CRMK-NATIONAL-EST1900')return false
                  }
                }
              }
          }
          return true
        }finally{basis='auto';preferredYear=null;offsetYear=0;windowSize=20}
    }""")
    assert ev("""()=>{
        const lu=()=>currentRegions().filter(p=>p.region.split('-')[0]==='LU')
          .map(p=>choose(p,1980)?.[2]).filter(Boolean).join();
        try{
          for(windowSize of [10,20]){
            preferredYear=null;
            if(lu()!==(windowSize===10?'SVLU1987':'SVLU1995'))return false;
            preferredYear=1980;
            if(lu()!=='CRLU-DON1980')return false
          }
          return true
        }finally{preferredYear=null;windowSize=20}
    }""")
    page.goto(base + '#rate-DK-AAB-1925')
    page.wait_for_function("!grouped&&year===1925&&selected.region==='DK-AAB'&&!dirty&&!drawId")
    assert ev("""()=>{
        const [m]=markerLayout();
        tooltip(m.x,m.y);
        return selected[3]===9.44&&selected[4]===55.03&&$('hint').textContent.includes('Family language count')&&
          !$('detail').textContent.includes('department')&&$('source').textContent.includes('no family count')
    }""")
    page.goto(base + '#surveys-1920')
    page.wait_for_function('surveyView()&&grouped&&firstYear(year)===1920&&!dirty&&!drawId')
    page.click('#download')
    with page.expect_download() as save:
        page.click('#saveView')
    with open(save.value.path(), encoding='utf-8-sig') as file:
        interwar = list(csv.DictReader(file))
    profiles = [r for r in interwar if r['series'] == 'NL-ZVL']
    assert len(profiles) == 5 and all(r['interviews'] == '100' and r['year'] == '1935' for r in profiles)
    assert sum(float(r['share_percent']) for r in profiles) == 100
    stories = [r for r in interwar if r['series'] == 'SM-EAST']
    assert len(stories) == 3 and all(r['interviews'] == '17' and r['year'] == '1929' for r in stories)
    assert round(sum(float(r['share_percent']) for r in stories), 2) == 99.99
    interwar = [r for r in interwar if r['series'] not in ('NL-ZVL', 'SM-EAST')]
    assert all(r['interviews'] == '' for r in interwar)
    assert Counter(r['series'] for r in interwar if r['series'].endswith('-EST')) == {
        'AT-EST': 8, 'UA-EST': 16, 'MK-NATIONAL-EST': 6}
    interwar = [r for r in interwar if not r['series'].endswith('-EST')]
    assert len(interwar) == 7
    assert {(r['series'], int(r['year'])) for r in interwar} == {
        ('IT-USE', 1921), ('DK-AAB', 1925), ('LT-KLA', 1932), ('ES-NAV', 1935),
        ('FR-MOS', 1936), ('FR-BR', 1936), ('FR-HR', 1936)}
    [aabenraa] = [r for r in interwar if r['series'] == 'DK-AAB']
    assert aabenraa['source_type'] == 'Family language count' and float(aabenraa['share_percent']) == 20
    page.goto(base + '#rate-FR-MOS-1946')
    page.wait_for_function("!grouped&&year===1946&&selected.region==='FR-MOS'&&!dirty&&!drawId")
    marks = ev("""()=>{
        const bounds=$('symbols').getBoundingClientRect();
        return markerLayout().map(m=>[m.p.region,m.x+bounds.left,m.y+bounds.top,m.radius])
    }""")
    assert len(marks) == 3
    for code, x, y, radius in marks:
        assert all((x-u)**2+(y-v)**2 > (radius+r)**2 for other, u, v, r in marks if other != code)
        page.mouse.move(x, y)
        assert 'Census percentage' in page.locator('#hint').inner_text()
        page.mouse.click(x, y)
        assert ev("selected.region") == code
    page.goto(base + '#surveys-1940')
    page.wait_for_function('surveyView()&&grouped&&firstYear(year)===1940&&!dirty&&!drawId')
    assert ev("""()=>{
        try{
          for(let t=1943;t<=1946;t++)for(preferredYear of [null,1946,1950,1962]){
            offsetYear=t%20;
            const fr=currentRegions().filter(p=>p.region.startsWith('FR')&&choose(p,t));
            if(preferredYear===1946?fr.length!==3||fr.some(p=>p.region==='FR'):
               fr.length!==1||fr[0].region!=='FR')return false
          }
          return true
        }finally{preferredYear=null;offsetYear=0}
    }""")
    page.click('#download')
    with page.expect_download() as save:
        page.click('#saveView')
    with open(save.value.path(), encoding='utf-8-sig') as file:
        early = list(csv.DictReader(file))
    assert {r['series'] for r in early} == {
        'FR-BR', 'FR-HR', 'FR-MOS', 'DK', 'NL', 'PT-POR-EDU', 'IE-BEL', 'IE-BAL', 'IE-CAS', 'SE-TOR', 'LV-REG', 'IT-USE'
    } | {code + '-EST' for code, t in new_rate_windows if t == 1940 and code not in ('FR', 'NL', 'DK', 'PT', 'IE', 'SE', 'IT')}
    assert {r['series']: float(r['share_percent']) for r in early if r['series'].startswith('IE-')} == {
        'IE-BAL': 11, 'IE-BEL': 19, 'IE-CAS': 58}
    [porto] = [r for r in early if r['series'] == 'PT-POR-EDU']
    assert porto['source_type'] == 'School report' and float(porto['share_percent']) == 75
    assert all(r['interviews'] == {'NL': '1064', 'SE-TOR': '838'}.get(r['series'], '') for r in early)
    assert sorted(float(r['share_percent']) for r in early if r['source_type'] == 'Census percentage') == [65.2, 68.2, 80.8]
    page.goto(base + '#survey-DK-1950')
    page.wait_for_function("!grouped&&surveyView()&&year===1950&&selected.region==='DK'&&!dirty&&!drawId")
    assert ev("""()=>{
        const m=markerLayout().find(a=>a.p===selected);
        tooltip(m.x,m.y);
        return mapped.length===1&&[$('hint'),$('detail')].every(node=>
          node.textContent.includes('Sample size unreported')&&!/null|NaN|0 interviews/.test(node.textContent))
    }""")
    # Multiple Italian questions share a point. Every shifted window
    # must yield just one set of percentages, including in an export.
    assert ev("""()=>{
        const italy=currentRegions().filter(p=>p.region.split('-')[0]==='IT');
        try{
          grouped=true;
          for(windowSize of [5,10,20])for(let t=1880;t<=2024;t++){
            offsetYear=t%windowSize;
            for(basis of ['auto','lang','eth']){
              const available=italy.flatMap(p=>p[5].filter(r=>
                r[0]>=t&&r[0]<t+windowSize&&matchMeasure(r)).map(r=>r[0]));
              for(preferredYear of [null,...available]){
                const rows=italy.map(p=>choose(p,t)).filter(Boolean);
                if(rows.length!==Number(!!available.length))return false;
                if(preferredYear&&rows[0][0]!==preferredYear)return false
              }
            }
          }
          return true
        }finally{grouped=false;basis='auto';preferredYear=null;offsetYear=0;windowSize=20}
    }""")
    # Both links must be usable without showing two markers for one place.
    for y, first, second in [(1988, 'IT-HOME', 'IT'), (1995, 'IT-HOME', 'IT'),
                             (2006, 'UA-HOME', 'UA'), (1900, 'MK-EST', 'MK-NATIONAL-EST')]:
        prefix, catalogue = ('rate', rate_links) if y == 1900 else ('survey', survey_links)
        page.goto(base + f'#{prefix}-{first}-{y}')
        for i, marker in enumerate((first, second, first)):
            page.wait_for_function('a=>surveyView()&&!grouped&&year===a[0]&&selected.region===a[1]&&!dirty&&!drawId',
                                   arg=[y, marker])
            assert ev("k=>mapped.filter(a=>a.p.region.split('-')[0]===k).map(a=>a.p.region)", first[:2]) == [marker]
            meta = catalogue[f'{prefix}-{marker}-{y}']
            assert (meta[1] if prefix == 'rate' else meta[0][1]) in page.inner_text('#detail')
            if first == 'IT-HOME':
                assert ev('''()=>{
                    const colors=Array.from(document.querySelectorAll('.surveyBar i'),i=>i.style.background);
                    return colors.length===new Set(colors).size
                }''')
            if i < 2:
                page.click('#alternateSurvey')
    page.goto(base + '#survey-DK-TON-1971')
    page.wait_for_function("surveyView()&&selected.region==='DK-TON'&&year===1971&&!dirty&&!drawId")
    assert ev("""mapped.length===1&&$('detail').textContent.includes('637 respondents · ages 21+')&&
        $('source').textContent.includes('seven nearby municipalities')&&
        document.querySelector('.surveyBar i').style.width==='94%'""")
    page.goto(base + '#survey-NL-1955')
    page.wait_for_function("!grouped&&surveyView()&&year===1955&&selected.region==='NL'&&!dirty&&!drawId")
    assert ev("""mapped.map(a=>a.r[2]).sort().join()==='CRHU-EST1955,CRPT-POR-EDU1955,SVNL1955'&&
        $('detail').textContent.includes('Franeker')&&
        $('detail').textContent.includes('1,064 pupils')&&responseTotal(choose(selected,year)[4])===128""")
    page.click('.surveyDates [data-y="1962"]')
    assert ev("""year===1962&&mapped.length===5&&$('detail').textContent.includes('Foreign languages understood')&&
        $('detail').textContent.includes('779 interviews · ages 20+')&&responseTotal(choose(selected,year)[4])>100""")
    page.click('.surveyDates [data-y="1967"]')
    assert ev("""year===1967&&mapped.length===1&&$('detail').textContent.includes('Friesland')&&
        $('detail').textContent.includes('800 respondents · ages 12+')&&responseTotal(choose(selected,year)[4])===100""")
    for code, scope, limit in [('LV', '2,873 pupils · grade 8', '61%'), ('LT', '2,361 pupils · start of grade 9', '87%'),
                               ('MD', '3,711 pupils · grade 8', 'Moldavian and Russian')]:
        ev(f"openFeatured('survey-{code}-1999')")
        assert scope in page.inner_text('#detail') and limit in page.inner_text('#source')
        assert ev("mapped.map(a=>a.p.region).sort()") == ['AD', 'LT', 'LV', 'MD']
        assert ev("choose(selected,year)[1]==='U'&&responseTotal(choose(selected,year)[4])===100")
    page.goto(base + '#survey-DE-1994')
    page.wait_for_function("!grouped&&surveyView()&&year===1994&&selected.region==='DE'&&!drawId&&!dirty")
    assert ev("""mapped.length===14&&['SVRU1994','SVUA1994'].every(id=>mapped.some(a=>a.r[2]===id))&&
        $('detail').textContent.includes('2,086 interviews')&&
        document.querySelector('.surveyBar i').style.width==='97%'""")
    page.click('.surveyDates [data-y="1987"]')
    assert ev("""year===1987&&mapped.length===10&&$('detail').textContent.includes('West Germany')&&
        $('detail').textContent.includes('957 interviews')&&$('detail').textContent.includes('conversation')&&
        document.querySelector('.surveyBar i').style.width==='35%'""")
    page.click('.surveyDates [data-y="1995"]')
    assert ev("""mapped.length===21&&choose(selected,year)[3]===2208&&
        document.querySelector('.surveyBar i').style.width==='96%'""")
    page.goto(base + '#survey-PL-MIE-1977')
    page.wait_for_function("surveyView()&&selected.region==='PL-MIE'&&year===1977&&!dirty&&!drawId")
    assert ev("""mapped.length===1&&selected[3]===18.02&&selected[4]===54.34&&
        $('detail').textContent.includes('38 pupils')&&$('source').textContent.includes('One class')&&
        document.querySelector('.surveyBar i').style.width==='89.5%'""")
    assert ev("""()=>{
        try{
          grouped=true;windowSize=20;
          for(let t=1976;t<=1977;t++)for(preferredYear of [null,1977,1995]){
            offsetYear=t%20;
            const pl=['PL','PL-MIE'].filter(code=>choose(surveyPoints.get(code),t));
            if(pl.length!==1||pl[0]!== (preferredYear===1977?'PL-MIE':'PL'))return false
          }
          return true
        }finally{grouped=false;preferredYear=null;offsetYear=0}
    }""")
    assert ev("""()=>{
        const pl=()=>['PL','PL-RUM'].filter(code=>choose(surveyPoints.get(code),1980)).join();
        try{
          grouped=true;offsetYear=0;windowSize=10;
          if(pl()!=='PL-RUM')return false;
          windowSize=20;
          if(pl()!=='PL')return false;
          preferredYear=1988;
          return pl()==='PL-RUM'
        }finally{grouped=false;preferredYear=null;offsetYear=0}
    }""")
    page.goto(base + '#survey-PL-1995')
    page.wait_for_function("surveyView()&&selected.region==='PL'&&year===1995&&!dirty&&!drawId")
    assert ev("""$('detail').textContent.includes('1,598 questionnaires · ages 18+')&&
        $('source').textContent.includes('1,564 valid')&&document.querySelector('.surveyBar i').style.width==='99.2%'""")
    page.click('.surveyDates [data-y="2005"]')
    assert ev("year===2005&&choose(selected,year)[3]===1000&&$('detail').textContent.includes('1,000 interviews')")
    page.goto(base + '#survey-AD-1995')
    page.wait_for_function("!grouped&&surveyView()&&year===1995&&selected.region==='AD'&&!drawId&&!dirty")
    assert ev("""mapped.length===21&&$('detail').textContent.includes('42.7%')&&
        $('source').textContent.includes('Govern d’Andorra')&&!$('detail').textContent.includes('Eurobarometer')""")
    page.click('.surveyDates [data-y="2022"]')
    assert ev("year===2022&&choose(selected,year)[3]===747&&$('detail').textContent.includes('44.1%')")
    page.goto(base + '#survey-IS-2009')
    page.wait_for_function("!grouped&&surveyView()&&year===2009&&selected.region==='IS'&&!drawId&&!dirty")
    assert ev("""mapped.length===3&&$('detail').textContent.includes('695 interviews · ages 18–75')&&
        $('source').textContent.includes('Nine people')&&document.querySelector('.surveyBar i').style.width==='97.1%'&&
        markerLayout().some(m=>m.p===selected&&m.x>0&&m.y>0&&m.x<innerWidth&&m.y<innerHeight)""")
    page.goto(base + '#survey-BY-2020')
    page.wait_for_function("!grouped&&surveyView()&&year===2020&&selected.region==='BY'&&!drawId&&!dirty")
    assert ev("""$('detail').textContent.includes('2,004 interviews · ages 16–64')&&
        $('detail').textContent.includes('Belarusian and Russian')&&$('detail').textContent.includes('41%')&&
        $('source').textContent.includes('cities over 20,000')""")
    for t, n, ages, total, lead in [(2023, 1205, '18–65', 131, 73), (2024, 800, '18–64', 138, 71)]:
        page.click(f'.surveyDates [data-y="{t}"]')
        assert ev("""([n,ages,total,lead])=>{
            const r=choose(selected,year);
            return r[3]===n&&responseTotal(r[4])===total&&shareBase(r)===100&&
              $('detail').textContent.includes('ages '+ages)&&$('source').textContent.includes('Shares overlap')&&
              document.querySelectorAll('.surveyBar').length===4&&
              document.querySelector('.surveyBar i').style.width===lead+'%'
        }""", [n, ages, total, lead])
    page.goto(base + '#survey-NO-2021')
    page.wait_for_function("surveyView()&&selected.region==='NO'&&year===2021&&!dirty&&!drawId")
    assert ev("""$('detail').textContent.includes('5,382 pupils · Grade 5')&&
        $('source').textContent.includes('1,673')&&responseTotal(choose(selected,year)[4])===100""")
    for key, shares in speakers.items():
        page.goto(base + '#' + key)
        page.wait_for_function("key=>selected?.[6]+'-'+year===key&&!grouped&&!dirty&&!drawId", arg=key)
        assert ev("""Object.fromEntries(pairs(choose(selected,year)[4]).map(([k,v])=>[groupLabel(k,'U'),v]))""") == shares
        assert page.locator('.surveyBar').count() == len(shares)
        assert 'Ethnologue' in page.inner_text('#source') and 'interviews' not in page.inner_text('#detail')
    page.goto(base + '#survey-SM-EAST-1929')
    page.wait_for_function("!grouped&&surveyView()&&selected.region==='SM-EAST'&&year===1929&&!dirty&&!drawId")
    assert ev("""$('detail').textContent.includes('17 pupils')&&$('source').textContent.includes('Serravalle')""")
    page.click('.surveyDates [data-y="1927"]')
    assert ev("""year===1927&&$('detail').textContent.includes('37 pupils')&&
        document.querySelectorAll('.surveyBar').length===2""")
    assert ev("""()=>{
        const sm=t=>['SM','SM-PRI','SM-EAST','SM-USE'].filter(k=>choose(surveyPoints.get(k),t)).join();
        try{
          grouped=true;offsetYear=0;windowSize=10;
          if(sm(1920)!=='SM-EAST'||sm(1930)!==''||sm(1990)!=='SM-USE'||sm(2000)!=='SM-PRI'||sm(2010)!=='SM')return false;
          for(windowSize of [10,20])for(let t=2003-windowSize;t<=1993;t++){
            offsetYear=t%windowSize;
            for(preferredYear of [null,1993,2002])
              if(sm(t)!==(preferredYear===1993?'SM-USE':'SM-PRI'))return false
          }
          windowSize=20;offsetYear=0;preferredYear=null;
          if(sm(2000)!=='SM')return false;
          preferredYear=2002;
          return sm(2000)==='SM-PRI'
        }finally{grouped=false;preferredYear=null;offsetYear=0}
    }""")
    page.goto(base + '#survey-SM-2023')
    page.wait_for_function("!grouped&&surveyView()&&selected.region==='SM'&&year===2023&&!dirty&&!drawId")
    assert ev("""$('detail').textContent.includes('384 pupils · Grades 2–4')&&
        $('source').textContent.includes('367 of the 384')&&$('detail').textContent.includes('95.6%')&&
        mapped.filter(a=>a.p.region==='SM').length===1&&mapped.some(a=>a.p.region==='IT')&&
        document.querySelectorAll('.surveyBar').length===2""")
    page.goto(base + '#survey-AZ-2023')
    page.wait_for_function("surveyView()&&selected.region==='AZ'&&year===2023&&!dirty&&!drawId")
    assert ev("""$('detail').textContent.includes('1,012 interviews · ages 18+')&&
        $('source').textContent.includes('Assamese')&&$('detail').textContent.includes('98.66%')""")
    page.goto(base + '#survey-BA-2023')
    page.wait_for_function("!grouped&&surveyView()&&year===2023&&selected.region==='BA'&&!drawId&&!dirty")
    assert ev("""$('detail').textContent.includes('Ethnicity survey')&&
        $('detail').textContent.includes('3,000 interviews')&&$('source').textContent.includes('102%')&&
        document.querySelector('.surveyBar i').style.width==='57%'""")
    page.click('#layers')
    page.select_option('#basis', 'eth')
    assert ev("mapped.map(a=>a.r[2])") == ['SVBA2023']
    page.select_option('#basis', 'lang')
    assert ev("mapped.length===31&&mapped.every(a=>a.p.region!=='BA')")
    page.select_option('#basis', 'auto')
    page.click('#settings [data-close]')
    for code, t, sample, limit in [
        ('BA', 2003, '3,313 interviews', 'oversampled'),
        ('AL', 2008, '7,584 interviews · ages 15–49', 'women aged 15–49'),
        ('XK', 2009, '3,992 households · 23,695 residents', 'resident members'),
        ('MK', 2011, '4,018 households · national sample', 'separate survey'),
        ('MK', 2018, '4,082 households · national sample', 'separate survey'),
    ]:
        page.goto(base + f'#survey-{code}-{t}')
        page.wait_for_function('a=>surveyView()&&!grouped&&year===a[1]&&selected.region===a[0]&&!dirty&&!drawId',
                               arg=[code, t])
        assert sample in page.inner_text('#detail') and limit in page.inner_text('#source')
        assert ev("choose(selected,year)[1]==='N'&&mapped.filter(a=>a.p===selected).length===1")
    page.goto(base + '#survey-CH-2024')
    page.wait_for_function("!grouped&&surveyView()&&year===2024&&selected.region==='CH'&&!drawId&&!dirty")
    assert ev("""$('detail').textContent.includes('14,528 interviews')&&
        $('detail').textContent.includes('Weekly language use')&&document.querySelectorAll('.surveyBar').length===9&&
        document.querySelector('.surveyBar i').style.width==='71.9%'&&shareBase(choose(selected,year))===100""")
    page.goto(base + '#survey-UA-2024')
    page.wait_for_function("!grouped&&surveyView()&&year===2024&&selected.region==='UA'&&!drawId&&!dirty")
    assert ev("""mapped.length===4&&$('detail').textContent.includes('2,016 interviews · ages 18+')&&
        $('source').textContent.includes('occupied areas')&&$('detail').textContent.includes('13.1%')&&
        document.querySelector('.surveyBar i').style.width==='78.4%'""")
    page.click('.surveyDates [data-y="2017"]')
    assert ev("""$('source').textContent.includes('Excludes Crimea')&&$('detail').textContent.includes('67.7%')""")
    page.goto(base + '#survey-TR-1993')
    page.wait_for_function("!grouped&&surveyView()&&year===1993&&selected.region==='TR'&&!drawId&&!dirty")
    assert ev("""$('detail').textContent.includes('6,519 interviews')&&
        question(choose(selected,year)).includes('ever-married women aged 15–49')""")
    page.click('.surveyDates [data-y="2003"]')
    assert ev("""$('detail').textContent.includes('8,075 interviews')&&$('detail').textContent.includes('82.6%')""")
    page.click('.surveyDates [data-y="2005"]')
    assert ev("""$('detail').textContent.includes('1,005 interviews · ages 15+')&&
        $('source').textContent.includes('European Commission')""")
    for t, n, total in [(2016, 6989, 94), (2020, 7280, 96)]:
        page.click(f'.surveyDates [data-y="{t}"]')
        assert page.evaluate("""([n,total])=>{
            const r=choose(selected,year);
            return r[3]===n&&responseTotal(r[4])===total&&shareBase(r)===100&&
              $('detail').textContent.includes('ages 18+')&&$('source').textContent.includes('without figures')&&
              document.querySelectorAll('.surveyBar').length===2
        }""", [n, total])
    page.goto(base + '#survey-ES-2005')
    page.wait_for_function("!grouped&&surveyView()&&year===2005&&selected.region==='ES'&&!drawId&&!dirty")
    assert ev("""()=>{
        const a=mapped.find(a=>a.p===selected);
        const m=markerLayout().find(m=>m.p===selected);
        tooltip(m.x,m.y);
        return !$('hint').hidden&&$('hint').textContent.includes('1,025 interviews')&&$('detail').textContent.includes('ages 15+')&&
          !$('hint').querySelector('.line')&&responseTotal(a.r[4])===107&&a.r[3]===1025&&
          document.querySelector('.surveyBar i').style.width==='89%'&&!$('plot')&&
          $('detail').textContent.includes('Answers can overlap')&&$('cens').textContent==='Percentages'
    }""")
    ev("filterKey('es')")
    assert ev("mapped.find(a=>a.p===selected).value===.89")
    page.click('.surveyDates [data-y="2023"]')
    assert ev("year===2023&&$('detail').textContent.includes('first answer only')&&mapped.length===32")
    page.click('#download')
    with page.expect_download() as save:
        page.click('#saveHistory')
    with open(save.value.path(), encoding='utf-8-sig') as file:
        exported = list(csv.DictReader(file))
    assert {r['year'] for r in exported} == {'1987', '1994', '1995', '2005', '2012', '2023'}
    assert [r['share_percent'] for r in exported if r['year']=='1987'] == ['9']
    assert all(r['series']=='ES' and 'population' not in r and 'count' not in r for r in exported)
    assert sum(int(r['share_percent']) for r in exported if r['year']=='2005') == 107
    page.click('#download')
    with page.expect_download() as save:
        page.click('#saveView')
    with open(save.value.path(), encoding='utf-8-sig') as file:
        view = list(csv.DictReader(file))
    assert {r['series'] for r in view} == {r['series'] for r in surveys if r['year'] == '2023'}
    assert all(r['year'] == '2023' and 0 < float(r['share_percent']) <= 100 for r in view)
    assert sorted(float(r['share_percent']) for r in view if r['series'] == 'UA') == [0.5, 0.8, 5.2, 15.7, 77.8]
    assert sorted(float(r['share_percent']) for r in view if r['series'] == 'BY') == [1, 1, 56, 73]
    assert {r['answer']: float(r['share_percent']) for r in view if r['series'] == 'BA'} == survey_links['survey-BA-2023'][1]
    assert {r['answer']: float(r['share_percent']) for r in view if r['series'] == 'SM'} == survey_links['survey-SM-2023'][1]
    page.click('[data-evidence=countries]')
    assert ev("!surveyView()&&countryView()&&mapped.every(a=>a.r[2].startsWith('CT'))")
    page.click('[data-evidence=surveys]')
    page.click('#historic')
    page.wait_for_selector('#loading',state='hidden',timeout=150000)
    assert ev("historicTiles&&!regionalView()&&mapped.every(a=>!reportedPercent(a.r[2]))")
    assert not errors, errors
    print(len(counts), 'count windows,', len(rate_links), 'rates and', len(survey_links), 'surveys in', len(combined), 'distinct windows')
    print('Checked shifted periods, layout isolation, positive survey shares and exports.')
    context.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        check(pw, sys.argv[1].rstrip('/') + '/')
