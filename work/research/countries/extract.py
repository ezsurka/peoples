"""Rebuild country and constituent census returns from public statistical tables.

Run from work with python3 -m research.countries.extract CACHE. Raw downloads
stay in the cache. Production builds use the reviewed CSV and no network.
"""
from collections import Counter, defaultdict
import csv
import html
import json
from pathlib import Path
import re
import sys
import time
from zipfile import ZipFile

from lxml import etree, html as dom
import openpyxl
import requests

from . import check_breakdown, crown_lands, imperial_districts
from .estimates import KOSOVO_1991, SERBIA_1991_COLUMNS

HERE = Path(__file__).resolve().parent
UN = 'https://data.un.org/Data.aspx?d=POP&f='
POP = 'https://pop-stat.mashke.org/'
BG = 'https://www.nsi.bg/en/file/17352/God1911.pdf#page=79'
CZ = 'https://csu.gov.cz/docs/107508/1af1ad8a-e324-6d87-aa04-6ec0c952d01f/130055160116.pdf?version=1.0'
with (HERE / 'territories.csv').open() as f:
    COUNTRIES = {r['code']: r for r in csv.DictReader(f)}

out = {}
columns = 'code year basis territory question total publisher url location note groups'.split()


def read(cache, filename, url):
    file = cache / filename
    if not file.exists():
        response = requests.get(url, timeout=90)
        response.raise_for_status()
        file.write_bytes(response.content)
        time.sleep(0.35)
    return file.read_bytes()


def add(code, year, basis, territory, question, total, publisher, url, location, note, groups):
    key = code, year, basis
    assert code in COUNTRIES and key not in out, key
    assert basis in ('N', 'U', 'L') and url.startswith('https://')
    assert all(type(v) is int and v >= 0 for v in groups.values()), key
    groups = {k: v for k, v in groups.items() if v}
    check_breakdown(key, groups, total)
    out[key] = [*key, territory, question, total, publisher, url, location, note,
                json.dumps(groups, ensure_ascii=False, separators=(',', ':'))]


def hungarian_censuses():
    # Keep the published mother-tongue counts. The settlement identifiers
    # in the small tables are checks on geography, not extra observations.
    def checked_rows(name, label):
        seen = set()
        with (HERE / name).open() as f:
            for row in csv.DictReader(f):
                assert row[label] not in seen
                seen.add(row[label])
                fields = list(row)[list(row).index('denominator') + 1:]
                groups = {k: int(row[k]) for k in fields}
                n = int(row['denominator'])
                assert min(groups.values()) >= 0 and sum(groups.values()) == n
                yield row, n, groups

    towns = Counter()
    ids = set()
    for row, n, groups in checked_rows('vojvodina-1880.csv', 'town'):
        for key in row['settlement_rows'].split(' + '):
            assert key not in ids and key not in {'911', '942'}
            ids.add(key)
        towns.update(groups)
    assert len(ids) == 10 and towns == {'Serbian': 42783, 'Hungarian': 76567, 'German': 17373, 'Other': 8481}
    add('RS-VOJ', 1880, 'L', 'Nine towns in Vojvodina · Hungary', 'Mother tongue', 145204,
        'Károly Kocsis and Eszter Kocsis-Hodosi · Hungarian Academy of Sciences',
        'https://www.hungarian-geography.hu/konyvtar/kiadv/Ethnic_geography.pdf#page=146',
        'Ethnic Geography of the Hungarian Minorities in the Carpathian Basin (1998), table 27, pp. 146–147.',
        'Nine town rows in Bačka and Banat. The retrospective grouping uses the authors’ town boundaries. '
        'Historical Subotica extended into present Hungary and is excluded. '
        'The marker is at Novi Sad. These towns lay outside the Kingdom of Serbia.', towns)

    # Table 14, section I. Fiume, Croatia-Slavonia and the separate
    # military line are outside this control. Language skills can overlap
    # mother tongue and are deliberately excluded.
    url = ('https://web.kshkonyvtar.hu/file-download/L2hvbWUvc2lsaW5mby9hcHBsaWNhdGlvbi93b3JrZ'
           'GlyL2NrZWRpdG9yQ3VzdG9tRmlsZXMvRsOpbnllcyBFbGVrIGRpZ2l0w6FsaXMgc3RhdGlzenRpa2FpIGvDtm55d'
           'nTDoXIvTWFneWFyIFN0YXRpc3p0aWthaSDDiXZrw7ZueXYg4oCTIMOaaiBmb2x5YW0vTVNFMl8xODk0LnBkZg%3D%3D')
    publisher = 'Hungarian Royal Central Statistical Office · Magyar statisztikai évkönyv 1894'
    control = {'Hungarian': 7356874, 'German': 1988589, 'Slovak': 1896641, 'Romanian': 2589066,
               'Ruthenian': 379782, 'Croatian': 183642, 'Serbian': 495105, 'Other': 243795}
    note = ('Civilians present in the historical statistical region. The marker is a reference point. '
            'The region can cross present borders. Other retains the remaining languages in the table.')
    regions = Counter()
    for row, n, groups in checked_rows('hungary-1890.csv', 'marker'):
        regions.update(groups)
        if row['marker'] == 'HU':
            continue  # The map obtains Danube–Tisza as the remainder of the control.
        page = 26 if row['pages'] == '34–35' else 27
        add(row['marker'], 1890, 'L', row['region'] + ' · Hungary', 'Mother tongue', n,
            publisher, url + f'#page={page}', f"Table 14, pp. {row['pages']}, {row['source_region']}.", note, groups)
    assert regions == control
    add('HU', 1890, 'L', 'Hungary · seven statistical regions', 'Mother tongue', 15133494,
        publisher, url + '#page=27', 'Table 14, pp. 34–37, Magyarország össz.',
        'The seven regions of Hungary in the 1890 census. The civilian population excludes the military, '
        'Fiume and Croatia-Slavonia. The adjacent censuses for Hungary use present borders.', control)


def transcriptions():
    hungarian_censuses()
    add('HU', 1880, 'L', 'Hungary · present territory', 'Mother tongue', 5343364,
        'Károly Kocsis and Zsolt Bottlik',
        'https://hungarian-geography.hu/kutatok/kocsis/terkepek/Mo-teruletenek_web.pdf#page=2',
        'Ethnic Map of Hungary, p. 2, present territory, 1880 row',
        'The nine counts use the total in this retrospective table. Another series gives 5,329,191. '
        'Other includes people whose affiliation is unknown.',
        {'Hungarian': 4402364, 'German': 606363, 'Slovak': 199778, 'Croatian': 59251, 'Serbian': 18792,
         'Slovene': 4610, 'Romanian': 24972, 'Ruthenian': 4198, 'Other': 23036})

    # Question 8 across all surviving Dudelange cards. The tables for
    # Luxembourg citizens and for three matching answers overlap this set.
    cards, luxembourgish, german = 1945, 578, 708
    add('LU-DUD', 1941, 'N', 'Dudelange · Luxembourg', 'Affiliation recorded under Nazi occupation',
        cards, 'Philippe Blasen and Denis Scuto · Tageblatt (2024)',
        'https://orbilu.uni.lu/bitstream/10993/61265/1/20240525_T_Personenstandsaufnahme2_Blasen_Scuto.pdf#page=4',
        '25–26 May 2024, p. 11, Düdelingen. Question 8 (Volkszugehörigkeit), 10 October 1941.',
        'Only surviving individual cards. The town had 12,998 residents. The occupiers discouraged '
        'Luxembourgish answers and some entries were altered. These cards cannot establish how people '
        'would have identified freely. Remaining cards include other and missing answers.',
        {'Luxembourgish': luxembourgish, 'German': german, 'Remaining cards': cards - luxembourgish - german})

    add('LU', 2011, 'L', 'Luxembourg', 'Main language', 476614, 'STATEC Luxembourg',
        'https://statistiques.public.lu/dam-assets/recensement/publication-8/docs/rp08-diversit-linguistique-fr.pdf#page=4',
        '2021 census, Linguistic diversity, table 1, 2011 column',
        'People who reported a main language. The 2021 UN return also includes nonresponse.',
        {'Luxembourgish': 265731, 'Portuguese': 74636, 'French': 57633, 'English': 10018,
         'Italian': 13896, 'German': 14658, 'Other': 40042})

    # Enciu, table 7. Both questions use the same province. The first
    # nine categories correspond. Thereafter the groupings differ.
    common = ('Romanian|Hungarian|German|Russian|Ruthenian or Ukrainian|'
              'Serbian, Croatian or Slovene|Bulgarian|Czech or Slovak|Polish|')
    for basis, question, rest, counts in [
        ('N', 'Ethnic affiliation',
         'Hutsul|Jewish|Greek|Albanian|Armenian|Turkish|Tatar|Gagauz|Roma|Other|Undeclared',
         [1610757, 829, 81089, 351912, 314211, 345, 163726, 540, 8104,
          4, 204858, 2044, 1809, 1509, 541, 14, 98172, 13518, 8975, 1445]),
        ('L', 'Mother tongue', 'Yiddish|Greek|Albanian|Armenian|Turkish or Tatar|Romani|Other|Undeclared',
         [1598573, 747, 80568, 370112, 331183, 189, 164551, 356, 3862,
          201278, 972, 1765, 448, 101356, 6520, 596, 1326]),
    ]:
        add('MD', 1930, basis, 'Bessarabia · Kingdom of Romania', question, 2864402,
            'Nicolae Enciu · 1930 Romanian census',
            'https://ibn.idsi.md/sites/default/files/imag_file/Valentin-Tomulet-tipar_2022_compres-606-626.pdf#page=17',
            'Table 7, p. 622, 29 December 1930. Census vol. II, pp. XXVI, XXVIII–XXX.',
            'Bessarabia included areas now in Ukraine and excluded territory east of the Dniester. '
            'The separate 1930 Romania series uses present borders. Both Bessarabian questions cover the same people.',
            dict(zip((common + rest).split('|'), counts, strict=True)))

    # Totals for both sexes, including unknown language. The yearbook marks
    # 1910 provisional. The totals are for Bulgaria at each census.
    for year, values in [
        (1887, [3154375, 2326250, 58326, 23541, 2245, 1065, 2142, 607331, 544, 50291, 80657, 1983]),
        (1892, [3310713, 2505326, 58518, 27531, 3620, 928, 818, 569728, 356, 52132, 90591, 1165]),
        (1900, [3744283, 2887860, 70887, 32573, 4432, 1714, 1503, 539656, 606, 89549, 115378, 125]),
        (1905, [4035575, 3210502, 69820, 36446, 5039, 3299, 2630, 514658, 648, 67396, 125137, 0]),
        (1910, [4337513, 3523311, 50866, 38554, 4800, 2538, 3022, 504560, 607, 76424, 132700, 131]),
    ]:
        groups = 'Bulgarian|Greek|Jewish language (source category)|German|Russian|Serbian|Turkish|French|Romani|Other|Unknown'
        add('BG', year, 'L', 'Bulgaria', 'Mother tongue', values[0], 'Bulgarian statistical yearbook 1911',
            BG, 'Table 23, printed page 49', 'Provisional language counts.' if year == 1910 else
            'Both sexes, including unknown language.', dict(zip(groups.split('|'), values[1:], strict=True)))

    # Statbel uses mutually exclusive language combinations. The printed
    # speaker totals below the early table overlap. Use them only as checks.
    for year, values, controls, note in [
        # The corrected 1880 rows are for ages 2+. The summary gives
        # German as 91,037, but the four detailed cells give 91,087.
        (1880, [5520009 - 147917 - 135141, 2230316, 2485384, 39550, 423752, 35250, 2956, 13331, 6412],
         [2702649, 2925423, 91087], 'The 1897 yearbook corrects returns from 15 municipalities. '
         'It excludes 283,058 children under two and puts deaf-mute respondents in the last category. '
         'The four cells including German sum to 91,087. The separate speaker summary prints 91,037.'),
        (1890, [6069321, 2485072, 2744271, 32206, 700997, 58590, 7028, 36185, 4972],
         [3280844, 3488481, 134009], 'Young children were assigned the language used most often in their household.'),
        (1900, [6693548, 2574805, 2822005, 28314, 801587, 66447, 7238, 42889, 350263],
         [3485728, 3673719, 144888], 'Children too young to speak are in the group reporting none of the three languages.'),
        (1910, [7423784, 2833334, 3220662, 31415, 871288, 74993, 8652, 52547, 330893], None,
         'Pre-war territory. The last category includes children under two.'),
        (1920, [7465782, 2854886, 3185226, 61796, 967958, 53460, 2396, 34060, 306000], None,
         'The revised table includes the eastern cantons and La Calamine. The earlier series '
         'for the pre-war territory counted 7,405,569. These are alternative totals.'),
        (1930, [8092004, 3039315, 3473291, 69033, 1045601, 67140, 9332, 54086, 334206], None,
         'The last category includes children under two.'),
        (1947, [8512195, 2910523, 3554230, 58955, 1325911, 83315, 23318, 215985, 339958], None,
         'The last category includes children under two.'),
    ]:
        if controls:
            assert [sum(values[k] for k in cols) for cols in ((1, 4, 5, 7), (2, 4, 6, 7), (3, 5, 6, 7))] == controls
        publisher = 'Belgian statistical yearbook'
        if year in (1910, 1920):
            publisher = 'Belgian Central Statistical Office'
            doc = 'S210.B1/S210.B1N_volkstelling_1930_Deel_II.pdf#page=14'
            location = f'1930 census, vol. II, table II, p. 12, Le Royaume, {year} panel'
        else:
            if year == 1880:
                edition, location = '1897_028.pdf#page=164', '1897 pp. 88–89, Le Royaume. Ages on pp. 68–69.'
            elif year < 1930:
                edition, location = '1905_036.pdf#page=164', 'Kingdom total, 1905 pp. 92–93'
            else:
                edition, location = '1957_078.pdf#page=83', 'Kingdom total, 1957 p. 49'
            doc = 'S000.A4/S000.A4F_Ann_stat_' + edition
        url = 'https://doc.statbel.fgov.be/publications/' + doc
        headers = ['French only', 'Flemish only', 'German only', 'French and Flemish', 'French and German',
                   'Flemish and German', 'All three national languages', 'None of the three']
        question = 'National languages spoken' + (' · ages 2+' if year == 1880 else '')
        add('BE', year, 'L', 'Belgium', question, values[0], publisher, url, location,
            'Speakers appear once in their reported language combination. ' + note,
            dict(zip(headers, values[1:], strict=True)))

    # Czech Statistical Office. Dots in the printed table have no separate
    # category. Ukrainian and Russian are a single cell in 1950 and 1961.
    for year, values in [
        (1921, [10005734, 6758983, 0, 0, 15732, 0, 0, 0, 0, 103521, 7049, 3061369, 59080, 0]),
        (1930, [10674386, 7304588, 0, 0, 44451, 0, 0, 0, 0, 92689, 11427, 3149820, 65692, 5719]),
        (1950, [8896133, 8343558, 0, 0, 258025, 0, 19384, 0, 0, 70816, 13201, 159938, 19770, 11441]),
        (1961, [9571531, 9023501, 0, 0, 275997, 0, 19549, 0, 0, 66540, 15152, 134143, 26554, 10095]),
        (1970, [9807697, 9270617, 0, 0, 320998, 0, 9794, 6619, 0, 64074, 18472, 80903, 26273, 9947]),
        (1980, [10291927, 9733925, 0, 0, 359370, 0, 10271, 5051, 0, 66123, 19676, 58211, 18264, 21036]),
        (1991, [10302215, 8363768, 1362313, 44446, 314877, 32903, 8220, 5062, 1926, 59383, 19932, 48556, 18812, 22017]),
        (2001, [10230060, 9249777, 380474, 10878, 193190, 11746, 22112, 12369, 1106, 51968, 14672, 39106, 69835, 172827]),
        (2011, [10436560, 6711624, 521801, 12214, 147152, 5135, 53253, 17872, 739, 39096, 8920, 18658, 257430, 2642666]),
    ]:
        groups = 'Czech Moravian Silesian Slovak Roma Ukrainian Russian Ruthenian Polish Hungarian German Other Unknown'.split()
        if year in (1950, 1961):
            groups[5] = 'Ukrainian and Russian'
        note = 'People present.' if year <= 1950 else 'Permanent residents.' if year <= 2001 else 'Usual residents.'
        if year == 1921:
            note += ' Other includes unidentified ethnicity. Territory as counted in 1921.'
        if year >= 2001:
            note += ' Other includes multiple affiliations.'
        add('CZ', year, 'N', 'Czech lands of Czechoslovakia' if year < 1993 else 'Czechia', 'Ethnicity',
            values[0], 'Czech Statistical Office', CZ, 'Table 1-16', note,
            dict(zip(groups, values[1:], strict=True)))


def central_europe():
    add('CZ-BOH', 1900, 'U', 'Bohemia · Austria-Hungary', 'Language of everyday use',
        6271012, 'David Spielbüchler · University of Vienna',
        'https://utheses.univie.ac.at/thesis/54506#page=15',
        'Table 4, p. 15, 1900 row, after Peter Urbanitsch.',
        'Kingdom of Bohemia only. Moravia and Austrian Silesia are outside this table. '
        'The language counts exclude foreign citizens. Prague locates the kingdom.',
        {'German': 2337013, 'Czech': 3930093, 'Other': 3906})

    # The 51,776 people in the second column are already in the first.
    add('CZ-BOR', 1945, 'N', 'Czech borderlands · Czechoslovakia',
        'Postwar administrative classification', 3649137, 'Eliška Petrová · Charles University',
        'https://dspace.cuni.cz/bitstream/handle/20.500.11956/152740/130304048.pdf?sequence=1#page=53',
        'Appendix 3, p. 53, 9 December 1945, citing Tomáš Staněk, p. 114.',
        'Borderlands only, during the forced displacement of Germans. The table groups Czechs with '
        'other Slavs. Its 51,776 German anti-fascists are a subset of the German count. '
        'Liberec marks the region. These are administrative categories.',
        {'German': 1918181, 'Czechs and other Slavs': 1730956})

    study = 'https://www.muzeologia.sk/index_htm_files/Premeny_obyvatelstva_TISLIAR%2C%20SPROCHA.pdf#page=80'
    authors = 'Pavol Tišliar and Branislav Šprocha'
    add('SK', 1900, 'L', 'Slovakia · territory reconstructed under Austria-Hungary',
        'Mother tongue', 2792569, authors, study, 'Table 15, p. 80, 1900 row and note 274.',
        'People present in the territory reconstructed by the authors from the Hungarian census. '
        'Other reconstructions use slightly different borders and totals.',
        {'Slovak': 1700842, 'Hungarian': 759173, 'German': 214302, 'Ruthenian': 84906, 'Other': 33346})

    # The footnote changes both the population base and the labels.
    add('SK-WAR', 1940, 'N', 'Slovakia · wartime borders', 'Nationality of citizens',
        2591368, authors, study, 'Table 15, p. 80, 1940 row and footnote. See also p. 25.',
        'Citizens only. The first column includes 3,253 Czechs. The fourth means Ukrainian in 1940. '
        'The territory excluded southern areas then in Hungary and included parts of Orava and Spiš '
        'counted by Poland in other years. The wartime classification was subject to political pressure.',
        {'Slovak and Czech': 2244264, 'Hungarian': 45880, 'German': 130192, 'Ukrainian': 61270,
         'Other': 109762})

    add('SK-S', 1941, 'L', 'Southern Slovakia · Hungary', 'Mother tongue', 857347,
        'Károly Kocsis · Hungarian census',
        'https://kisebbsegkutato.tk.elte.hu/uploads/files/olvasoszoba/migraciokot/Telepitesek_es_az_etnikai%20terszerkezet.pdf#page=25',
        'Table 1, Belvederi Dél-Szlovákia, 1941 row and territorial note.',
        'Only the part of present Slovakia transferred to Hungary in November 1938. '
        'The table balances at 857,347. The prose gives 857,529, with the same Hungarian and Slovak '
        'counts. The map uses the table throughout. Košice marks the area.',
        {'Slovak': 113619, 'Hungarian': 728904, 'Other': 14824})


def czechia(cache):
    # Bohemia, Moravia and Austrian Silesia. Check both margins of table 1.
    lands = [(4241918, 2467724, 1541, 1761, 6712944),
             (1868971, 719435, 14924, 1527, 2604857),
             (180348, 325523, 235224, 361, 741456)]
    assert all(sum(row[:-1]) == row[-1] for row in lands)
    totals = [sum(col) for col in zip(*lands, strict=True)]
    assert totals == [6291237, 3512682, 251689, 3649, 10059257]
    add('CZ', 1910, 'U', 'Czech lands · Austria-Hungary', 'Language of everyday use',
        totals[-1], 'Arnold Suppan · Austrian Academy of Sciences',
        'https://austriaca.at/0xc1aa5576%200x003acef7.pdf#page=162',
        'Hitler – Beneš – Tito, table 1, p. 147, from the 1910 census',
        'Citizens present in Bohemia, Moravia and Austrian Silesia. The historical borders differ '
        'from present Czechia. Foreigners are outside this language return.',
        dict(zip(['Czech', 'German', 'Polish', 'Other'], totals[:-1], strict=True)))

    # The combination column has two entries per person. Only its national
    # control counts individuals. Check all 79 lines against both controls.
    url = ('https://scitani.gov.cz/docs/42301/8ea55afa-d6e9-cac1-0272-e3e8b11323aa/'
           'sldb2021_pv_obyvatelstvo_podle_narodnosti_vc_kombinaci.xlsx')
    read(cache, 'cz2021.xlsx', url)
    sheet = openpyxl.load_workbook(cache / 'cz2021.xlsx', read_only=True, data_only=True)['Narodnost_kombinace']
    rows = list(sheet.values)
    singles, dual, total = rows[4][1:4]
    assert (singles, dual, total) == (6783008, 420101, 10524167)
    data = rows[6:85]
    assert rows[85][0] == 'neuvedeno' and rows[85][3] == 3321058
    assert sum(r[1] for r in data) == singles and sum(r[2] for r in data) == 2 * dual
    assert all(r[1] + r[2] == r[3] for r in data)
    names = ('Afghan|Albanian|American|English|Arab|Armenian|Australian|Azerbaijani|Basque|Belgian|'
             'Belarusian|Bosnian (Muslim)|British|Bulgarian|Chechen|Montenegrin|Czech|Czechoslovak|Chinese|Danish|'
             'Estonian|European|Finnish|French|Galician|Georgian|Croatian|Indian|Iraqi|Irish|Icelandic|Italian|'
             'Japanese|Other|Canadian|Catalan|Kazakh|Korean|Kurdish|Kyrgyz|Lithuanian|Latvian|Sorbian|Hungarian|'
             'Macedonian|Moldovan|Mongolian|Moravian|German|Dutch|Norwegian|Palestinian|Polish|Portuguese|Austrian|'
             'Roma|Romanian|Ruthenian|Russian|Greek|Scottish|Silesian|Slovak|Slovene|Serbian|Syrian|Spanish|'
             'Swedish|Swiss|Tajik|Turkish|Turkmen|Ukrainian|Uzbek|Walloon|Welsh|Vietnamese|Flemish|Jewish')
    source = ('afghánská|albánská|americká (USA)|anglická|arabská|arménská|australská|azerbájdžánská|baskická|'
              'belgická|běloruská|bosenská (muslimská)|britská|bulharská|čečenská|černohorská|česká|československá|'
              'čínská|dánská|estonská|evropská|finská|francouzská|galicijská|gruzínská|chorvatská|indická|irácká|'
              'irská|islandská|italská|japonská|jiná|kanadská|katalánská|kazašská|korejská|kurdská|kyrgyzská|'
              'litevská|lotyšská|lužickosrbská|maďarská|makedonská|moldavská|mongolská|moravská|německá|nizozemská|'
              'norská|palestinská|polská|portugalská|rakouská|romská|rumunská|rusínská|ruská|řecká|skotská|slezská|'
              'slovenská|slovinská|srbská|syrská|španělská|švédská|švýcarská|tádžická|turecká|turkmenská|ukrajinská|'
              'uzbecká|valonská|velšská|vietnamská|vlámská|židovská')
    translations = dict(zip(source.split('|'), names.split('|'), strict=True))
    groups = {translations[r[0]]: r[1] for r in data}
    groups['Two ethnicities'] = dual
    groups['Not stated'] = rows[85][3]
    add('CZ', 2021, 'N', 'Czechia', 'Ethnicity', total, 'Czech Statistical Office',
        url, 'Population by ethnicity and combinations, rows 5–86',
        'Each named group counts single declarations. People with two ethnicities form one separate group.', groups)


def checked_districts(cache, stem, column, headings, districts, separate=0):
    """Reconcile the highest-level rows without counting the towns below them."""
    url, rows = population_table(cache, stem)
    assert rows[1][column:] == ['Total', *headings]
    fields = range(column + 1, len(rows[1]))
    parts = []
    for i, label in districts.items():
        assert rows[i][column - 1] == label
        parts.append(numbers(rows[i], column, fields))
    totals = [sum(col) for col in zip(*parts, strict=True)]
    assert totals == list(map(int, rows[2][column + 1:]))
    if separate:
        # Estonia prints the unclassified special registration twice,
        # once as a heading and once as its only component.
        assert rows[-2][:2] == ['Eriti arvestatud', str(separate)]
        assert rows[-1][:2] == ['', str(separate)]
        assert not any(rows[-2][2:] + rows[-1][2:])
    n = int(rows[2][column])
    assert sum(totals) + separate == n
    return url, n, totals


def baltic_censuses(cache):
    url, n, values = checked_districts(cache, 'estonia-ethnic1881', 1,
        'Estonians Germans Russians Swedes Jews Other Unknown'.split(),
        {3: 'Harju', 7: 'Järva', 10: 'Lääne', 13: 'Pärnu', 16: 'Saare',
         19: 'Tartu', 22: 'Viljandi', 25: 'Viru', 28: 'Võru'})
    assert n == 881455
    add('EE', 1881, 'U', 'Nine counties · Estonia', 'Historical classification by language',
        n, 'Population Statistics · Tim Bespyatov', url,
        'Eesti, 1881. The nine counties reproduce all seven columns.',
        'The Baltic census excluded Narva and Petseri. Tallinn here has 27,173 in the Estonian '
        'language group. The separate nationality figure of 29,231 is not added. The historical '
        'categories differ from present-day ethnic identities.',
        dict(zip('Estonian German Russian Swedish Jewish Other Unknown'.split(), values, strict=True)))

    separate = 17927
    url, n, values = checked_districts(cache, 'estonia-ethnic1941', 1,
        'Estonians Russians Swedes Latvians Poles Finns Ingrians Lithuanians Other Unknown'.split(),
        {3: 'Piirkond Tallinn-linn', 6: 'Piirkond Tallinn-maa', 16: 'Piirkond Tartu',
         33: 'Piirkond Pärnu', 46: 'Piirkond Narva', 52: 'Piirkond Kuressaare',
         60: 'Allpiirkond Petseri'}, separate)
    assert n == 1017811 and sum(values) == 999884
    labels = 'Estonian Russian Swedish Latvian Polish Finnish Ingrian Lithuanian Other Unknown'.split()
    add('EE', 1941, 'N', 'Estonia · German occupation', 'Nationality in the wartime register',
        n, 'Population Statistics · Tim Bespyatov', url,
        '1 December 1941. Eesti, seven district totals and Eriti arvestatud. See Maiste and Puur, table 1.',
        'The register classifies 999,884 people, including 1,313 unknowns. Another 17,927 were '
        'counted separately without a nationality breakdown. The published columns omit separate '
        'German and Jewish totals. Wartime borders included Petseri.',
        {**dict(zip(labels, values, strict=True)), 'Separately registered': separate})

    add('LV-RIG', 1881, 'U', 'Riga · Russian Empire', 'Historical classification by language in use',
        169320, 'Toms Ķikuts · University of Latvia',
        'https://dspace.lu.lv/bitstreams/5d28a1f4-6568-4307-aa20-08e94783c6e0/download#page=55',
        'Table 4, Riga, 1881 row. Absolute counts only.',
        'City only. The table classifies nationalities by language in use and reports growth '
        'separately. The 1913 city table has a different scope and classification.',
        {'German': 66775, 'Latvian': 49974, 'Russian': 31976, 'Jewish': 14222,
         'Polish': 3197, 'Other': 3176})


def dodecanese(cache):
    labels = ['Greek', 'Turkish', 'Italian', 'French', '"Jewish"', 'Armenian', '(Judeo-)Spanish',
              'English', 'Russian', 'Arabic', 'Albanian', 'Polish', 'German', 'Serbo-Croatian']
    url, n, values = checked_districts(cache, 'greece-lang1947-dodecanese', 2, labels,
        {3: 'Ródhu', 11: 'Kalímnu', 17: 'Karpáthu', 20: 'Kó'})
    assert n == 115343
    add('GR-DOD', 1947, 'L', 'Dodecanese · Greece', 'Reported language', n,
        'Population Statistics · Tim Bespyatov', url,
        'Δωδεκάνησος, 1947. The four province rows reproduce the total for all 14 languages.',
        'Islands only. Rhodes marks the archipelago. The source lists “Jewish” and '
        '“(Judeo-)Spanish” separately. The Greek census of 1951 includes the islands.',
        dict(zip(labels, values, strict=True)))


def baltic():
    # The published list covers citizens. Figure 5 identifies foreigners
    # separately. Appendix 14 combines these with the smaller groups.
    groups = ('Lithuanian|Jewish|Polish|Russian|German|Latvian|Belarusian|English|Armenian|Czech|Roma|'
              'Danish|Estonian|Greek|Georgian|Karaim|French|Romanian|Serbian|Finnish|Swedish|Tatar|'
              'Turkish|Ukrainian|Hungarian|Unknown')
    counts = [1701863, 153743, 65599, 50460, 29231, 14883, 4421, 11, 4, 19, 284, 2, 46, 3,
              6, 141, 20, 3, 2, 6, 7, 973, 3, 43, 6, 13]
    assert sum(counts) == 2021792 and sum(counts[7:]) == 1592
    values = dict(zip(groups.split('|'), counts, strict=True))
    values['Foreigners (ethnicity unclassified)'] = 7179
    add('LT', 1923, 'N', 'Lithuania · 1923 census area', 'Census nationality', 2028971,
        'Lithuanian census · reproduced by Ignas Banevičius, Vilnius University',
        'https://epublications.vu.lt/object/elaba%3A210546407/210546407.pdf#page=16',
        'Figures 3–5, pp. 16–17 and national row on p. 80',
        'Excludes the Vilnius and Klaipėda regions. The census classifies citizens by nationality and lists '
        '7,179 foreigners separately.', values)

    groups = ('Latvian|American|English|Armenian|Azerbaijani|Belarusian|Bashkir|Bulgarian|Chechen|Czech|'
              'Roma|Chuvash|Danish|Jewish|French|Greek|Georgian|Estonian|Indian|Italian|Karelian|Kazakh|'
              'Komi|Korean|Russian|Chinese|Lezgin|Lithuanian|Livonian|Mari|Moldovan|Mordvin|Norwegian|'
              'Ossetian|Polish|Romanian|Finnish|Spanish|Tajik|Tatar|Turkish|Udmurt|Ukrainian|Hungarian|'
              'Uzbek|German|Vietnamese|Swedish|Other|Not selected or unknown')
    counts = [1187891, 166, 260, 1967, 1515, 58632, 187, 379, 129, 90, 4838, 500, 158, 4372, 256,
              261, 887, 1587, 1139, 275, 158, 302, 180, 175, 463587, 265, 213, 21517, 160, 204, 1453,
              409, 76, 216, 37203, 480, 313, 132, 188, 1865, 253, 190, 42282, 208, 1297, 2447, 265, 139,
              1920, 49637]
    values = dict(zip(groups.split('|'), counts, strict=True))
    # Independently check the seven categories of the Latvia row in table 1.28.
    major = [values[k] for k in ('Latvian', 'Russian', 'Belarusian', 'Ukrainian', 'Polish', 'Lithuanian')]
    assert major + [sum(counts) - sum(major)] == [1187891, 463587, 58632, 42282, 37203, 21517, 82111]
    add('LV', 2021, 'N', 'Latvia', 'Ethnicity', 1893223, 'Central Statistical Bureau of Latvia',
        'https://stat.gov.lv/system/files/publication/2021-10/Nr_05_Demografija_2021_%2821_00%29_LV_EN.pdf#page=31',
        'Demography 2021, table 1.22, 2021 column. Control in table 1.28.',
        'Usually resident population on 1 January 2021. Includes 49,637 with no selected or known ethnicity.', values)


def kazakhstan():
    # The 1999 column in the 2009 volume has its own row order and
    # categories. Read the national total before the urban/rural panels.
    groups = ('Kazakh|Russian|Abaza|Abkhaz|Avar|Austrian|Agul|Adyghe|Azerbaijani|Albanian|Aleut|Altai|'
              'American|English|Arab|Armenian|Assyrian|Afghan|Balkar|Bashkir|Belarusian|Baloch|Bulgarian|'
              'Buryat|Hungarian|Veps|Vietnamese|Gagauz|Dutch|Greek|Georgian|Dargin|Dolgan|Dungan|Jewish|'
              'Mountain Jewish|Georgian Jewish|Central Asian Jewish|Izhorian|Ingush|Spanish|Italian|'
              'Itelmen|Kabardian|Kalmyk|Karaim|Karakalpak|Karachay|Karelian|Ket|Kyrgyz|Chinese|Komi|'
              'Komi-Permyak|Korean|Koryak|Krymchak|Cuban|Kumyk|Kurdish|Lak|Latvian|Lezgin|Livonian|'
              'Lithuanian|Mansi|Mari|Moldovan|Mongol|Mordvin|Nanai|Peoples of India and Pakistan|German|'
              'Nenets|Negidal|Nivkh|Nogai|Oroch|Ossetian|Persian|Polish|Romanian|Rutul|Rushani|Sámi|'
              'Sakha (Yakut)|Selkup|Serbian|Slovak|Tabasaran|Tajik|Talysh|Tatar|Crimean Tatar|Tat|Tofa|'
              'Tuvan|Turkish|Turkmen|Udi|Udmurt|Udege|Uzbek|Uyghur|Ukrainian|Ulta (Orok)|Ulch|Finnish|'
              'French|Croatian|Khakas|Khanty|Tsakhur|Roma|Circassian|Czech|Chechen|Chuvan|Chuvash|Chukchi|'
              'Swedish|Shor|Shughni|Evenk|Even|Enets|Estonian|Yukaghir|Japanese')
    counts = [
        8011452, 4480675, 64, 185, 1407, 45, 126, 130, 78325, 46, 8, 462, 98, 81, 533, 14762, 371, 491, 2079,
        23247, 111924, 33, 6916, 553, 440, 30, 29, 678, 21, 12705, 5361, 879, 25, 36945, 6745, 14, 18, 28, 15,
        16900, 34, 113, 2, 23, 731, 28, 1497, 1400, 411, 5, 10925, 3510, 387, 935, 99944, 48, 20, 50, 643,
        32764, 590, 1816, 4619, 3, 7070, 8, 6495, 19462, 602, 16145, 19, 682, 353462, 83, 1, 8, 350, 4, 2039,
        2870, 47302, 594, 113, 20, 2, 115, 3, 1, 48, 298, 25673, 691, 249052, 1007, 51, 29, 35, 78711, 1733,
        294, 9095, 47, 370765, 210377, 547065, 1, 3, 547, 31, 39, 355, 24, 17, 5130, 182, 945, 31802, 375,
        11864, 19, 24, 212, 21, 30, 28, 7, 1819, 6, 35]
    values = dict(zip(groups.split('|'), counts, strict=True))
    assert len(values) == 129
    add('KZ', 1999, 'N', 'Kazakhstan', 'Census nationality', 14981281,
        'Agency of Statistics of the Republic of Kazakhstan',
        'https://stat.gov.kz/upload/medialibrary/7e7/0xycss5fu6xv4tgr7uznyaivd43mc235/'
        '%D0%9D%D0%B0%D1%86%D0%B8%D0%BE%D0%BD%D0%B0%D0%BB%D1%8C%D0%BD%D1%8B%D0%B9%20%D1%81%D0%BE%D1%81%D1%82%D0%B0%D0%B2%20%D0%BA%D0%B0%D0%B7.pdf#page=5',
        '2009 census results, Халықтың ұлттық құрамы, pp. 4–6, Барлық халық, 1999 column.',
        'Whole country including its Asian territory. This retrospective table supplies both the '
        '1999 total and its breakdown. It separates Tat, Tatar and Crimean Tatar.', values)

    # Table 1, all residents, both sexes. Resolve ambiguous translations in
    # the English edition against the original names in the Kazakh edition.
    # Preserve separate entries for Tat and Tatar, Even and Evenk, etc.
    groups = ('Kazakh|Russian|Abaza|Abkhaz|Avar|Austrian|Agul|English|Adyghe|'
              'Albanian|Aleut|Altai|American|Arab|Armenian|Assyrian|Afghan|Azerbaijani|'
              'Balkar|Bashkir|Belarusian|Baloch|Bulgarian|Buryat|Hungarian|Veps|Vietnamese|'
              'Gagauz|Dutch|Greek|Georgian|Georgian Jewish|Dargin|Danish|Dolgan|Dungan|'
              'Jewish|Japanese|Izhorian|Ingush|Spanish|Italian|Itelmen|Kabardian|Karaim|'
              'Karelian|Ket|Korean|Komi|Komi-Permyak|Koryak|Cuban|Kurdish|Kalmyk|'
              'Karakalpak|Karachay|Kumyk|Kyrgyz|Crimean Tatar|Krymchak|Chinese|Lak|Latvian|'
              'Lezgin|Livonian|Lithuanian|Mansi|Mari|Moldovan|Mongol|Mordvin|Nanai|'
              'Nganasan|Negidal|German|Nenets|Nivkh|Nogai|Oroch|Central Asian Jewish|Ossetian|'
              'Uzbek|Persian|Polish|Romanian|Rutul|Sámi|Sakha (Yakut)|Selkup|Serbian|'
              'Slovak|Roma|Tabasaran|Talysh|Tatar|Tat|Mountain Jewish|Tajik|Tuvan|'
              'Turkish|Turkmen|Udi|Udmurt|Udege|Ukrainian|Ulta (Orok)|Ulch|Peoples of India and Pakistan|'
              'Uyghur|Finnish|French|Khakas|Khalkha Mongol|Khanty|Croatian|Tsakhur|Circassian|'
              'Czech|Chuvan|Chuvash|Chukchi|Swedish|Chechen|Shor|Even|Evenk|'
              'Estonian|Not stated|Other')
    for year, total, counts in [
        (2009, 16009597, [
            10096763, 3793764, 27, 76, 1202, 61, 94, 191, 87, 459, 4, 221, 411, 618, 13776, 195, 659, 85292,
            1798, 17263, 66476, 137, 4523, 346, 357, 1, 35, 493, 46, 8846, 4990, 23, 790, 0, 3, 51944, 3485,
            46, 1, 15120, 41, 209, 0, 226, 231, 518, 0, 100385, 15, 561, 121, 45, 38325, 422, 2828, 995, 481,
            23274, 1532, 35, 3424, 382, 1123, 3481, 49, 4925, 32, 4416, 14245, 365, 8013, 14, 0, 6, 178409, 7,
            4, 276, 3, 5, 1326, 456997, 4819, 34057, 421, 82, 0, 119, 2, 213, 115, 4065, 222, 132, 204229, 93,
            30, 36277, 37, 97015, 2234, 247, 5824, 2, 333031, 0, 1, 1783, 224713, 373, 73, 223, 0, 429, 102,
            2, 111, 271, 25, 7301, 5, 16, 31431, 96, 11, 2, 986, 0, 8]),
        (2021, 19186015, [
            13497891, 2981946, 43, 102, 1434, 40, 103, 145, 110, 52, 0, 361, 166, 555, 15358, 309, 783,
            145615, 2347, 19834, 76484, 31, 5778, 437, 439, 8, 36, 572, 68, 11890, 5394, 91, 989, 6, 7, 78817,
            4064, 36, 2, 17509, 77, 285, 0, 332, 102, 197, 2, 118450, 246, 805, 2, 98, 47880, 660, 20007,
            1688, 900, 34184, 359, 1, 3077, 329, 1157, 5018, 10, 5531, 4, 5289, 16989, 159, 9954, 4, 1, 0,
            226092, 47, 3, 461, 7, 7, 1779, 614047, 249, 35319, 696, 113, 1, 160, 3, 116, 32, 4200, 379, 83,
            218653, 57, 8, 49827, 37, 85478, 2378, 372, 6607, 5, 387327, 3, 0, 485, 290337, 432, 91, 304, 4,
            31, 26, 5, 125, 410, 1, 8329, 3, 0, 33557, 177, 11, 11, 1090, 24806, 47585]),
    ]:
        values = dict(zip(groups.split('|'), counts, strict=True))
        assert len(values) == 129
        add('KZ', year, 'N', 'Kazakhstan', 'Census nationality', total, 'Bureau of National Statistics of Kazakhstan',
            'https://stat.gov.kz/upload/medialibrary/cee/3rsfg8ps3xo19orb284esg4rx27ihqf7/'
            '%D0%9D%D0%B0%D1%86%D0%B8%D0%BE%D0%BD%D0%B0%D0%BB%D1%8C%D0%BD%D1%8B%D0%B9%20%D1%81%D0%BE%D1%81%D1%82%D0%B0%D0%B2.pdf#page=6',
            'National composition, table 1, pp. 6–8, both sexes, ' + str(year) + ' column',
            'Whole country including its Asian territory. Includes people who did not indicate a nationality.', values)


def balkan_districts_1916():
    # Gadzhanov's summary on pp. 280–281. The district rows include their towns.
    totals = defaultdict(Counter)
    seen = set()
    with (HERE / 'balkan-districts-1916.csv').open() as f:
        for row in csv.DictReader(f):
            marker, district, total = row.pop('marker'), row.pop('district'), int(row.pop('denominator'))
            counts = {k: int(v) for k, v in row.items() if int(v)}
            assert district not in seen and min(counts.values()) > 0 and sum(counts.values()) == total, district
            seen.add(district)
            totals[marker].update(counts)
    assert len(seen) == 6 and set(totals) == {'MK-KP', 'XK-PRI'}
    # Check against the town and village breakdown on p. 242 and the
    # town and remaining villages on p. 254, and the regional totals on p. 255.
    east, pristina = totals['MK-KP'], totals['XK-PRI']
    assert east == {'Bulgarian': 16526 + 1432 + 35728, 'Turkish': 6201 + 500, 'Roma': 759}
    assert pristina == {'Muslim Albanian': 128682, 'Catholic Albanian': 4324,
                        'Serbian': 50951, 'Jewish': 328, 'Roma': 2081}
    pristina['Albanian'] = pristina.pop('Muslim Albanian') + pristina.pop('Catholic Albanian')
    url = 'https://macedonia.kroraina.com/bg_1916/bg_1916_2_13.htm'
    note = ('Bulgarian occupation. Gadzhanov revised administrative records using home language and customs. '
            'These contested labels reflect his classification. They cannot establish how residents identified themselves. ')
    for marker, title, pages, anchor, total, groups, scope in [
        ('MK-KP', 'Kočani and Kriva Palanka districts', '242, 254', 'tabl', 61146, east,
         'Two districts in present-day North Macedonia, including their towns.'),
        ('XK-PRI', 'Prishtina area · four districts', '254–255', 'a6', 186366, pristina,
         'Podujevë, Gjilan, Prishtina and Ferizaj. Albanian combines the Muslim and Catholic columns.'),
    ]:
        add(marker, 1916, 'N', title, 'Wartime register · author’s classification', total,
            'D. G. Gadzhanov · edited by Petăr Petrov', url + '#' + anchor,
            f'1916 expedition, report 13, pp. 239, {pages} and 280–281', note + scope, groups)


def republics_1991():
    # Both questions describe the same population. Use only the republic
    # rows, never Sarajevo, its municipalities or a second federal total.
    bosnia = 'Bosnia and Herzegovina · Yugoslavia'
    population = 4377033
    add('BA', 1991, 'N', bosnia, 'Ethnic affiliation', population,
        'Agency for Statistics of Bosnia and Herzegovina',
        'https://bhas.gov.ba/data/Publikacije/Bilteni/2009/DEM_00_2008_TB_1_HR.pdf#page=21',
        'Demography (2009), p. 20, table 8, 1991 counts.',
        'Muslim was a census nationality. The mother tongue table covers the same people.',
        {'Montenegrin': 10071, 'Croatian': 760852, 'Macedonian': 1596, 'Muslim (nationality)': 1902956,
         'Slovene': 2190, 'Serbian': 1366104, 'Yugoslav': 242682, 'Albanian': 4925, 'Czech': 590,
         'Italian': 732, 'Jewish': 426, 'Hungarian': 893, 'German': 470, 'Polish': 526, 'Roma': 8864,
         'Romanian': 162, 'Russian': 297, 'Ruthenian': 133, 'Slovak': 297, 'Turkish': 267,
         'Ukrainian': 3929, 'Other': 17592, 'Undeclared': 14585, 'Regional affiliation': 224, 'Unknown': 35670})
    add('BA', 1991, 'L', bosnia, 'Mother tongue', population,
        'Statistical Office of the Republic of Bosnia and Herzegovina',
        'https://fzs.ba/wp-content/uploads/2016/06/Etnicka-obiljezja-stanovnistva-bilten-233.pdf#page=20',
        'Statistical Bulletin 233 (1993), p. 20, mother tongue by municipality, UKUPNO BIH.',
        'The republic total retains the published responses, including separate Serbo-Croatian '
        'and Croato-Serbian columns. The ethnic affiliation table covers the same people.',
        {'Bosnian': 1641990, 'Serbo-Croatian': 1165129, 'Serbian': 824877, 'Croatian': 593703,
         'Croato-Serbian': 61597, 'Yugoslav': 11575, 'Romani': 10430, 'Albanian': 5448,
         'Herzegovinian': 4679, 'Ukrainian': 2953, 'Slovene': 1845, 'Macedonian': 1597,
         'Romanian': 1172, 'German': 952, 'Hungarian': 905, 'Ruthenian': 700, 'Italian': 600,
         'Islamic': 451, 'Czech': 449, 'Turkish': 395, 'Russian': 386, 'Polish': 329,
         'Other': 3128, 'Unknown': 41743})
    add('ME', 1991, 'N', 'Montenegro · Yugoslavia', 'Nationality or ethnic affiliation', 615035,
        'MONSTAT · Statistical Office of Montenegro',
        'https://monstat.org/userfiles/file/publikacije/godisnjak%202010/stanovnistvo.pdf#page=8',
        'Statistical Yearbook of Montenegro 2010, p. 42, table 4–7, 1991 counts.',
        'Muslim was a census nationality. The yearbook uses a different definition of permanent '
        'population for 2003.',
        {'Montenegrin': 380467, 'Serbian': 57453, 'Yugoslav': 26159, 'Albanian': 40415,
         'Italian': 58, 'Macedonian': 1072, 'Hungarian': 205, 'Muslim (nationality)': 89614,
         'German': 124, 'Roma': 3282, 'Russian': 118, 'Slovene': 369, 'Croatian': 6244,
         'Other': 437, 'Undeclared': 1944, 'Regional affiliation': 998, 'Unknown': 6076})

    # Table 3–2 flags exactly three non-overlapping estimates. Remove
    # their entire rows in the same edition and category order. Vojvodina
    # is already in the republic total. It must not be added again.
    labels = SERBIA_1991_COLUMNS
    serbia = [6446595, 139299, 323625, 1674353, 343942, 246411, 140237, 42331, 66798, 105406, 249994]
    assert sum(serbia) == 9778991
    for total, excluded in [
        (KOSOVO_1991.total, [KOSOVO_1991.groups[label] for label in labels]),
        (49238, [14660, 44, 75, 29588, 0, 133, 4408, 0, 1, 9, 320]),  # Bujanovac
        (38943, [3206, 7, 35, 34992, 1, 118, 505, 0, 0, 0, 79]),  # Preševo
    ]:
        assert sum(excluded) == total
        serbia = [a - b for a, b in zip(serbia, excluded, strict=True)]
    add('RS-ENUM', 1991, 'N', 'Serbia (partial) · Yugoslavia', 'Ethnic affiliation', 7734614,
        'Statistical Office of the Republic of Serbia',
        'https://publikacije.stat.gov.rs/G1997/Pdf/G19972002.pdf#page=29',
        'Municipalities in the Republic of Serbia (1997), table 3–2, republic and province rows '
        'and the Pčinja district municipalities, including the notes on estimates.',
        'Includes Vojvodina. Excludes Kosovo, Bujanovac and Preševo because the source estimates '
        'their populations. Other includes smaller groups, regional affiliation, undeclared and '
        'unknown responses. Muslim was a census nationality.',
        dict(zip(labels, serbia, strict=True)))


def refugee_register_1996():
    # Table 5. Take the Bosnia and Croatia totals once, without their
    # subrows. The other rows are Macedonia, Slovenia, FRY and no answer.
    by_origin = [
        [224088, 4317, 1821, 6029, 5978, 8728, 2416],
        [281642, 1142, 2873, 391, 2712, 7125, 1658],
        [1194, 9, 8, 2, 31, 78, 0],
        [2769, 106, 19, 14, 36, 209, 15],
        [842, 6, 1, 30, 23, 46, 1],
        [5411, 171, 28, 143, 115, 3952, 96],
    ]
    assert list(map(sum, by_origin)) == [253377, 297543, 1322, 3168, 949, 9916]
    groups = {'Serbian': 515946, 'Montenegrin': 5751, 'Croatian': 4750, 'Muslim (nationality)': 6609,
              'Yugoslav': 8895, 'Other': 20138, 'No reply': 4186}
    assert [sum(col) for col in zip(*by_origin, strict=True)] == list(groups.values())
    assert sum(groups.values()) == 537937 + 28338 == 566275  # Table 1, Serbia and Montenegro
    add('YU-REF', 1996, 'N', 'Registered refugees · Federal Republic of Yugoslavia',
        'Nationality of registered refugees', 566275,
        'UNHCR and the refugee and displacement commissions of Serbia and Montenegro',
        'https://kirs.gov.rs/media/uploads/Dokumenti-i-publikacije/Izvestaji/'
        'Popis%20izbeglica%20i%20drugih%20ratom%20ugrozenih%20lica%20u%20SRJ%201996.pdf#page=22',
        'Popis izbeglica i drugih ratom ugroženih lica u Saveznoj Republici Jugoslaviji, tables 1 and 5.',
        'Voluntary registration in Serbia and Montenegro, April–June 1996. Only registered refugees '
        'are included. The separate 79,791 other people affected by war are excluded. Muslim was '
        'a nationality category. These shares describe refugees only.', groups)


def venezia_giulia():
    # Krasna, p. 391. Table 1 groups smaller languages together. Both
    # tables cover the same people and should agree, including the residual.
    # Province, present, Italian, Slovene, Croatian, Serbian, other, non-Italian.
    provinces = [
        ('Fiume', 115065, 60894, 25179, 26013, 0, 2979, 54171),
        ('Gorizia', 207750, 78475, 129185, 13, 0, 77, 129275),
        ('Pola', 296460, 161739, 28884, 103924, 236, 1677, 134721),
        ('Trieste', 357142, 286962, 68511, 404, 0, 1265, 70180),
        ('Zara', 25302, 18553, 1, 4591, 1, 2156, 6749),
    ]
    for province, total, italian, *groups, other_languages in provinces:
        assert total - italian == sum(groups) == other_languages, province
    smaller = {'German': 2422, 'Albanian': 2076, 'Romanian': 2070, 'Hungarian': 1051,
               'Polish': 228, 'Other': 307}
    counts = {'Italian': 606623, 'Slovene': 251760, 'Croatian': 134945, 'Serbian': 237}
    assert tuple(map(sum, zip(*(p[1:] for p in provinces)))) == (
        1001719, *counts.values(), sum(smaller.values()), 395096)
    add('IT-VG', 1936, 'U', 'Venezia Giulia and Zara · Kingdom of Italy',
        'Language of use · administrative classification', 1001719,
        'Francesca Krasna · Annales 10 (2000)',
        'https://zdjp.si/wp-content/uploads/2000/12/Annales-22-00-PDF-A.pdf#page=130',
        'P. 391, tables 1 and 2. Census base and classification on p. 384.',
        'People present in Fiume, Gorizia, Pola, Trieste and Zara on 21 April 1936. '
        'A confidential study completed in 1939 under Fascist rule supplemented census records '
        'with police information. These classifications are not self-declared ethnic identities.',
        {**counts, **smaller})


def balkans():
    republics_1991()
    balkan_districts_1916()
    # S. Kadria, p. 85. Districts include their towns. Kruja's categories
    # exceed its printed total by 4, Zhur's fall short by 7,000 and Berat
    # has no detail. Do not repair them from the separate religion table.
    albania = {
        'Puka': (32504, [32486, 0, 0, 0, 0, 18, 0]),
        'Shkodër': (84509, [81997, 2, 1675, 5, 15, 673, 142]),
        'Western Tirana': (111088, [106737, 1, 562, 2, 14, 3724, 48]),
        'Southern Tirana': (31588, [31367, 0, 0, 0, 0, 220, 1]),
    }
    labels = ['Albanian', 'Vlach', 'Serbo-Croatian', 'Bulgarian', 'Greek', 'Roma', 'Other']
    totals = Counter()
    for district, (n, counts) in albania.items():
        assert sum(counts) == n, district
        totals.update(dict(zip(labels, counts, strict=True)))
    add('AL-NC', 1918, 'N', 'Four districts · Albania', 'Nationality in the 1918 registration', 259689,
        'Austro-Hungarian enumeration · Sali Kadria, Albanian Studies',
        'https://akad.gov.al/wp-content/uploads/2026/06/AS-1-2026-ONLINE_compressed.pdf#page=86',
        'S. Kadria (2026), p. 85, population by district. Instructions on pp. 72–73.',
        'Puka, Shkodër and the western and southern Tirana returns, including their towns. '
        'Registrars used language in some classifications. Kruja and Zhur have conflicting totals. '
        'Berat has no group breakdown.', totals)

    # Markovich, pp. 92–93. The non-Serb row is a control, never another
    # slice. The 1884 column disagrees with the 1890 census comparison.
    for year, total, subtotal, counts in [
        (1890, 2161961, 206017, [1955944, 143684, 37581, 4510, 1359, 6878, 12005]),
        (1895, 2312484, 229002, [2083482, 159510, 46212, 5048, 717, 6437, 11078]),
    ]:
        assert sum(counts[1:]) == subtotal
        if year == 1890:
            assert counts[:2] == [1004448 + 951496, 73015 + 70669]
            assert total == 1109885 + 1052076
        groups = ['Serbian', 'Vlach', 'Roma', 'Jewish', 'Bulgarian', 'German', 'Other']
        add('RS', year, 'N', 'Kingdom of Serbia', 'Historical classification', total,
            'Slobodan G. Markovich · Institute for Balkan Studies, Belgrade',
            'https://www.researchgate.net/publication/361474119_Ethnic_and_National_Minorities_in_Serbia_'
            'and_the_Kingdom_of_Yugoslavia',
            'Minorities in the Balkans, pp. 92–93, ethnic composition of Serbia, 1866–1910',
            'The kingdom before the Balkan Wars excludes Vojvodina and Kosovo. This retrospective '
            'classification draws on language and origin. Markovich labels the Romanian column Vlach.',
            dict(zip(groups, counts, strict=True)))

    # Keep both numbers in each historical comparison on the same base.
    # An archival revision of the 1923 total has no matching minority count.
    add('AL', 1923, 'N', 'Albania', 'Greek minority · historical classification', 803959,
        'Marenglen Çobo · European University of Tirana',
        'https://uet.edu.al/wp-content/uploads/2018/11/Marenglen_Cobo_Punim_Final.pdf#page=72',
        '1923 population and minority count, note 137, citing Beqir Meta, p. 50.',
        'Original September 1923 count. A later archival total of 814,380 has no matching breakdown '
        'here. Classification may reflect religious affiliation. The remainder includes other minorities.',
        {'Greek': 33706, 'Remaining population': 803959 - 33706})

    # The state report explicitly attributes the 1935 submission to the
    # 1930 census. Use the census total in the UN Demographic Yearbook.
    # The Paris delegation's 1946 comparison used a different numerator.
    add('AL', 1930, 'N', 'Albania', 'Greek minority · government classification', 1003097,
        'Albanian government · second state report to the Council of Europe',
        'https://rm.coe.int/CoERMPublicCommonSearchServices/DisplayDCTMContent?documentId=090000168008b62a#page=13',
        'Annexes, p. 12, note 3. Total from UN Demographic Yearbook 1949–50, 25 May 1930.',
        'The government reported 37,271 to the League of Nations in 1935. A 1946 comparison gives 40,846. '
        'This is an official classification. The remainder includes other minorities.',
        {'Greek': 37271, 'Remaining population': 1003097 - 37271})

    add('AL', 1945, 'N', 'Albania', 'Greek minority · historical classification', 1122044,
        'Idlir Lika · Nationalities Papers',
        'https://doi.org/10.1017/nps.2026.10224',
        'Table 1 and note 2, citing Berxholli, Protopapa and Prifti (1994), p. 429.',
        'September 1945 census. The source reports the Greek minority and the total population. '
        'The remaining population includes other minorities. Later returns give more detail.',
        {'Greek': 26535, 'Remaining population': 1122044 - 26535})

    # INSTAT gives the overall and minority totals separately, then
    # itemises the latter. The 1989 district table is already on the map.
    for year, total, minorities, counts in [
        (1950, 1218945, 35201, [28996, 2273, 893, 1876, 1163]),
        (1955, 1391499, 47227, [35345, 3431, 1613, 4249, 2589]),
        (1960, 1626315, 44570, [37282, 4235, 3053]),
        (1979, 2590600, 54687, [49307, 4097, 66, 1217]),
    ]:
        assert sum(counts) == minorities
        groups = ['Greek', 'Macedonian', 'Serbian and Montenegrin', 'Aromanian', 'Other']
        note = 'Albanian is the census total less the published non-Albanian subtotal.'
        if year >= 1960:
            groups.remove('Aromanian')
            note += ' No separate Aromanian count was collected.'
        if year == 1960:
            groups[1:3] = ['Yugoslav (1960 census grouping)']
            note += (' The source puts 4,235 on the Macedonian line but the footnote says that Macedonian,'
                     ' Serbian and Montenegrin nationalities were combined as Yugoslav.')
        values = dict(zip(groups, counts, strict=True))
        values['Albanian'] = total - minorities
        add('AL', year, 'N', 'Albania', 'Census nationality', total, 'INSTAT Albania',
            'https://cdn.osce.org/sites/default/files/f/documents/e/7/14956.pdf#page=6',
            'EF.DEL/42/05, tables 1 and 2', note, values)

    # 1895, p. XXXI. The six district figures are checks on the Sephardic
    # count. Only the two origin groups within the Jewish population enter
    # the atlas. The register gives no general language breakdown.
    districts = {'Sarajevo': 3633, 'Banja Luka': 402, 'Bihać': 161, 'Donja Tuzla': 794,
                 'Travnik': 655, 'Mostar': 84}
    assert sum(districts.values()) == 5729
    # The 1895 column reprinted by ANUBiH on p. 338 lists 2,484 separately.
    assert 8213 - sum(districts.values()) == 2484
    add('BA-JC', 1895, 'N', 'Jewish communities · Bosnia and Herzegovina', 'Community of origin in the census',
        8213, 'Provincial Government of Bosnia and Herzegovina',
        'https://archive.org/download/popis-ziteljstva-u-bosni-i-hercegeovini/'
        'Popis_ziteljstva_u_Bosni_i_Hercegeovini_text.pdf#page=39',
        'Glavni rezultati popisa žiteljstva, 22 April 1895, Sarajevo 1896, pp. XXVI and XXXI.',
        'Only civilians recorded as Jewish across Bosnia and Herzegovina. The census classified them '
        'by community of origin. It describes the second group as Ashkenazi. The later comparison '
        'calls it other Jewish residents. The census did not collect everyday language.',
        {'Sephardic': sum(districts.values()), 'Ashkenazi': 2484})

    groups = ('Serbo-Croatian|Spanish|German|Hungarian|Czech|Polish|Ruthenian|Slovene|Slovak|Italian|'
              'Romanian|Bulgarian|Russian|French|English|Turkish|Arabic|Albanian|Greek|Romani|Other')
    counts = [1822564, 7886, 22968, 6443, 7045, 10975, 7431, 3108, 482, 2462,
              608, 96, 28, 35, 12, 129, 10, 273, 49, 5419, 21]
    add('BA', 1910, 'L', 'Bosnia and Herzegovina · Austria-Hungary', 'Mother tongue', 1898044,
        'Monumenta Srebrenica, book 2',
        'https://bastina.ba/wp-content/uploads/2013/07/izdavastvo_20130722_MONUMENTA_SREBRENICA_KNJIGA_2.pdf#page=34',
        'Table 8, country column, from the 1910 census, table 5, pp. 44–53',
        'The source combines Serbian and Croatian. The Tuzla and Srebrenica columns are subdivisions.',
        dict(zip(groups.split('|'), counts, strict=True)))


def ireland(cache):
    publisher = 'Central Statistics Office, Ireland'
    link = 'https://data.cso.ie/table/'

    def table(name):
        url = f'https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/{name}/CSV/1.0/en'
        return csv.DictReader(read(cache, f'ie{name}.csv', url).decode('utf-8-sig').splitlines())

    def language(name, year, total, speakers, others, missing=None):
        unit = 'Ireland · present territory' if year < 1926 else 'Irish Free State' if year < 1937 else 'Ireland'
        ages = 'all ages' if year < 1926 else 'ages 3+'
        groups = {'Can speak Irish': speakers}
        note = 'Ability to speak Irish does not establish mother tongue or frequency of use. '
        if year < 1926:
            note += 'Retabulated for the 26 counties, including only part of Ulster. '
        if missing is None:
            groups['No Irish reported'] = others
            note += 'This table gives no separate count of unanswered questions.'
        else:
            groups.update({'Cannot speak Irish': others, 'Not stated': missing})
            note += 'The denominator includes people who did not answer.'
        add('IE', year, 'L', unit, f'Ability to speak Irish · {ages}', total, publisher, link + name,
            f'{name}, State, {year}, persons', note, groups)

    # The 1926 tables overlap. Use the ages 3+ series from that date.
    # A0902 groups nonresponse with non-speakers in 1996. A0903 separates it.
    for name, years in [('A0901', (1881, 1891, 1901, 1911)),
                        ('A0902', (1926, 1936, 1946, 1961, 1971, 1981, 1986, 1991))]:
        provinces = defaultdict(dict)
        for r in table(name):
            year = int(r['CensusYear'])
            if year in years and r['UNIT'] == 'Number':
                provinces[year, r['Statistic Label']][r['Province']] = int(r['VALUE'])
        for year in years:
            counts = []
            for label in ('Irish speakers', 'Non-Irish speakers'):
                areas = provinces[year, label]
                state = areas.pop('State')
                assert set(areas) == {'Leinster', 'Munster', 'Connacht', 'Ulster (part of)'}
                assert sum(areas.values()) == state
                counts.append(state)
            language(name, year, sum(counts), *counts)

    for name, year in [('A0903', 1996), ('B1104', 2002), ('C0904', 2006)]:
        regions = defaultdict(dict)
        for r in table(name):
            if r['Sex'] == 'Both sexes' and r['UNIT'] == 'Number':
                assert int(r['CensusYear']) == year
                regions[r['Ability to Speak Irish']][r['Regional Authority']] = int(r['VALUE'])
        counts = []
        for label in ('Population', 'All Irish speakers', 'Non-Irish speakers', 'Not stated'):
            areas = regions[label]
            state = areas.pop('State')
            assert len(areas) == 8 and sum(areas.values()) == state
            counts.append(state)
        language(name, year, *counts)

    # FY066 also gives all-age population and percentages among respondents.
    # The first four statistics refer to the full population aged 3 and over.
    rows = {(int(r['Census Year']), r['Sex'], r['Statistic Label']): int(r['VALUE'])
            for r in table('FY066') if r['Age Group'] == 'All ages' and
            r['Counties and Cities'] == 'State' and r['UNIT'] == 'Number'}
    for year in (2011, 2016, 2022):
        counts = []
        for label in ('Population aged 3 years and over', 'Irish speakers', 'Non-Irish speakers', 'Not stated'):
            n = rows[year, 'Both sexes', label]
            assert n == rows[year, 'Male', label] + rows[year, 'Female', label]
            counts.append(n)
        language('FY066', year, *counts)

    groups = {r['Ethnic or Cultural Background']: int(r['VALUE']) for r in table('E8005')
              if r['Birthplace'] == 'All countries' and r['CensusYear'] == '2016'}
    total = groups.pop('All ethnic or cultural backgrounds')
    assert total == 4689921 and len(groups) == 9
    add('IE', 2016, 'N', 'Ireland', 'Ethnic or cultural background', total, publisher, link + 'E8005',
        'E8005, 2016, all countries of birth',
        'Usually resident and present in the State, all ages. The Irish language question has a different base.',
        groups)


def norway():
    # The earlier censuses list Kvens first. Store Sámi first throughout
    # and check each transcription against the male and female subtotals.
    for year, volume, page, total, groups in [
        (1891, 'iii_278', 10, 1988674,
         [(10274, 10512, 20786), (4740, 4638, 9378), (936276, 1022234, 1958510)]),
        (1900, 'iv_083', 10, 2221477,
         [(9565, 10112, 19677), (3973, 3804, 7777), (1053155, 1140868, 2194023)]),
        (1910, 'v_182', 12, 2357790,
         [(9166, 9424, 18590), (3703, 3469, 7172), (1110291, 1221737, 2332028)]),
        (1920, 'vii_081', 139, 2649775,
         [(9612, 9716, 19328), (3808, 3501, 7309), (1446, 1368, 2814), (2620324,)]),
        (1930, 'ix_017', 52, 2814194,
         [(9778, 9330, 19108), (4111, 3693, 7804), (1704, 1488, 3192), (1356326, 1427764, 2784090)]),
    ]:
        # In 1920 the remainder is printed only in the combined-sex table.
        assert all(sum(v[:2]) == v[2] for v in groups if len(v) == 3)
        url = f'https://www.ssb.no/a/histstat/nos/nos_{volume}.pdf#page={page}'
        names = ['Sámi', 'Kven']
        note = 'Historical census classification. The rules changed between censuses. '
        if year < 1920:
            label = 'Table 1, kingdom total'
            note += 'Population present. The remainder includes people of different backgrounds.'
            if year == 1900:
                note += ' The census warns of undercounting in several districts.'
        else:
            label = 'Tables 4 and 5, kingdom total, pp. 51 and 56' if year == 1920 else 'Table 2, kingdom total'
            names.append('Sámi and Kven')
            note += 'Resident population. The mixed Sámi and Kven category is counted once.'
        names.append('Norwegian (census classification)' if year == 1920 else 'Other, mainly Norwegian')
        add('NO', year, 'N', 'Norway', 'Historical population classification', total, 'Statistics Norway',
            url, label, note, dict(zip(names, (v[-1] for v in groups), strict=True)))

    # Table VIII gives both the resident population and the five disjoint
    # home-language combinations. The residual includes homes outside the question.
    rural = [
        (97995, 92631, 311, 287,   0,   0,  0,  0,  22,  25,   0,   0),
        (52843, 49477, 288, 214,  33,  25,  0,  0, 166, 145,   1,   0),
        (28789, 25692, 3563, 3153, 747, 634, 20, 19, 327, 277, 160, 124),
    ]
    totals = list(map(sum, zip(*rural, strict=True)))
    assert totals == [179627, 167800, 4162, 3654, 780, 659, 20, 19, 515, 447, 161, 124]
    people, *uses = [sum(pair) for pair in zip(totals[::2], totals[1::2])]
    assert sum(uses) == 10541
    names = ['Sámi', 'Kven', 'Sámi and Kven', 'Sámi and Norwegian', 'Kven and Norwegian']
    add('NO-NOR', 1950, 'U', 'Northern Norway · rural municipalities', 'Daily home language · Sámi and Kven',
        people, 'Statistics Norway', 'https://www.ssb.no/a/histstat/nos/nos_xi_236.pdf#page=65',
        'Table VIII, rural totals by county. See also pp. 21–22, table 12.',
        'Rural Nordland, Troms and Finnmark only. The question targeted Sámi and Kven households. '
        'Each combination counts once. Remaining residents include households outside the question.',
        {**dict(zip(names, uses, strict=True)), 'Remaining population': people - sum(uses)})

    # The supplemental schedule reports two different questions over the same tracts.
    for basis, question, table, page, names, expected, rows in [
        ('L', 'Was Sámi the first language spoken?', 1, 21,
         ['Sámi', 'Another first language', 'No response'], [10535, 86499, 16840],
         [(507, 6391, 7862), (1446, 24359, 5355), (8582, 55749, 3623)]),
        ('N', 'Sámi self-identification', 4, 22,
         ['Sámi', 'Does not identify as Sámi', 'Uncertain', 'Declined to answer', 'No response'],
         [9175, 83674, 2632, 1813, 16580],
         [(668, 6015, 111, 159, 7807), (944, 23817, 746, 333, 5320), (7563, 53842, 1775, 1321, 3453)]),
    ]:
        assert list(map(sum, rows)) == [14760, 31160, 67954]
        assert list(map(sum, zip(*rows, strict=True))) == expected
        add('NO-NOR', 1970, basis, 'Northern Norway · selected census tracts', question, 113874,
            'Statistics Norway · V. Aubert', f'https://www.ssb.no/a/histstat/art/art_107.pdf#page={page}',
            f'Articles 107, table {table}, Nord-Norge i alt',
            'Selected tracts in Nordland, Troms and Finnmark with at least one answered supplementary form. '
            'The denominator includes all residents in those tracts. First language and identity are separate questions.',
            dict(zip(names, expected, strict=True)))


def swiss_guard():
    # One completed ceremony per date. Use the language of the oath itself.
    # Neither a recruit's canton nor the language of a speech supplies a count.
    ceremonies = [
        (1996, 28, (19, 5, 3, 1), 'APIC · cath.ch', '6 May 1996',
         'https://cath.ch/newsf/apic-prestation-serment-28-gardes-suisses-discours-pape'),
        (2007, 38, (22, 11, 3, 2), 'ATS · L’Express', '7 May 2007, Monde, p. 22',
         'https://doc.rero.ch/record/75930/files/2007-05-07.pdf#page=22'),
        (2016, 23, (11, 10, 1, 1), 'Keystone-SDA · SWI swissinfo.ch', '6 May 2016',
         'https://www.swissinfo.ch/ger/23-neue-schweizergardisten-im-vatikan-vereidigt/42138466'),
        (2019, 23, (12, 4, 5, 2), 'Vatican News', '7 May 2019',
         'https://www.vaticannews.va/de/vatikan/news/2019-05/'
         'schweizergarde-vereidigung-23-gardisten-eid-abgelegt-gardekaplan.html'),
        (2020, 38, (22, 12, 3, 1), 'Vatican News', '5 October 2020',
         'https://www.vaticannews.va/de/vatikan/news/2020-10/'
         'vatikan-38-schweizergarde-vereidigt-graf-widmer-reden-video.html'),
        (2021, 34, (23, 8, 2, 1), 'Keystone-ATS · SWI swissinfo.ch', '6 May 2021',
         'https://www.swissinfo.ch/fre/'
         'le-pr%C3%A9sident-de-la-conf%C3%A9d%C3%A9ration-rend-visite-au-pape-fran%C3%A7ois/46596550'),
        (2022, 36, (22, 12, 2, 0), 'Vatican News', '6 May 2022',
         'https://www.vaticannews.va/de/vatikan/news/2022-05/schweizergarde-vereidigung-audienzhalle.html'),
        (2023, 23, (12, 7, 2, 2), 'Katholisches Medienzentrum · kath.ch', '7 May 2023',
         'https://www.kath.ch/newsd/23-schweizergardisten-vereidigt-eine-grosse-familie/'),
        (2024, 34, (16, 16, 2, 0), 'Keystone-ATS · LFM', '6 May 2024',
         'https://www.lfm.ch/actualite/suisse/le-pape-aux-gardes-suisses-moins-de-portables-visitez-rome/'),
    ]
    for year, total, counts, publisher, reported, url in ceremonies:
        day = '4 October' if year == 2020 else '6 May'
        add('VA-SG', year, 'U', 'Swiss Guard recruits · Vatican City', 'Language of the oath', total,
            publisher, url, f'Report of {reported}. Oath languages at the {day} {year} ceremony.',
            'Only new recruits taking the oath at this ceremony. Each used one language. '
            'The figures cannot describe the whole Guard, Vatican residents or the recruits’ home languages.',
            dict(zip(('German', 'French', 'Italian', 'Romansh'), counts, strict=True)))


def sweden():
    url = ('https://share.scb.se/ov9993/data/historisk%20statistik//SOS%201911-/'
           'Statistisk%20%C3%A5rsbok%20(SOS)%201914-2014/Statistisk-arsbok-for-Sverige-1945.pdf#page=38')
    # Each triplet is men, women, both. Table 4 gives the kingdom total
    # and table 15 gives two groups across all counties, above the local detail.
    for year, population, finns, sami in [
        (1880, (2215243, 2350425, 4565668), (8457, 8519, 16976), (3140, 3264, 6404)),
        (1890, (2317187, 2467794, 4784981), (9848, 9657, 19505), (3433, 3413, 6846)),
        (1900, (2506436, 2630005, 5136441), (11225, 10913, 22138), (3469, 3514, 6983)),
        (1910, (2698729, 2823674, 5522403), (12935, 12355, 25290), (3611, 3527, 7138)),
        (1920, (2898256, 3006233, 5904489), (15263, 14984, 30247), (3702, 3460, 7162)),
        (1930, (3020848, 3121343, 6142191), (16966, 16963, 33929), (3349, 3132, 6481)),
    ]:
        assert all(m + f == n for m, f, n in (population, finns, sami))
        note = ('The yearbook identifies Finns and Sámi. The rest of the kingdom is shown together '
                'without assigning an ethnicity.')
        if year == 1930:
            note += ' The reporting rules changed in 1930.'
        add('SE', year, 'N', 'Sweden', 'Historical population classification', population[2],
            'Statistics Sweden', url, 'Statistical yearbook 1945, tables 4 and 15, pp. 4 and 18', note,
            {'Finnish': finns[2], 'Sámi': sami[2], 'Remaining population': population[2] - finns[2] - sami[2]})

    # National supplement, not the regional table 3 or the whole population.
    # Reconcile both ways of entering the supplement before grouping by language.
    both, parents, current, neither = 4125, 1138, 15, 4915
    assert both + current == 4140 and both + parents == 5263
    assert both + parents + current == 5278 == 4971 + 307
    assert 4971 + neither == 9886
    add('SE-SAM', 1945, 'U', 'Sámi census supplement · Sweden', 'Sámi in the current and parental home', 10193,
        'Statistics Sweden', 'https://share.scb.se/ov9993/data/historisk%20statistik/SOS%201911-/'
        'Folk-%20och%20bostadsr%C3%A4kningarna/Folkr%C3%A4kningen%201910-1960/'
        'Folkr%C3%A4kningen%201945%20%28SOS%29/Folkrakningen-1945_4.pdf#page=19',
        '1945 census, volume IV, pp. 5* and 19*, table 1, p. 3, national totals',
        'Includes people recorded with Sámi in their current or parental home or eligible for reindeer herding. '
        'Coverage outside the three northernmost counties may be incomplete. The criteria changed after 1930.',
        {'Sámi in both homes': both, 'Sámi only in parental home': parents,
         'Sámi only in current home': current, 'No Sámi recorded at home': neither})

    # SOU 1983:57, table 10, grades 1–3, 4–6 and 7–9 and the published totals.
    rows = {
        'Arabic': (665, 504, 337, 1506),
        'Assyrian/Syriac group': (999, 972, 669, 2640),
        'Danish': (1089, 1234, 1133, 3456),
        'English': (1325, 1311, 958, 3594),
        'Estonian': (90, 115, 217, 422),
        'Finnish': (11343, 12714, 13010, 37067),
        'French': (299, 277, 192, 768),
        'Greek': (1007, 984, 843, 2834),
        'Icelandic': (214, 176, 103, 493),
        'Italian': (495, 514, 532, 1541),
        'Yugoslav languages': (2767, 2857, 2419, 8043),
        'Chinese': (454, 360, 378, 1192),
        'Norwegian': (527, 605, 614, 1746),
        'Polish': (1043, 848, 559, 2450),
        'Portuguese': (180, 187, 150, 517),
        'Romani language': (167, 114, 90, 371),
        'Sámi': (104, 135, 96, 335),
        'Spanish': (2077, 1626, 1253, 4956),
        'Czech': (218, 206, 137, 561),
        'Turkish': (778, 650, 486, 1914),
        'German': (1292, 1861, 1993, 5146),
        'Hungarian': (658, 648, 574, 1880),
        'Other languages': (1254, 1157, 875, 3286),
    }
    assert all(a + b + c == n for a, b, c, n in rows.values())
    assert list(map(sum, zip(*rows.values()))) == [29045, 30055, 27618, 86718]
    for year, total, finnish in [(1978, 81214, 39104), (1979, 85449, 40338), (1980, 86596, 39737),
                                 (1981, 87002, 38661), (1982, 86718, 37067)]:
        note = 'Week 45. Only pupils in grades 1–9 recorded with a home language other than Swedish. '
        if year == 1982:
            groups = {name: counts[-1] for name, counts in rows.items()}
            assert groups['Finnish'] == finnish
            note += 'The Assyrian/Syriac category groups pupils of that origin across several home languages.'
        else:
            groups = {'Finnish': finnish, 'Other non-Swedish home languages': total - finnish}
            note += 'The historical comparison gives a separate count for Finnish only.'
        add('SE-EDU', year, 'U', 'Sweden · compulsory schools', 'Home languages other than Swedish', total,
            'Statistics Sweden · SOU 1983:57',
            'https://filedn.com/ljdBas5OJsrLJOq6KhtBYC4/forarbeten/sou/1983/sou-1983-57.pdf#page='
            + ('78' if year == 1982 else '81'),
            'Olika ursprung, gemenskap i Sverige, tables 14 and 16, p. 79' +
            (', and table 10, p. 76' if year == 1982 else ''), note, groups)


def austrian_language_returns():
    # 1890, both printings of table 5 checked against the Galician handbook,
    # table 6. The first value in each row is the published denominator.
    # The Küstenland and Dalmatia totals are checks, never extra map points.
    lands, by_marker = {}, defaultdict(list)
    with (HERE / 'austria-1890.csv').open(encoding='utf-8', newline='') as f:
        rows = csv.reader(f)
        columns = next(rows)[3:]
        for land, marker, total, *values in rows:
            assert land not in lands and marker in ('', 'AT', 'CZ', 'SI')
            assert len(values) == len(columns) == 9
            counts = tuple(map(int, values))
            assert min(counts) >= 0 and sum(counts) == int(total), land
            lands[land] = (int(total), *counts)
            by_marker[marker].append(land)
    assert len(lands) == 14
    assert tuple(map(sum, zip(*lands.values()))) == (
        23473056, 8461580, 5472871, 3719232, 3105221, 1176672, 644926, 675305, 209110, 8139)
    assert lands['Carniola'][5] + lands['Carniola'][6] == 466928
    question = 'Language of everyday use'
    source = ('https://www.stat.gov.rs/media/2570/'
              'spisakstarihstatistickihknjigaaustougarskemonarhije-1887-1901.pdf#page=27')
    for code, title, expected, scope in [
        ('AT', 'Seven Austrian crown lands', 5920772,
         'The same seven lands as in 1910. Tyrol and Vorarlberg share a row.'),
        ('CZ', 'Czech lands', 8654903, 'Includes the whole of Austrian Silesia.'),
        ('SI', 'Duchy of Carniola', 495654, 'Only part of present Slovenia.'),
    ]:
        names = by_marker[code]
        total, *values = map(sum, zip(*(lands[name] for name in names)))
        assert total == expected
        add(code, 1890, 'U', title + ' · Austria-Hungary', question, total,
            'Austrian Central Statistical Commission', source,
            'Österreichisches Statistisches Handbuch, 1898 and 1899 volumes, III, p. 5, table 5. '
            + ', '.join(names) + '.',
            f'Austrian citizens present on 31 December 1890. {scope} The language columns were '
            'checked against the totals for all 14 reporting areas.',
            dict(zip(columns, values, strict=True)))

    add('AT-KTN', 1900, 'U', 'Duchy of Carinthia · Austria-Hungary', question, 360800,
        'Fran Zwitter · SIstory',
        'https://www.sistory.si/media/legacy/publikacije/9001-10000/9169/fran_zwitter_prebivalstvo-na-slovenskem_1936_A.pdf#page=94',
        'Prebivalstvo na Slovenskem, p. 94, Koroška, 1900 columns.',
        'Austrian citizens present in historical Carinthia, including territory now in Slovenia '
        'and Italy. The table gives only the Slovene count and the total.',
        {'Slovene': 90495, 'All other languages': 360800 - 90495})

    # The Trieste language totals and Slovene counts also appear in
    # Zwitter, pp. 93–94. The population column includes foreign citizens.
    for year, present, total, values in [
        (1890, 157466, 135415, (7107, 100039, 27725, 404, 140)),
        (1900, 178599, 151010, (8880, 116825, 24679, 451, 175)),
    ]:
        assert values[2] == {1890: 27725, 1900: 24679}[year]
        add('IT-TRS', year, 'U', 'Trieste and its territory · Austria-Hungary', question, total,
            'Francesco Scabar · Quaderni 30 (2019)', 'https://hrcak.srce.hr/en/file/368464#page=4',
            f'P. 310, Andamento popolazione Trieste, {year} row. Zwitter, pp. 93–94, Trst.',
            f'The five language columns cover {total:,} Austrian citizens among {present:,} people present. '
            'Only Trieste and its territory within the Austrian Littoral.',
            dict(zip(('German', 'Italian', 'Slovene', 'Serbo-Croatian', 'Other'), values, strict=True)))

    # Table 3. Combine the municipal rows once, checking each judicial
    # subdivision. The parallel religion columns cover a different base.
    bay = [
        ((3902, 117, 80, 372), [(2789, 108, 80, 359), (1113, 9, 0, 13)]),
        ((7809, 353, 714, 712), [(3355, 327, 646, 603), (666, 7, 17, 7), (925, 1, 0, 0),
                               (678, 0, 0, 1), (526, 15, 2, 96), (584, 1, 35, 0),
                               (339, 0, 0, 0), (736, 2, 14, 5)]),
        ((2478, 64, 42, 14), [(957, 2, 6, 5), (1521, 62, 36, 9)]),
    ]
    for subtotal, towns in bay:
        assert tuple(map(sum, zip(*towns))) == subtotal
    values = tuple(map(sum, zip(*(subtotal for subtotal, towns in bay))))
    assert values == (14189, 534, 836, 1098)
    add('ME-KOT', 1890, 'U', 'Inner Bay of Kotor · Austria-Hungary', question, 18006 - 1349,
        'Ivan Crkvenčić and Antun Schaller · Hrvatski geografski glasnik 68/1 (2006)',
        'https://hrcak.srce.hr/en/file/15258#page=5', 'P. 55, table 3, Govorni jezici. Scope on p. 52.',
        'The language table covers 16,657 of 18,006 people in twelve coastal municipalities. '
        'This is a smaller area than Kotor district in the other years. The Principality of Montenegro is outside it.',
        dict(zip(('Serbo-Croatian', 'German', 'Italian', 'Other'), values, strict=True)))


def alpine_lands(cache):
    austrian_language_returns()
    question = 'Language of everyday use'
    territory = 'Duchy of Carniola · Austria-Hungary'
    add('SI', 1900, 'U', territory, question, 504332, 'Fran Zwitter · SIstory',
        'https://www.sistory.si/media/legacy/publikacije/9001-10000/9169/fran_zwitter_prebivalstvo-na-slovenskem_1936_A.pdf#page=94',
        'Prebivalstvo na Slovenskem, pp. 93–94, Kranjska, note 3',
        'Austrian citizens present in Carniola. Note 3 combines Slovene and Serbo-Croatian. '
        'The other languages are the balance of the total. The crown land covered part of present Slovenia.',
        {'Slovene and Serbo-Croatian': 475477, 'All other languages': 504332 - 475477})

    # Suppan, table 2. Zwitter independently records the two South Slavic
    # columns together, in the same scope as the 1900 return.
    groups = {'Slovene': 490978, 'Serbo-Croatian': 205, 'German': 27915, 'Italian': 369}
    assert groups['Slovene'] + groups['Serbo-Croatian'] == 491183
    groups['Languages not itemised'] = 520327 - sum(groups.values())
    add('SI', 1910, 'U', territory, question, 520327, 'Arnold Suppan · Austrian Academy of Sciences',
        'https://austriaca.at/0xc1aa5576%200x003acef7.pdf#page=239',
        'Hitler – Beneš – Tito, table 2, p. 224, Krain',
        'Austrian citizens present in Carniola. The four named languages leave 860 people in other categories. '
        'The crown land covered part of present Slovenia.', groups)

    # The land summaries report German everywhere, but the other columns
    # vary by volume. Keep the scope of each column in its label.
    total = 0
    groups = Counter()
    fields = {'lang_german': 'German', 'lang_slovene': 'Slovene in Styria and Carinthia',
              'lang_czech': 'Bohemian, Moravian and Slovak in Lower Austria',
              'lang_italian': 'Italian and Ladin in Tyrol and Vorarlberg', 'lang_other': 'Other languages'}
    controls = {'Niederösterreich': 3264010, 'Oberösterreich': 843146, 'Salzburg': 208562,
                'Steiermark': 1394699, 'Tirol': 916265, 'Vorarlberg': 132908}
    for stem in ('lower-austria', 'upper-austria', 'salzburg', 'styria', 'tyrol-vorarlberg'):
        file = stem + '-1910.csv'
        raw = read(cache, file, 'https://europeanpeoplesatlas.org/data/census/' + file)
        for r in csv.DictReader(raw.decode('utf-8-sig').splitlines()):
            if r['level'] != 'land':
                continue
            n = int(r['total']) - int(r['foreigners'])
            values = {fields[k]: int(v) for k, v in r.items() if k.startswith('lang_') and v and int(v)}
            assert n == controls.pop(r['name'].removeprefix('Landessumme für ')) == sum(values.values())
            total += n
            groups.update(values)
    assert not controls
    # Carinthia has no land row in the local transcription. Use the same
    # citizen denominator as Carniola and Styria in Suppan, table 2.
    total += 387072
    groups.update({'German': 304287, fields['lang_slovene']: 82212, 'Other languages': 387072 - 304287 - 82212})
    assert total == 7146662
    add('AT', 1910, 'U', 'Seven Austrian crown lands · Austria-Hungary', question, total,
        'Austrian Statistical Commission and Arnold Suppan', 'https://europeanpeoplesatlas.org/sources/austria-1910/',
        'Spezialortsrepertorium, six land totals, and Suppan, table 2, p. 224, Kärnten',
        'Lower and Upper Austria, Salzburg, Styria, Carinthia, Tyrol and Vorarlberg. Includes areas now in Italy '
        'and Slovenia. Only Austrian citizens present. German is shown throughout. Other languages include '
        'speakers outside the lands where their language was listed separately.', groups)


def austria(cache):
    alpine_lands(cache)
    # The provincial report defines the remainder as other or unknown.
    # Its 1961 language breakdown is restricted to selected areas.
    for year, question, total, german, slovene, windisch, other, scope in [
        (1923, 'Language spoken best and used for thinking', 371227, 331910, 37292, 0, 2025,
         'People present at the census.'),
        (1934, 'Language of cultural affiliation', 405129, 376930, 26796, 0, 1403,
         'Residents were asked which linguistic culture they identified with.'),
        (1939, 'Mother tongue', 416268, 373089, 21701, 21478, 0,
         'German Reich citizens only. The nationality question is separate.'),
        (1951, 'Language of everyday use', 474764, 428784, 22329, 19766, 3885,
         'Residents including foreign citizens.'),
    ]:
        note = 'Carinthia only. ' + scope
        if windisch:
            note += (' The census separated Slovene and Windisch, a historical label for Slovene dialects. '
                     'Both categories include bilingual responses. The published counts include these once.')
        add('AT-KTN', year, 'U' if year == 1951 else 'L',
            'Carinthia · ' + ('German Reich' if year == 1939 else 'Austria'), question, total,
            'Carinthian provincial government · Statistics Austria',
            'https://www.nsks.at/images/downloads/408/2020_69a_bericht_de_web_%281%29.pdf#page=55',
            f'Bericht 2020 zur Lage der slowenischen Volksgruppe, p. 52, {year} and notes 1–5', note,
            {'German': german, 'Slovene': slovene, 'Windisch (source category)': windisch, 'Other or unknown': other})

    url = 'https://www.statistik.at/fileadmin/pages/402/Umgangssprache.ods'
    read(cache, 'atnew.ods', url)
    with ZipFile(cache / 'atnew.ods') as book:
        root = etree.fromstring(book.read('content.xml'))
    table = root.findall('.//{*}table')[1]
    rows = table.findall('{*}table-row')
    assert 'österreichischer Staatsbürgerschaft' in ''.join(rows[0].itertext())
    languages = {'Kroatisch': 'Croatian', 'Slowenisch': 'Slovene', 'Tschechisch': 'Czech',
                 'Ungarisch': 'Hungarian', 'Slowakisch': 'Slovak', 'Serbokroatisch': 'Serbo-Croatian',
                 'Türkisch': 'Turkish', 'Sonstige (einschl. unbekannt)': 'Other or unknown'}
    # A1 counts citizens. For 2001 we already have all residents, including non-citizens.
    for year, first, end, total in [(1971, 2, 11, 7279630), (1981, 11, 23, 7263890), (1991, 23, 35, 7278096)]:
        assert ''.join(rows[first].itertext()).strip() == str(year)
        values = []
        for row in rows[first+1:end]:
            label = ''.join(row[0].itertext()).removesuffix('2)').removesuffix('1)')
            counts = [int(c.get('{urn:oasis:names:tc:opendocument:xmlns:office:1.0}value')) for c in row[1:11]]
            assert len(counts) == 10 and counts[0] == sum(counts[1:])
            values.append((label, counts[0]))
        assert [k for k, n in values[:3]] == ['Insgesamt', 'Ausschließlich Deutsch', 'Andere Sprache']
        groups = {languages[k]: n for k, n in values[3:]}
        assert sum(groups.values()) == values[2][1] and values[0][1] == total
        groups['German only'] = values[1][1]
        add('AT', year, 'U', 'Austria · citizens only', 'Language of daily use', total, 'Statistics Austria',
            url, f'A1, Austria column, rows {first+2}–{end}',
            'Austrian citizens living in Austria. Languages used alongside German are counted once under '
            'the other language. The 2001 table covers all residents.', groups)


def malta():
    # Brincat's separate language columns can overlap. Compare just the
    # English count with the population in NSO Census 2021, tables 1–2.
    # Table 2 also gives a second check from the male and female counts.
    for year, men, women, population, english, italian in [
        (1891, 81316, 83721, 165037, 13604, 18052),
        (1911, 105601, 105963, 211564, 27811, 24247),
        (1921, 102745, 109513, 212258, 36774, 25329),
        (1931, 117457, 124164, 241621, 54700, 32416),
    ]:
        assert men + women == population and 0 < min(english, italian) <= max(english, italian) < population
        scope = ('The census excludes non-Maltese service personnel but includes their families.'
                 if year == 1931 else 'The census excludes non-Maltese service personnel and their families.')
        add('MT', year, 'L', 'Malta and Gozo', 'Recorded knowledge of English', population,
            'Joseph M. Brincat · National Statistics Office, Malta',
            'https://www.academia.edu/42810086/The_Language_Question_and_Education_a_political_controversy_on_a_linguistic_topic',
            f'Yesterday’s Schools (2017), chapter 10, table 1, {year}. Population from NSO Census 2021, tables 1–2.',
            f'{scope} The remainder includes anyone outside the language question. The separate Italian '
            f'count ({italian:,}) can include English speakers and is not added. The 1901 table has a narrower base.',
            {'English recorded': english, 'Remaining population': population - english})

    # Table 15 crosses six levels of Italian (rows) with English (columns).
    # The speaking levels are speak only, speak and read, and speak/read/write.
    # Sum just those nine intersections and use table 14 for the margins.
    groups = Counter()
    for people, english, italian, cells in [
        (78838, 12984, 12279, [749, 12, 41, 42, 132, 37, 272, 158, 7512]),
        (79929, 5938, 8748, [120, 6, 11, 14, 75, 24, 76, 92, 4029]),
    ]:
        both = sum(cells)
        assert 0 < both <= min(english, italian) and english + italian - both <= people
        groups['Speaks English and Italian'] += both
        groups['Speaks English but not Italian'] += english - both
        groups['Speaks Italian but not English'] += italian - both
        groups['Speaks neither English nor Italian'] += people - english - italian + both
    assert groups['Speaks English and Italian'] + groups['Speaks English but not Italian'] == 18922
    assert groups['Speaks English and Italian'] + groups['Speaks Italian but not English'] == 21027
    add('MT', 1901, 'L', 'Malta and Gozo', 'Spoken English and Italian · ages 5+', 158767,
        'Great Britain, Census Office',
        'https://www.tradeshouselibrary.org/uploads/4/7/7/2/47723681/census_of_the_british_empire._1901.pdf#page=151',
        'Census of the British Empire, 1901, p. 83, Maltese Islands, tables 14 and 15.',
        'People aged five or older born in the Maltese Islands or of Maltese parentage. '
        'Speaking ability, including everyone who could speak both languages once. '
        'The census reported reading and writing skills in Maltese separately.', groups)

    # Question 22 allowed several languages. Only one yes/no margin is additive.
    total, maltese = 324386, 317311
    add('MT', 1995, 'L', 'Malta', 'Conversational Maltese · ages 10+', total,
        'National Statistics Office, Malta',
        'https://nso.gov.mt/wp-content/uploads/Census2005_vol1.pdf#page=42',
        'Census 2005, volume 1, p. xlii, table 17, 1995 column. Census 1995, question 22.',
        'The census allowed more than one language. The remainder includes anyone who did '
        'not report speaking Maltese. Other language totals overlap this count.',
        {'Can speak Maltese': maltese, 'Maltese not reported': total - maltese})


def bilbao():
    # Table 6, in printed order. Use the recount of the register forms, not
    # the 1922 summary in table 1 or the larger INE population in note 24.
    districts = [
        (11142, 1117), (11280, 1157), (11008, 1609), (6971, 1266), (10911, 2467),
        (12481, 2877), (11390, 2635), (8893, 2395), (9925, 2782), (9885, 3273),
    ]
    assert all(0 <= n <= residents for residents, n in districts)
    total, basque = map(sum, zip(*districts))
    assert (total, basque) == (103886, 21578) and round(100 * basque / total, 2) == 20.77
    add('ES-BIL', 1920, 'L', 'Bilbao · Spain', 'Knowledge of Basque, including learners', total,
        'Mikel Aizpuru Murua and Karmele Zarraga Sangroniz · Bidebarrieta 22 (2011)',
        'https://ojs.ehu.eus/index.php/Bidebarrieta/article/download/18748/16707#page=13',
        '1920 municipal register, table 6, p. 127. Coding and denominator on p. 121.',
        'The ten districts of Bilbao in 1920 exclude Begoña and Deusto. The recount includes partial '
        'knowledge and people learning Basque. The remainder includes missing answers.',
        {'Some Basque or learning': basque, 'Remaining population': total - basque})


def catalonia(cache):
    # Barcelona table 2.5 groups municipalities by size. The skills overlap.
    # Check all seven column totals, then use the balanced metropolitan row.
    by_size = [
        (8395, 6699, 1515, 5798, 1878, 97, 10369),
        (16678, 11002, 3169, 7848, 4158, 98, 20935),
        (69779, 45676, 11216, 34481, 58933, 1113, 129825),
        (141154, 87495, 19978, 62585, 90883, 3105, 235142),
        (449780, 254830, 51717, 172523, 381620, 413, 831812),
        (1447460, 1056255, 333541, 815152, 226867, 60243, 1734571),
    ]
    assert [sum(col) for col in zip(*by_size)] == [2133246, 1461957, 421136, 1098387, 764339, 65069, 2962654]
    add('ES-BCN', 1975, 'L', 'Metropolitan Barcelona · Spain', 'Understanding Catalan', 2962654,
        'Modest Reixach i Pla · Generalitat de Catalunya and Fundació Jaume Bofill',
        'https://www.equitat.org/uploads/docs/4/y/h/o/z/t/x/y/a/0381_1_0.pdf#page=34',
        '1975 municipal register, metropolitan area, p. 32, table 2.5, total row.',
        'All ages in 27 municipalities. Four population-size rows differ by one person each. '
        'The metropolitan total balances. Speaking, writing and habitual use overlap comprehension.',
        {'Understands Catalan': 2133246, 'Does not understand Catalan': 764339, 'Not recorded': 65069})

    url = 'https://www.idescat.cat/pub/?id=censp&n=17'
    for first, suffix, years in [(1981, '&t=198100', [1981]), (1986, '&t=198600', [1986]),
                                 (1991, '', [1991, 1996, 2001])]:
        page = dom.fromstring(read(cache, f'idescat{first}.html', url + suffix).decode('utf-8'))
        rows = {}
        for row in page.xpath('//table/tbody/tr'):
            cells = [x.text_content().strip().replace('.', '') for x in row.xpath('./th|./td')]
            if cells[0] in map(str, years):  # The 2011 row includes rounded survey estimates.
                year = int(cells[0])
                assert year not in rows
                rows[year] = list(map(int, cells[1:]))
        for year in years:
            if year == 1981:
                yes, no, blank, total = rows[year]
            elif year == 1986:
                total, yes, _, _, _, no, blank = rows[year]
            else:
                yes, _, _, _, no, total = rows[year]
                blank = 0
            source = {1981: 'Municipal register', 1986: 'Municipal register',
                      1996: 'Population statistics'}.get(year, 'Population census')
            add('ES-CAT', year, 'L', 'Catalonia · Spain', 'Understanding Catalan · ages 2+', total,
                'Idescat', url + suffix, f'{source}, Catalunya, coneixement del català, {year} row.',
                'Residents aged two or older in Catalonia. Only the comprehension question is used. '
                'Speaking, reading and writing skills can overlap.',
                {'Understands Catalan': yes, 'Does not understand Catalan': no, 'Not recorded': blank})


def caucasus_schools():
    # Magsumov et al., part 1, tables 13–14. The 1889 and 1894 ethnic
    # totals differ from the enrolments. The 1904 groups are estimates.
    # From 1908 use part 2, tables 10–11. The two sources agree in 1908.
    author = 'T. A. Magsumov et al. · European Journal of Contemporary Education (2020)'
    groups = ['Russian', 'Georgian', 'Armenian', 'Tatar', 'Mountain peoples', 'Jewish', 'Other']
    for year, boys, girls, total, counts in [
        (1884, 60, 84, 144, [14, 1, 90, 1, 34, 2, 2]),
        (1898, 1002, 164, 1166, [33, 2, 722, 8, 14, 3, 384]),
        (1900, 1416, 297, 1713, [153, 2, 854, 24, 12, 5, 663]),
        (1908, 3360, 830, 4190, [1139, 21, 1559, 264, 15, 1192]),
        (1909, 3917, 961, 4878, [1033, 11, 1873, 288, 95, 1578]),
        (1910, 5011, 1263, 6274, [1138, 20, 2604, 568, 163, 1781]),
        (1911, 6341, 1803, 8144, [1245, 10, 3530, 634, 488, 2237]),
        (1912, 8401, 2117, 10518, [1235, 9, 4991, 478, 660, 3145]),
        # 1913 groups sum to 12,700 against an enrolment of 12,650.
        (1914, 9335, 3369, 12704, [1539, 21, 6481, 874, 760, 3029]),
    ]:
        assert boys + girls == total
        early = year < 1908
        ref = 'Part 1, tables 13–14, pp. 229–230' if early else 'Part 2, tables 10–11, pp. 467–468'
        doc = 'EJ1249719' if early else 'EJ1262686'
        note = ('Primary pupils in the Kars oblast school returns. The oblast extended beyond today’s '
                'Turkish border. The categories follow the education district reports. ')
        if year == 1884:
            note += 'The 84 girls attended a private school.'
        elif not early:
            note += 'The later series covers ministry schools. Jewish pupils have no separate column.'
        labels = groups if early else groups[:5] + ['Other']
        add('TR-KAR-EDU', year, 'N', 'Kars oblast · primary schools', 'Recorded ethnicity · primary pupils',
            total, author, f'https://files.eric.ed.gov/fulltext/{doc}.pdf#page=10',
            f'The System of Public Education in Kars Oblast, {ref}, {year} row.',
            note.strip(), dict(zip(labels, counts, strict=True)))

    # The Erivan teacher seminary has an incomplete 1914 breakdown.
    # Keep the same four gymnasia at both dates. In 1914 the two Erivan
    # girls' columns balance only as a pair, so never assign them by school.
    labels = ['Armenian', 'Russian', 'Georgian', 'Tatar', 'Mountain peoples', 'Other']
    for year, all_boys, seminary, boys, all_girls, erivan, alexandropol in [
        (1908, 653, 85, [304, 103, 8, 118, 2, 33], 981,
         ([259, 137, 27, 5, 2, 15], [152, 8, 2, 0, 0, 2]), [233, 121, 8, 0, 0, 10]),
        (1914, 804, 120, [404, 94, 24, 131, 0, 31], 1224,
         ([249, 25, 10, 5, 0, 3], [233, 106, 12, 12, 2, 14]), [318, 150, 40, 0, 0, 45]),
    ]:
        assert sum(boys) == all_boys - seminary
        assert sorted(map(sum, erivan)) == ([164, 445] if year == 1908 else [292, 379])
        assert sum(alexandropol) == (372 if year == 1908 else 553)
        assert sum(map(sum, erivan)) + sum(alexandropol) == all_girls
        counts = map(sum, zip(boys, *erivan, alexandropol, strict=True))
        note = ('Year-end enrolment at one boys’ and two girls’ schools in Erivan and one girls’ '
                'school in Alexandropol. The teacher seminary is excluded in both years.')
        if year == 1914:
            note += ' The two Erivan girls’ breakdowns match the combined enrolment only.'
        add('AM-EDU', year, 'N', 'Erivan and Alexandropol · secondary schools',
            'Recorded ethnicity · secondary pupils', all_boys - seminary + all_girls,
            'A. M. Mamadaliev et al. · Bylye Gody 17(2), 2022',
            f'https://bg.cherkasgu.press/pdf.html?n=1655137049.pdf#page={165 if year == 1908 else 166}',
            f'The System of Public Education in the Erivan Province, part 3, pp. 716–718 and table 1, {year}.',
            note, dict(zip(labels, counts, strict=True)))


def salonica_school():
    # Bouroutis, Mingling Together, p. 273, tables 1 and 2. Use the
    # religious breakdown only as a cross-check on each enrolment.
    years = (1897, 1901, 1903, 1904, 1905, 1906, 1907)
    totals = (202, 187, 162, 160, 152, 160, 162)
    by_religion = [
        (38, 27, 28, 32, 30, 34, 38), (30, 29, 31, 32, 27, 28, 26),
        (71, 39, 27, 26, 27, 28, 25), (2, 2, 2, 4, 4, 2, 2),
        (55, 78, 61, 53, 47, 50, 55), (6, 12, 13, 13, 17, 18, 16),
    ]
    assert tuple(map(sum, zip(*by_religion, strict=True))) == totals
    languages = {
        'German': (49, 53, 41, 50, 37, 47, 47),
        'Italian': (25, 9, 9, 10, 11, 10, 8),
        'English': (6, 1, 2, 4, 4, 5, 7),
        'French': (4, 8, 8, 6, 8, 5, 6),
        'Sephardic (mother tongue)': (38, 59, 54, 44, 40, 45, 48),
        'Bulgarian': (5, 1, 4, 3, 4, 6, 6),
        'Greek': (64, 36, 24, 25, 26, 20, 20),
        'Albanian': (3, 2, 2, 2, 2, 2, 3),
        'Turkish': (7, 10, 11, 11, 15, 16, 14),
        'Armenian': (0, 5, 3, 4, 4, 3, 2),
    }
    # Blank cells disappear in the text edition. The three columns in
    # Schools, Clubs, and Enterprise, table 2, fix the singletons in
    # 1897 and 1905. Only the combined row is certain for 1904, 1906–07.
    remaining = (1, 3, 4, 1, 1, 1, 1)
    assert sum(remaining) == sum([1, 3, 4, 1, 1]) + sum([1, 1])
    for i, (year, total) in enumerate(zip(years, totals, strict=True)):
        groups = {label: row[i] for label, row in languages.items()}
        note = ('One school in Ottoman Salonica, outside the Greek kingdom. Shown at the start of the '
                'school year. The author calls the Spanish language category Sephardic in English.')
        if year in (1904, 1906, 1907):
            groups['Serbian or Russian'] = remaining[i]
            note += ' The available text leaves one pupil’s placement between Serbian and Russian unclear.'
        else:
            groups['Russian' if year == 1905 else 'Serbian'] = remaining[i]
        add('GR-TH-EDU', year, 'L', 'Salonica (Thessaloniki) · German School · Ottoman Empire',
            'Mother tongue · pupils only', total, 'Andreas K. Bouroutis · Mingling Together',
            'https://www.academia.edu/34337732',
            f'The German School of Thessaloniki, p. 273, table 1, Μητρική γλώσσα, {year}–{year+1}.',
            note, groups)


def welsh_schools():
    publisher = 'D. G. Williams · The Open University (1984)'
    title = 'Bilingual education in Cardiganshire, 1904–1974'

    def reference(page, table):
        # Sixteen sheets precede printed page 1 in the repository copy.
        return (f'https://oro.open.ac.uk/64729/1/350910.pdf#page={page + 16}',
                f'{title}, p. {page}, table {table}.')

    # Tables 3.6 and 3.13, in district order. Compare with the separate
    # county totals. The 1928 comparison combines two kinds of non-speakers.
    districts = {
        1928: [(1261, 46), (1885, 675), (776, 101), (778, 52), (1074, 34), (919, 10)],
        1945: [(899, 141), (1009, 955), (481, 252), (503, 108), (701, 86), (596, 47)],
        1949: [(792, 116), (826, 617), (406, 192), (297, 92), (784, 54), (559, 35)],
    }
    for year, total, speakers, others, page, table, scope in [
        (1928, 7611, 6693, (339, 579), 157, '3.5',
         'Elementary school returns from six districts.'),
        (1932, 6905, 5918, (370, 617), 157, '3.5',
         'Elementary school headteachers reported to the inspectors.'),
        (1945, 5778, 4189, (1589,), 161, '3.6',
         'April primary rolls include evacuees and Bryn Road Central School.'),
        (1949, 4770, 3664, (1106,), 172, '3.13',
         'September primary rolls after reorganisation. Bryn Road Central School had closed.'),
    ]:
        if year in districts:
            assert tuple(map(sum, zip(*districts[year]))) == (speakers, sum(others))
        groups = {'Can speak Welsh': speakers}
        if len(others) == 2:
            groups.update({'Understands but cannot speak Welsh': others[0], 'Does not understand Welsh': others[1]})
        elif year == 1949:
            groups = {'Welsh-speaking pupils': speakers, 'English-speaking pupils': others[0]}
        else:
            groups['Cannot speak Welsh'] = others[0]
        question = 'Language classification' if year == 1949 else 'Ability to speak Welsh'
        add('GB-CGN-EDU', year, 'L', 'Cardiganshire · Wales · United Kingdom', question + ' · pupils only',
            total, publisher, *reference(page, table),
            f'{scope} One county only. The marker is at Aberaeron.', groups)

    # Table 3.11 removes the County Schools for the comparison with
    # Cardiganshire. The 1947 figures on p. 176 miss their total by 16.
    add('GB-CAE-EDU', 1943, 'L', 'Caernarvonshire · Wales · United Kingdom', 'Main language · pupils only',
        15613, publisher, *reference(168, '3.11'),
        'May school returns for one county, including evacuees. The comparison includes infant, '
        'junior and central schools and excludes County Schools. The marker is at Caernarfon.',
        {'Welsh': 11718, 'English': 3895})


def foreign_office_schools():
    # V/2121, European entries for the series missing a count in the
    # 1960s. Keep each Schülerzahlen line separate from Unterrichtssprache.
    # Steyl has two schools at the same town marker, on separate rows.
    for code, city, school, page, enrolled, german in [
        ('BE-BRU-EDU', 'Brussels', 'German School', 3, 264, 248),
        ('DK-CPH-EDU', 'Copenhagen', 'St Petri School', 3, 263, 68),
        ('GR-ATH-EDU', 'Athens', 'German School', 4, 684, 125),
        ('GR-TH-EDU', 'Thessaloniki', 'German School', 4, 318, 15),
        ('NL-HAG-EDU', 'The Hague', 'German School', 6, 163, 136),
        ('NL-ROT-EDU', 'Rotterdam', 'German School', 7, 46, 41),
        ('NL-BUD-EDU', 'Budel', 'German School', 7, 78, 78),
        ('PT-LIS-EDU', 'Lisbon', 'German School', 7, 626, 202),
        ('PT-POR-EDU', 'Porto', 'German School', 7, 309, 26),
        ('SE-STO-EDU', 'Stockholm', 'German School', 8, 283, 92),
        ('ES-MAD-EDU', 'Madrid', 'German School', 8, 1079, 388),
        ('ES-BCN-EDU', 'Barcelona', 'German School', 8, 899, 393),
        ('ES-BIL-EDU', 'Bilbao', 'German School', 9, 346, 108),
        ('ES-LPA-EDU', 'Las Palmas', 'German School', 9, 243, 79),
        ('ES-SS-EDU', 'San Sebastián', 'German School', 9, 299, 41),
        ('ES-TFE-EDU', 'Santa Cruz de Tenerife', 'German School', 9, 251, 70),
        ('ES-SEV-EDU', 'Seville', 'German School', 10, 177, 27),
        ('ES-VAL-EDU', 'Valencia', 'German School', 10, 438, 33),
        ('ES-VIG-EDU', 'Vigo', 'German School', 10, 171, 13),
        ('RU-MOS-EDU', 'Moscow', 'German embassy school', 10, 27, 23),
        ('NL-GLA-EDU', 'Glanerbrug', 'St Josefs-Kolleg', 11, 36, 36),
        ('NL-STY-EDU', 'Steyl', 'Two religious schools', 11, 134 + 192, 134 + 191),
        ('NL-VLO-EDU', 'Vlodrop', 'Kolleg St Ludwig', 11, 205, 205),
        ('BE-UCC-EDU', 'Brussels', 'European School', 12, 1709, 382),
        ('BE-MOL-EDU', 'Mol', 'European School', 12, 611, 82),
        ('DE-KAR-EDU', 'Karlsruhe', 'European School', 12, 260, 104),
        ('LU-EUR-EDU', 'Luxembourg', 'European School', 12, 1324, 200),
        ('NL-BER-EDU', 'Bergen', 'European School', 12, 93, 9),
    ]:
        country = COUNTRIES[code[:2]]['name']
        location = f'{country}, {city}'
        scope = 'One school only. '
        if code == 'NL-STY-EDU':
            scope = ('Arnold-Jansen-Schule (134 of 134) and St Michaels-Gymnasium '
                     '(191 of 192) share one town marker. ')
        if page == 11:
            scope += 'The report describes these pupils as coming from West Germany. '
        if page == 12 or code == 'BE-BRU-EDU':
            location += f', {school}'
        if code == 'RU-MOS-EDU':
            location = 'Soviet Union, Moscow'
            scope = 'One embassy school in the Russian SFSR. '
        note = ('All pupils were recorded as German-speaking. ' if german == enrolled else
                'It gives no language breakdown for the remaining pupils. ')
        add(code, 1967, 'L', f'{city} · {school} · {country}',
            'Pupils recorded as German-speaking', enrolled, 'West German Foreign Office · Bundestag',
            f'https://dserver.bundestag.de/btd/05/021/0502121.pdf#page={page}',
            f'Drucksache V/2121, 31 August 1967, p. {page}. {location}, Schülerzahlen.',
            scope + 'The report lists German-speaking pupils separately from the language of instruction. '
            + note + 'The year is the report date.',
            {'German-speaking pupils': german, 'Remaining pupils': enrolled - german})


def school_registers(cache):
    caucasus_schools()
    salonica_school()
    welsh_schools()

    # Málaga, 1 November 1908. Check both language columns against the
    # five rows of table 2 and the independent class and sex totals.
    german, non_german = (17, 2, 0, 0, 0), (4, 5, 10, 3, 1)
    assert [a + b for a, b in zip(german, non_german, strict=True)] == [21, 7, 10, 3, 1]
    assert sum(german) == 19 and sum(non_german) == 23
    assert 42 == 11 + 6 + 10 + 5 + 8 + 2 == 29 + 13
    add('ES-MAL-EDU', 1908, 'L', 'Málaga · German School · Spain', 'Mother tongue · pupils only',
        42, 'Deutsche Schule Málaga · annual report',
        'https://www.dsmalaga.com/wp-content/uploads/2023/09/1-845x472.jpg.webp',
        '1 November 1908, p. 17, table 2, Muttersprache columns. Class totals below the table.',
        'One school only. The table distinguishes German from all other mother tongues. '
        'The separate citizenship and religion columns refer to the same pupils.',
        {'German': sum(german), 'Non-German mother tongue': sum(non_german)})

    # Seville. Nationality totals are independent checks on enrolment.
    # The brochure reports one mother tongue, so leave the rest unspecified.
    for year, enrolled, german, page, period, scope in [
        (1928, 57, 24, 23, '1928', 'The school recorded 31 German nationals, a separate question.'),
        (1955, 32, 2, 24, 'November 1955', 'One primary class at the resumption of teaching.'),
        (1958, 120, 15, 24, '1958', 'Grades 1–4 only. Excludes 49 children in kindergarten.'),
        (1971, 322, 31, 24, 'School year 1971/72', 'Shown at the start of the school year.'),
    ]:
        if year in (1928, 1958):
            assert enrolled == sum({1928: [31, 19, 7], 1958: [13, 107]}[year])
        add('ES-SEV-EDU', year, 'L', 'Seville · German School · Spain', 'Mother tongue · pupils only',
            enrolled, 'Deutsche Schule Sevilla · Schulbroschüre 2021/22',
            'https://de.readkong.com/page/2021-2022-schulbrosch-re-colegio-aleman-de-sevilla-9952647',
            f'School history, p. {page}. {period}, Muttersprache.',
            f'One school only. {scope} The school gives no further breakdown for the remaining pupils.',
            {'German': german, 'Remaining pupils': enrolled - german})

    foreign_office_schools()

    # The same six figures appear on p. 332 of Cities in the Balkans
    # (2021). The total in that edition is 41. Only the 2024 edition balances.
    add('MK-BIT-EDU', 1885, 'N', 'Monastir (Bitola) · American girls’ school',
        'Recorded origin · pupils only', 42, 'Elmira Vassileva · Revista istorică 35 (2024)',
        'https://revistaistorica.com/wp-content/uploads/2024/12/6.Vassileva-Extract105-126.pdf#page=18',
        'Monastir, 1885/86 school year, p. 378 and notes 81 and 83.',
        'One girls’ school in the Ottoman Empire. Boarders could come from other towns. '
        'The school assigned the categories. The atlas uses Roma and renders Wallachian as Vlach. '
        'The six figures sum to 42, matching the 2024 publication. The 2021 version printed 41.',
        {'American': 4, 'Albanian': 4, 'Greek': 3, 'Roma': 3, 'Vlach': 3, 'Bulgarian': 25})

    # Otto identifies the rest of the school explicitly. The Netherlands-wide
    # figures for 1917 in the same article fall short of the enrolment total.
    pupils, flemish = 281, 29
    add('NL-SPK-EDU', 1918, 'N', 'Spekholzerheide · Belgian school in the Netherlands',
        'Recorded family background · pupils only', pupils, 'Willem Otto · MijnStreek 2017, no. 4',
        'https://www.landvanherle.nl/editie/2017/2017-4.pdf#page=15',
        'Spekholzerheide, inquiry following a May 1918 complaint, p. 15 and notes 26–27.',
        'One Belgian school in Kerkrade. The commission classified 29 pupils as Flemish and identified '
        'the remaining 252 as children of interned Walloon miners. All 29 were born in Wallonia and 19 '
        'spoke French better than Flemish. These labels describe family background.',
        {'Flemish': flemish, 'Children of Walloon miners': pupils - flemish})

    # The register year is the start of the school year. Keep the two
    # schools separate as Bender has no return here for 1918/19.
    publication = 'Vasile Crețu · Moldova State University (2020)'
    source = 'https://msuir.usm.md/bitstreams/016cd007-0298-46de-ac8e-6e9cfc4448f2/download#page=125'
    for year, romanian, other in [(1918, 195, 111), (1919, 198, 87)]:
        add('MD-CH-EDU', year, 'N', 'Chișinău · Girls’ Lyceum No. 1', 'Recorded origin · pupils only',
            romanian + other, publication, source, 'p. 125, ref. 203. ANRM 2108/2/21, f. 2.',
            f'Both divisions of one girls’ school in {year}/{year+1}. The two reported groups give the enrolment.',
            {'Romanian': romanian, 'Other origins': other})
    add('MD-BD-EDU', 1919, 'N', 'Bender · Girls’ Lyceum', 'Recorded origin · pupils only',
        86 + 109, publication, source, 'p. 125, ref. 136. ANRM 2108/2/12, f. 20.',
        'One girls’ school in 1919/1920. The return lists 25 of 86 lower and 16 of 109 upper pupils '
        'as Romanian. The remainder has no further breakdown.',
        {'Romanian': 25 + 16, 'Other origins': (86 - 25) + (109 - 16)})

    # Use the same definition across all ten years. The retrospective
    # series includes pupils recorded centrally by their municipalities.
    def pupils(year, day, table):
        url = f'https://www.ssb.no/a/kortnavn/utgrs/arkiv/tab-{day}-{table:02}.html'
        page = dom.fromstring(read(cache, f'no{year}tab{table}.html', url).decode('iso8859-1'))
        rows = {}
        for line in page.xpath('//tr'):
            cells = [''.join(c.text_content().split()) for c in line.xpath('./td|./th')]
            if cells and re.fullmatch(r'\d{4}/\d{2}', cells[0]):
                t = int(cells[0][:4])
                assert t not in rows and cells[0].endswith(str(t+1)[-2:])
                rows[t] = int(cells[1]), int(cells[2])
        assert set(rows) == set(range(1992, year+1))
        return url, rows

    url, series = pupils(2001, '2002-06-04', 10)
    _, previous = pupils(2000, '2001-06-06', 4)
    assert previous.items() <= series.items()
    for year, (total, minority) in series.items():
        add('NO-EDU', year, 'L', 'Norway · compulsory schools', 'Mother tongue · pupils only', total,
            'Statistics Norway', url, f'Table 10, {year}/{str(year+1)[-2:]} school year, first two counts.',
            'School register including pupils recorded centrally by municipalities. The minority-language '
            'column covers mother tongues other than Norwegian and Sámi. The remainder is not subdivided.',
            {'Other than Norwegian or Sámi': minority, 'Remaining pupils': total - minority})

    # In 1997 the published series refers to preschools. Keep the change
    # in population visible in both the reporting title and the question.
    publisher = 'Statistics Iceland'
    add('IS-EDU', 1997, 'L', 'Iceland · preschools', 'Mother tongue · preschool children only', 14857,
        publisher, 'https://hagstofa.is/media/44164/leik97.pdf#page=11',
        'Leikskólar 1997, December enrolment, Landið allt, and chart on other mother tongues.',
        'Children in 250 preschools in December. Later returns cover compulsory schools.',
        {'Other than Icelandic': 520, 'Remaining preschool children': 14337})

    # Table 10, capital region and other regions. Never add the national
    # column again. The same ten pupils are excluded in tables 1 and 10.
    names = ('Polish|Philippine languages|English|Thai|Serbo-Croatian|Vietnamese|Lithuanian|Spanish|Russian|'
             'Danish|Albanian|German|Chinese|Swedish|Norwegian|Portuguese|French|Arabic|Bulgarian|Faroese|'
             'Hungarian|Estonian|Czech|Latvian|Romanian|Ukrainian|Urdu|Finnish|Dutch|Indonesian|Flemish|'
             'Italian|Sinhalese|Malay|Hebrew|Japanese|Korean|Mongolian|Swahili|Undisclosed').split('|')
    capital = [137, 95, 89, 77, 51, 79, 57, 41, 35, 27, 41, 27, 35, 8, 16, 17, 17, 16, 8, 7,
               5, 1, 5, 6, 5, 4, 3, 5, 4, 1, 4, 2, 1, 3, 2, 2, 1, 0, 0, 27]
    elsewhere = [206, 55, 60, 47, 53, 8, 28, 27, 20, 23, 7, 13, 3, 21, 12, 10, 5, 0, 6, 7,
                 6, 8, 2, 0, 1, 2, 3, 0, 1, 4, 0, 2, 3, 0, 0, 0, 1, 2, 2, 4]
    groups = {name: a+b for name, a, b in zip(names, capital, elsewhere, strict=True)}
    assert (sum(capital), sum(elsewhere), sum(groups.values())) == (961, 652, 1613)
    add('IS-EDU', 2006, 'L', 'Iceland · compulsory schools', 'Mother tongue · pupils only', 43875,
        publisher, 'https://hagstofas3bucket.hagstofa.is/hagstofan/media/public/'
        'b3f10d58-06c3-469b-9230-425d6cc9ee29/pub_doc_kWOTQop.pdf#page=18',
        'Autumn 2006, tables 1 and 10, pp. 10 and 18.',
        'Excludes grade zero and Kárahnjúkaskóli. The register gives 1,613 pupils with a mother tongue '
        'other than Icelandic, including 31 without a specified language.',
        {**groups, 'Remaining pupils': 43875 - 1613})
    iceland_schools()


def iceland_schools():
    base = 'https://www.statice.is/publications/news-archive/education/'
    for year, total, other, path in [
        (2013, 42734, 2775, 'the-average-age-of-teachers-in-compulsory-schools-increases'),
        (2014, 43136, 3275, 'more-female-headmasters-in-compulsory-schools'),
        (2015, 43760, 3543, 'pupils-and-staff-in-compulsory-schools-in-autumn-2015'),
        (2016, 44527, 4148, 'pupils-and-staff-in-compulsory-schools-autumn-2016'),
        (2017, 45195, 4470, 'https://hagstofa.is/utgafur/frettasafn/menntun/grunnskolar-haustid-2017'),
        (2018, 45904, 4874, 'pupils-and-staff-in-compulsory-schools-2018'),
        (2019, 46254, 5343, 'pupils-in-compulsory-schools-in-the-autumn-of-2019'),
        (2020, 46688, 5611, 'pupils-in-compulsory-schools-in-the-autumn-of-2020'),
        (2021, 46859, 5810, 'pupils-in-compulsory-schools-in-the-autumn-of-2021'),
        (2022, 47115, 6570, 'pupils-in-compulsory-schools-2022'),
        (2023, 47507, 7361, 'pupils-in-compulsory-schools-2023'),
        (2024, 47162, 7661, 'pupils-in-compulsory-schools-2024'),
    ]:
        add('IS-EDU', year, 'L', 'Iceland · compulsory schools', 'Mother tongue · pupils only', total,
            'Statistics Iceland', (path if path.startswith('https://') else base + path) + '/',
            f'Autumn {year}, enrolment total and foreign mother tongue count.',
            'Pupils in compulsory education. The published mother tongue count is independent of citizenship.',
            {'Other than Icelandic': other, 'Remaining pupils': total - other})


def schleswig():
    # Hanssen's table I lists three languages, not every response. Keep
    # whole districts and leave the residual (including bilinguals) intact.
    districts = [
        (55966, 6382, 49051, 34),  # Hadersleben
        (27332, 4560, 22142, 15),  # Apenrade
        (32177, 4330, 27375, 8),   # Sonderburg
    ]
    assert [n - sum(row) for n, *row in districts] == [499, 615, 464]
    north = [sum(col) for col in zip(*districts, strict=True)]
    assert north == [115475, 15272, 98568, 57]
    add('DK-NS', 1890, 'L', 'Northern Schleswig · Prussia', 'Mother tongue', north[0],
        'Prussian census · H. P. Hanssen-Nørremølle',
        'https://slaegtsbibliotek.dk/911863.pdf#page=7',
        'Sønderjydske Aarbøger 1913, De danske Sønderjyder, table I, pp. 2–3, 1890 rows.',
        'Hadersleben, Apenrade and Sonderburg. The table separates German, Danish and Frisian. '
        'The remaining people include bilingual respondents. The split districts of Tondern and '
        'Flensburg-Land remain with the rest of the province.',
        {'German only': north[1], 'Danish': north[2], 'Frisian': north[3],
         'Other or bilingual': north[0] - sum(north[1:])})

    # Prussian statistical yearbook, table 19. Whole districts are the
    # common unit. Flensburg-Land and Tondern were split only in 1920.
    for year, province, districts in [
        (1905, (1504248, 1336069, 134185, 17846, 12671, 1756, 1721), [
            (60133, 10814, 48528, 97, 343, 338, 13),
            (30322, 7173, 22642, 35, 239, 223, 10),
            (35307, 7061, 27542, 21, 427, 243, 13)]),
        (1910, (1621004, 1443485, 136814, 18273, 18330, 1642, 2460), [
            (63575, 12203, 50596, 93, 528, 146, 9),
            (32416, 7809, 23913, 85, 346, 258, 5),
            (39909, 10576, 28561, 36, 572, 139, 25)]),
    ]:
        assert all(total == sum(values) for total, *values in [province, *districts])
        north = [sum(col) for col in zip(*districts, strict=True)]
        rest = [a-b for a, b in zip(province, north, strict=True)]
        languages = ['German only', 'Danish', 'Frisian', 'Other language',
                     'German and Danish', 'German and another language (other)']
        note = ''
        if year == 1905:
            languages[1], languages[4] = 'Danish or Norwegian', 'German and Danish or Norwegian'
            note = ' Both Danish columns include Norwegian in 1905.'
        for marker, place, row, scope in [
            ('DK-NS', 'Northern Schleswig', north,
             'Hadersleben, Apenrade and Sonderburg. These three districts passed to Denmark in 1920.'),
            ('DE-SH', 'Schleswig-Holstein · 22 other districts', rest,
             'The other 22 districts, including all of Flensburg-Land and Tondern. The two were split in 1920.'),
        ]:
            add(marker, year, 'L', place + ' · Prussia', 'Mother tongue', row[0],
                'Königlich Preußisches Statistisches Landesamt',
                'https://sbc.org.pl/Content/323223/PDF/ii29681-1912-10-0001.pdf#page=67',
                f'Statistisches Jahrbuch für den Preussischen Staat, vol. 10, p. 27, table 19, {year}.',
                scope + note, dict(zip(languages, row[1:], strict=True)))


def alsace_lorraine():
    # The non-German subtotal includes the three named single languages.
    single = {'French': 198318, 'Italian': 18750, 'Polish': 1410}
    assert 1492347 + 219638 + 7485 == 1719470
    add('FR-AL', 1900, 'L', 'Alsace-Lorraine · German Empire', 'Mother tongue', 1719470,
        'Statistik des Deutschen Reichs · M. Rademacher',
        'https://www.eirenicon.com/rademacher/www.verwaltungsgeschichte.de/elsasslothringen.html',
        'Reichsland Elsaß-Lothringen, Einwohnerzahl and Muttersprache, 1900.',
        'The German Empire return includes this territory. German and another language is one '
        'category. The table names three languages within the non-German subtotal.',
        {'German': 1492347, **single, 'Other': 219638 - sum(single.values()),
         'German plus another language': 7485})

    add('FR-AL', 1926, 'U', 'Alsace and Moselle · France', 'Reported language combinations', 1601206,
        'Office de statistique d’Alsace et de Lorraine · Annales de Géographie',
        'https://www.persee.fr/doc/geo_0003-4010_1931_num_40_228_11131',
        'L’état linguistique d’Alsace et de Lorraine (1931), opening table for the 7 March 1926 census.',
        'Bas-Rhin, Haut-Rhin and Moselle. The denominator is the sum of the five published groups. '
        'The bilingual categories count people once. The 1900 return asked a different question.',
        {'Alsatian dialect only': 983289, 'French with dialect or German': 175051,
         'Dialect and German': 55715, 'French only': 318165, 'German only': 68986})

    # Kauffman's table specifies a residence period, not an age cutoff.
    # Each row is a separate occupational group, including those without
    # an occupation. Check all three columns before taking differences.
    groups = [
        (66540, 66420, 41100), (7760, 7580, 5440), (44900, 44420, 40880),
        (21880, 21740, 21500), (38240, 38100, 37880), (74900, 74140, 72820),
        (237660, 233860, 211020), (21080, 20820, 18960), (16860, 16620, 15920),
        (679520, 670900, 522180),
    ]
    assert all(people >= answered >= french for people, answered, french in groups)
    total, replies, speakers = (sum(c) for c in zip(*groups, strict=True))
    assert (total, replies, speakers) == (1209340, 1194600, 987700)
    add('FR-AL', 1962, 'U', 'Alsace · France', 'Ability to speak French', total,
        'Jean Kauffman · Université Laval',
        'https://files.eric.ed.gov/fulltext/ED187128.pdf#page=61',
        'La question scolaire en Alsace (1972), appendix VII, table for 1962.',
        'Residents of Alsace for more than five years according to the table heading. '
        'Unlike the earlier returns, this table excludes Moselle. People reporting French could '
        'also speak other languages. Of the 1,194,600 who answered, 206,900 did not report French.',
        {'Speaks French': speakers, 'French not reported': replies - speakers,
         'No answer': total - replies})


def carinthian_schools():
    # The upper schools have a Slovene count but no matching denominator here.
    total, slovene = 12868, 6247
    assert slovene + 486 == 6733
    add('AT-KTN-EDU', 1949, 'L', 'Carinthia · Bilingual primary schools · Austria',
        'Mother tongue as recorded by teachers · pupils only', total,
        'Carinthian education authorities · reproduced by Janko Pleterski',
        'https://www.sistory.si/media/legacy/publikacije/1-1000/791/Avstrija_in_njeni_slovenci_1945-1976.pdf#page=68',
        'Avstrija in njeni Slovenci (2000), pp. 69 and 188, citing Verordnungsblatt für das Schulwesen '
        'in Kärnten, 1949, XI/XII, p. 99.',
        'In 1948–49 teachers recorded 6,247 of 12,868 pupils in the participating bilingual primary '
        'schools as having Slovene as their mother tongue. The remaining 6,621 are the difference. '
        'The separate 486 in upper schools are excluded. Teachers assessed language and the schools '
        'covered only part of Carinthia.',
        {'Slovene': slovene, 'Remaining pupils': total - slovene})


def interwar_and_occupation():
    # Statistik des Deutschen Reichs, vol. 451, section 4. The table on
    # p. 4/43 defines the areas. Page 4/46 partitions each into exclusive
    # mother-tongue categories. Never add bilingual rows to either language.
    url = 'https://digi.bib.uni-mannheim.de/fileadmin/gv/364900261_19330451/pdf/364900261_0550.pdf'
    czech = 'Czech or Moravian'
    districts = [
        ('OS', 'Oberschlesien', 1456364, 1084883,
         {'Polish': (266375, 99193), czech: (2574, 338)}, 3001),
        ('NSL', 'Niederschlesische Grenzkreise', 143818, 142634, {'Polish': (788, 224)}, 172),
        ('GL', 'Kreise Glatz und Strehlen', 177949, 174644, {'Czech': (1591, 1299)}, 415),
        ('GM', 'Grenzmark Posen-Westpreußen', 335392, 325542, {'Polish': (3194, 6357)}, 299),
        ('WP', 'Abstimmungsgebiet Westpreußen', 176213, 170249, {'Polish': (4193, 1635)}, 136),
        ('OP', 'Lauenburg und Bütow', 89461, 86397, {'Kashubian': (1298, 976), 'Polish': (511, 212)}, 67),
        ('ALL', 'Abstimmungsgebiet Allenstein', 587100, 531145,
         {'Masurian': (24103, 15689), 'Polish': (10031, 5389)}, 743),
        ('SME', 'Südmemelkreise', 261607, 259192, {'Lithuanian': (1272, 965)}, 178),
        ('LAU', 'Lausitz', 844724, 785321, {'Sorbian': (33203, 23964)}, 2236),
        ('MSH', 'Mittelschleswig', 205806, 193651, {'Danish': (1301, 2826), 'Frisian': (772, 6947)}, 309),
    ]
    assert sum(row[2] for row in districts) == 4278434
    for district, label, total, german, answers, other in districts:
        code = 'DE-' + district
        groups = {'German only': german}
        for language, (both, alone) in answers.items():
            groups['German and ' + language] = both
            groups[language] = alone
        groups['Other'] = other
        note = ('The 1933 census under Nazi rule published this table for German citizens in selected '
                'districts only. Each bilingual answer counts once. The marker locates the historical '
                'area approximately, regardless of present borders.')
        if district == 'OS':
            note += ' The Czech or Moravian figures cover only Ratibor city and district and Leobschütz.'
        if district == 'LAU':
            note += ' The table uses Wendisch for Sorbian and combines three areas of Lusatia.'
            assert total == 365038 + 141532 + 338154
        add(code, 1933, 'L', COUNTRIES[code]['name'] + ' · German Reich', 'Mother tongue · citizens only', total,
            'Statistisches Reichsamt · Universitätsbibliothek Mannheim', url,
            f'16 June 1933 census, p. 4/46, {label}. See also the district list on p. 4/43.', note, groups)

    # The first two columns are complementary territories. The final
    # column already includes both and is the only one on the map.
    vilnius = [324234, 315042, 81257, 22792, 3109]
    rest = [1930783, 41028, 4923, 56209, 18463]
    combined = [2255017, 356070, 86180, 79001, 21572]
    assert sum(vilnius) == 746434 and sum(rest) == 2051406
    assert [a + b for a, b in zip(vilnius, rest, strict=True)] == combined
    add('LT', 1942, 'N', 'Lithuania · German occupation', 'Recorded nationality · Jewish residents excluded',
        2797840, 'Aleksander Srebrakowski · Wrocławskie Studia Wschodnie 1 (1997)',
        'https://hist.uwr.edu.pl/wp-content/uploads/sites/74/2022/07/'
        'A.-Srebrakowski-Liczba-Polako%CC%81w-na-Litwie.-Spis-1942.pdf#page=6',
        '27 May 1942 census, table 2, p. 174, final column. See p. 172 on exclusions.',
        'The Nazi occupation authorities excluded Jewish residents during the Holocaust. '
        'These figures describe only those enumerated within the 1942 boundaries, including Vilnius '
        'and parts of present-day Belarus. The source discusses the reliability of the classifications.',
        dict(zip(('Lithuanian', 'Polish', 'Belarusian', 'Russian', 'Other'), combined, strict=True)))


def german_states():
    # Muka, section III A, official returns D. Districts 1–3 and their
    # subtotal describe the same population. Row 4 covers the remainder.
    saxony = [
        (35944, 67318, 103262),   # Bautzen
        (7597, 50043, 57640),     # Kamenz
        (4817, 89172, 93989),     # Löbau
        (3052, 2714862, 2717914),
    ]
    assert all(s + g == n for s, g, n in saxony)
    assert tuple(map(sum, zip(*saxony[:3]))) == (48358, 206533, 254891)
    sorbian, german, total = map(sum, zip(*saxony))
    assert (sorbian, german, total) == (51410, 2921395, 2972805)
    add('DE-SAX', 1880, 'L', 'Kingdom of Saxony · German Empire',
        'Mother tongue · two published categories', total,
        'Royal Saxon Statistical Bureau · reproduced by Arnošt Muka · Sorbian Institute',
        'https://www1.sorabicon.de/statistik-der-sorben/statistiken/RoLoArMuStatistika_3_A_00',
        'Die Statistik der Lausitzer Sorben, III A, Volkszählung des Jahres 1880, '
        'D. Gesamtzahlen der Sorben, row 5. R. Langer, Lětopis 63 (2016), no. 1, p. 9, on the question.',
        'The table puts everyone outside the Sorbian count in the German column. '
        'This binary classification can obscure other languages and bilingualism. '
        'Muka described underreporting. His separate 1884 calculations reuse earlier totals and are excluded.',
        {'German': german, 'Sorbian': sorbian})

    publisher = 'Statistisches Landesamt Schleswig-Holstein'
    url = ('https://www.statistischebibliothek.de/mir/servlets/MCRFileNodeServlet/'
           'SHMonografie_derivate_00000004/1226-20.pdf#page=47')
    location = 'Beiträge zur historischen Statistik Schleswig-Holsteins, p. 25, table 12'
    groups = {'German only': 1051237, 'German and Frisian': 390, 'German and Danish': 2033,
              'German and another language (other)': 725, 'Frisian': 19690, 'Danish': 135132,
              'Swedish': 3816, 'Polish': 4058, 'Other': 2442}
    assert sum(n for k, n in groups.items() if k.startswith('German and ')) == 3148
    assert sum(n for k, n in groups.items() if not k.startswith('German')) == 165138
    add('DE-SH', 1890, 'L', 'Schleswig-Holstein · Prussia', 'Mother tongue', 1219523,
        publisher, url, location + ', 1 December 1890.',
        'Prussian province within its 1876–1920 borders, including northern Schleswig. '
        'The bilingual and non-German subtotals each include languages the table does not name.', groups)
    add('DE-SH', 1946, 'L', 'Schleswig-Holstein · British occupation zone', 'Mother tongue', 2575204,
        publisher, url, location + ', note for 29 October 1946.',
        'State boundaries after 1937. The source lists four responses. The remainder is unclassified.',
        {'German only': 2557345, 'Danish only': 9648, 'Russian': 2484, 'Polish': 1701,
         'Remaining population': 4026})
    add('DE-SH', 1950, 'L', 'Schleswig-Holstein · West Germany', 'Non-German mother tongue', 2594648,
        publisher, url, location + ', note for 13 September 1950. Population from table 11.',
        'Only the count reporting a non-German mother tongue is available here. '
        'The table does not distinguish individual languages or missing answers in the balance.',
        {'Non-German mother tongue': 18642, 'Remaining population': 2576006})

    # Table 12 also classifies citizenship and ancestry. Only the final
    # mother-tongue line belongs here, including the three special groups.
    total, german = 11810075, 11684399
    assert total == 5376672 + 6433403 == 11705289 + 20792 + 22323 + 61671
    assert german == 5305083 + 6379316 == 11640746 + 20753 + 22125 + 775
    add('DE-NW', 1946, 'L', 'North Rhine-Westphalia · British occupation zone', 'German mother tongue', total,
        'Statistisches Landesamt Nordrhein-Westfalen',
        'https://www.statistischebibliothek.de/mir/servlets/MCRFileNodeServlet/'
        'NWHeft_derivate_00017885/Z029%201949_A.pdf#page=29',
        'Statistisches Jahrbuch Nordrhein-Westfalen 1949, p. 13, table 12, last line, 29 October 1946.',
        'Population present, including service groups, civilian internees and displaced persons. '
        'The source gives a separate count for German mother tongue and leaves the other languages unspecified.',
        {'German': german, 'Remaining population': total - german})


def cyprus():
    # Table 23 separates native speakers and examination results. Table 24
    # puts all three in the "good" column alongside the other good speakers.
    counts = [407568, 19635, 9136, 6301, 3648, 2769, 1057]
    assert sum(counts[1:]) == 42546
    men, women = [191583, 13951, 6605, 10371], [215985, 5684, 2531, 3404]
    assert (sum(men), sum(women)) == (222510, 227604)
    assert [m + f for m, f in zip(men, women, strict=True)] == counts[:3] + [sum(counts[3:])]
    groups = ['No English or unspecified', 'Slight knowledge', 'Moderate knowledge', 'Good knowledge',
              'Ordinary examination', 'Distinction or higher examination', 'English mother tongue']
    add('CY', 1946, 'L', 'Cyprus · whole island', 'Knowledge of English', 450114,
        'Statistical Service of Cyprus',
        'https://library.cystat.gov.cy/Documents/KeyFigure/Census_1946_literacy_level.pdf#page=4',
        'Census of Cyprus 1946, p. 47, table 23, all ages. Checked against table 24.',
        'All ages. This question measures English proficiency. The census groups no knowledge with unspecified '
        'answers. Native speakers appear separately and are included once in the 42,546 reporting some English.',
        dict(zip(groups, counts, strict=True)))

    url = ('https://library.cystat.gov.cy/Documents/KeyFigure/'
           'POP_CEN_1960-POP%28RELIG_GROUP%29_DIS_MUN_COM-EN-250216.pdf#page=2')
    # Table IV. Keep the clipped last column as an unlabelled remainder.
    # Reconcile both the sex totals and the territorial split independently.
    island =    [577615, 442521, 2708, 3628, 104350, 20955, 502, 2921]
    men =       [285288, 217367, 1354, 1756,  51488, 11591, 270, 1435]
    women =     [292327, 225154, 1354, 1872,  52862,  9364, 232, 1486]
    districts = [574013, 442363, 2706, 3627, 104333, 17604, 475, 2875]
    bases =     [  3602,    158,    2,    1,     17,  3351,  27,   46]
    for a, b in [(men, women), (districts, bases)]:
        assert [x + y for x, y in zip(a, b, strict=True)] == island
    assert [r[0] - sum(r[1:]) for r in (island, men, women, districts, bases)] == [30, 27, 3, 30, 0]
    names = ['Greek', 'Maronite', 'Armenian', 'Turkish', 'British', 'Roma', 'Other']
    groups = dict(zip(names, island[1:], strict=True))
    groups['Unidentified column'] = island[0] - sum(groups.values())
    add('CY', 1960, 'N', 'Cyprus · whole island', 'Historical census classification', island[0],
        'Statistical Service of Cyprus', url, '1960 census, volume I, table IV, Whole Cyprus',
        'Includes the sovereign bases and retained areas. The census called this classification “race”. '
        'The scan cuts off the final column. Its 30 people remain separate from the published Other group.', groups)

    # Table I uses the Cypriot population for this question. Several
    # percentages in the 1992 column use the wrong denominator. Check the
    # published counts against the two independent sex columns instead.
    names = ['Greek Cypriot', 'Armenian', 'Maronite', 'Latin', 'Turkish Cypriot', 'Not stated']
    for year, both, men, women in [
        (1992, [576519, 572311, 1016, 2910, 109, 163, 10],
               [287057, 284934, 483, 1490, 46, 99, 5], [289462, 287377, 533, 1420, 63, 64, 5]),
        (2001, [624755, 618455, 1341, 3658, 279, 361, 661],
               [309777, 306638, 675, 1872, 110, 232, 250], [314978, 311817, 666, 1786, 169, 129, 411]),
    ]:
        assert [m + f for m, f in zip(men, women, strict=True)] == both
        assert all(sum(r[1:]) == r[0] for r in (men, women, both))
        add('CY', year, 'N', 'Cyprus · Cypriot citizens in the census area', 'Ethnic or religious group',
            both[0], 'Statistical Service of Cyprus',
            'https://library.cystat.gov.cy/Documents/Publication/CENSUS%20OF%20POPULATION%202001-VOL.1.pdf#page=31',
            f'2001 census, volume I, table I, p. 39, {year} column',
            'Cypriots in the area controlled by the Republic. This is the census’s combined classification. '
            'The statistical service warns that some smaller communities are underreported. '
            'Shares use the six counts and their Cypriot total.',
            dict(zip(names, both[1:], strict=True)))


def wales(cache):
    source = ('https://www.carmarthenshire.gov.wales/media/1226026/'
              '2011-census-the-welsh-in-carmarthenshire.pdf#page=88')
    names = ['English only', 'Welsh only', 'English and Welsh', 'Other languages', 'Not stated']
    # Keep the original 1921 count of missing answers. The later compilation
    # distributes some of them between categories. Its 1971 row is 4,000 short.
    for year, total, speakers, counts in [
        (1891, 1685614, 910289, [759416, 508036, 402253, 3076, 12833]),
        (1901, 1864696, 929824, [928222, 280905, 648919, 3893, 2757]),
        (1911, 2247927, 977366, [1208282, 190292, 787074, 3762, 58517]),
        (1921, 2486740, 922092, [1466211, 155989, 766103, 0, 98437]),
        (1931, 2472378, 909261, [1563117, 97932, 811329, 0, 0]),
        (1981, 2645094, 503532, [2141562, 21304, 482228, 0, 0]),
        (1991, 2723623, 508098, [2215525, 0, 508098, 0, 0]),
    ]:
        assert counts[1] + counts[2] == speakers
        publisher = 'Carmarthenshire County Council'
        url, location = source, f'D. Phillips, The Welsh Language in Carmarthenshire, table 1.3, {year}'
        note = 'Covers Wales only. Bilingual speakers appear once.'
        groups = dict(zip(names, counts, strict=True))
        if year in (1891, 1921):
            publisher = 'General Register Office · England and Wales'
            section = 'Languages in Wales and Monmouthshire' if year == 1891 else 'Welsh language'
            url = f'https://www.visionofbritain.org.uk/census/EW{year}GEN/11'
            location = f'{year} census, General Report, {section}'
            if year == 1891:
                note += ' The census cautions that some bilingual speakers were reported as Welsh only.'
            else:
                note += ' Includes visitors on census night. Missing replies follow the original census report.'
        if year == 1991:
            groups = {'Can speak Welsh': speakers, 'Remaining population': counts[0]}
            note += ' This census no longer distinguishes Welsh-only speakers.'
        territory = 'Wales and Monmouthshire' if year < 1974 else 'Wales'
        age = 2 if year == 1891 else 3
        add('GB-WLS', year, 'L', territory + ' · United Kingdom', f'Welsh language · ages {age}+',
            total, publisher, url, location, note, groups)

    for year, table, controls in [(1951, 'wt02', [2472429, 41155, 673531]),
                                  (1961, 'ws02', [2518711, 26223, 629779])]:
        url = f'https://www.nomisweb.co.uk/output/census/{year}/{table}.zip'
        filename = f'w{table}.zip'
        read(cache, filename, url)
        with ZipFile(cache / filename) as archive:
            rows = archive.read(f'{table}/{year}_{table}_values.csv').decode('utf-8-sig').splitlines()
        country, = [r for r in csv.DictReader(rows) if r['area_type'] == 'Country' and r['area'] == 'Wales']
        values = [int(v) for k, v in country.items() if k.startswith(('5w2_', '6ws2_'))]
        assert len(values) == 78 and all(values[i] == values[i+1]+values[i+2] for i in range(0, 78, 3))
        assert values[0] == values[3]+values[6] and values[6:15] == [sum(values[15+i::9]) for i in range(9)]
        total, welsh, both = values[6:15:3]
        assert [total, welsh, both] == controls
        add('GB-WLS', year, 'L', 'Wales and Monmouthshire · United Kingdom', 'Welsh language · ages 3+',
            total, 'Office for National Statistics · Nomis', url, f'{year} census, {table.upper()}, Wales, country row',
            'Only Wales and Monmouthshire. The remainder is everyone aged three or older outside the two Welsh-speaking groups.',
            {'Welsh only': welsh, 'English and Welsh': both, 'Remaining population': total-welsh-both})


def scotland():
    url = 'https://electricscotland.com/history/census/censusofscotland02.pdf#page=114'
    for year, total, spoken, both, only in [
        (1881, 3735573, 231594, None, None),
        (1891, 4025647, 254415, 210677, 43738),
        (1901, 4472103, 230806, 202700, 28106),
        (1911, 4760904, 202398, 183998, 18400),
    ]:
        groups = {'Gaelic speaker': spoken}
        if both is not None:
            assert both + only == spoken
            groups = {'Gaelic and English': both, 'Gaelic without English': only}
        groups['Remaining population'] = total-spoken
        add('GB-SCT', year, 'L', 'Scotland · United Kingdom', 'Recorded Gaelic speakers', total,
            'Census of Scotland', url, f'1911 census, volume II, table H1, {year}',
            'Scotland only. The table uses the whole population, including young children. '
            'The remainder includes everyone outside the recorded speaker count. '
            'The 1881 question did not distinguish bilingual speakers.', groups)

    # Keep both the speaker count and its population base from the same
    # age table. The all-age counts in 1921 and 1931 are slightly higher.
    for year, total, speakers, reference in [
        (1921, 4573371, 158761, 'tables 37, 38 and 62'),
        (1931, 4588909, 136130, 'tables 30 and 52'),
        (1961, 4892822, 80978, 'Gaelic report, table 6'),
        (1971, 4967110, 88892, 'Gaelic report, table 2'),
        (1981, 4843553, 79307, 'Gaelic report, table 3 and appendix B'),
        (1991, 4809698, 65978, 'LBS table L67S'),
    ]:
        add('GB-SCT', year, 'L', 'Scotland · United Kingdom', 'Gaelic speakers · ages 3+', total,
            'United Kingdom · Council of Europe', 'https://rm.coe.int/16806f0f0a#page=115',
            f'Third UK periodical report, Gaelic population, table 1, {year} census, {reference}',
            'Scotland only. The table counts speakers aged three or older. It includes bilingual speakers '
            'once and measures ability to speak, regardless of fluency or use at home.',
            {'Gaelic speaker': speakers, 'Remaining population': total-speakers})

    # The age table explicitly lacks 1951. Use the all-age base in the
    # separate census compilation, consistent with the earlier H1 tables.
    both, only = 93269, 2178
    assert both + only == 95447
    add('GB-SCT', 1951, 'L', 'Scotland · United Kingdom', 'Recorded Gaelic speakers', 5096415,
        'Gordon Cameron · University of the Highlands and Islands',
        'https://pureadmin.uhi.ac.uk/ws/portalfiles/portal/43318142/Gordon_Cameron_final_thesis.pdf#page=39',
        'Language and culture as a societal asset, table 2.1, 1951 census',
        'Scotland only. This table places Gaelic speakers aged three or older against the entire population. '
        'The remainder includes young children.',
        {'Gaelic and English': both, 'Gaelic without English': only, 'Remaining population': 5096415-95447})

    # ScotPHO's 19 categories sum to both of its printed subtotals. Check
    # the three groupings combined in Irish in Britain, table 2, separately.
    white = {'White Scottish': 4226965, 'Other White British': 510354, 'Other White': 163600,
             'White Polish': 90736, 'White Irish': 56877, 'White Gypsy/Traveller': 3343}
    remaining = {'Pakistani': 72871, 'Mixed or multiple ethnic groups': 60899, 'Indian': 52951,
                 'Other African': 52729, 'Chinese': 47075, 'Other Asian': 32187, 'Other ethnic group': 27328,
                 'Arab': 22304, 'Bangladeshi': 6934, 'African': 5907, 'Other Caribbean or Black': 4018,
                 'Caribbean': 2214, 'Black': 546}
    assert sum(white.values()) == 5051875 and sum(remaining.values()) == 387963
    assert white['Other White'] + white['White Polish'] == 254336
    assert remaining['African'] + remaining['Other African'] == 58636
    assert remaining['Other Caribbean or Black'] + remaining['Caribbean'] + remaining['Black'] == 6778
    add('GB-SCT', 2022, 'N', 'Scotland · United Kingdom', 'Ethnic group', 5439838,
        'Scottish Public Health Observatory · National Records of Scotland',
        'https://jenkteach.co.uk/wp-content/uploads/2025/05/Population-composition-ScotPHO.pdf#page=1',
        'Scotland’s Census 2022, ScotPHO, Population composition, table 1',
        'Scotland held its census in 2022. The two subtotals in this table give 5,439,838. '
        'Other census tables can differ slightly after confidentiality adjustments. '
        'This classification differs from the 2021 censuses elsewhere in the UK.', white | remaining)


def uk_censuses(cache):
    wales(cache)
    scotland()
    url = 'https://www.nomisweb.co.uk/output/census/2021/census2021-ts021.zip'
    read(cache, 'census2021-ts021.zip', url)
    with ZipFile(cache / 'census2021-ts021.zip') as archive:
        rows = archive.read('census2021-ts021-ctry.csv').decode('utf-8-sig').splitlines()
    header, *rows = csv.reader(rows)
    countries = {r[1]: list(map(int, r[3:])) for r in rows}
    assert countries['England and Wales'] == [x+y for x, y in zip(countries['England'], countries['Wales'], strict=True)]
    for code, name in [('GB-ENG', 'England'), ('GB-WLS', 'Wales')]:
        values = countries[name]
        groups = {}
        for i, j in [(1, 7), (7, 11), (11, 16), (16, 22), (22, 25)]:
            assert values[i] == sum(values[i+1:j])
            for col in range(i+1, j):
                group = header[col+3].removeprefix('Ethnic group: ')
                assert group.startswith(header[i+3].removeprefix('Ethnic group: ') + ': ')
                label = group.split(': ', 1)[1]
                if label == 'English, Welsh, Scottish, Northern Irish or British':
                    label = 'White British, English, Welsh, Scottish or Northern Irish'
                elif label == 'Irish':
                    label = 'White Irish'
                groups[label] = values[col]
        assert len(groups) == 19
        add(code, 2021, 'N', name + ' · United Kingdom', 'Ethnic group', values[0],
            'Office for National Statistics · Nomis', url, f'Census 2021, TS021, country table, {name}',
            f'Usual residents in {name} only. Each person appears in one of 19 categories. '
            'England and Wales used the same question. Other parts of the UK used different classifications.', groups)

    url = 'https://www.nisra.gov.uk/system/files/statistics/census-2021-ms-b01.xlsx'
    read(cache, 'ni-2021-ms-b01.xlsx', url)
    book = openpyxl.load_workbook(cache / 'ni-2021-ms-b01.xlsx', read_only=True, data_only=True)
    header, row = book['NI'].iter_rows(min_row=9, max_row=10, values_only=True)
    book.close()
    assert row[:3] == ('Northern Ireland', 'N92000002', 1903179) and header[2] == 'All usual residents'
    add('GB-NIR', 2021, 'N', 'Northern Ireland · United Kingdom', 'Ethnic group', row[2],
        'Northern Ireland Statistics and Research Agency', url, 'Census 2021, MS-B01a, NI, row 10',
        'Usual residents in Northern Ireland only. The census reports Irish Traveller and Roma separately.',
        dict(zip(header[3:], row[3:], strict=True)))


def liechtenstein():
    base = 'https://www.statistikportal.li/statistikportal/publications/'
    early = base + '101-statistisches-jahrbuch/1983/01/1/101.1983.01_01_statistisches-jahrbuch-1983.pdf#page=50'
    later = base + '151-amt-fuer-statistik/111-volkszaehlung/2000/02/1/111.2000.02_01_vz-2000-bd2-religion-sprachen.pdf#page=59'
    languages = ['German', 'French', 'Italian', 'Romansh', 'Other']
    totals = {}
    for year, male, female in [
        (1930, [4984, 4953, 3, 18, 2, 8], [4964, 4931, 5, 16, 6, 6]),
        (1941, [5502, 5472, 4, 14, 4, 8], [5592, 5536, 5, 22, 7, 22]),
        (1950, [6695, 6609, 17, 39, 6, 24], [7062, 6947, 28, 42, 13, 32]),
        (1960, [8130, 7811, 29, 241, 6, 43], [8498, 8290, 35, 70, 14, 89]),
        (1970, [10616, 9733, 40, 576, 24, 243], [10734, 10160, 44, 162, 36, 332]),
        (1980, [12519, 11144, 65, 446, 54, 810], [12696, 11748, 87, 207, 48, 606]),
    ]:
        assert sum(male[1:]) == male[0] and sum(female[1:]) == female[0]
        total, *counts = totals[year] = [m + f for m, f in zip(male, female, strict=True)]
        if year < 1970:
            add('LI', year, 'L', 'Liechtenstein', 'Mother tongue', total, 'Liechtenstein statistical yearbook',
                early, '1983 edition, mother tongue since 1930', 'All residents, both sexes combined.',
                dict(zip(languages, counts, strict=True)))

    # The later census publication disaggregates the older "other" column.
    names = languages[:4] + ['English', 'Dutch', 'Scandinavian languages', 'Greek', 'Spanish',
                             'Slavic languages excluding Czech and Slovak', 'Czech and Slovak', 'Hungarian', 'Other']
    for year, total, counts in [
        (1970, 21350, [19893, 84, 738, 60, 55, 22, 36, 86, 211, 102, 18, 23, 22]),
        (1980, 25215, [22892, 152, 653, 102, 80, 34, 42, 64, 277, 522, 22, 24, 351]),
        (1990, 29032, [26130, 164, 730, 54, 151, 30, 30, 70, 438, 410, 11, 18, 796]),
        (2000, 33307, [29205, 158, 979, 56, 169, 50, 40, 54, 577, 565, 26, 15, 1413]),
    ]:
        if year in totals:
            assert [total, *counts[:4], sum(counts[4:])] == totals[year]
        add('LI', year, 'L', 'Liechtenstein', 'Mother tongue' if year <= 1980 else 'Main language', total,
            'Liechtenstein census 2000', later, 'Volume 2, table 2.203-00.00, p. 59',
            'All residents. The comparison table uses the same language groupings across four censuses.',
            dict(zip(names, counts, strict=True)))

    # Only the comparison column. From 2025 people can give multiple languages.
    # Recombine the two newly detailed rows to check the original 2020 table.
    names = ['German', 'English', 'Italian', 'Turkish', 'Spanish', 'Portuguese', 'Albanian',
             'Serbian and Croatian', 'French', 'Ukrainian', 'Russian', 'Other']
    counts = [36088, 199, 494, 362, 324, 390, 207, 288, 79, 17, 67, 540]
    assert counts[:-3] + [sum(counts[-3:])] == [36088, 199, 494, 362, 324, 390, 207, 288, 79, 624]
    add('LI', 2020, 'L', 'Liechtenstein', 'Main language', 39055, 'Amt für Statistik Liechtenstein',
        base + '111-volkszaehlung/2025/01/1/111.2025.01.1_01_volkszaehlung-2025-erste-ergebnisse.pdf#page=7',
        'Volkszählung 2025, Erste Ergebnisse, p. 7, Hauptsprache, 2020 column',
        'One main language per person. The table combines Serbian and Croatian and lists Ukrainian '
        'and Russian separately. The 2025 column allows multiple answers.',
        dict(zip(names, counts, strict=True)))


def romania():
    # Table 7, unadjusted December 1920 enumeration. Row h fills in
    # absent settlements using 1910 figures after the border exchange.
    regions = [
        ('RO-LB', 'Left bank of the Tisza', 'Tisza bal partja', 17,
         [1168544, 660198, 334448, 42131, 97284, 34483]),
        ('RO-TM', 'Tisza–Maros', 'Tisza-Maros szöge', 18,
         [1310962, 733705, 186363, 273229, 21882, 95783]),
        ('RO-TR', 'Historical Transylvania', 'Királyhágóntúl', 18,
         [2634618, 1536217, 784942, 224067, 62174, 27218]),
    ]
    assert [sum(col) for col in zip(*(r[-1] for r in regions), strict=True)] == [
        5114124, 2930120, 1305753, 539427, 181340, 157484]
    for code, name, original, page, (total, *values) in regions:
        note = ('Romanian enumeration in December 1920. Officials classified people by origin. '
                'The 1910 census asked for mother tongue. The three regional rows together cover '
                '5,114,124 people in Transylvania and western Romania.')
        if code == 'RO-TM':
            note += (' Includes villages later transferred to Yugoslavia. In a combined period '
                     'this row and the overlapping Banat return are alternatives.')
        add(code, 1920, 'N', name + ' · Romania', 'Nationality by origin', total, 'E. Árpád Varga',
            f'https://www.kia.hu/kiakonyvtar/konyvtar/erdely/erd69-20.pdf#page={page}',
            f'Table 7, {original}, 1920. See notes a and h on p. 19.', note,
            dict(zip(('Romanian', 'Hungarian', 'German', 'Jewish', 'Other'), values, strict=True)))

    total, hungarian = 164507, 7100
    add('RO-UNI', 1989, 'N', 'Higher education · Romania', 'Hungarian minority students', total,
        'Emese Belényi, Gábor Flóra and Éva Szolár', 'https://mek.oszk.hu/11800/11865/11865.pdf#page=126',
        'Minority Higher Education in Romania, table 2, p. 126, academic year 1989/90.',
        'Students enrolled in higher education only. The table counts Hungarian minority students '
        'regardless of the teaching language. The remaining students have no further breakdown. '
        'The source prints 4.31%. The map calculates the share from the two published counts.',
        {'Hungarian': hungarian, 'Remaining students': total - hungarian})


def soviet_students():
    # Table II lists the republic of study, the nationality named for that
    # republic, Russians elsewhere and other nationalities. The Russian SFSR
    # has just two groups. Use the four non-atlas republics as controls only.
    rows = (
        ('RU', 'Russian SFSR', 'Russian', 1496097, 1241587, 0, 254510),
        ('UA', 'Ukrainian SSR', 'Ukrainian', 417748, 260945, 125464, 31339),
        ('BY', 'Byelorussian SSR', 'Belarusian', 59296, 40003, 12718, 6575),
        ('UZ', 'Uzbek SSR', 'Uzbek', 101271, 47758, 26280, 27233),
        ('KZ', 'Kazakh SSR', 'Kazakh', 77135, 31351, 34039, 11745),
        ('GE', 'Georgian SSR', 'Georgian', 56322, 43238, 5390, 7694),
        ('AZ', 'Azerbaijan SSR', 'Azerbaijani', 36017, 25509, 5311, 5197),
        ('LT', 'Lithuanian SSR', 'Lithuanian', 26713, 23758, 1572, 1383),
        ('MD', 'Moldavian SSR', 'Moldavian', 19217, 9702, 4393, 5122),
        ('LV', 'Latvian SSR', 'Latvian', 21568, 13940, 5251, 2377),
        ('KG', 'Kirghiz SSR', 'Kyrgyz', 17379, 8182, 6345, 2852),
        ('TJ', 'Tajik SSR', 'Tajik', 19959, 9473, 4680, 5806),
        ('AM', 'Armenian SSR', 'Armenian', 20165, 19080, 645, 440),
        ('TM', 'Turkmen SSR', 'Turkmen', 13151, 7285, 3915, 1951),
        ('EE', 'Estonian SSR', 'Estonian', 13507, 11092, 1930, 485),
    )
    assert [sum(col) for col in list(zip(*rows))[3:]] == [2395545, 1792903, 237933, 364709]
    for code, place, label, total, local, russian, other in rows:
        assert total == local + russian + other
        if code in ('UZ', 'KG', 'TJ', 'TM'):
            continue
        page = 246 if code in ('AM', 'EE') else 245
        groups = {label: local}
        if russian:
            groups['Russian'] = russian
        groups['Other nationalities'] = other
        add(code + '-UNI', 1960, 'N', place + ' · higher education', 'Student nationality', total,
            'Dmytro Solovey · Prolog (1963)',
            f'https://diasporiana.org.ua/wp-content/uploads/books/21151/file.pdf#page={page}',
            'Ukrainian Science in Colonial Fetters, appendix II, pp. 246–247, citing Высшее образование '
            'в СССР, pp. 128–155. See also table 15б on p. 63.',
            'Students enrolled in higher education at the start of 1960–61, by republic of study. '
            'The table reports nationality. It gives no citizenship or teaching language breakdown. '
            'Students could study outside their home republic. This register covers only students.', groups)


def poland():
    add('PL', 1921, 'N', 'Poland · 1921 census area', 'Declared nationality', 25694700,
        'Polish census · reproduced by A. Jeziorkowska-Polakowska and S. J. Dąbrowski',
        'https://biblioteka.teatrnn.pl/Content/131636/%C5%BBydowskie%20organizacje%20skautowe%20'
        'na%20Lubelszczy%C5%BAnie%201916-1949.pdf#page=16',
        'Narodowości według spisu z 1921 r., introduction, note 5. Census of 30 September 1921, '
        'Tablice państwowe, vol. 31, p. 56.',
        'Includes the military. Excludes Upper Silesia and the Vilnius territories outside the census. '
        'Boycotts and nonparticipation affected the figures. The source renders Ruthenian as Ukrainian. '
        'Tutejsi (local) is separate from other and unknown answers.',
        {'Polish': 17789287, 'Ruthenian': 3898428, 'Jewish': 2048878, 'Belarusian': 1035693,
         'German': 769392, 'Lithuanian': 24044, 'Russian': 48920, 'Tutejsi (local)': 38943,
         'Czech': 30628, 'Other': 9856, 'Unknown': 631})

    # Supplement, p. XVI. Footnote b includes 304,322 in Poland's total
    # but excludes them from both geographic splits and the four categories.
    towns = [6395670, 189911, 785450, 53558]
    villages = [14124508, 227520, 1502850, 345968]
    previous = [17948553, 229429, 251861, 373517]
    recovered = [2571625, 188002, 2036439, 26009]
    counts = [20520178, 417431, 2288300, 399526]
    for a, b in [(towns, villages), (previous, recovered)]:
        assert [x + y for x, y in zip(a, b, strict=True)] == counts
    add('PL', 1946, 'N', 'Poland', 'Nationality', 23929757, 'Główny Urząd Statystyczny',
        'https://statlibr.stat.gov.pl/exlibris/aleph/a22_1/apache_media/473MVL6RCN1X85KD5XQ2KTRRQRC36L.pdf#page=16',
        '14 February 1946 summary census, supplement, p. XVI, Poland and notes a–b',
        'Resettlement was underway. The census separates pending cases and includes 304,322 people '
        'in the total without a nationality breakdown.',
        dict(zip(['Polish', 'Pending verification or rehabilitation', 'German', 'Other',
                  'Outside the nationality breakdown'], counts + [304322], strict=True)))

    # Table 7.2 reports first and second identities. Only the first column
    # partitions the population, including respondents with two identities.
    groups = dict(zip('Silesian Kashubian German Ukrainian Belarusian English American Italian Jewish Russian '
                      'French Lemko Roma Irish Lithuanian Dutch Other'.split(),
                      [236588, 15177, 42558, 64909, 43693, 4685, 2610, 3377, 8064, 10977, 2079,
                       9226, 9026, 944, 8088, 1089, 62200], strict=True))
    assert sum(groups.values()) == 525290
    groups.update(Polish=37499700, Unknown=11128)
    add('PL', 2021, 'N', 'Poland', 'First national or ethnic identification', 38036118, 'Statistics Poland',
        'https://stat.gov.pl/files/gfx/portalinformacyjny/pl/defaultaktualnosci/6536/6/2/1/'
        'ludnosc._stan_i_struktura_demograficzno-spoleczna_w_swietle_wynikow_nsp_2021_2.pdf#page=117',
        '2021 census, table 7.2, first declaration',
        'A second identity was allowed. Only the first declaration is counted, including unknown responses.', groups)


def bulgarian_censuses():
    # Table 8 gives language. Table 7 labels the 1975 ethnic counts as 1985.
    # Do not recreate an ethnic census in a year without that question.
    for year, total, values in [
        (1946, 7029349, (6151424, 701141, 99270, 77514)),
        (1975, 8727771, (8321001, 399722, 1193, 5855)),
    ]:
        note = 'These returns reflect the categories and recording practices of the time.'
        if year == 1975:
            note += ' Assimilation policies make comparisons for Turkish and Romani especially difficult.'
        add('BG', year, 'L', 'Bulgaria', 'Mother tongue', total,
            'Stamen Marinov · Economic Thought Journal',
            'https://etj.iki.bas.bg/etj/article/download/506/976/982#page=14',
            'Major Tendencies in the Development of Bulgarian Population in the XXth Century, table 8, p. 185.',
            note, dict(zip(('Bulgarian', 'Turkish', 'Romani', 'Other'), values, strict=True)))

    publisher = 'National Statistical Institute of Bulgaria'
    add('BG', 1992, 'L', 'Bulgaria', 'Mother tongue', 8487317, publisher,
        'https://www.nsi.bg/file/17644/God1994.pdf#page=111',
        'Statistical Yearbook 1994, table 34, p. 77, 4 December 1992.',
        'National column. The urban and rural columns subdivide the same people.',
        {'Bulgarian': 7275717, 'Turkish': 813639, 'Romani': 310425, 'Tatar': 7833,
         'Jewish': 780, 'Armenian': 9996, 'Gagauz': 402, 'Other': 60044, 'Unknown': 8481})
    add('BG', 2011, 'N', 'Bulgaria', 'Ethnic group', 7364570, publisher,
        'https://www.nsi.bg/census2011/pdocs2/census2011final_en.pdf#page=23',
        'Census 2011, final results, ethnic group, pp. 22–23.',
        'All residents. The published percentages refer to 6,680,980 respondents. Other includes the '
        '235 double declarations once. Undeclared is separate from the 683,590 missing responses.',
        {'Bulgarian': 5664624, 'Turkish': 588318, 'Roma': 325343, 'Other': 49304,
         'Undeclared': 53391, 'No answer': 7364570 - 6680980})


def central(cache):
    url = 'https://censusresults.nsi.bg/Census/Reports/1/2/R7.aspx'
    page = dom.fromstring(read(cache, 'bg.html', url).decode('utf8'))
    rows = [[x.text_content().strip() for x in row.xpath('./td')]
            for row in page.xpath('//tr') if len(row.xpath('./td')) > 7]
    keys = ['Българска', 'Турска', 'Ромска', 'Друга2', 'Не се самоопределя3']
    for i, row in enumerate(rows):
        if len(row) != 11 or not row[0].isdigit() or ',' in row[2]:
            continue
        year = int(row[0])
        if year > 1992:
            continue  # Later tables use a respondent base. UN includes the nonresponse categories.
        parts = rows[i + 1:i + 6]
        assert [r[0] for r in parts] == keys
        values = [int(''.join(re.findall(r'\d', r[1])) or 0) for r in parts]
        total = int(row[2].replace(' ', ''))
        add('BG', year, 'N', 'Bulgaria', 'Ethnic group', total, 'National Statistical Institute of Bulgaria',
            url, 'Comparative table 7, total population', 'Town and village columns are subdivisions of the national figure.',
            dict(zip(['Bulgarian', 'Turkish', 'Roma', 'Other', 'Undeclared'], values, strict=True)))
    assert sum(k[0] == 'BG' and k[2] == 'N' for k in out) == 11

    url = 'https://www.eirenicon.com/rademacher/www.verwaltungsgeschichte.de/fremdsprachen.html'
    doc = dom.fromstring(read(cache, 'de.html', url))
    values = [int(t.replace('.', '')) for t in (td.text_content().strip() for td in doc.xpath('//td'))
              if re.fullmatch('[0-9.]+', t)]
    assert values[0] == 56367178
    groups = ('German|German plus another language|Polish|French|Masurian|Danish|Lithuanian|Kashubian|Wendish|'
              'Dutch|Italian|Moravian|Czech|Frisian|English|Walloon|Russian|Swedish|Hungarian|Spanish|Portuguese|Other')
    add('DE', 1900, 'L', 'German Empire', 'Mother tongue', values[0], 'Statistik des Deutschen Reichs',
        url, 'Vol. 150, 1 December 1900, via M. Rademacher',
        'Bilingual German speakers form a separate category. The census includes territories outside Germany today.',
        dict(zip(groups.split('|'), values[1:], strict=True)))

    # 1925, p. 635. Citizens and noncitizens by bilingual and single
    # response. German proficiency in the last columns is a nested subtotal.
    languages = {
        'Polish': (507721, 37977, 214115, 142199),
        'Masurian': (31172, 171, 49926, 372),
        'Wendish': (9967, 37, 62462, 160),
        'Czech or Moravian': (9983, 6220, 10795, 19587),
        'Danish': (2289, 900, 5222, 2272),
        'Lithuanian': (2860, 407, 2751, 1457),
        'Dutch': (1343, 7089, 3461, 24489),
        'Russian': (3371, 5316, 3581, 19372),
        'English': (1675, 1454, 3576, 4871),
        'Italian': (290, 2304, 994, 7912),
        'French': (1994, 1339, 3375, 3763),
        'Hungarian': (330, 1728, 885, 5473),
        'Other': (3346, 7125, 12809, 25110),
    }
    assert list(map(sum, zip(*languages.values(), strict=True))) == [576341, 72067, 373952, 257037]
    groups = {'German only': 60503230 + 627992}
    for language, (a, b, c, d) in languages.items():
        groups['German and ' + (language if language != 'Other' else 'another language')] = a + b
        groups[language] = c + d
    add('DE', 1925, 'L', 'German Reich · excluding the Saar', 'Mother tongue', 62410619,
        'Statistisches Reichsamt · Universitätsbibliothek Mannheim',
        'https://digi.bib.uni-mannheim.de/fileadmin/gv/364900261_19250401/pdf/364900261_0647.pdf',
        '16 June 1925 census, pp. 633–635, resident population and mother tongues',
        'Includes foreign residents. A person reporting German and another mother tongue counts once '
        'in the bilingual category. Knowledge of German is a separate question.', groups)

    url = 'https://www.czoernig.com/_files/ugd/289401_999b494355a048fdbdbc3ebfb08269aa.xlsx'
    read(cache, 'at1880.xlsx', url)
    sheet = openpyxl.load_workbook(cache / 'at1880.xlsx', read_only=True, data_only=True)['Aufenthalt_BH']
    rows = [r for r in sheet.values if (r[1] or '').strip() == 'BH']
    assert len(rows) == 359 and sum(r[9] for r in rows) == 22144244
    assert len({(r[0], r[3]) for r in rows}) == len(rows)
    assert all(sum(r[63:]) == r[62] for r in rows)
    keys = ['German', 'Bohemian, Moravian and Slovak', 'Polish', 'Ruthenian', 'Slovene',
            'Serbo-Croatian', 'Italian and Ladin', 'Romanian', 'Hungarian']
    used = set()
    for code, name, lands, size, note in [
        ('AT', 'Cisleithania', (), 359, 'The Austrian half of the monarchy, including Galicia, Bohemia and Dalmatia.'),
        ('CZ', 'Czech lands', ('BO', 'MA', 'SI'), 138, 'Bohemia, Moravia and Austrian Silesia.'),
        ('SI', 'Duchy of Carniola', ('KI',), 12, 'This crown land included Ljubljana and only part of present Slovenia.'),
    ]:
        assert used.isdisjoint(lands)
        used.update(lands)
        districts = [r for r in rows if not lands or r[0] in lands]
        assert len(districts) == size
        n = sum(r[62] for r in districts)
        present = sum(r[9] for r in districts)
        add(code, 1880, 'U', name + ' · Austria-Hungary', 'Language of everyday use',
            n, 'Tomáš Cvrček, Czoernig Datahub',
            'https://www.czoernig.com/datasets-1/population-composition%3A-cisleithania-1880',
            'Aufenthalt_BH, ' + (', '.join(lands) if lands else 'rows 8–366'),
            f'{note} The language table covers {n:,} of the {present:,} people present.',
            {k: sum(r[i] for r in districts) for i, k in enumerate(keys, 63)})
    assert used.isdisjoint({'GA', 'BU'})
    crown_lands.collect(cache, read, add, rows, keys)
    adriatic(cache, rows, keys)
    south_tyrol()


def adriatic(cache, rows, keys):
    question = 'Language of everyday use'
    for code, unit, land, place, row, total in [
        ('IT-TRS', 'Trieste and its territory', 'KS', 'Triest (mit Gebiet)', 90, 120515),
        ('ME-KOT', 'Kotor district', 'DA', 'Cattaro', 355, 32595),
    ]:
        district, = [r for r in rows if r[0] == land and r[3] == place]
        assert district[62] == total
        add(code, 1880, 'U', unit + ' · Austria-Hungary', question, total,
            'Tomáš Cvrček, Czoernig Datahub',
            'https://www.czoernig.com/datasets-1/population-composition%3A-cisleithania-1880',
            f'Aufenthalt_BH, {land} row {row}, {place}',
            f'Only {unit}. The language table covers {total:,} of {district[9]:,} people present.',
            dict(zip(keys, district[63:], strict=True)))

    # Mrduljaš separates civilians and soldiers. Keep only the language
    # columns. The later ethnicity columns are the author’s reconstruction.
    civilians = {'German': 116, 'Italian': 601, 'Other': 87, 'Serbo-Croatian': 30856}
    military = {'German': 726, 'Italian': 130, 'Other': 942, 'Serbo-Croatian': 231}
    assert sum(civilians.values()) == 34115 - 2455 == 31660
    assert sum(military.values()) == 2981 - 952 == 2029
    add('ME-KOT', 1900, 'U', 'Kotor district · Austria-Hungary', question, 33689,
        'Saša Mrduljaš · Migracijske i etničke teme', 'https://hrcak.srce.hr/file/345818#page=17',
        'Table 5, p. 257 and appendix 3, p. 271, K. Kotor, JEZ and the four language columns',
        'Austrian citizens present in the coastal district, including 31,660 civilians and 2,029 soldiers. '
        'Excludes the neighbouring Principality of Montenegro.', Counter(civilians) + Counter(military))

    for code, title, filename, level, place, total in [
        ('IT-TRS', 'Trieste and its territory', 'littoral-1910.csv', 'gemeinde', 'Triest, Trieste, Trst', 190913),
        ('ME-KOT', 'Kotor district', 'dalmatia-1910.csv', 'district', 'Cattaro, Kotor', 36014),
    ]:
        url = 'https://europeanpeoplesatlas.org/data/census/' + filename
        table = list(csv.DictReader(read(cache, filename, url).decode('utf-8-sig').splitlines()))
        r, = [x for x in table if x['level'] == level and x['name'] == place]
        assert int(r['total']) - int(r['foreigners']) == total
        fields = {'lang_german': 'German', 'lang_slovene': 'Slovene', 'lang_serbocroat': 'Serbo-Croatian',
                  'lang_italian': 'Italian', 'lang_other': 'Other'}
        if code == 'ME-KOT':
            courts = [x for x in table if x['level'] == 'court' and x['district'] == place]
            assert len(courts) == 4
            for key in [*fields, 'total', 'foreigners']:
                assert sum(int(x[key] or 0) for x in courts) == int(r[key] or 0)
        add(code, 1910, 'U', title + ' · Austria-Hungary', question, total,
            'Austrian Central Statistical Commission · European Peoples Atlas', url,
            f'Spezialortsrepertorium, {r["page"]}, {place}, {level}',
            f'Only {title}. Military personnel are included. The language table covers {total:,} '
            f'Austrian citizens of {int(r["total"]):,} people present.',
            {label: int(r[k] or 0) for k, label in fields.items()})

    # The bilingual column is a subset of the 18,150 Slovene speakers.
    add('IT-TRS', 1921, 'L', 'Trieste district · Italy', 'Reported language', 238655,
        'Francesco Scabar', 'https://hrcak.srce.hr/file/388112#page=7',
        'Il censimento italiano del 1° dicembre 1921, pp. 353–355, Trieste',
        'The district return identifies 16,483 of the 18,150 Slovene speakers as bilingual in Italian. '
        'Foreign nationals appear separately. The table gives no separate German count here.',
        {'Italian': 202382, 'Slovene and Italian': 16483, 'Slovene alone': 18150-16483, 'Foreign nationals': 18123})


def south_tyrol():
    title = 'South Tyrol · Italy'
    # Mezzalira, table 3, gives the combined German and Ladin figure.
    # For 1953 Eisermann's German figure reconciles with both controls.
    for year, total, combined, german, italian, ladin, note in [
        (1943, 291698, 186932, 176297, 104766, 10635, 'Wartime count by the German authorities.'),
        (1953, 341521, 226953, 214257, 114568, 12696,
         'Italian Border Zones Office statistics. Eisermann gives 214,257 German speakers, six more than '
         'the Ortslexikon. His figure reconciles with the German and Ladin subtotal in Mezzalira, table 3.'),
    ]:
        assert german + ladin == combined
        add('IT-BOL', year, 'L', title, 'Administrative language groups', total,
            'Austrian Academy of Sciences · Giorgio Mezzalira',
            'https://www.oeaw.ac.at/fileadmin/subsites/Institute/VID/PDF/Publications/diverse_Publications/'
            'Historisches_Ortslexikon/Ortslexikon_Suedtirol.pdf#page=3',
            f'Historisches Ortslexikon Südtirol, pp. 3–4, {year}. Mezzalira (2006), table 3.',
            'Province of Bolzano only. ' + note, {'Italian': italian, 'German': german, 'Ladin': ladin})
    # One provincial series. Do not mix the provisional resident count in
    # the 2024 yearbook with the count of valid declarations.
    url = 'https://assets-eu-01.kc-usercontent.com/b5376750-8076-01cf-17d2-d343e29778a7/98520241-b20d-48bd-b942-8b4f839ce672/JB2021.pdf#page=118'
    for year, total, italian, german, ladin, other in [
        (1961, 373863, 128271, 232717, 12594, 281),
        (1971, 414041, 137759, 260351, 15456, 475),
        (1981, 430568, 123695, 279544, 17736, 9593),
        (1991, 440508, 116914, 287503, 18434, 17657),
        (2001, 462999, 113494, 296461, 18736, 34308),
        (2011, 504643, 118120, 314604, 20548, 51371),
    ]:
        if year == 1961:
            question, label = 'Language of everyday use', 'Other languages'
        elif year == 1971:
            question, label = 'Language group', 'No group declared'
        elif year == 1981:
            question, label = 'Language group', 'Foreign residents or no valid declaration'
        else:
            question, label = 'Language group declaration', 'Foreign residents, temporary absence or invalid declaration'
        note = 'Province of Bolzano only. The table includes the balance outside the three language groups.'
        if year == 1981:
            note += ' The later municipal comparison includes 56 additional declarations after census day.'
        add('IT-BOL', year, 'U' if year == 1961 else 'L', title, question, total, 'ASTAT Bolzano', url,
            f'Statistical yearbook 2021, table 3.17, p. 118, {year} and note b', note,
            {'Italian': italian, 'German': german, 'Ladin': ladin, label: other})
    add('IT-BOL', 2024, 'L', title, 'Language group declaration', 450373, 'ASTAT Bolzano',
        'https://assets-eu-01.kc-usercontent.com/b5376750-8076-01cf-17d2-d343e29778a7/775f53cb-b8b9-4c2b-b3f8-cd625a72b610/pressnote_1160211_mit56_2024.pdf#page=5',
        '2024 language census, table 1, p. 5, valid declarations',
        'Province of Bolzano only. The 442,320 declarations of membership and 8,053 of affiliation '
        'are counted once each. The denominator is valid declarations.',
        {'Italian': 117896 + 3624, 'German': 304968 + 4032, 'Ladin': 19456 + 397})


def population_table(cache, stem):
    # The transcriptions use optional closing tags, including an unclosed
    # nobr inside most cells. Split on the opening table markers.
    url = POP + stem + '.htm'
    page = read(cache, stem + '.html', url).decode('utf-8-sig')
    body = re.split(r'</table>', page, flags=re.I)[0]
    rows = []
    for line in re.split(r'<tr\b[^>]*>', body, flags=re.I)[1:]:
        cells = re.split(r'<t[dh]\b[^>]*>', line, flags=re.I)[1:]
        rows.append([' '.join(html.unescape(re.sub('<[^>]*>', '', c)).split()) for c in cells])
    return url, rows


def numbers(row, start, indices):
    assert set(row[i] for i in indices if not row[i].isdigit()) <= {'-', '…', ''}
    values = [int(row[i]) if row[i].isdigit() else 0 for i in indices]
    # Accept an unnumbered cell only when the numeric entries exhaust the
    # denominator. We publish only positive counts.
    assert sum(values) == int(row[start]), row[:3]
    return values


def group_names(pairs):
    result = {}
    for pair in pairs.split('|'):
        key, value = pair.split('=')
        assert key not in result
        result[key] = value
    return result


RUSSIAN = group_names(
    'Русские=Russian|Украинцы=Ukrainian|Узбеки=Uzbek|Белорусы=Belarusian|Татары=Tatar|Казахи=Kazakh|'
    'Азербайджанцы=Azerbaijani|Армяне=Armenian|Грузины=Georgian|Евреи=Jewish|Таджики=Tajik|Чуваши=Chuvash|'
    'Молдаване=Moldovan|Башкиры=Bashkir|Немцы=German|Литовцы=Lithuanian|Мордва=Mordovian|Нет данных=No data|'
    'Туркмены=Turkmen|Киргизы=Kyrgyz|Чеченцы=Chechen|Не указавшие=Undeclared|Отказавшиеся отвечать=Declined to answer|'
    'Поляки=Polish|Латыши=Latvian|Удмурты=Udmurt|Татары и татары крымские=Tatars including Crimean Tatars|'
    'Марийцы=Mari|Белоруссы=Belarusian|Эстонцы=Estonian|Аварцы=Avar|Осетины=Ossetian|Казаки=Kazakh (1926)|'
    'Буряты=Buryat|Якуты=Yakut|Кабардинцы=Kabardian|Даргинцы=Dargin|Лезгины=Lezgin|Кумыки=Kumyk|Ингуши=Ingush|'
    'Корейцы=Korean|Греки=Greek|Коми=Komi|Тюрки=Turkic (1926)|Болгары=Bulgarian|Каракалпаки=Karakalpak|'
    'Тувинцы=Tuvan|Цыгане=Roma|Калмыки=Kalmyk|Карелы=Karelian|Карачаевцы=Karachay|Народности Дагестана=Peoples of Dagestan|'
    'Уйгуры=Uyghur|Адыгейцы=Adyghe|Лакцы=Lak|Турки=Turkish|Коми-пермяки=Komi-Permyak|Табасараны=Tabasaran|'
    'Гагаузы=Gagauz|Венгры=Hungarian|Балкарцы=Balkar|Курды=Kurdish|Хакасы=Khakas|Ногайцы=Nogai|Татары крымские=Crimean Tatar|'
    'Финны=Finnish|Нет национальности=No ethnicity|Румыны=Romanian|Вотяки=Votyak (1926)|Абхазы=Abkhazian|Алтайцы=Altai|'
    'Черкесы=Circassian|Коми и коми-пермяки=Komi including Komi-Permyaks|Авары=Avar|Иностранцы=Foreigners|'
    'Чечены=Chechen|Ненцы=Nenets|Абазины=Abaza|Мишари=Mishar|Зыряне=Zyrian|Эвенки=Evenki|Дунгане=Dungan|'
    'Талыши=Talysh|Китайцы=Chinese|Ханты=Khanty|Другие=Other|Эсты=Estonian|Персы=Persian|Пермяки=Permyak|'
    'Рутульцы=Rutul|Агулы=Agul|Лезги=Lezgin|Шорцы=Shor|Вепсы=Veps|Народности Севера=Peoples of the North|'
    'Ассирийцы=Assyrian|Арабы=Arabic|Чукчи=Chukchi|Финны ленинградские=Leningrad Finns|Таты=Tat|Эвены=Even|'
    'Чехи=Czech|Кряшены=Kryashen|Цахуры=Tsakhur|Езиды=Yazidi|Лаки=Lak|Прочие=Other|Не указано=Not stated|'
    'Прочие (не указано или указано неточно)=Unspecified or imprecise|Шведы=Swedish|Итальянцы=Italian|'
    'Другие (в т.ч. "россияне)=Other including people of Russia')
CYRILLIC = str.maketrans('AaBEeKkMHOPopCTcyXx', 'АаВЕеКкМНОРорСТсуХх')
REPUBLICS = {
    # Zero-based source rows. Each list exhausts the union exactly. In 1926
    # take the three Caucasian units in place of their federation. The next
    # Armenian row repeats the same total. Abkhazia is already in Georgia.
    1926: [4, 444, 489, 637, 651, 658, 675, 721],
    1939: [4, 249, 302, 322, 337, 344, 361, 408, 428, 448, 468],
    1959: [4, 307, 388, 415, 466, 481, 496, 514, 550, 565, 583, 591, 599, 607, 615],
    1970: [4, 272, 353, 377, 434, 452, 467, 485, 524, 539, 557, 566, 574, 582, 591],
    1979: [4, 272, 353, 377, 440, 458, 480, 501, 546, 561, 579, 582, 585, 588, 591],
    1989: [4, 273, 354, 379, 436, 452, 474, 493, 532, 547, 566, 569, 572, 575, 578],
}
REPUBLIC = {'Российск': ('RU', 'Russian SFSR'), 'Белорусск': ('BY', 'Byelorussian SSR'),
            'Украинск': ('UA', 'Ukrainian SSR'), 'Азербайджанск': ('AZ', 'Azerbaijan SSR'),
            'Армянск': ('AM', 'Armenian SSR'), 'Грузинск': ('GE', 'Georgian SSR'),
            'Казахск': ('KZ', 'Kazakh SSR'), 'Киргизск': ('KG', ''), 'Таджикск': ('TJ', ''),
            'Туркменск': ('TM', ''), 'Узбекск': ('UZ', ''), 'Латвийск': ('LV', 'Latvian SSR'),
            'Литовск': ('LT', 'Lithuanian SSR'), 'Молдавск': ('MD', 'Moldavian SSR'),
            'Эстонск': ('EE', 'Estonian SSR'), 'ССР Армении': ('AM', 'Armenian SSR'),
            'ССР Грузии': ('GE', 'Georgian SSR')}


def tiflis(cache):
    stem = 'georgia-ethnic-loc1917-east'
    url, rows = population_table(cache, stem)
    # The source marks districts with links and communities with heading cells.
    lines = [line for line in read(cache, stem + '.html', url).decode('utf-8-sig').splitlines()
             if line.startswith('<tr>')]
    labels = ('Georgian|Armenian|Tatar|Turkish|Turkic (historical category)|Ossetian|Greek|Russian|'
              'German|Kurds (Kists)|Persian|Jewish|Assyrian|Lezgin|Other').split('|')
    assert rows[1][2:] == ['Georgians', 'Armenians', 'Tatars', 'Turks', '"Turkics"', 'Ossetians',
                           'Greeks', 'Russians', 'Germans', 'Kurds (Kists)', 'Persians', 'Jews',
                           'Assyrians', 'Lezgins', 'Other']
    # Footnote 1 specifies people included in community figures without a settlement count.
    missing = {'Амамлинское': {'German': 7}, 'Монастырское': {'Ossetian': 61},
               'Земо-Ходашенское': {'Ossetian': 18}}
    parents, reported = {}, {}
    sizes, children = Counter(), defaultdict(Counter)
    for i, (line, row) in enumerate(zip(lines, rows, strict=True)):
        if line.startswith('<tr><th class=bt>'):
            continue
        level = 0 if i == 2 else 1 if '<a>' in line else 2 if line.startswith('<tr><th>') else 3
        sizes[level] += 1
        if row[1] == '-':
            assert level == 3 and row[0] == 'Махмутло (хут.)' and set(row[1:]) == {'-'}
            continue
        counts = Counter(dict(zip(labels, numbers(row, 1, range(2, len(row))), strict=True)))
        if level:
            children[parents[level - 1]].update(counts)
        if level < 3:
            parents[level] = i
            reported[i] = counts
    assert sizes == {0: 1, 1: 9, 2: 264, 3: 2239}
    for i, counts in reported.items():
        children[i].update(missing.pop(rows[i][0], {}))
        assert children[i] == counts, rows[i][0]
    assert not missing
    add('GE-TIF', 1917, 'N', 'Rural Tiflis governorate · eastern Georgia', 'Census nationality', 834361,
        'Population Statistics · Tim Bespyatov', url,
        '1917 agricultural census of Tiflis governorate, first total row and footnote 1.',
        'Rural population of nine districts. The city is excluded. Community totals include 86 people '
        'omitted from the settlement breakdown. The original nationality categories are retained.', reported[2])


def autonomous_republics(rows, url, indices, names):
    # These are already in the union check. Read the same columns as the
    # parent rows, excluding all four "of which" columns under Georgian.
    for label, code, name, total, note in [
        ('{Казакская АССР}', 'KZ', 'Kazakh ASSR · Russian SFSR', 6503006,
         'Includes the Karakalpak autonomous region. The census uses the historical Kazakh '
         'classification. Borders differ from the later Kazakh SSR.'),
        ('Молдавская АССР', 'MD-MAS', 'Moldavian ASSR · Ukrainian SSR', 572339,
         'East of the Dniester, including land in present Ukraine. The point marks Balta, '
         'then the capital. The 1930 Bessarabian census covers the other side of the river. '
         'One Adjarian is already in the Georgian count.'),
    ]:
        row, = (r for r in rows if r[0] == label)
        groups = dict(zip(names, numbers(row, 1, indices), strict=True))
        assert int(row[1]) == total
        if code == 'MD-MAS':
            assert groups['Georgian'] == 18 and row[rows[0].index('в т.ч. Аджарцы')] == '1'
        add(code, 1926, 'N', name + ' · USSR', 'Census nationality', total, 'Population Statistics',
            url, 'Population by region, ' + label, note, groups)


def eastern(cache):
    for year in [*REPUBLICS, 2002, 2010, 2021]:
        soviet = year in REPUBLICS
        url, rows = population_table(cache, ('ussr' if soviet else 'russia') + '-ethnic' + str(year))
        start = 1 if soviet else 2
        headings = rows[0]
        # в т.ч. = "of which". In 1959 these columns alone would add
        # 8,737,808 spurious people. Keep the parent counts.
        indices = [i for i in range(start + 1, len(headings)) if not headings[i].startswith('в т.ч.')]
        names = [headings[i].translate(CYRILLIC) for i in indices]
        names = [RUSSIAN.get(name, name) for name in names]
        assert len(set(names)) == len(names), (year, Counter(names).most_common(3))
        control = numbers(rows[start], start, indices)
        components = []
        for j in REPUBLICS.get(year, [2]):
            row = rows[j]
            assert len(row) == len(headings)
            values = numbers(row, start, indices)
            components.append(values)
            if soviet:
                [(code, territory)] = [v for k, v in REPUBLIC.items() if row[0].startswith(k)]
                if not territory:
                    continue  # The four Central Asian republics remain in the cross-check only.
                territory += ' · USSR'
                note = 'The republic as enumerated, including its non-European territory. The union total is a control only.'
                if code == 'RU' and year == 1926:
                    note += ' Includes the Kazakh and Kirghiz autonomous republics.'
                if code in ('GE', 'AM', 'AZ') and year == 1926:
                    note += ' Constituent of the Transcaucasian SFSR.'
            else:
                assert row[0] == 'Россия'
                code, territory = 'RU', 'Russian Federation'
                note = 'Whole federation, including Asian Russia.'
                if year == 2021:
                    note += ' This compilation excludes Crimea and Sevastopol.'
            add(code, year, 'N', territory, 'Census nationality', int(row[start]), 'Population Statistics',
                url, 'Population by region, ' + row[0], note, dict(zip(names, values, strict=True)))
        assert [sum(col) for col in zip(*components, strict=True)] == control, year
        if year == 1926:
            autonomous_republics(rows, url, indices, names)


# Reviewed returns from UN Demographic Statistics Database tables 26 and 27.
# Language totals can have a different universe from the ethnic group table.
# Never infer a language from citizenship or ability to speak a language.
UNITED_NATIONS = {
    26: {
        'AM': [2001, 2022], 'AZ': [2009, 2019], 'BG': [2001, 2021],
        'GE': [2002, 2014], 'HR': [2011, 2021], 'IE': [2006, 2011, 2022],
        'LT': [2011, 2021], 'ME': [2003, 2011], 'MK': [2002, 2021],
        'PL': [2002], 'RO': [2002, 2011], 'RS': [2002, 2011, 2022],
        'SK': [2001, 2011, 2021], 'SI': [2002], 'AL': [2011], 'GB': [2001, 2011],
    },
    27: {
        'AL': [2011, 2023], 'AM': [2001, 2022], 'AZ': [2009, 2019], 'BG': [2011],
        'HR': [2011], 'CY': [2001], 'CZ': [2001, 2011], 'EE': [2000, 2011, 2021],
        'GE': [2014], 'LV': [2000, 2011], 'LI': [2010, 2015], 'LT': [2021],
        'LU': [2021], 'MT': [2005, 2021], 'MD': [2004, 2014], 'ME': [2003],
        'MK': [2002], 'PL': [2002], 'RO': [2002, 2011, 2021],
        'RS': [2002, 2011, 2022], 'SK': [2001, 2011, 2021], 'SI': [2002],
        'CH': [2000], 'UA': [2001], 'GB': [2011],
    }
}
NOTES = {
    'RS': 'Kosovo is excluded.',
    'CY': 'Only the territory covered by the Republic of Cyprus census.',
    'MD': 'The census excludes territory outside the control of the Moldovan authorities.',
    'GB': 'The Channel Islands and Isle of Man are excluded. Results combine the UK census administrations.',
    'GE': 'Limited to the areas included by the Georgian census.',
    'IE': 'Census ethnic or cultural background. The definition of the resident population varies by date.',
    'AM': 'Enumeration and residence definitions vary across the censuses.',
    'AZ': 'The two questions have different response totals. Each is shown on its own base.',
    'LT': 'Some smaller categories may be suppressed by the source.',
    'LU': 'Main language. Responses include a category for people who gave no language.',
    'LI': 'The table combines Serbian and Croatian.',
}


def united_nations(cache):
    for table, roster in UNITED_NATIONS.items():
        for code, years in roster.items():
            country = COUNTRIES[code]
            number = country['un']
            query = f'tableCode:{table};areaCode:0;sexCode:0;countryCode:{number}'
            file = f'un-{table}-{number}'
            doc = dom.fromstring(read(cache, file + '.html', UN + query).decode('utf-8-sig'))
            split = int(doc.get_element_by_id('spanRecordCountB').text) > 50
            for year in years:
                url = UN + query
                if split:
                    url += f';refYear:{year}'
                    doc = dom.fromstring(read(cache, f'{file}-{year}.html', url).decode('utf-8-sig'))
                data = [[a.text_content().strip() for a in row]
                        for row in doc.xpath('//div[@class="DataContainer"]//tr')[1:]]
                assert len(data) == int(doc.get_element_by_id('spanRecordCountB').text)
                rows = [r for r in data if r[1] == str(year)]
                assert rows and all(r[2:4] == ['Total', 'Both Sexes'] for r in rows)
                assert len({tuple(r[5:8]) for r in rows}) == 1
                name = {'CZ': 'Czechia', 'RU': 'Russian Federation', 'MD': 'Republic of Moldova',
                        'GB': 'United Kingdom of Great Britain and Northern Ireland'}.get(code, country['name'])
                assert all(r[0] == name for r in rows), (name, rows[0][0])
                counts = {r[4]: int(r[8].replace(',', '')) for r in rows}
                assert len(counts) == len(rows)
                total = counts.pop('Total')
                question, basis = ('National or ethnic group', 'N') if table == 26 else ('Reported language', 'L')
                if table == 27 and ((code, year) in [('LV', 2011), ('MT', 2005)] or code == 'PL'):
                    question, basis = 'Language in usual use', 'U'
                note = NOTES.get(code, '')
                if code == 'LI':
                    # The shortened UN label omits Croatian. The census office
                    # confirms both combined counts on p. 7 of the 2020 report.
                    question = 'Main language'
                    combined = counts.pop('Serbian')
                    assert combined == {2010: 244, 2015: 325}[year]
                    counts['Serbian and Croatian'] = combined
                if code == 'MT':
                    note = 'Persons aged five or older.' if year == 2021 else 'Persons aged ten or older.'
                if code == 'MK' and year == 2021:
                    note = 'Resident population only.'
                if code in ('RS', 'ME') and year < 2006:
                    name += ' · Serbia and Montenegro' if year == 2003 else ' · FR Yugoslavia'
                add(code, year, basis, name, question, total, 'UN Statistics Division', url,
                    f'Table {table}, both sexes, all areas. {rows[0][5]}.', note, counts)


def yugoslav_provinces(cache, kingdom, languages):
    # Page 1 of the 1921 census gives seven provinces, including two
    # cross-border regions. Check the original column order independently
    # against both transcriptions, which put German and Hungarian earlier.
    url = 'https://publikacije.stat.gov.rs/G1921/Pdf/G19214001.pdf#page=1'
    _, communes = population_table(cache, 'yugoslavia-lang-oldcomm1921')
    assert kingdom[0] == communes[0] and kingdom[1] == communes[1]
    original = ('Serbian and Croatian|Slovene|Czechoslovak|Ruthenian|Polish|Russian|Hungarian|'
                'German|Albanian|Turkish|Romanian and Aromanian|Italian|French|English|Other and unknown').split('|')
    assert set(languages) == set(original)
    provinces = [
        ('RS', 'Srbija', 'Serbia', 'Includes both northern and southern census regions, including '
         'districts in today’s Kosovo and North Macedonia. Banat, Bačka and Baranja are separate.',
         [4133478, 3339369, 3625, 2801, 35, 286, 4176, 2532, 5969, 420473, 149210, 159549, 503, 717, 231, 44002]),
        ('ME', 'Crna Gora', 'Montenegro', 'The census places Berane, Bijelo Polje and Plevlje in southern Serbia.',
         [199227, 181989, 55, 40, 3, 3, 54, 17, 33, 16838, 108, 6, 39, 3, 1, 38]),
        ('BA', 'Bosna i Hercegovina', 'Bosnia and Herzegovina', 'The six district totals include Sarajevo.',
         [1890440, 1826657, 4682, 6377, 8146, 10705, 2636, 2577, 16471, 626, 231, 1334, 1762, 39, 14, 8183]),
        ('YU-DAL', 'Dalmacija', 'Dalmatia', 'Dalmatian territory in the kingdom. The marker is at Split.',
         [620432, 611323, 1048, 363, 0, 71, 712, 68, 1068, 204, 43, 77, 4706, 15, 35, 699]),
        ('HR', 'Hrvatska, Slavonija, Međumurje, ostrvo Krk sa opštinom Kastav', 'Croatia and Slavonia',
         'Includes Međimurje, Krk, Kastav, Zemun and Srijem. Dalmatia is separate.',
         [2739888, 2437858, 23260, 54344, 6349, 3077, 5923, 71928, 124156, 652, 300, 541, 4659, 200, 114, 6527]),
        ('SI', 'Slovenija sa Prekmurjem', 'Slovenia with Prekmurje', 'Only the territory in the kingdom.',
         [1054919, 11898, 980222, 2941, 35, 338, 1630, 14429, 41514, 103, 237, 31, 701, 125, 38, 677]),
        ('YU-BBB', 'Banat, Bačka i Baranja', 'Banat, Bačka and Baranja',
         'Parts of all three regions within the kingdom. The marker is at Novi Sad.',
         [1346527, 502415, 7105, 48666, 11047, 284, 5437, 376107, 316579, 761, 193, 69530, 183, 64, 20, 8136]),
    ]
    combined = Counter()
    for code, name, title, scope, (total, *values) in provinces:
        counts = dict(zip(original, values, strict=True))
        [row] = [r for r in kingdom if r[0] == name]
        assert int(row[1]) == total and [v[1:] for v in communes].count(row[1:]) == 1
        assert counts == dict(zip(languages, numbers(row, 1, range(2, 17)), strict=True))
        combined.update(counts)
        add(code, 1921, 'L', title + ' · Kingdom of Serbs, Croats and Slovenes', 'Mother tongue', total,
            'General State Statistics · Statistical Office of the Republic of Serbia', url,
            'Census of 31 January 1921, population present by mother tongue, province row, ' + name,
            '1921 census boundaries. Includes civilians and military personnel present. ' + scope, counts)
    assert combined == dict(zip(languages, numbers(kingdom[1], 1, range(2, 17)), strict=True))
    southern_serbia(kingdom, communes, languages, original, url)


def southern_serbia(kingdom, communes, languages, original, url):
    # The 1921 districts cross current borders. Retain every district as
    # printed, checking all columns against both reordered transcriptions.
    def printed(name):
        [row] = [r for r in kingdom if r[0] == name]
        assert sum(r[1:] == row[1:] for r in communes) == 1
        columns = dict(zip(languages, numbers(row, 1, range(2, 17)), strict=True))
        return [int(row[1]), *(columns[k] for k in original)]

    parts = defaultdict(list)
    with (HERE / 'southern-serbia-1921.csv').open(encoding='utf-8', newline='') as f:
        rows = csv.reader(f)
        assert next(rows)[3:] == original
        for district, marker, *cells in rows:
            row = list(map(int, cells))
            assert row == printed(district) and row[0] == sum(row[1:])
            parts[marker].append((district, row))
    districts = [d for group in parts.values() for d, _ in group]
    assert len(districts) == len(set(districts)) == 16 and set(parts) == {'RS', 'XK', 'MK'}
    southern = printed('Južna Srbija')
    assert list(map(sum, zip(*(r for group in parts.values() for _, r in group)))) == southern
    assert list(map(sum, zip(printed('Severna Srbija'), southern))) == printed('Srbija')
    for code, label, expected in [('XK', 'Four Kosovo districts', 428283),
                                  ('MK', 'Seven Macedonian districts', 856968)]:
        names, rows = zip(*parts[code])
        total, *counts = map(sum, zip(*rows))
        assert total == expected
        add(code, 1921, 'L', label + ' · Kingdom of Serbs, Croats and Slovenes', 'Mother tongue', total,
            'General State Statistics · Statistical Office of the Republic of Serbia', url,
            '31 January 1921, Južna Srbija, districts of ' + ', '.join(names) + '.',
            'Districts grouped by the present location of their seats. Includes civilians and military '
            'personnel present. Boundaries differ from today’s borders.' +
            (' Kumanovo included Preševo.' if code == 'MK' else ''),
            dict(zip(original, counts, strict=True)))


def finland_register():
    # Statistics Finland, Population structure 2011, appendix table 1.
    # The 1990 row is a control for the existing municipal series only.
    for year, total, finnish, swedish, sami, other in [
        (1980, 4787778, 4476807, 300482, 1343, 9146),
        (1981, 4812150, 4500986, 300150, 1385, 9629),
        (1982, 4841715, 4529896, 300087, 1398, 10334),
        (1983, 4869858, 4557191, 299916, 1404, 11347),
        (1984, 4893748, 4580218, 299661, 1678, 12191),
        (1985, 4910664, 4596908, 299098, 1699, 12959),
        (1986, 4925644, 4611856, 298295, 1726, 13767),
        (1987, 4938602, 4624376, 297591, 1710, 14925),
        (1988, 4954359, 4638941, 297155, 1726, 16537),
        (1989, 4974383, 4656325, 296840, 1730, 19488),
    ]:
        add('FI', year, 'L', 'Finland', 'Registered language', total, 'Statistics Finland',
            'https://otos.stat.fi/server/api/core/bitstreams/395432ca-7fa2-447b-bb4b-31d294bb9d0c/content#page=5',
            f'Population structure 2011, p. 5, appendix table 1, {year} row.',
            'Year-end population by registered language. The national table groups all other languages together. '
            'The municipal series starts in 1990.',
            {'Finnish': finnish, 'Swedish': swedish, 'Sámi': sami, 'Other languages': other})


def yugoslav_districts(cache, kingdom, languages):
    # The same 378 districts are listed by banovina and by later territory.
    # Several names repeat or gain a qualifier in the second table. Compare
    # the complete numeric rows including multiplicity, then each subtotal.
    url, regions = population_table(cache, 'yugoslavia-lang-1931')
    columns = range(2, 8)
    assert regions[0][1:] == kingdom[0][1:] and regions[1][1:] == kingdom[1][1:]
    units = {
        'Bosna i Hercegovina': 'BA', 'Crna Gora': 'ME', 'Hrvatska': 'HR',
        'Makedonija': 'MK', 'Slovenija': 'SI', 'Srbija - Uža Srbija': 'RS',
        'Srbija - Kosovo-Metohija': 'XK', 'Srbija - Vojvodina': 'RS',
    }

    def sections(rows):
        totals, districts = {}, Counter()
        subtotal = None
        for row in rows[2:]:
            if row[1] == 'Ukupno':
                assert subtotal and not any(pending) and row[1:] == rows[0][1:]
                subtotal = None
                continue
            values = tuple(numbers(row, 1, columns))
            if subtotal is None:
                assert row[0] not in totals
                subtotal = row[0]
                totals[subtotal] = values
                pending = list(values)
            else:
                districts[values] += 1
                pending = [a - b for a, b in zip(pending, values, strict=True)]
        assert subtotal and not any(pending)
        assert [sum(col) for col in zip(*totals.values(), strict=True)] == numbers(rows[1], 1, columns)
        assert sum(districts.values()) == 378 and len(districts) == 378
        assert sum(map(sum, districts.elements())) == int(rows[1][1]) == 13934038
        return totals, districts

    provinces, original = sections(kingdom)
    parts, districts = sections(regions)
    assert len(provinces) == 10 and districts == original and parts.keys() == units.keys()
    for code in sorted(set(units.values())):
        names = [name for name, unit in units.items() if unit == code]
        counts = [sum(col) for col in zip(*(parts[name] for name in names), strict=True)]
        title = ('Macedonia' if code == 'MK' else COUNTRIES[code]['name']) + ' · Yugoslavia'
        note = '1931 districts regrouped by later territory. The census combines four South Slavic languages.'
        if code == 'RS':
            note += ' Includes Vojvodina. Kosovo has its own point.'
        add(code, 1931, 'L', title, 'Reported language', sum(counts), 'Population Statistics', url,
            'District subtotals, ' + ' and '.join(names), note, dict(zip(languages, counts, strict=True)))


def imperial_territories(cache, url, rows, names):
    """Keep the imperial census hierarchy intact, including every small language column."""
    def counts(row):
        assert len(row) == len(names) + 2
        return Counter(dict(zip(names, numbers(row, 1, range(2, len(row))), strict=True)))

    def combined(items):
        result = Counter()
        for item in items:
            result.update(item)
        return result

    regions = [(2, 53), (54, 65), (66, 78), (79, 89), (90, 100)]
    units = {}
    for start, end in regions:
        provinces = {r[0]: counts(r) for r in rows[start+1:end]}
        assert len(provinces) == end-start-1 and provinces.keys().isdisjoint(units)
        assert combined(provinces.values()) == counts(rows[start])
        units.update(provinces)
    assert combined(units.values()) == counts(rows[1])

    # Split two provinces at the district level. Each district already
    # includes its towns, so ignore the town and rural detail rows.
    county_url, districts = population_table(cache, 'empire1897-lang-counties-cities')
    assert districts[0][2:] == rows[0][2:]
    # Each Kars district has a town and a remainder. Check both levels
    # against the provincial return, then consume just that return below.
    kars = next(i for i, row in enumerate(districts) if row[0] == 'Карсская область')
    parts = []
    for i, total in enumerate((134142, 65763, 59230, 31519)):
        start = kars + 1 + 3*i
        district, town, rest = districts[start:start+3]
        assert district[0].endswith(' округ') and int(district[1]) == total
        assert rest[0] == 'прочее население' and counts(town) + counts(rest) == counts(district)
        parts.append(counts(district))
    assert combined(parts) == counts(districts[kars]) == units['Карсская']
    for province, size in [('Лифляндская', 9), ('Витебская', 11)]:
        start = next(i for i, r in enumerate(districts) if r[0] == province + ' губерния')
        end = next(i for i in range(start+1, len(districts)) if not districts[i][0])
        parts = {r[0].removesuffix(' уезд'): counts(r) for r in districts[start+1:end] if r[0].endswith(' уезд')}
        assert len(parts) == size and parts.keys().isdisjoint(units)
        assert combined(parts.values()) == counts(districts[start]) == units.pop(province)
        units.update(parts)

    # The series codes are lookup keys. The reporting units below use
    # census borders, with no attempt to split a district by modern area.
    for code, unit, members, note in [
        ('PL', 'Vistula provinces', ' '.join(r[0] for r in rows[55:65]),
         'All ten provinces of Russian Poland, including Suwałki. Excludes the Austrian and German partitions.'),
        ('MD', 'Bessarabia', 'Бессарабская',
         'Includes northern and southern districts now in Ukraine. Excludes districts east of the Dniester.'),
        ('UA', 'Nine Ukrainian governorates',
         'Волынская Киевская Подольская Черниговская Полтавская Харьковская Херсонская Екатеринославская Таврическая',
         'Volhynia, Kyiv, Podolia, Chernihiv, Poltava, Kharkiv, Kherson, Katerynoslav and Taurida. '
         'Includes Crimea and districts now in Russia and Moldova. Excludes Galicia and Bessarabia.'),
        ('LT', 'Kovno and Vilna', 'Ковенская Виленская',
         'Both governorates in full, including territory now in Belarus. Suwałki is in the Vistula provinces.'),
        ('BY', 'Grodno, Minsk, Mogilev and part of Vitebsk',
         'Гродненская Минская Могилевская Витебский Велижский Городокский Дриссенский Лепельский Невельский Полоцкий Себежский',
         'Includes areas now in Poland and Russia. The three Latgale districts appear with Latvia. '
         'Vilna governorate appears with Kovno.'),
        ('EE', 'Estland and northern Livonia', 'Эстляндская Верроский Перновский Юрьевский Эзельский Феллинский',
         'Estland plus the Livonian districts of Võru, Pärnu, Tartu, Saaremaa and Viljandi. '
         'Follows the 1897 county table of Statistics Estonia.'),
        ('LV', 'Courland, southern Livonia and Latgale',
         'Курляндская Рижский Валкский Венденский Вольмарский Двинский Люцинский Режицкий',
         'Courland plus Riga, Valka, Cēsis and Valmiera in Livonia and Daugavpils, Ludza and Rēzekne in Vitebsk. '
         'Uses whole districts, including all of Valka.'),
        ('GE', 'Kutaisi and Tiflis', 'Кутаисская Тифлисская',
         'Two complete governorates including Batum and territory outside present Georgia.'),
        ('AM', 'Erivan governorate', 'Эриванская',
         'Includes Nakhchivan. Parts of present Armenia belonged to other governorates.'),
        ('AZ', 'Baku and Elisabethpol', 'Бакинская Елисаветпольская',
         'Two complete governorates including territory now in Armenia. Excludes Nakhchivan and the Zakatala district.'),
        ('TR-KAR', 'Kars oblast', 'Карсская',
         'Kars, Ardahan, Kağızman and Oltu districts, including their towns. All four district seats are in '
         'present-day Türkiye. The return covers only the historical oblast and excludes Ottoman territory.'),
        ('KZ', 'Five steppe regions', 'Акмолинская Семипалатинская Семиреченская Тургайская Уральская',
         'Akmolinsk, Semipalatinsk, Semirechye, Turgay and Uralsk. Includes territory now in Russia and Kyrgyzstan. '
         'Excludes Syr Darya and the Inner Horde.'),
    ]:
        # A province or district consumed twice will fail here.
        groups = combined(units.pop(key) for key in members.split())
        if code == 'PL':
            assert groups == counts(rows[54])
        if code in ('EE', 'LV'):
            assert sum(groups.values()) == {'EE': 958351, 'LV': 1929387}[code]
        add(code, 1897, 'L', unit + ' · Russian Empire', 'Mother tongue', sum(groups.values()),
            'Population Statistics', county_url if code in ('EE', 'LV', 'BY', 'TR-KAR') else url,
            '1897 census, ' + ('Привислинские губернии' if code == 'PL' else ', '.join(members.split())),
            note, groups)


def historical(cache):
    # Use one national row only, never any of its regional subtotals.
    sources = {
        'AL': ('albania', [2023]), 'AM': ('armenia', [2011]), 'AZ': ('azerbaijan', [1999]),
        'BY': ('belarus', [2009]), 'BA': ('bosnia', [2013]), 'HR': ('croatia', [2001]),
        'EE': ('estonia', [1922, 1934]), 'GE': ('georgia', [2024]), 'GR': ('greece', [1907, 1928, 1951]),
        'XK': ('kosovo', [2011, 2024]), 'LV': ('latvia', [1920, 1925, 1930, 1935]),
        'MK': ('macedonia', [1994]), 'MD': ('moldova', [2024]), 'ME': ('montenegro', [2023]),
        'PL': ('poland', [1931]), 'RO': ('romania', [1930, 1941, 1956, 1966, 1977, 1992, 2021]),
        'TR': ('turkey', [1927, 1935, 1945, 1950, 1955, 1960, 1965]),
        'YU': ('yugoslavia', [1921, 1931]),
    }
    categories = {
        'poland-lang1931': 'Polish|Ukrainian|Ruthenian or local|Belarusian|Russian|Czech|Lithuanian|German|Yiddish|Hebrew|Other|Not stated',
        'yugoslavia-lang-1921': 'Serbian and Croatian|Slovene|German|Hungarian|Albanian|Romanian and Aromanian|Turkish|Czechoslovak|Ruthenian|Russian|Polish|Italian|French|English|Other and unknown',
        'yugoslavia-lang-1931kingdom': 'Serbian, Croatian, Slovene and Macedonian|Other Slavic|Albanian|German|Hungarian|Other',
    }
    for code, (country, years) in sources.items():
        lang = code in ('PL', 'YU', 'GR', 'TR')
        for year in years:
            stem = country + ('-lang' if lang else '-ethnic') + ('-' if code == 'YU' else '') + str(year)
            if code == 'YU' and year == 1931:
                stem += 'kingdom'
            if code == 'GR' and year == 1951:
                stem += 'mt'
            url, rows = population_table(cache, stem)
            h = 0 if code in ('PL', 'YU', 'BY') else 2 if code == 'XK' else 1
            header, row = rows[h:h + 2]
            start = header.index('Total') if h else 1
            if len(header) > len(row):
                assert code == 'TR' and header[-1].startswith('List of places')
                header = header[:-1]
            assert len(header) == len(row), stem
            if stem in categories:
                header = header[:start + 1] + categories[stem].split('|')
                assert len(header) == len(row)
            indices = [i for i in range(start + 1, len(header)) if header[i] and not header[i].startswith('(incl.')]
            assert all(not row[i] for i in range(start + 1, len(header)) if not header[i])
            groups = [header[i] for i in indices]
            if code == 'BY':
                groups = [RUSSIAN.get(g.capitalize(), g) for g in groups]
            assert len(groups) == len(set(groups)), stem
            title, note = COUNTRIES[code]['name'], NOTES.get(code, '')
            if code == 'YU':
                title = 'Kingdom of Serbs, Croats and Slovenes' if year == 1921 else 'Kingdom of Yugoslavia'
                note = 'One kingdom total. The census combines several South Slavic languages.'
            if code == 'TR':
                note = 'Whole country including Anatolia. The language categories change between censuses.'
            if code == 'PL':
                note = 'Interwar borders. The compilation combines Ruthenian and local responses.'
            if code == 'RO' and year == 1930:
                note = 'Retabulation for the present territory of Romania. The interwar kingdom was larger.'
                title = 'Romania · present territory'
            if code == 'RO' and year == 1941:
                note = 'The April census used the reduced borders of 1941, before the invasion of the Soviet Union.'
            if code == 'XK':
                note = 'Census coverage in northern municipalities is incomplete. See the table for the reporting area.'
            if code == 'BA':
                note = 'The published resident population for Bosnia and Herzegovina.'
            if code == 'EE':
                note = 'Subgroups of the Estonian population, including Setos, already belong to the Estonian total.'
            add(code, year, 'L' if lang else 'N', title, 'Reported language' if lang else 'Ethnic affiliation',
                int(row[start]), 'Population Statistics', url, 'Country row, ' + row[0], note,
                dict(zip(groups, numbers(row, start, indices), strict=True)))
            if code == 'YU' and year == 1921:
                yugoslav_provinces(cache, rows, groups)
            if code == 'YU' and year == 1931:
                yugoslav_districts(cache, rows, groups)

    url, rows = population_table(cache, 'empire1897-lang')
    header, row = rows[:2]
    assert row[:2] == ['Российская империя', '125640021']
    translations = group_names(
        'Великорусский=Great Russian|Малорусский=Little Russian|Белорусский=Belarusian|Польский=Polish|'
        'Чешский и словакский=Czech and Slovak|Сербский=Serbian|Болгарский=Bulgarian|Литовский=Lithuanian|'
        'Жмудский=Samogitian|Латышский=Latvian|Молдаванский и румынский=Moldovan and Romanian|Французский=French|'
        'Итальянский=Italian|Испанский и португальский=Spanish and Portuguese|Немецкий=German|Шведский=Swedish|'
        'Английский=English|Еврейский=Jewish language (source category)|Грузинский=Georgian|Армянский=Armenian|'
        'Эстонский=Estonian|Мордовский=Mordovian|Татарский=Tatar|Башкирский=Bashkir|Чувашский=Chuvash|'
        'Киргиз-кайсацкий=Kirghiz-Kaisak|Сартский=Sart|Узбекский=Uzbek|'
        'Норвежский и датский=Norwegian and Danish|Голландский=Dutch|Имеретинский=Imeretian|'
        'Мингрельский=Mingrelian|Сванетский=Svan|Греческий=Greek|Албанский=Albanian|'
        'Персидский=Persian|Таджикский=Tajik|Талышинский=Talysh|Татский=Tat|Курдские=Kurdish languages|'
        'Осетинские=Ossetian languages|Индусский=Indian (source category)|Цыганский=Romani|Авганский=Afghan|'
        'Кабардинский=Kabardian|Черкесский=Circassian|Абхазский=Abkhaz|Чеченский=Chechen|'
        'Ингушский=Ingush|Кистинский=Kist|Аварско-андийский=Avar and Andic|Даргинский=Dargin|'
        'Кюринский=Kürin|Удинский=Udi|Кази-кумукский и остальные лезгинские=Kazi-Kumukh and other Lezgian languages|'
        'Лезгинские без распределения=Lezgian languages, unspecified|Финский=Finnish|Вотяцкий=Votyak|'
        'Карельский=Karelian|Ижорский=Ingrian|Чудский=Chud|Лопарский=Sámi|Зырянский=Zyrian|'
        'Пермяцкий=Permyak|Черемисский=Cheremis|Вогульский=Vogul|Остяцкий=Ostyak|Венгерский=Hungarian|'
        'Мещерякский=Meshcheryak|Тептярский=Teptyar|Карачаевский=Karachay|Кумыкский=Kumyk|Ногайский=Nogai|'
        'Турецкий=Turkish|Карапапахский=Karapapakh|Туркменский=Turkmen|Кара-киргизский=Kara-Kirghiz|'
        'Кипчакский=Kipchak|Кара-калпакский=Karakalpak|Таранчинский=Taranchi|Кашгарский=Kashgarian|'
        'Тюркские без распределения=Turkic languages, unspecified|Якутский=Yakut|Калмыцкий=Kalmyk|'
        'Бурятский=Buryat|Монгольский=Mongolian|Самоедские=Samoyedic languages|Тунгузские=Tungusic languages|'
        'Манчжурский=Manchu|Чукотский=Chukchi|Коряцкий=Koryak|Камчадальский=Kamchadal|Юкагирский=Yukaghir|'
        'Чуванский=Chuvan|Эскимосский=Eskimo (source category)|Гиляцкий=Gilyak|Аинский=Ainu|Алеутский=Aleut|'
        'Енисейско-остяцкий=Yenisei Ostyak|Китайский=Chinese|Корейский=Korean|Японский=Japanese|'
        'Арабский=Arabic|Айсорский=Assyrian|Прочие=Other|Не указавшие языка=Language not stated')
    names = [translations[v] for v in header[2:]]
    assert len(set(names)) == len(names) == 106
    add('RU', 1897, 'L', 'Russian Empire', 'Mother tongue', int(row[1]), 'Population Statistics', url,
        'Empire total', 'Includes the Vistula provinces, the Caucasus and Asian territories. Finland is separate. '
        'The first two language names follow the historical terminology of the source.',
        dict(zip(names, numbers(row, 1, range(2, len(row))), strict=True)))
    imperial_territories(cache, url, rows, names)


def main(cache):
    cache.mkdir(parents=True, exist_ok=True)
    transcriptions()
    central_europe()
    czechia(cache)
    baltic()
    baltic_censuses(cache)
    dodecanese(cache)
    imperial_districts.add_returns(add)
    kazakhstan()
    balkans()
    refugee_register_1996()
    venezia_giulia()
    ireland(cache)
    finland_register()
    norway()
    sweden()
    swiss_guard()
    austria(cache)
    interwar_and_occupation()
    carinthian_schools()
    german_states()
    alsace_lorraine()
    schleswig()
    school_registers(cache)
    malta()
    bilbao()
    catalonia(cache)
    cyprus()
    uk_censuses(cache)
    liechtenstein()
    romania()
    soviet_students()
    poland()
    central(cache)
    bulgarian_censuses()
    tiflis(cache)
    eastern(cache)
    united_nations(cache)
    historical(cache)
    with (HERE / 'returns.csv').open('w', encoding='utf8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(columns)
        writer.writerows(out[k] for k in sorted(out))
    print(len(out), 'balanced country and constituent census returns')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
