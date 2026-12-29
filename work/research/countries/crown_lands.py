"""Reconcile district language returns for Austrian Galicia and Bukovina."""
from collections import Counter
import csv
from io import StringIO
from pathlib import Path
import re


# Names follow the tables. The groups use the location of each seat today.
# Dobromil/Bircza had its seat at Dobromil by the 1880 census.
POLAND = set('''Bochnia Brzesko Brzozów Chrzanów Cieszanów Dąbrowa Gorlice Grybów Jasło Krosno
Łańcut Limanowa Lisko Mielec Myślenice Neumarkt Nisko Pilzno Przemyśl Ropczyce Rzeszów Sanok
Saybusch Tarnobrzeg Tarnów Wadowice Wieliczka'''.split())
ROMANIA = {'Kimpolung', 'Radautz', 'Sereth', 'Suczawa'}
# Exclusive assignment. Every other seat in these two lands is in Ukraine.
SEATS = {
    ('GA', 1880): (76, POLAND | {'Stadt Krakau', 'Krakau Landbezirk', 'Biala', 'Jaroslau', 'Kolbuszówa', 'Neu-Sandec'}),
    ('GA', 1900): (80, POLAND | {'Stadt Krakau', 'Krakau Landbezirk', 'Biała', 'Jarosław', 'Kolbuszowa',
                                'Neusandez', 'Podgórze', 'Przeworsk', 'Strzyżów'}),
    ('GA', 1910): (17, {'Przemyśl', 'Sanok', 'Kraków', 'Jasło', 'Nowy Sącz', 'Rzeszów', 'Tarnów', 'Wadowice'}),
    ('BU', 1880): (9, ROMANIA),
    ('BU', 1900): (10, ROMANIA | {'Gurahumora'}),
    ('BU', 1910): (12, {'Gura Humorului', 'Câmpulung', 'Rădăuți', 'Siret', 'Suceava'}),
}
MARKERS = {
    'GA': (('PL-GAL', 'Kraków', 'Poland'), ('UA-GAL', 'Lviv', 'Ukraine')),
    'BU': (('RO-BUK', 'Suceava', 'Romania'), ('UA-BUK', 'Chernivtsi', 'Ukraine')),
}

# Statystyka Polski, table 34. Court district, citizens, Polish, Ruthenian, German, other.
GALICIA_1910 = """Lwów|897608|461161|420863|14551|1033
Brzeżany|418279|145442|271353|1463|21
Czortków|384549|141974|240731|1596|248
Kołomyja|437748|106260|325410|5718|360
Przemyśl|521406|252717|260817|6248|1624
Sambor|469075|173993|291719|3199|164
Sanok|321294|175136|144969|1112|77
Stanisławów|668850|207844|451470|8873|663
Stryj|363422|87975|261176|14152|119
Tarnopol|363150|182495|179309|1006|340
Złoczów|471448|178577|285377|6896|598
Kraków|666547|656068|950|6147|3382
Jasło|292898|251415|41199|147|137
Nowy Sącz|343994|316417|26477|1015|85
Rzeszów|549203|542219|5808|978|198
Tarnów|368967|366668|309|1769|221
Wadowice|442039|426139|155|15244|501"""

# Ungureanu, p. 45. District, citizens, German, Romanian, Ruthenian, Polish, Hungarian, other.
BUKOVINA_1910 = """Chernivtsi city|85458|41360|13440|15254|14893|57|454
Chernivtsi rural|103306|12924|29563|57136|3565|0|118
Gura Humorului|61242|13706|42684|1287|2935|607|23
Câmpulung|59364|17967|33091|7553|689|6|58
Kitsman|45107|4049|120|39432|1373|0|133
Rădăuți|90635|23822|54762|8533|845|2502|171
Siret|65347|9956|19199|26819|2274|7050|49
Storozhynets|69147|13819|33469|17845|3997|0|17
Suceava|66408|11723|46529|6327|1636|169|24
Vashkivtsi|42252|5625|242|34670|1700|0|15
Vyzhnytsia|55462|11359|90|42779|1185|0|49
Zastavna|51201|2541|65|47466|1118|0|11"""


def overview(data, land):
    # The same totals occur above the provincial summary. Take only the summary.
    for r in csv.DictReader(StringIO(data.decode('utf-8-sig'))):
        if r['level'] != 'district_total' or not r['note'].startswith('Landesübersicht'):
            continue
        name = r['district'].split(',')[0]
        if name in ('Krakau', 'Lemberg'):
            name = 'Stadt ' + name if 'Stadt mit eigenem Statut' in r['note'] else name + ' Landbezirk'
        groups = {k: int(r['lang_' + k.lower()]) for k in ('German', 'Ruthenian', 'Other')}
        if land == 'GA':
            groups['Polish'] = int(r['lang_polish'])
        else:
            groups['Romanian'] = int(r['lang_romanian'])
            # The footnoted Polish and Hungarian counts are already in Other.
            for label, key in [('Polish', 'poln'), ('Hungarian', 'magy')]:
                values = re.findall(r'(\d+) ' + key, r['note'])
                assert len(values) <= 1
                groups[label] = int(values[0]) if values else 0
                groups['Other'] -= groups[label]
        assert sum(groups.values()) <= int(r['total']) == int(r['male']) + int(r['female'])
        yield name, sum(groups.values()), groups


def printed(table, columns):
    for line in table.splitlines():
        name, total, *values = line.split('|')
        yield name, int(total), dict(zip(columns, map(int, values), strict=True))


def collect(cache, read, add, rows, keys):
    audit = []

    def record(land, year, districts, control, publisher, url, location):
        size, seats = SEATS[land, year]
        name = 'Galicia' if land == 'GA' else 'Bukovina'
        kind = 'court districts' if (land, year) == ('GA', 1910) else 'district and city returns'
        districts = list(districts)
        names = {d for d, _, _ in districts}
        assert len(names) == len(districts) == size and seats < names, (land, year, seats - names)
        counts = [Counter(), Counter()]
        for district, total, groups in districts:
            assert min(groups.values()) >= 0 and sum(groups.values()) == total > 0, (district, year)
            part = 0 if district in seats else 1
            counts[part].update(groups)
            audit.append(dict(year=year, land=name, marker=MARKERS[land][part][0], unit=kind,
                              district=district, denominator=total, **groups))
        assert counts[0] + counts[1] == control, (land, year, counts)
        for (marker, city, country), values, n in zip(MARKERS[land], counts, (len(seats), size-len(seats)), strict=True):
            note = (f'{n} of {size} {kind} in {name} with seats in present-day {country}. '
                    'Whole historical districts can cross modern borders. The circle marks a group of districts. '
                    'The language table covers Austrian citizens present.')
            add(marker, year, 'U', f'{name} ({city} group) · Austria-Hungary', 'Language of everyday use',
                sum(values.values()), publisher, url, location, note, values)

    for land, volume, pages, control, languages in [
        ('GA', 'galicia', '812 and 814', [324336, 5541, 3058400, 2549707, 96, 14, 91, 276, 0],
         dict(German=212327, Polish=3982033, Ruthenian=3080543, Other=9800)),
        ('BU', 'bukovina', '100', [108820, 1738, 18251, 239690, 38, 0, 24, 190005, 9887],
         dict(German=159486, Romanian=229018, Ruthenian=297798, Polish=26857, Hungarian=9516, Other=829)),
    ]:
        districts = [(r[3], r[62], dict(zip(keys, r[63:], strict=True))) for r in rows if r[0] == land]
        record(land, 1880, districts, Counter(dict(zip(keys, control, strict=True))),
               'Tomáš Cvrček, Czoernig Datahub',
               'https://www.czoernig.com/datasets-1/population-composition%3A-cisleithania-1880',
               'Aufenthalt_BH, ' + ('GA rows 269–344' if land == 'GA' else 'BU rows 345–353'))
        filename = volume + '-1900.csv'
        url = 'https://europeanpeoplesatlas.org/data/census/' + filename
        record(land, 1900, overview(read(cache, filename, url), land), languages,
               'Austrian Central Statistical Commission · European Peoples Atlas', url,
               'Gemeindelexikon, Landesübersicht, printed pages ' + pages)

    gal = dict(Polish=4672500, Ruthenian=3208092, German=90114, Other=9771)
    record('GA', 1910, printed(GALICIA_1910, gal), gal, 'Adam Krzyżanowski and Kazimierz Kumaniecki',
           'https://mbc.cyfrowemazowsze.pl/Content/17639/PDF/17639.pdf#page=69',
           'Statystyka Polski (1915), p. 39, tables 33 and 34')
    buk = dict(German=168851, Romanian=273254, Ruthenian=305101, Polish=36210, Hungarian=10391, Other=1122)
    record('BU', 1910, printed(BUKOVINA_1910, buk), buk, 'Constantin Ungureanu',
           'https://muzeulbucovinei.ro/portal-mnb/uploads/2025/12/anuarul-muzeului-national-al-bucovinei-1.pdf#page=45',
           'Anuarul Muzeului Național al Bucovinei, pp. 44–45, language of everyday use')
    with Path(__file__).with_name('austrian-districts.csv').open('w', encoding='utf8', newline='') as file:
        fields = ['year', 'land', 'marker', 'unit', 'district', 'denominator', *keys, 'Other']
        writer = csv.DictWriter(file, fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(audit)
