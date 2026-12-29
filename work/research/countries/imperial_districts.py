"""City and district returns in former Russian imperial territory, 1900–1916."""

from collections import Counter, defaultdict
import csv
from pathlib import Path


def add_returns(add):
    # St Petersburg, table X, pp. 48–53. The last three lines of each
    # spread give city, suburbs and grand total in the same column order.
    languages = ('Russian|Belarusian|Little Russian|English|Armenian|Bashkir|Bulgarian|'
                 'Hungarian|Dutch|Greek|Georgian|Danish|Jewish|'
                 'Samogitian|Italian|Spanish|Karelian|Latvian|Lithuanian|Mordvin|'
                 'Norwegian|German|Persian|Polish|Portuguese|Romanian|'
                 'Serbian|Slovak|Tatar|Turkish|Finnish|French|Czech|Swedish|Japanese|'
                 'Estonian|Caucasian mountain languages|Other or not stated').split('|')
    city = [1090409, 692, 1443, 2046, 895, 24, 185, 123, 102, 254, 284, 178, 11668,
            91, 594, 68, 310, 7097, 5666, 44, 30, 43866, 36, 38314, 8, 119,
            133, 57, 5244, 109, 15638, 3523, 304, 3890, 26, 13401, 124, 1127]
    suburbs = [170132, 165, 70, 236, 21, 1, 3, 3, 4, 5, 4, 4, 867,
               12, 54, 0, 53, 1124, 1285, 3, 0, 4599, 8, 6719, 0, 2,
               4, 1, 581, 0, 2677, 154, 47, 313, 0, 2043, 1, 296]
    total = [1260541, 857, 1513, 2282, 916, 25, 188, 126, 106, 259, 288, 182, 12535,
             103, 648, 68, 363, 8221, 6951, 47, 30, 48465, 44, 45033, 8, 121,
             137, 58, 5825, 109, 18315, 3677, 351, 4203, 26, 15444, 125, 1423]
    assert sum(city) == 1248122 and sum(suburbs) == 191491
    assert [a + b for a, b in zip(city, suburbs, strict=True)] == total
    add('RU-SPB', 1900, 'L', 'St Petersburg · city and suburbs', 'Mother tongue', 1439613,
        'St Petersburg municipal statistical office · Russian Geographical Society',
        'https://elib.rgo.ru/handle/123456789/229647',
        'Census of 15 December 1900, Population (1903), table X, columns 48–53, scan pp. 39–41.',
        'City and four suburban sections. The 38 language categories follow the census terminology, '
        'including “Little Russian” and “Jewish”. Each suburban return enters the total once.',
        dict(zip(languages, total, strict=True)))

    # Use the internally reconciled count table only. The article's prose
    # and its abbreviated comparison in table 8 give different figures.
    districts = [
        (333156, [108299, 94571, 85965, 1994, 14757, 9125, 104, 9806, 8535]),  # Petropavlovsk
        (364400, [95432, 108460, 127903, 6202, 3176, 15615, 738, 149, 6725]),  # Kokchetav
        (167475, [107919, 10907, 46373, 993, 835, 101, 0, 4, 343]),  # Atbasar
        (336802, [219463, 23386, 71441, 9789, 2398, 1764, 3713, 163, 4685]),  # Akmolinsk
    ]
    groups = 'Kazakh Russian Ukrainian German Tatar Mordvin Belarusian Polish Other'.split()
    totals = [531113, 237324, 331682, 18978, 21166, 26605, 4555, 10122, 20288]
    assert all(sum(counts) == n for n, counts in districts)
    assert [sum(col) for col in zip(*(counts for n, counts in districts), strict=True)] == totals
    add('KZ-AKM', 1915, 'N', 'Akmolinsk · four districts', 'Ethnic groups in the provincial register',
        1201833, 'Akmolinsk statistical committee · Z. Saktaganova and M. Utegenov',
        'https://ejh.buketov.edu.kz/jh/article/download/2134/1111#page=11',
        'Provincial reviews, 1915 figures reproduced in table 7, p. 38 (2026).',
        'Petropavlovsk, Kokchetav, Atbasar and Akmolinsk. Omsk is excluded. All four district totals '
        'and all nine group totals agree within table 7. Other passages give conflicting figures.',
        dict(zip(groups, totals, strict=True)))

    # Each table uses its own city limits and definition of population.
    assert 120798 + 93881 == 214679
    add('AZ-BAK', 1913, 'N', 'Baku · Russian Empire', 'Ethnic origin in the municipal return',
        214679, 'Baku city administration · reproduced by CNIS',
        'https://www.cnis-baku.org/en/b/kitab-1.pdf#page=124',
        'The Baku Oil and Local Communities, pp. 123–124, section II, city report of 29 May 1915',
        'Baku within its 1913 municipal limits. The city report uses historical labels, including separate '
        'Caucasian and Kazan Tatar categories. Shares use the counts in the report.',
        {'Russian': 76229, 'Caucasian Tatar': 45972, 'Armenian': 41685, 'Persian': 25097,
         'Jewish': 9689, 'Georgian': 4077, 'German': 3280, 'Kazan Tatar': 2346, 'Polish': 1772,
         'Lezgin': 1343, 'Other peoples of the Caucasus': 476, 'Other': 2713})

    assert 57087 + 59045 == 116132
    add('EE-TAL', 1913, 'N', 'Tallinn · Russian Empire', 'Nationality in the city statistics',
        116132, 'Tallinn city statistics · reproduced by R. Pullat',
        'https://dspace.ut.ee/server/api/core/bitstreams/ba95c78e-1d9f-4518-909e-9a1c3b534ad9/content#page=48',
        'Tallinnast ja tallinlastest 1871–1917, table 6, p. 42, after Tallinn Statistical Yearbook 1924, p. 16',
        'Civil population of Tallinn (Reval) on 1 January 1913. The unknown category stays separate.',
        {'Estonian': 83133, 'Russian': 13275, 'German': 12424, 'Jewish': 1100, 'Other': 4725, 'Unknown': 1475})

    german = 30337 + 38391
    assert german == 68728
    add('LV-RIG', 1913, 'N', 'Riga · Russian Empire', 'German population in the city table',
        507635, 'Jahrbuch des Deutschtums in Lettland 1926',
        'https://dom.lndb.lv/data/obj/file/16223375.pdf#page=62',
        'Table 17, p. 60, Riga, 1913 row',
        'Riga including the military. The table identifies the German population only. '
        'The remainder is everyone else combined. Other publications use different city limits.',
        {'German': german, 'Remaining population': 507635 - german})

    # Table 3 gives all 14 districts of Białystok–Grodno, then two from
    # Wilno–Suwałki. Keep districts whole. Never add either published parent.
    parts = defaultdict(Counter)
    with Path(__file__).with_name('ober-ost-districts.csv').open(encoding='utf8') as f:
        reader = csv.reader(f)
        categories = next(reader)[5:]
        rows = list(reader)
    assert len({row[3] for row in rows}) == len(rows) == 16
    for year, _, marker, district, total, *values in rows:
        counts = list(map(int, values))
        assert year == '1916' and sum(counts) == int(total) and min(counts) >= 0, district
        parts[marker].update(dict(zip(categories, counts, strict=True)))
    assert set(parts) == {'BY-GRO', 'PL-BIA', 'LT-VIL'}
    combined = parts['BY-GRO'] + parts['PL-BIA']
    assert [combined[k] for k in categories] == [397, 10919, 367592, 145639, 19524, 152192, 3099, 120]
    assert sum(combined.values()) == 699482
    for marker, name, total, note in [
        ('BY-GRO', 'Grodno', 394294, 'Ten districts of Białystok–Grodno grouped by their seats, including Lida.'),
        ('PL-BIA', 'Białystok', 305188, 'Four districts of Białystok–Grodno. These are Białystok city and rural, Sokółka and Bielsk.'),
        ('LT-VIL', 'Vilnius', 203916, 'Both Wilno rows from Wilno–Suwałki combined. The source labels for city and rural appear reversed.'),
    ]:
        add(marker, 1916, 'N', name + ' districts · Ober Ost', 'Wartime ethnic classification',
            total, 'V. Volkava · German occupation census',
            'https://rcin.org.pl/Content/141168/WA303_175936_III3419_Volkava.pdf#page=171',
            'Table 3, both pages. Lithuanian State Historical Archives, f. 641, op. 1, d. 967a, ff. 1v–3.',
            note + ' Wartime displacement and the authorities’ classification affect comparisons. '
            'Other follows the author’s tabulation.', parts[marker])
