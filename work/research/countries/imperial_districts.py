"""City returns from 1913 and district returns under German occupation in 1916."""

from collections import Counter, defaultdict
import csv
from pathlib import Path


def add_returns(add):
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
