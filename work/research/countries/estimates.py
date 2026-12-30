"""Published demographic estimates. Keep the printed units apart from census headcounts."""
import csv
from dataclasses import dataclass
from math import fsum

from . import group_id


@dataclass(frozen=True)
class Estimate:
    series: str
    year: int
    source_location: str
    total: int | float
    groups: dict[str, int | float]
    note: str = ''
    unit: str = 'thousands of people'
    published_percent: dict[str, float] | None = None
    source: tuple[str, str, str] | None = None
    scope: str = ''
    basis: str = 'N'
    question: str = ''
    marker_code: str = ''

    @property
    def reference(self):
        return self.source or SOURCES[self.year]

    @property
    def marker(self):
        return self.marker_code or self.series + '-EST'

    @property
    def shares(self):
        # A one-group estimate cannot supply a breakdown of the remainder.
        assert all(n > 0 for n in self.groups.values()) and self.total > 0
        if self.unit == 'percent':
            # total is the population. Never turn rounded shares into group headcounts.
            assert len(self.groups) > 1 and fsum(self.groups.values()) == 100
            return dict(sorted(self.groups.items(), key=lambda pair: -pair[1]))
        assert self.unit in ('people', 'thousands of people')
        if (self.series, self.year) == ('TR', 1980):
            # Nezan prints 23.8%. His figures give 23.87%, consistent only
            # with truncation to one decimal. Keep the discrepancy visible.
            assert set(self.groups) == {'Kurdish'}
            assert self.published_percent == {'Kurdish': (1000 * self.groups['Kurdish'] // self.total) / 10}
            return self.published_percent
        if self.series == 'BG':
            assert self.year == 1989 and set(self.groups) == {'Turkish'} and self.published_percent
        else:
            assert len(self.groups) > 1 and fsum(self.groups.values()) == self.total, (self.series, self.year)
        if self.published_percent:
            assert self.published_percent == {
                k: round(100 * n / self.total, 1) for k, n in self.groups.items()}
            return self.published_percent
        items = sorted(self.groups.items(), key=lambda pair: -pair[1])
        # A thousand people in the French or Polish table would round to
        # zero at two decimals. Preserve those small positive categories.
        return {k: round(100 * count / self.total, 3 if count * 10000 < self.total else 2)
                for k, count in items}


# The reference date belongs to the table. Book publication years, citizenship
# columns and totals for broader linguistic families never supply another date.
SOURCES = {
    1897: ('August Kral · reproduced by T. Tomoski (1969)',
           'https://www.zirm.mk/wp-content/uploads/2021/10/IST-1969.1.06-Tomoski-T.-Naselenieto-vo-Bitolskiot-'
           'sandzak-vo-1897-godina-spored-statistickiot-pregled-na-avstriskiot-vicekonzulat-A.-Kral.pdf#page=6',
           'Bevölkerungs-Ausweis des Wilajetes Monastir, end of 1897'),
    1900: ('Vasil Kanchov · Bulgarian Literary Society',
           'https://macedonia.kroraina.com/vk/vk_2_36.htm',
           'Македония. Етнография и статистика (1900)'),
    1959: ('S. I. Bruk, ed. · Soviet Academy of Sciences (1962)',
           'https://ru.djvu.online/file/RES00UgnsCZ1p', 'Численность и расселение народов мира'),
    1961: ('S. I. Bruk and V. S. Apenchenko, eds. · Soviet Academy of Sciences (1964)',
           'https://djvu.online/file/a5e1vD6jVefm4', 'Атлас народов мира · Этнический состав населения стран мира'),
    1978: ('S. I. Bruk · Nauka (1981)', 'https://books.google.com/books?id=CAAuAAAAMAAJ',
           'Население мира · Этнодемографический справочник'),
    1980: ('Kendal Nezan · Studia Kurdica (1990)',
           'https://bnk.institutkurde.org/images/pdf/74FXNJ321G.pdf#page=71',
           'Kürt kültürünün Türkiye’de ikinci hayatî sınavı'),
    1988: ('Republic of Cyprus · cited by the Federal Research Division, Library of Congress',
           'https://tile.loc.gov/storage-services/master/frd/frdcstdy/cy/'
           'cypruscountrystu00sols/cypruscountrystu00sols.pdf#page=96',
           'Eric Solsten, ed., Cyprus: A Country Study'),
    1989: ('Bulgarian Ministry of the Interior and local authorities · reproduced in Геополитика',
           'https://www.geopolitica.eu/spisanie-geopolitika/74-2004/broi1-2004/'
           '1697-kursyt-kym-asimilaciq-krahut-na-demografskite-reformi-v-sicualisticheska-bylgariq',
           'Geopolitika, issue 1 (2004)'),
    1991: ('Statistical Office of the Republic of Serbia',
           'https://publikacije.stat.gov.rs/G1997/Pdf/G19972002.pdf#page=29',
           'Municipalities in the Republic of Serbia (1997)'),
    2000: ('U.S. Committee for Refugees',
           'https://www.refworld.org/reference/annualreport/uscri/2001/92740',
           'World Refugee Survey 2001, Yugoslavia'),
}

SOURCES[1930] = SOURCES[1955] = SOURCES[1959]

# Table 3–2 uses these columns for the republic and each component.
# The same provincial row is removed from the partial census in extract.py.
SERBIA_1991_COLUMNS = ('Serbian', 'Montenegrin', 'Yugoslav', 'Albanian', 'Hungarian',
                       'Muslim (nationality)', 'Roma', 'Romanian', 'Slovak', 'Croatian', 'Other')
KOSOVO_1991 = Estimate(
    'XK', 1991, 'table 3–2, pp. 29–30, Kosovo province row and estimate footnotes', 1956196,
    dict(zip(SERBIA_1991_COLUMNS, (194190, 20365, 3457, 1596072, 142, 66189,
                                  45745, 15, 26, 8062, 21933), strict=True)),
    'A census boycott led the statistical office to estimate the provincial distribution. '
    'The total of 1,956,196 is excluded in full from Serbia’s partial 1991 return. '
    'Muslim was a nationality category. Other includes smaller groups, regional affiliation, '
    'undeclared and unknown responses. The figures cannot establish local populations.',
    unit='people')


# These are reconstructions for the territory of the country. The map uses
# the last year of the printed interval, once, for a composite estimate.
SLOVENIA = ('Živko Šifrer · reproduced by Milivoja Šircelj, Statistical Office of Slovenia',
            'https://www.stat.si/doc/pub/sestava_preb_slo.pdf#page=116',
            'Verska, jezikovna in narodna sestava prebivalstva Slovenije')
MACEDONIA = ('A. Stojmilov and B. Apostolovska-Toševska · Ss. Cyril and Methodius University, Skopje',
             'https://ukim.edu.mk/wp-content/uploads/2025/06/socioekonomska_geografija_na_republika_makedonija.pdf#page=65',
             'Социоекономска географија на Република Македонија (2016)')
NAULKO = ('Vsevolod Naulko · National Academy of Sciences of Ukraine',
          'https://nte.etnolog.org.ua/uploads/2003/5-6/publications/22.pdf#page=5',
          'Етнодемографічний розвиток людства і Україна')
UKRAINE_COLUMNS = ('Ukrainian', 'Russian', 'Jewish', 'Polish', 'German', 'Moldovan and Romanian',
                   'Greek', 'Bulgarian', 'Belarusian', 'Czech and Slovak', 'Hungarian', 'Tatar',
                   'Crimean Tatar', 'Armenian', 'Gagauz', 'Other')


def national_estimates():
    # Table 49 publishes a population and rounded shares, no group counts.
    columns = ('Slovene', 'German', 'Hungarian', 'Italian', 'Other')
    for year, total, values in [
        (1880, 1172918, (89.1, 7, 1.1, 2, 0.8)),
        (1890, 1223439, (88.9, 7.2, 1.2, 2.2, 0.5)),
        (1900, 1254708, (88.7, 7.3, 1.4, 2.3, 0.3)),
        (1910, 1291913, (87.6, 8.1, 1.6, 2.4, 0.3)),
    ]:
        yield Estimate('SI', year, f'table 49, p. 116, {year} row', total, dict(zip(columns, values, strict=True)),
                       f'Šifrer reconstructed the ethnic composition of {total:,} people within present borders '
                       'from languages of everyday use. These are rounded shares. The census did not ask '
                       'people to identify their ethnicity. The separate Carniola table covers a smaller area.',
                       unit='percent', source=SLOVENIA, scope=f'Slovenia · present borders, {year}')

    columns = ('Macedonian', 'Albanian', 'Turkish', 'Roma', 'Vlach', 'Other')
    for year, total, values, note in [
        (1900, 909000, (534000, 88000, 175000, 20000, 30000, 62000),
         'The printed whole percentages differ from the counts. Bitola city has its own separate estimate.'),
        (1921, 797841, (540000, 111000, 119000, 7800, 9000, 11041),
         'The seven districts in the language table use different borders and include Preševo.'),
    ]:
        yield Estimate('MK', year, f'national composition table, p. 63, {year} row', total,
                       dict(zip(columns, values, strict=True)),
                       f'The authors reconstruct national groups for the territory of North Macedonia. '
                       f'Shares use their figures for {total:,} people. {note}',
                       unit='people', source=MACEDONIA, scope=f'North Macedonia · present borders, {year}',
                       marker_code='MK-NATIONAL-EST')

    for date, total, values, note in [
        ('1897–1900', 29397.4, (21100, 2401, 2615.3, 1255.9, 616.9, 419.4, 100.2, 188.3, 122.1,
                                34.4, 108.3, 51.1, 195.1, 15.5, 22.1, 151.8),
         'The 1897 Russian and 1900 Austro-Hungarian censuses used language classifications.'),
        ('1921–1926', 38569, (28625.6, 3164.8, 2491.9, 2193.8, 624.9, 454.4, 120.7, 223.1, 85.7,
                              84.2, 123.3, 22.3, 179.1, 21.1, 22.1, 132),
         'The table combines Polish and Soviet returns. The footnote also cites Romania’s 1930 census. '
         'The separate 1926 Ukrainian SSR census covers a smaller territory.'),
    ]:
        yield Estimate('UA', int(date[-4:]), f'national composition table, PDF p. 5, {date} column and footnote',
                       total, dict(zip(UKRAINE_COLUMNS, values, strict=True)),
                       f'Naulko’s reconstruction combines several censuses within modern borders. {note} '
                       'Shares use rounded thousands. The map places the combined estimate once, '
                       'at the end of the printed interval.',
                       source=NAULKO, scope=f'Ukraine · present borders, {date}')
    yield Estimate('UA', 1914, 'chapter III, p. 55, opening paragraph', 37000000,
                   {'Ukrainian': 73, 'Russian speakers': 8.1, 'Jewish': 8.8, 'Polish': 5.4,
                    'Remaining population': 4.7},
                   'About 37 million residents on the eve of World War I. The author explains that the '
                   'statistics classified Russian speakers as Russian, including some Ukrainians. '
                   'The 4.7% remainder is the difference from the four published shares.',
                   unit='percent', scope='Ukraine · present borders, eve of World War I',
                   source=('Piotr Eberhardt · Polish Academy of Sciences',
                           'https://rcin.org.pl/Content/31433/PDF/WA51_44605_r2006-vol13_Geopolitical-Studies.pdf#page=57',
                           'Geopolitical Studies 13 (2006)'))
    yield Estimate('UA', 1941, 'pp. 86–87, Estimated National Composition of Ukraine, June 1941', 41149316,
                   {'Ukrainian': 30187139, 'Russian': 5118975, 'Jewish': 2419580, 'Polish': 1789995,
                    'Romanian': 477332, 'German': 473217, 'Greek': 119333, 'Bulgarian': 230436,
                    'Belarusian': 90528, 'Other': 242781},
                   'The study estimated 41,149,316 people in the Ukrainian SSR before the German invasion. '
                   'It held reconstructed group shares constant and assumed average Soviet population growth. '
                   'The republic then excluded Crimea and Transcarpathia.',
                   unit='people', scope='Ukrainian SSR · June 1941 borders',
                   source=('University of Chicago · Human Relations Area Files',
                           'https://diasporiana.org.ua/wp-content/uploads/books/30275/file.pdf#page=101',
                           'Aspects of Contemporary Ukraine'))

    # Hecke's provisional West Hungary includes land outside Burgenland.
    # Take only his Alpine subtotal and both Carinthian plebiscite areas.
    german = 5711970 + 50562 + 22579
    other = 156836 + 5795 + 49100
    foreign = 353899 + 2253 + 459
    assert german == 5785111 and german + other + foreign == 6353453  # Table 3
    assert 217072 + 26225 + 43633 + 4870 == 291800  # Burgenland, table 35
    yield Estimate('AT', 1910, 'tables 2–3, pp. 51–52, Austria excluding West Hungary. '
                   'Burgenland from Kocsis and Kocsis-Hodosi, Ethnic Geography, table 35, p. 198 '
                   '(https://www.hungarian-geography.hu/konyvtar/kiadv/Ethnic_geography.pdf#page=201)',
                   6645253, {'German': german + 217072, 'Other languages': other + 291800 - 217072,
                             'Foreign nationals without language data': foreign},
                   'Approximation for the later republic. Hecke’s Alpine provinces and both Carinthian '
                   'voting areas report everyday language for citizens. Foreigners remain unclassified. '
                   'The 291,800 people in present Burgenland come from a separate mother tongue table, '
                   'replacing the broader West Hungary row. Small boundary differences remain.',
                   unit='people', basis='U', scope='Austria · approximate republic borders, 1910',
                   question='Everyday language and Burgenland mother tongue',
                   source=('Wilhelm Hecke · Károly Kocsis and Eszter Kocsis-Hodosi',
                           'https://www.zobodat.at/pdf/Mitt-Oesterr-Geograph-Ges_63_0049-0053.pdf#page=3',
                           'Das neue Staatsgebiet Österreichs (1920)'))

    for year, total, values, measure in [
        (1934, 6760, {'German': 6585, 'Czech': 48, 'Slovak': 3.6, 'Slovene': 31.4,
                      'Croatian and Serbian': 42, 'Romani': 7, 'Hungarian': 18, 'Other and unknown': 25},
         'Language affiliation'),
        (1951, 6934, {'German': 6843, 'Czech': 4.9, 'Slovak': 0.7, 'Slovene': 24,
                      'Croatian and Serbian': 34, 'Hungarian': 11, 'Other and unknown': 16.4},
         'Language of everyday use'),
    ]:
        yield Estimate('AT', year, f'table 32, p. 122, {year} language column, notes 1–3', total, values,
                       f'{measure} in the census, rounded to thousands. German includes German-speaking '
                       'Austrians, Germans and German Swiss. The table combines Croatian and Serbian. '
                       'Note 2 warns of undercounts for these languages and Slovene.',
                       basis='L' if year == 1934 else 'U', source=SOURCES[1959],
                       scope=f'Austria · {year} census, rounded figures')
    yield Estimate('AT', 1959, 'table 32, p. 122, 1959 column, notes 5–6', 7049,
                   {'Austrian': 6530, 'German': 300, 'German Swiss': 2, 'Dutch': 1, 'Jewish': 10,
                    'English': 1, 'American': 1, 'Russian': 1, 'Ukrainian': 2, 'Polish': 3, 'Czech': 10,
                    'Slovak': 2, 'Slovene': 80, 'Croatian': 50, 'Serbian': 3, 'Bulgarian': 1, 'Italian': 10,
                    'French': 1, 'Romanian': 2, 'Roma': 2, 'Hungarian': 30, 'Other and unknown': 7},
                   'The German estimate includes resettled people. The compilers used religious statistics '
                   'for the Jewish estimate.')


ESTIMATES = (
    *national_estimates(),
    # Only the city row in each source. Do not mix the district returns,
    # house counts or C. S. Blunt’s alternative 1897 estimate into it.
    Estimate('MK', 1897, 'appendix 3, p. 50, Bitolja, columns 3–14', 34260, {
        'Ottoman Turks': 7500, 'Gheg Albanians': 7990, 'Exarchist Slavs': 5500,
        'Patriarchist Slavs': 2500, 'Vlachs': 6500, 'Jewish': 4270},
        'Kral combined official and private sources for his end-of-1897 estimate. The city row '
        'covers 34,260 people. The separate 5,389 counts houses. Church affiliation distinguishes '
        'two Slavic categories. The author warned of competing estimates and possible bias.',
        unit='people'),
    Estimate('MK', 1900, 'part II, section 36, Bitola district, row 1, Bitola (Monastir)', 37000, {
        'Christian Bulgarians': 10000, 'Turkish': 10500, 'Muslim Albanians': 1500,
        'Vlachs': 7000, 'Jewish': 5500, 'Roma': 2000, 'Other': 500},
        'The estimate for Bitola city covers 37,000 people. The date identifies Kanchov’s 1900 '
        'tabulation. His categories combine religion and attributed nationality. They do not '
        'measure self-identification. A change from Kral’s classification cannot establish '
        'a population trend.', unit='people'),
    # Köznevelés figures as reprinted in the 1955 column of table 26.
    Estimate('HU', 1955, 'table 26, p. 117, 1955 column and note 4', 9749, {
        'Hungarian': 9329, 'Slovak': 60, 'Croatian and Serbian': 45, 'German': 220,
        'Romanian': 15, 'Roma': 50, 'Other and unknown': 30},
        'The editors cite the Hungarian Ministry of Education via J. S. Siegel (1958). '
        'The two groups in the brace share one figure.'),
    # Table 37's 1921 column is citizenship. The two later columns
    # cover different borders and use different classifications.
    Estimate('IT', 1930, 'table 37, p. 126, 1930 column and notes 3–5', 41177, {
        'Italian': 39888, 'Rhaeto-Romance': 17, 'French and French Swiss': 100, 'Catalan': 14,
        'German, German Swiss and Austrian': 303, 'Slovene': 381, 'Croatian': 192,
        'Albanian': 101, 'Greek': 35, 'Hungarian': 7, 'Other and unknown': 139},
        'Bruk reproduces a language estimate for the Kingdom of Italy, citing Dudley Kirk. '
        'Italian includes Friulians. Braces combine the French and German categories with '
        'related groups. The figures in thousands total 41,177,000. The kingdom included '
        'territories along the Adriatic now outside Italy.'),
    # 1959
    Estimate('IT', 1959, 'table 37, p. 126, 1959 column and notes 6–8', 49052, {
        'Italian': 48060, 'Italian Swiss': 5, 'Rhaeto-Romance': 350, 'French': 80,
        'French Swiss': 5, 'Spanish': 3, 'Catalan': 15, 'German': 10, 'German Swiss': 3,
        'Austrian': 200, 'Jewish': 35, 'English': 5, 'American': 5, 'Russian': 1,
        'Polish': 3, 'Czech': 3, 'Slovak': 2, 'Slovene': 100, 'Croatian': 20, 'Serbian': 5,
        'Albanian': 80, 'Greek': 30, 'Hungarian': 5, 'Turkish': 1, 'Other and unknown': 26},
        'The Austrian category includes South Tyroleans. The Jewish estimate uses religion. '
        'The national estimate uses postwar borders.'),
    Estimate('PL', 1959, 'table 24, p. 116', 29257, {
        'Polish': 28830, 'Russian': 20, 'Ukrainian': 150, 'Belarusian': 100, 'Czech': 5, 'Slovak': 20,
        'German': 50, 'Jewish': 40, 'Lithuanian': 5, 'Roma': 30, 'Tatar': 1, 'Other and unknown': 6},
        'The authors included Masurians and Kashubians in the Polish figure.'),
    Estimate('HU', 1959, 'table 26, p. 117, 1959 column and note 5', 9953, {
        'Hungarian': 9470, 'Ukrainian': 3, 'Czech': 1, 'Slovak': 60, 'Slovene': 5, 'Croatian': 20,
        'Serbian': 20, 'German': 200, 'Jewish': 100, 'Romanian': 15, 'Roma': 50, 'Other and unknown': 9},
        'The authors estimated the Jewish category allowing for emigration. '
        'The 1955 column grouped Croats and Serbs together and used different categories.'),
    Estimate('MC', 1959, 'table 40, p. 127', 23, {
        'Italian': 7, 'French': 12, 'Other and unknown': 4},
        'The authors did not list a separate Monégasque figure.'),
    Estimate('MT', 1959, 'table 41, p. 127', 325, {
        'Maltese': 310, 'English': 8, 'Italian': 5, 'Other and unknown': 2},
        'The source covers Malta and Gozo. The adjacent 1948 column concerns birthplace.'),
    Estimate('FR', 1959, 'table 46, pp. 130–131', 45097, {
        'French': 38950, 'Italian': 900, 'Italian Swiss': 5, 'Corsican': 260, 'French Swiss': 40,
        'Walloon': 50, 'Spanish': 400, 'Catalan': 200, 'Portuguese': 30, 'Romanian': 10, 'Argentinian': 1,
        'German': 200, 'German Swiss': 30, 'Austrian': 5, 'Luxembourgish': 10,
        'Alsatian and Lorrainer': 1200, 'Dutch': 10, 'Flemish': 300, 'Jewish': 300, 'Swedish': 2,
        'Norwegian': 1, 'Danish': 1, 'English': 15, 'American': 40, 'Irish': 5, 'Breton': 1100,
        'Russian': 50, 'Ukrainian': 5, 'Polish': 350, 'Czech': 15, 'Slovak': 2, 'Croatian': 2,
        'Serbian': 15, 'Bulgarian': 2, 'Lithuanian': 1, 'Latvian': 2, 'Albanian': 1, 'Greek': 15,
        'Persian': 2, 'Roma': 1, 'Armenian': 30, 'Basque': 130, 'Saudi Arab': 1, 'Syrian Arab': 3,
        'Lebanese Arab': 4, 'Egyptian Arab': 1, 'Algerian Arab': 300, 'Moroccan Arab': 15, 'Tunisian Arab': 3,
        'Hungarian': 15, 'Finnish': 5, 'Turkish': 10, 'Chinese': 2, 'Vietnamese': 10, 'Maltese': 5,
        'Other and unknown': 35},
        'Metropolitan France. The authors drew on earlier language, migration and religious data.'),
    Estimate('BE', 1959, 'table 47, p. 132', 9104, {
        'Flemish': 4800, 'German': 85, 'German Swiss': 4, 'Austrian': 2, 'Luxembourgish': 9,
        'Dutch': 55, 'Jewish': 40, 'Swedish': 1, 'English': 8, 'American': 2, 'Walloon': 3770,
        'French': 60, 'French Swiss': 1, 'Italian': 180, 'Spanish': 5, 'Portuguese': 1, 'Romanian': 2,
        'Russian': 2, 'Ukrainian': 4, 'Polish': 45, 'Czech': 3, 'Slovak': 1, 'Croatian': 2, 'Serbian': 2,
        'Lithuanian': 2, 'Latvian': 2, 'Greek': 2, 'Hungarian': 5, 'Turkish': 1, 'Other and unknown': 8},
        'The authors drew on earlier migration and religious data. The 1947 census asked about language.'),
    Estimate('LU', 1959, 'table 49, p. 133', 324, {
        'Luxembourgish': 295, 'German': 8, 'Flemish': 2, 'Italian': 8, 'French': 4, 'Walloon': 3,
        'Polish': 1, 'Other and unknown': 3}),
    Estimate('IS', 1959, 'table 52, p. 136', 172, {
        'Icelandic': 167, 'Danish': 2, 'American': 1, 'Other and unknown': 2},
        'The authors explicitly note the lack of national composition statistics. '
        'These figures are their own approximation.'),
    Estimate('CY', 1959, 'table 97, p. 206, 1959 column and note 6', 558, {
        'Greek': 440, 'Armenian': 5, 'Turkish': 98, 'Arab': 1.4, 'English': 10,
        'Jewish': 0.2, 'Other and unknown': 3.4},
        'The authors inferred the English figure from the 1958 residual. The table covers the whole island.'),
    # 1961
    Estimate('IT', 1961, 'Italy, maps 36–37', 49455, {
        'Italian': 48500, 'Friulian and Ladin': 350, 'French': 80, 'Catalan': 15,
        'Austrian': 210, 'German': 15, 'Slovene': 80, 'Croatian': 20,
        'Albanian': 80, 'Greek': 30, 'Jewish': 30, 'Other and unknown': 45},
        'The authors group Friulians and Ladins together.'),
    Estimate('AT', 1961, 'Austria, map 40', 7067, {
        'Austrian': 6600, 'German': 250, 'Slovene': 80, 'Croatian': 50, 'Czech': 10, 'Italian': 15,
        'Jewish': 10, 'Hungarian': 30, 'Other and unknown': 22}),
    Estimate('IS', 1961, 'Iceland, maps 36–37', 180, {
        'Icelandic': 175, 'Other and unknown': 5}),
    Estimate('MT', 1961, 'Malta and Gozo, maps 36–37', 329, {
        'Maltese': 315, 'English': 7, 'Italian': 5, 'Other and unknown': 2},
        'The source covers Malta and Gozo. The groups describe origin, independent of language skills.'),
    Estimate('MC', 1961, 'Monaco, maps 36–37', 24, {
        'French': 12, 'Italian': 8, 'Other and unknown': 4},
        'The authors did not list a separate Monégasque figure.'),
    Estimate('NO', 1961, 'Norway, maps 36–37', 3611, {
        'Norwegian': 3540, 'Swedish': 20, 'Sámi': 20, 'Finnish including Kvens': 10, 'Other and unknown': 21}),
    Estimate('PL', 1961, 'Poland, maps 36–37', 29965, {
        'Polish': 29540, 'Ukrainian': 150, 'Belarusian': 100, 'Russian': 20, 'Slovak': 20,
        'German': 50, 'Roma': 30, 'Jewish': 30, 'Other and unknown': 25}),
    # 1978
    Estimate('IT', 1978, 'p. 305, Italy', 56697, {
        'Italian': 55400, 'Friulian': 520, 'French': 90, 'Ladin': 15, 'Catalan': 15,
        'Italian Swiss': 13, 'Austrian': 300, 'Jewish': 50, 'German': 20,
        'Luxembourgish': 15, 'Slovene': 100, 'Croatian': 5, 'Albanian': 115,
        'Greek': 25, 'Other and unknown': 14},
        'The table lists Friulians and Ladins separately. Shares use the amounts in thousands '
        'to preserve small groups that the printed percentage column rounds to zero.'),
    Estimate('CY', 1978, 'p. 456, Cyprus', 620, {
        'Greek Cypriot': 492, 'Turkish Cypriot': 115, 'Armenian': 4,
        'Syrian Maronite': 4, 'Italian': 3, 'Other and unknown': 2},
        'The estimate covers the island as a whole after the displacements of 1974–1975.'),
    Estimate('FR', 1978, 'p. 336, France', 53302, {
        'French': 44000, 'Italian': 1200, 'Portuguese': 760, 'Spanish': 550, 'Corsican': 280,
        'Catalan': 250, 'Martinican': 150, 'Guadeloupean': 100, 'Walloon': 60, 'French Swiss': 20,
        'Romanian': 6, 'French Canadian': 6, 'Alsatian': 1400, 'Jewish': 540, 'Flemish': 250,
        'German': 200, 'American': 70, 'English': 20, 'Dutch': 11, 'German Swiss': 11, 'Austrian': 10,
        'Luxembourgish': 5, 'English Canadian': 5, 'Breton': 1100, 'Polish': 300, 'Yugoslav': 70,
        'Russian': 40, 'Czech': 10, 'Armenian': 180, 'Greek': 15, 'Algerian': 872, 'Moroccan': 304,
        'Tunisian': 140, 'Other Arabs': 10, 'Basque': 130, 'Turkish': 45, 'Soninke': 30, 'Roma': 20,
        'Hungarian': 11, 'Toucouleur': 10, 'Vietnamese': 7, 'Bambara': 5, 'Other and unknown': 99},
        'Metropolitan France. The author classified Alsatians and Bretons separately.'),
    Estimate('DE', 1978, 'p. 330, Federal Republic of Germany', 59400, {
        'German': 55600, 'Austrian': 170, 'Dutch': 140, 'Danish': 80, 'American': 71, 'English': 54,
        'Jewish': 27, 'German Swiss': 27, 'Flemish': 15, 'Swedish': 9, 'English Canadian': 8,
        'English Australian': 6, 'Frisian': 6, 'Norwegian': 5, 'Luxembourgish': 5, 'Italian': 565,
        'Spanish': 200, 'Portuguese': 110, 'French': 59, 'Romanian': 10, 'Brazilian': 5, 'Chilean': 5,
        'Yugoslav': 600, 'Polish': 45, 'Czech': 27, 'Moroccan': 25, 'Tunisian': 17, 'Jordanian': 14,
        'Egyptian': 7, 'Syrian': 6, 'Algerian': 5, 'Turkish': 1000, 'Greek': 320, 'Persian': 19,
        'Hungarian': 18, 'Korean': 15, 'Indian': 12, 'Japanese': 11, 'Finnish': 9, 'Indonesian': 9,
        'Pakistani': 5, 'Filipino': 5, 'Other and unknown': 54},
        'West Germany only. The book treats West Berlin and East Germany separately.'),
    Estimate('GR', 1978, 'p. 290, Greece', 9360, {
        'Greek': 8940, 'Sarakatsani': 10, 'Macedonian': 150, 'Bulgarian': 20, 'Turkish': 80,
        'Aromanian': 60, 'Albanian': 60, 'Armenian': 10, 'Roma': 10, 'Jewish': 5,
        'Other and unknown': 15},
        'The author distinguished Sarakatsani from the other Greeks. Several classifications are contested.'),
    Estimate('MT', 1978, 'pp. 311–312, Malta', 336, {
        'Maltese': 325, 'English': 5, 'Italian': 3, 'Remaining population': 3},
        'The last 3 thousand are the difference between the total and the three estimates in the text.'),
    Estimate('NL', 1978, 'p. 315, Netherlands', 13936, {
        'Dutch': 11350, 'Flemish': 1650, 'Frisian': 400, 'German': 150, 'Surinamese Creole': 50,
        'Jewish': 15, 'English': 14, 'American': 9, 'Spanish': 32, 'Italian': 20, 'Portuguese': 7,
        'French': 5, 'Surinamese Indian': 60, 'Turkish': 55, 'Moroccan': 30, 'South Moluccan': 25,
        'Yugoslav': 12, 'Javanese': 10, 'Greek': 5, 'Other and unknown': 37},
        'The author assigned much of North Brabant and Limburg to a separate Flemish category.'),
    Estimate('PT', 1978, 'p. 323, Portugal', 9800, {
        'Portuguese': 9775, 'Spanish': 15, 'Brazilian': 10},
        'The country total includes the islands.'),
    Estimate('TR', 1978, 'p. 526, Türkiye', 43210, {
        'Turkish': 37500, 'Turkmen': 100, 'Karapapak': 50, 'Tatar': 10, 'Gagauz': 10,
        'Kurdish': 4100, 'Arab': 680, 'Assyrian': 50, 'Circassian': 150, 'Abaza': 10,
        'Georgian': 90, 'Laz': 30, 'Bulgarian': 35, 'Bosnian': 30, 'Serbian': 5, 'Greek': 120,
        'Armenian': 100, 'Roma': 30, 'Jewish': 30, 'Albanian': 15, 'Spanish': 12, 'French': 6,
        'Other and unknown': 47}, 'The national estimate includes both Europe and Asia.'),
    Estimate('TR', 1980, 'pp. 68–69, note 6, calculation for 1980', 44736957,
             {'Kurdish': 10680000},
             'Nezan estimated the Kurdish share using regional populations and assumptions about migration. '
             'He reported 23.8% for 1980. His figures of 10,680,000 out of 44,736,957 imply 23.87%. '
             'The map preserves his printed share. Other estimates differ substantially. '
             'The census supplied no published ethnic breakdown.',
             unit='people', published_percent={'Kurdish': 23.8}),
    Estimate('CY', 1988, 'p. 58, Population', 687500, {
        'Greek Cypriot': 550400, 'Turkish Cypriot': 128200, 'Other groups': 8900},
        'The original estimate for all 687,500 island residents includes 6,300 Armenians and Maronites '
        'in the Greek Cypriot figure. After the 1992 census, the statistical service revised its estimates '
        'to account for emigration. The revised 1988 total of 666,900 has a different breakdown. '
        'The shares here use the original figures throughout.',
        unit='people', published_percent={'Greek Cypriot': 80.1, 'Turkish Cypriot': 18.6, 'Other groups': 1.3}),
    Estimate('BG', 1989, 'Table 1, 1 January 1989 column, Turkish row', 8949618,
             {'Turkish': 847584},
             'The authorities classified 847,584 of 8,949,618 residents as Turkish before the 1989 exodus. '
             'Only this published share is shown. The table mixes religious and ethnic categories. '
             'The 1985 census did not ask about ethnicity.',
             unit='people', published_percent={'Turkish': 9.5}),
    KOSOVO_1991,
    Estimate('YU', 2000, 'opening figures for internal displacement at the end of 2000', 196300 + 32200,
             {'Serbian': 176500, 'Roma': 28500, 'Muslim Slavs': 8600, 'Albanian': 1600, 'Unknown': 13300},
             'The survey estimates 196,300 internally displaced people in Serbia and 32,200 in Montenegro '
             'at the end of 2000. Shares use the rounded figures for these 228,500 people only. The '
             '250,000 displaced within Kosovo are separate. The source uses the term “Muslim Slavs”. '
             'The percentages cannot describe all residents or the earlier refugee register.',
             unit='people'),
)


def attach_estimates(data, roster, points, catalogue):
    for row in ESTIMATES:
        code = row.marker
        # A local estimate has its own marker coordinates in the roster.
        place = roster.get(code, roster[row.series])
        title = 'West Germany' if row.series == 'DE' else place['name']
        publisher, url, book = row.reference
        location = f'{book}, {row.source_location}.'
        basis = row.basis
        if row.scope:
            kind = 'Demographic estimate'
            question = row.question or {'N': 'Estimated ethnic composition', 'L': 'Language affiliation',
                                        'U': 'Language of everyday use'}[basis]
            scope, note = row.scope, row.note
        elif code in roster:
            kind = 'Local demographic estimate'
            question = 'Estimated groups · city only'
            scope = f'{title} · {row.year} estimate'
            note = row.note
        elif (row.series, row.year) == ('IT', 1930):
            kind = 'Demographic estimate'
            basis = 'U'
            question, scope = 'Estimated language groups', 'Kingdom of Italy · 1930 estimate'
            note = row.note
        elif (row.series, row.year) == ('YU', 2000):
            title = 'Internally displaced people · FR Yugoslavia'
            kind = 'Displacement estimate'
            question = 'Estimated ethnic shares among displaced people'
            scope = 'Serbia and Montenegro · end of 2000'
            note = row.note
        elif row.series == 'BG':
            kind = 'Administrative estimate'
            question, scope = 'Share classified as Turkish', 'Bulgaria · 1 January 1989'
            note = row.note
        elif (row.series, row.year) == ('TR', 1980):
            kind = 'Demographic estimate'
            question, scope = 'Kurdish share in Nezan’s estimate', 'Türkiye · 1980 estimate'
            note = row.note
        elif (row.series, row.year) == ('CY', 1988):
            kind = 'Demographic estimate'
            question, scope = 'Estimated community shares', 'Cyprus · whole island, 1988 estimate'
            note = row.note
        else:
            kind = 'Demographic estimate'
            question = 'Estimated ethnic composition'
            scope = f'{title} · {row.year} estimate'
            note = row.note if row.unit == 'people' else (
                    f'The estimate covers {row.total * 1000:,} people. The shares use the published '
                    'figures in thousands, rounded before conversion. These categories reflect the authors’ '
                    'judgment. They do not measure self-identification or language use. ' + row.note).strip()
        source = f'CR{code}{row.year}'
        assert code not in data['countrySurveys'] and source not in data['ext']
        data['ext'][source] = [publisher, title, kind, url, 'census-rate', note, location]
        point = points.setdefault(code, [title, float(place['longitude']), float(place['latitude']), []])
        values = row.shares
        groups = [(group_id(k, data['extraLabels']), v) for k, v in values.items()]
        assert len(dict(groups)) == len(groups) and all(0 < share <= 100 for _, share in groups)
        point[3].append([row.year, basis, source, None, [n for pair in groups for n in pair], None, question, scope])
        # Preserve one entry per rate marker in the public inventory. The
        # separate breakdown and the map's own export include all the groups.
        answer, share = next(iter(values.items()))
        catalogue.append((code, row.year, title, question, answer, share, publisher, url, location, note))


def publish_estimates(root, atlas):
    with (root / 'country-estimates.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['series', 'year', 'group', 'estimated', 'total', 'unit', 'share_percent',
                         'scope', 'source_url', 'source_location', 'limits', 'map'])
        for row in ESTIMATES:
            _, url, book = row.reference
            partial = len(row.groups) == 1
            for label, share in row.shares.items():
                value = '' if row.unit == 'percent' else row.groups[label]
                writer.writerow([row.series, row.year, label, value, row.total,
                                 row.unit, share,
                                 'one category' if partial else 'full estimate', url,
                                 f'{book}, {row.source_location}.', row.note,
                                 f'{atlas}/#rate-{row.marker}-{row.year}'])
