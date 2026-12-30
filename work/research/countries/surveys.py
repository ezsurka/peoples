"""National language and ethnicity surveys. Run python3 -m research.countries.surveys CACHE
with pdftotext and pyreadstat installed. The atlas build uses the resulting CSV offline.
"""
import csv
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

from . import HERE, group_id

ANDORRA = ('https://www.govern.ad/documents/d/guest/'
           'cu_22_web-indicador_dusos_linguistics_compressed-1-?download=true')
ICELAND = 'https://fel.hi.is/sites/fel.hi.is/files/2020-08/islensk_menningarvog_skyrsla.pdf'
ISSP_1995 = 'https://access.gesis.org/dbk/16319?download_purpose=-99'
GALLUP_1950 = 'https://danmarkshistorien.lex.dk/Gallup_1950_Kan_De_g%C3%B8re_Dem_forst%C3%A5elig_p%C3%A5_engelsk%3F'
TIMSS_1999 = 'https://isc.bc.edu/timss1999i/pdf/T99i_Sci_All.pdf'
# International Science Report, exhibits 2, 4.2, A.5 and A.7. The
# assessment samples are separate from the weighted item percentages.
TIMSS_PUPILS = {
    'LV': (2873, (92, 6, 2), 'grade 8', 'Latvian-speaking schools',
           'Only Latvian-speaking pupils were in scope, covering 61% of the target population.'),
    'LT': (2361, (99, 1, 0), 'start of grade 9', 'Lithuanian-speaking pupils',
           'Only Lithuanian-speaking pupils were in scope, covering 87% of the target population. '
           'They took the assessment at the start of the next school year. Never rounds to 0%.'),
    'MD': (3711, (89, 10, 1), 'grade 8', 'school sample',
           'The study combined pupils tested in Moldavian and Russian. It gives no split by language here.'),
}
TONDER = 'https://tidsskrift.dk/okonomi-og-politik/article/download/172768/213069/389442'
MIECHUCINO = 'https://bibliotekacyfrowa.eu/Content/2612/image001.pdf#page=42'
FRANEKER = 'https://www.mpaginae.nl/At/IMGdb/Enc/EvFF.pdf#page=14'
FRIESLAND = 'https://pure.knaw.nl/ws/files/5400672/Rapportaazje_Taal_yn_Frysl_n_de_folgjende_generaasje.pdf#page=15'
OPINION = 'https://access.gesis.org/dbk/9496'
ECS70 = 'https://access.gesis.org/dbk/9484'
ECS73 = 'https://www.randystevenson.com/wp-content/uploads/2010/06/ZA3521_cod_appendix.pdf'
ECS73_PAGES = {'BE': 246, 'LU': 250, 'IE': 254}
SEESSP = 'https://neuron.mefst.hr/docs/CMJ/issues/2008/49/1/CMJ_49%281%29_RINGDAL_18293460.pdf'
ALBANIA_DHS = 'https://www.dhsprogram.com/pubs/pdf/FR230/FR230.pdf'
KOSOVO_DHS = 'https://kosovo.unfpa.org/sites/default/files/pub-pdf/DHSreportEng-pdf.pdf'
MACEDONIA_MICS = {
    2011: ('https://mics.ipums.org/mics/resources/enum_materials_pdf/report_mk2011a_eng.pdf',
           29, 'HH.3, p. 9', 'April–July 2011'),
    2018: ('https://www.unicef.org/northmacedonia/media/9141/file/MK_MICS_Findings_Report_ENG.pdf',
           47, 'SR.3.1, p. 33', 'November 2018–March 2019'),
}
NSCP = 'https://www.measurebih.com/uimages/2023-NSCP-BiH-Report-508.pdf'
ELRC = 'https://dam-api.bfs.admin.ch/hub/api/dam/assets/34788129/master'
PIRLS = ('https://www.udir.no/contentassets/8528b7f40b9f47b086e781cfc49ae011/'
         '20230515_endelig_pirls_rapport_2021_nettversjon-1.pdf')
SAN_MARINO = 'https://doi.org/10.1449/120423'
LITS = 'https://www.ebrd.com/home/what-we-do/office-of-the-chief-economist/lits/life-in-transition-survey-data.html'
LITS_DATA = 'https://www.ebrd.com/content/dam/ebrd_dxp/assets/zip/office-of-the-chief-economist/lits_iv_dta.zip'
LITS_METHOD = ('https://www.ebrd.com/content/dam/ebrd_dxp/assets/pdfs/office-of-the-chief-economist/'
               'publications/life-in-transition-survey-iv/LITS-IV-Technical-report.pdf#page=59')
TDHS = 'https://www.demogr.mpg.de/publications/files/3075_1212999308_1_full%20text.pdf#page=198'
TDHS_SAMPLES = {
    1993: 'https://www.dhsprogram.com/pubs/pdf/FR57/FR57.pdf#page=29',
    2003: 'https://www.dhsprogram.com/pubs/pdf/FR160/00FrontMatter00.pdf#page=16',
}
TEPAV = ('https://tepav.s3.eu-west-1.amazonaws.com/upload/files/1705669183-7.'
         'Pluralism_Confronts_Radicalization_in_Turkiye_TEPAV_Surveys_on_Religion_and_Radical_Attitudes_'
         'in_a_Muslim_Majority_Country.pdf')
RAZUMKOV = 'https://razumkov.org.ua/'
ZOIS = ('https://www.zois-berlin.de/fileadmin/media/Bilder/3-Publikationen/'
        'ZOiS_Report/2021/ZOiS_Report_3_2021.pdf')
FES = 'https://collections.fes.de/publikationen/download/pdf/'
BELARUS_FES = {
    # Document, chart page, figure, methods page, age range, sample size,
    # Russian, Belarusian, Ukrainian and Polish. English has no native share.
    2023: ('450582', 20, '1.7', 9, '18–65', 1205, [73, 56, 1, 1]),
    2024: ('1665334', 21, '13', 4, '18–64', 800, [71, 63, 2, 2]),
}
UKRAINE = RAZUMKOV + 'en/news/the-identity-of-ukraine-s-citizens-trends-of-change-june-2024'
# Interview counts and fieldwork dates come from the individual surveys.
# The December 2013 column has no confirmed language survey sample yet.
UKRAINE_WAVES = {
    2006: (11216, '20 April–12 May', 'uploads/journal/ukr/NSD79_2006_ukr.pdf#page=3'),
    2015: (10071, '11–23 December', 'uploads/journal/ukr/NSD161-162_2016_ukr.pdf#page=2'),
    2017: (2016, '3–9 March', 'images/Material_Conference/2017_04_12_ident/2017-Identi-3.pdf#page=4'),
    2023: (2020, '23–31 May', 'napriamky/sotsiologichni-doslidzhennia/identychnist-gromadian-ukrainy-tendentsii-zmin-traven-2023r'),
    2024: (2016, '6–12 June', 'napriamky/sotsiologichni-doslidzhennia/identychnist-gromadian-ukrainy-tendentsii-zmin-cherven-2024r'),
}

PORTAL = 'https://europa.eu/eurobarometer/api/deliverable/download/file?deliverableId='
PUBLISHER = 'European Commission'
ARCHIVE = 'ab.gov.tr/files/ardb/evt/1_avrupa_birligi/1_6_raporlar/1_4_eurobarometers/'
CEEB6 = ('https://www.' + ARCHIVE + 'central_and_eastern_eurobarometer._public_opinion_'
         'and_the_european_union_19_countries_survey_march_1996.pdf')
# The four series missing the 1990s. Keep each country's reported answers
# together. A position in the table ranks shares, not a person's languages.
CEEB6_RESULTS = {
    # Interviews, November 1995 fieldwork, annex, conversational languages.
    'AL': (1005, '13–24', 44, {'Albanian': 99, 'Italian': 29, 'English': 22, 'French': 7, 'Greek': 6}),
    'EE': (1000, '6–17', 44, {'Russian': 83, 'Estonian': 77, 'English': 22, 'Finnish': 14, 'German': 11}),
    'AM': (1000, '1–10', 45, {'Armenian': 99, 'Russian': 78, 'English': 13, 'Azerbaijani': 5,
                               'French / German': 3}),
    'GE': (1059, '7–23', 45, {'Georgian': 88, 'Russian': 65, 'Armenian': 6, 'German': 5, 'Azerbaijani': 5}),
}
STANDARD = {
    1994: ('41.0', 'https://' + ARCHIVE + 'Eurobarometer_N41._PUBLIC_OPINION_IN_THE_EUROPEAN_UNION_July_1994.pdf',
           'Table 26, p. A38', 89, 54),
    1995: ('44.0', 'https://www.' + ARCHIVE + 'EUROBAROMETER_PUBLIC_OPINION_IN_THE_EUROPEAN_UNION._44_SPRING_1996.pdf',
           'Table 8.1, pp. B110–111', 238, 249),
}
# Fieldwork year, not publication year. Column order within each PDF page.
WAVES = {
    2005: (243, 37732, 141, [
        'German|English|Arabic|Bulgarian|Catalan|Chinese|Croatian|Danish|Spanish|Estonian|Finnish|French|Greek|Hungarian|Italian',
        'Latvian|Lithuanian|Luxembourgish|Maltese|Dutch|Polish|Portuguese|Romanian|Russian|Slovak|Slovenian|Swedish|Czech|Turkish|Irish',
        "Basque|Galician|Other regional language|Other|Don't know"]),
    2012: (386, 40201, 54, [
        'Arabic|Basque|Bulgarian|Catalan|Chinese|Croatian|Czech',
        'Danish|Dutch|English|Estonian|Finnish|French|Galician',
        'German|Greek|Hindi|Hungarian|Irish|Italian|Japanese',
        'Korean|Latvian|Lithuanian|Luxembourgish|Maltese|Polish|Portuguese',
        'Romanian|Russian|Scottish Gaelic|Slovak|Slovenian|Spanish|Swedish',
        'Turkish|Urdu|Welsh|Other']),
    2023: (540, 92141, 26, [
        'Albanian|Arabic|Basque|Bulgarian|Catalan|Chinese|Croatian|Czech|Danish|Dutch|Estonian',
        'English|Finnish|French|Frisian|Friulian|Galician|Greek|German|Hungarian|Irish|Italian',
        'Japanese|Kurdish|Latvian|Lithuanian|Low German|Luxembourgish|Maltese|Occitan|Polish|Portuguese|Romanian',
        "Romany|Russian|Sámi|Sardinian|Serbian/Bosnian/Montenegrin|Slovak|Slovenian|Spanish|Swedish|Turkish|Ukrainian|Yiddish|Other|No mother tongue|Don't know"])
}
PDFS = {
    37732: '7b23f59b2d55ae857f1dade6266394eaad9976d2b102a53c41d59ef04282695d',
    40201: '763da091cfac7744d57a6e37a9b7814f60715ebfaade5db67eba6ebd3f04c07b',
    92141: '96ab745d24d2c98d9e950be527844b9734a2767d995de4f23198d7fdff66f94b',
    92148: '15f020e14b9bdf94a64b1717d86d35c929e76a6bb676fc9c5de29613621ce0f9'
}
SAMPLES = {1994: (12, 13029), 1995: (15, 16641), 2005: (29, 28694), 2012: (27, 26751), 2023: (27, 26523)}
CODES = {'EL': 'GR', 'UK': 'GB'}


def standard_surveys():
    # Transcribed national columns. Both reports print a weighted German
    # column between West and East. Only interview counts combine subsamples.
    # Keep every printed zero and the published rounding.
    languages = 'Danish German French Italian Dutch English Spanish Portuguese Greek'.split()
    for year, rows in [
        (1994, [
            # Country, interviews (p. A3), printed total, table 26.
            ('BE', 1028, 101, [0, 1, 40, 0, 59, 0, 0, 1, 0, 0, 0]),
            ('DK', 1000, 100, [99, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0]),
            ('DE', 1058+1028, 100, [1, 97, 0, 0, 0, 0, 0, 0, 0, 2, 0]),
            ('GR', 1002, 100, [0, 0, 0, 0, 0, 0, 0, 0, 100, 0, 0]),
            ('ES', 1000, 100, [0, 0, 0, 0, 0, 0, 86, 0, 0, 14, 0]),
            ('FR', 996, 100, [0, 1, 95, 1, 0, 0, 0, 1, 0, 2, 0]),
            ('IE', 1004, 100, [0, 0, 0, 0, 0, 90, 0, 0, 0, 10, 0]),
            ('IT', 1055, 100, [0, 0, 0, 100, 0, 0, 0, 0, 0, 0, 0]),
            ('LU', 500, 101, [0, 2, 1, 2, 0, 0, 0, 2, 0, 94, 0]),
            ('NL', 1001, 100, [0, 0, 0, 0, 94, 1, 0, 0, 0, 5, 0]),
            ('PT', 1000, 100, [0, 0, 0, 0, 0, 0, 0, 100, 0, 0, 0]),
            ('GB', 1051+306, 99, [0, 0, 0, 0, 0, 96, 0, 0, 0, 3, 0]),
        ]),
        (1995, [
            # Samples from C.4.1 (44.0 only). Table 8.1 has no total row.
            ('BE', 1016, None, [0, 1, 37, 3, 55, 0, 1, 0, 0, 0, 0, 0, 1, 2]),
            ('DK', 1000, None, [98, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1]),
            ('DE', 1094+1114, None, [0, 96, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0]),
            ('GR', 1006, None, [0, 0, 0, 0, 0, 0, 0, 0, 99, 0, 0, 0, 0, 0]),
            ('ES', 1000, None, [0, 0, 0, 0, 0, 0, 89, 0, 0, 0, 0, 0, 10, 0]),
            ('FR', 1007, None, [0, 1, 96, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0]),
            ('IE', 1005, None, [0, 0, 0, 0, 0, 94, 0, 0, 0, 0, 0, 0, 4, 0]),
            ('IT', 1024, None, [0, 0, 0, 99, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
            ('LU', 957, None, [0, 4, 8, 4, 2, 1, 1, 9, 0, 0, 0, 0, 67, 5]),
            ('NL', 1018, None, [0, 1, 0, 0, 97, 0, 0, 0, 0, 0, 0, 0, 2, 0]),
            ('AT', 1005, None, [1, 97, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0]),
            ('PT', 995, None, [0, 0, 0, 0, 0, 0, 1, 99, 0, 0, 0, 0, 0, 0]),
            ('FI', 1032, None, [0, 0, 0, 0, 0, 0, 0, 0, 0, 6, 93, 0, 0, 0]),
            ('SE', 1010, None, [1, 1, 0, 0, 0, 1, 0, 0, 0, 93, 2, 0, 2, 1]),
            ('GB', 1054+304, None, [0, 1, 0, 0, 1, 97, 0, 0, 0, 0, 0, 0, 2, 0]),
        ]),
    ]:
        extra = ['Swedish', 'Finnish', 'Russian'] if year == 1995 else []
        labels = languages + extra + ['Other', "Don't know"]
        assert (len(rows), sum(r[1] for r in rows)) == SAMPLES[year]
        for code, n, total, values in rows:
            assert sum(values) == total if total is not None else 98 <= sum(values) <= 101
            yield code, year, n, dict(zip(labels, values, strict=True))


def early_surveys():
    # GESIS ZA0078, Q23. The printed percentages exclude people who
    # named no language. Divide the absolute mentions by all interviews.
    # None marks a language with no separate result in that sample.
    languages = ['German', 'English', 'French', 'Italian', 'Dutch', 'Other']
    rows = [
        # Sample, interviews, at least one, none, no answer, mentions.
        ('BE', 770, 428, 342, 0, [173, 139, 229, 18, 143, 16]),
        ('DE', 1523, 403, 1094, 26, [None, 256, 163, 42, 33, 91]),
        ('FR', 1518, 500, 1003, 15, [218, 238, None, 107, 6, 105]),
        ('LU', 184, 156, 28, 0, [None, 43, 148, 51, 8, 45]),
        ('NL', 779, 517, 262, 0, [480, 359, 193, 21, None, 36]),
    ]
    assert sum(row[1] for row in rows) == 4774
    for code, n, active, none, missing, mentions in rows:
        counts = {k: v for k, v in zip(languages, mentions, strict=True) if v is not None}
        assert active + none + missing == n and max(counts.values()) <= active <= sum(counts.values())
        counts['No foreign language'] = none
        counts['No answer'] = missing
        yield code, 1962, n, {k: round(100*v/n, 1) for k, v in counts.items()}

    # ZA0626, v9. The publication uses the 1,288 valid answers.
    counts = {'Flemish': 728, 'French': 560}
    valid = sum(counts.values())
    assert valid == 1296 - 8
    yield 'BE', 1970, 1296, {k: round(100*v/valid, 1) for k, v in counts.items()}

    # ZA3521 Appendix 5, ECS73 column. Codes are specific to country
    # and wave. In Luxembourg code 1 means Luxembourgish in this wave.
    for code, n, counts in [
        ('BE', 1266, {'Dutch': 737, 'French': 515, 'Other': 12, 'Both': 2}),
        ('LU', 330, {'Luxembourgish': 318, 'French': 10, 'Unknown or no answer': 2}),
        ('IE', 1199, {'English': 1134, 'Irish': 52, 'Other': 1, 'Unknown or no answer': 12}),
    ]:
        assert sum(counts.values()) == n
        yield code, 1973, n, {k: round(100*v/n, 1) for k, v in counts.items()}

    # Berger-Schmitt, table 2, first column. The text and header disagree
    # about the multilingual column. Only English has an unambiguous series.
    # ZA3521 p. 33 tabulates the actual EB28 file by sample. Ireland,
    # Great Britain and Northern Ireland have no English percentage here.
    english = [
        ('FR', 999, 20), ('BE', 1005, 30), ('NL', 965, 60), ('DE', 957, 35),
        ('IT', 1032, 11), ('LU', 302, 40), ('DK', 1002, 52), ('GR', 1000, 25),
        ('ES', 1016, 9), ('PT', 1000, 13),
    ]
    assert sum(n for _, n, _ in english) + 997 + 992 + 316 == 11583
    for code, n, share in english:
        yield code, 1987, n, {'English': share}


def balkan_surveys():
    # SEESSP, table 1. Use the respondents' ethnicity, not the municipality strata.
    respondents = {'Bosniak': 1304, 'Croatian': 831, 'Serbian': 1022, 'Other': 156}
    assert sum(respondents.values()) == 1515 + 1798 == 3313
    shares = {k: round(n * 100 / 3313) for k, n in respondents.items()}
    assert list(shares.values()) == [39, 25, 31, 5]
    yield 'BA', 2003, 3313, shares

    # Albania DHS table 3.1. The men's and women's samples have separate weights.
    women = {'Albanian': (7432, 97.9), 'Greek': (15, 0.2), 'Roma': (105, 1.3),
             'Macedonian': (11, 0.2), 'Montenegrin': (8, 0.2), 'Other': (13, 0.2)}
    assert sum(n for n, _ in women.values()) == 7584
    yield 'AL', 2008, 7584, {k: pct for k, (_, pct) in women.items()}

    # KDHS table 2.1 gives the members of the 3,992 households interviewed.
    # Check the sample by sex and use the precision of the printed total column.
    residents = {
        'Albanian': (10947, 10936, 92.4), 'Serbian': (488, 445, 3.9), 'Bosnian': (122, 144, 1.1),
        'Turkish': (102, 80, 0.8), 'Roma': (35, 30, 0.3), 'Ashkali': (95, 106, 0.8),
        'Egyptian': (16, 11, 0.1), 'Gorani': (68, 56, 0.5), 'Other': (3, 6, 0.04),
        'Declined to answer': (3, 2, 0.02),
    }
    male_counts, female_counts, _ = zip(*residents.values())
    assert sum(male_counts) == 11879 and sum(female_counts) == 11816
    for male, female, pct in residents.values():
        assert round((male + female) * 100 / 23695, 2 if pct < 0.1 else 1) == pct
    yield 'XK', 2009, 3992, {k: pct for k, (_, _, pct) in residents.items()}

    # National household tables only. Both reports also contain a separate
    # survey of Roma settlements. Never add those interviews to the national sample.
    for year, n, weighted, raw, shares in [
        (2011, 4018, [2921, 784, 310, 3], [2606, 1071, 340, 1], [72.7, 19.5, 7.7, 0.1]),
        (2018, 4082, [3014, 625, 443], [2923, 808, 351], [73.8, 15.3, 10.8]),
    ]:
        assert sum(weighted) == sum(raw) == n
        labels = ['Macedonian', 'Albanian', 'Other']
        if year == 2011:
            labels.append('Missing or unknown')
        yield 'MK', year, n, dict(zip(labels, shares, strict=True))


def eastern_surveys():
    # Institute of Sociology, monitoring appendix, e6. Keep both languages
    # as a single answer and retain the other and nonresponse columns.
    labels = ['Ukrainian', 'Russian', 'Ukrainian and Russian', 'Other', 'No answer']
    for year, values in [
        (1992, [36.8, 29.0, 32.0, 2.0, 0.2]),
        (1994, [36.7, 32.4, 29.4, 0.7, 0.8]),
        (1996, [36.9, 33.1, 29.6, 0.4, 0.0]),
        (1998, [37.6, 33.4, 28.4, 0.5, 0.1]),
        (2000, [39.1, 36.0, 24.8, 0.2, 0.0]),
        (2002, [38.2, 33.2, 28.0, 0.5, 0.1]),
        (2004, [38.4, 34.3, 26.3, 0.9, 0.1]),
        (2006, [38.0, 39.2, 22.6, 0.3, 0.0]),
        (2008, [42.0, 36.8, 19.9, 0.8, 0.4]),
        (2010, [41.7, 34.9, 22.1, 0.9, 0.4]),
        (2012, [42.9, 35.4, 20.9, 0.3, 0.4]),
        (2013, [38.7, 37.9, 22.8, 0.6, 0.1]),
    ]:
        assert 99.9 <= round(sum(values), 1) <= 100.1
        # The 2006 native-language survey has its own existing link.
        yield 'UA-HOME' if year == 2006 else 'UA', year, None, dict(zip(labels, values, strict=True))

    # Russian Statistical Yearbook 2002, table 5.11, both 1994 columns.
    # Rates per 100,000, not a sample of 100,000 people.
    per_100k = {
        'Russian': 82950, 'Tatar': 3773, 'Ukrainian': 2345, 'Chuvash': 1172, 'Bashkir': 936,
        'Belarusian': 662, 'Mordovian': 636, 'German': 536, 'Udmurt': 485, 'Armenian': 485,
        'Avar': 411, 'Mari': 405, 'Kazakh': 387, 'Ossetian': 315, 'Buryat': 308, 'Sakha (Yakut)': 300,
        'Kabardian': 274, 'Jewish': 268, 'Komi': 244, 'Lezgin': 201, 'Kumyk': 195, 'Ingush': 172,
        'Tuvan': 144,
    }
    assert sum(per_100k.values()) == 97604
    per_100k['Remaining population'] = 100000 - sum(per_100k.values())
    yield 'RU', 1994, None, {k: v / 1000 for k, v in per_100k.items()}


def zeeland_profiles():
    # RND III, numbered profiles only. Check each local denominator before
    # pooling speakers. Averaging the percentages of 30 places would bias it.
    columns = {
        'local_dialect': 'Usual local dialect',
        'specific_setting': 'Dialect in a specific setting',
        'dutch_or_standard': 'Dutch or standard speech',
        'mixed': 'Mixed dialect and Dutch',
        'unclear': 'Usual speech unclear',
    }
    sites, totals = set(), Counter()
    with (HERE / 'zeeland-1933-35.csv').open(encoding='utf8') as f:
        for row in csv.DictReader(f):
            site = row['atlas_id']
            assert site not in sites and f'/{site}_' in row['source_url']
            sites.add(site)
            counts = {label: int(row[key]) for key, label in columns.items()}
            assert min(counts.values()) >= 0 and sum(counts.values()) == int(row['profiles']) > 0
            totals.update(counts)
    n = sum(totals.values())
    assert len(sites) == 30 and n == 100
    # Reker gives the fieldwork interval for volume III, not a date for each profile.
    return 'NL-ZVL', 1935, n, {label: 100 * count / n for label, count in totals.items()}


def san_marino_writing():
    # Anderson III. One row per pupil in each collection year. Classify
    # the main text only, before the editor’s Italian translation. A pupil
    # can have two published pieces, including one in each language.
    seen, periods = set(), {1927: Counter(), 1929: Counter()}
    with (HERE / 'san-marino-pupils.csv').open(encoding='utf8') as f:
        for row in csv.DictReader(f):
            year = int(row['year'])
            italian, dialect = (row[k].split() for k in ('italian_entries', 'dialect_entries'))
            assert italian or dialect
            assert year == 1927 or row['school'] == 'Serravalle'
            for item in map(int, italian + dialect):
                assert item not in seen
                seen.add(item)
            label = 'Both across texts' if italian and dialect else 'Italian' if italian else 'Sammarinese dialect'
            periods[year][label] += 1
    # 111–113 lack school attributions. No household language is inferred.
    assert seen == set(range(57, 119)) - {111, 112, 113}
    assert [sum(counts.values()) for counts in periods.values()] == [37, 17]
    for year, counts in periods.items():
        n = sum(counts.values())
        yield 'SM-EAST', year, n, {label: round(100 * k / n, 2) for label, k in counts.items()}


# The Doxa question concerns different family members. ISTAT asks for
# habitual use and includes a fourth response. Retain the two 1988 waves.
DOXA_FAMILY = {
    1974: (51.3, 25.0, 23.7),
    1982: (46.7, 29.4, 23.9),
    1988: (39.6, 34.4, 26.0),
}
ISTAT_FAMILY = {
    1988: (41.5, 32, 24.9, 0.6),
    1995: (44.4, 23.8, 28.3, 1.5),
    2000: (44.1, 19.1, 32.9, 3),
    2006: (45.5, 16, 32.5, 5.1),
    2015: (45.9, 14.1, 32.2, 6.9),
    2024: (53.6, 9.6, 28.4, 7.7),
}


def italian_surveys():
    for year, values in DOXA_FAMILY.items():
        labels = ('Dialect with everyone', 'Italian with everyone', 'Depends on the relative')
        assert round(sum(values), 1) == 100
        yield 'IT', year, None, dict(zip(labels, values, strict=True))
    for year, values in ISTAT_FAMILY.items():
        labels = ('Only or mostly Italian', 'Only or mostly dialect', 'Both Italian and dialect', 'Another language')
        yield 'IT-HOME', year, None, dict(zip(labels, values, strict=True))


def national_surveys():
    yield from italian_surveys()
    for code, (n, _, _, shares) in CEEB6_RESULTS.items():
        yield code, 1995, n, shares
    yield from san_marino_writing()
    yield zeeland_profiles()
    # Gushchin gives percentages of pupils separately from numbers of classes.
    yield 'LV-RIG-EDU', 1905, None, {'Latvian': 68, 'German': 17, 'Russian': 15}
    # Multiple choices in Switzerland. Norway rounds each share to an integer.
    yield 'CH', 2015, None, {
        'German or Swiss German': 63, 'French': 22.7, 'Italian and regional dialects': 8.1,
        'Romansh': 0.5, 'Other languages': 21.5}
    yield 'NO', 2015, 4329, {'Always': 69, 'Almost always': 16, 'Sometimes': 14, 'Never': 2}
    yield from early_surveys()
    yield from balkan_surveys()
    yield from eastern_surveys()
    for code, (n, values, *_) in TIMSS_PUPILS.items():
        assert sum(values) == 100
        yield code, 1999, n, dict(zip(('Always or almost always', 'Sometimes', 'Never'), values, strict=True))
    # Riksdag 1957:4, §17, p. 51. The four counts add to 837 while
    # the stated sample is 838. Keep the published percentages as printed.
    yield 'SE-TOR', 1956, 838, {
        'Swedish only': 7.3, 'Finnish and Swedish': 36.1,
        'Finnish only': 28.2, 'Finnish with limited Swedish': 28.4,
    }
    # Gallup reports the national shares, but gives no interview count.
    yield 'DK', 1950, None, {'Yes': 20, 'Partly': 12, 'No': 68}
    # Table 3, sample I. Table 1 covers only parents from the same sample.
    yield 'DK-TON', 1971, 637, {'Used German': 6, 'Did not use German': 94}
    # Franeker, not the neighbouring municipality of Franekeradeel.
    # Pupils could speak more than one language. Keep the published shares.
    yield 'NL', 1955, 1064, {'Town Frisian': 83, 'Frisian': 33, 'Dutch': 12}
    # Table 6.1 includes multilingual respondents in the Frisian group.
    yield 'NL', 1967, 800, {'Frisian': 71, 'Dutch only': 13, 'Regional language': 16}

    # MICS table HH.3. The 2010/11 heading combines ethnicity and
    # language, but its footnote and question HC1b specify mother tongue.
    for year, n, raw, weighted, shares in [
        (2010, 15800, [8740, 5051, 2009], [8501, 5158, 2141], [53.8, 32.6, 13.5]),
        (2015, 16500, [9241, 5141, 2117, 1], [9124, 4811, 2564, 1], [55.3, 29.2, 15.5, 0]),
    ]:
        assert sum(raw) == sum(weighted) == n
        # Both published columns are rounded, independently, to whole
        # weighted households and tenths of a percentage point.
        for count, pct in zip(weighted, shares, strict=True):
            assert abs(100 * count / n - pct) <= .05 + 50 / n
        labels = ['Kazakh', 'Russian', 'Other']
        if year == 2015:
            labels.append('Missing or unknown')
        yield 'KZ', year, n, dict(zip(labels, shares, strict=True))

    # Montanari, §3. The two interviewers were among these speakers.
    varieties = {'Northeastern Sammarinese': 7, 'Southwestern Sammarinese': 10}
    assert sum(varieties.values()) == 17
    yield 'SM', 2017, 17, {k: round(n * 100 / 17, 1) for k, n in varieties.items()}

    # Stefanelli et al., §3.1. The language result covers the final sample.
    # The 435 participants in the wider project include these pupils.
    pupils, italian = 384, 367
    assert 410 - 14 - 12 == pupils == 130 + 133 + 121
    yield 'SM', 2023, pupils, {
        'Italian': round(100 * italian / pupils, 1),
        'Remaining pupils': round(100 * (pupils - italian) / pupils, 1),
    }

    # A. Maszke, Pomerania 6/1978, p. 40. Only the first question.
    # Map the 1977/78 school year at its start and use a local marker.
    pupils, no_home_use = 38, 4
    yield 'PL-MIE', 1977, pupils, {
        'Spoke Kashubian at home': round(100 * (pupils - no_home_use) / pupils, 1),
        'Did not speak it at home': round(100 * no_home_use / pupils, 1),
    }

    # ISSP 1995, ZA2880, V56, PL column, printed pp. 60–62. The published
    # unweighted percentages omit code 99. Never add second/third answers.
    first = {'Polish': 1551, 'Other': 8, 'Belarusian': 2, 'Ukrainian': 2, 'Russian': 1}
    valid = sum(first.values())
    assert valid == 1564 and valid + 34 == 1598
    yield 'PL', 1995, 1598, {label: round(n * 100 / valid, 1) for label, n in first.items()}

    # Govern d’Andorra, Coneixements i usos lingüístics 1995–2022, p. 10.
    # First language only. The next chart asks about identification.
    # Sample sizes from the technical appendix, printed pp. 44–45.
    labels = ['Catalan', 'Spanish', 'French', 'Portuguese', 'English', 'Other']
    for year, n, values in [
        (1995, 1016, [42.7, 34.6, 10.8, 10.7, 1.7, 4.8]),
        (1999,  671, [35.1, 43.2,  9.5, 10.9, 1.3, 6.2]),
        (2004,  677, [29.9, 43.4, 10.7, 14.7, 1.2, 6.9]),
        (2009,  821, [28.9, 43.9, 10.5, 17.9, 1.3, 5.4]),
        (2014,  727, [39.5, 43.8,  9.7, 18.6, 3.5, 5.5]),
        (2018,  742, [35.7, 43.2,  8.9, 17.1, 1.8, 5.0]),
        (2022,  747, [44.1, 40.3, 10.0, 13.5, 3.0, 6.8]),
    ]:
        yield 'AD', year, n, dict(zip(labels, values, strict=True))

    # Íslensk menningarvog, figure 3 and table 1. Only a yes/no question.
    # Interviews refer to the full survey, not necessarily every answer.
    yield 'IS', 2009, 695, {'Icelandic': 97.1, 'Other': 2.9}

    # Norway's report excludes the paper bridge sample from the results.
    assert 7055 - 1673 == 5382
    yield 'NO', 2021, 5382, {'Always': 59, 'Almost always': 22, 'Sometimes': 16, 'Never': 3}

    # Exhibit 4, sample bar only. The 2013 census bar is a comparison.
    yield 'BA', 2023, 3000, {'Bosniak': 57, 'Croatian': 12, 'Serbian': 28, 'Other or undeclared': 3}

    # ELRC 2024, printed p. 8, Total column. Languages overlap.
    yield 'CH', 2024, 14528, {
        'German': 71.9, 'Swiss German': 63.1, 'French': 35, 'Italian': 14.2, 'English': 43.5,
        'Spanish': 5.6, 'Portuguese': 4.2, 'Albanian': 3.5, 'Bosnian, Croatian, Montenegrin or Serbian': 3.1,
    }

    # ZOiS reports one rounded distribution with an explicit bilingual
    # category. The FES studies give independent shares in the right column.
    yield 'BY', 2020, 2004, {'Russian': 47, 'Belarusian and Russian': 41, 'Belarusian': 12}
    for year, (*_, n, values) in BELARUS_FES.items():
        labels = ['Russian', 'Belarusian', 'Ukrainian', 'Polish']
        yield 'BY', year, n, {**dict(zip(labels, values, strict=True)), 'English': None}

    # Yavuz, table VI.1.2. The eligible respondents in these two surveys
    # were women aged 15–49 who had ever married. The 1998 questionnaire
    # also covered never-married women. Its tabulation base is unresolved.
    labels = ['Turkish', 'Kurdish', 'Arabic', 'Other']
    for year, n, values in [(1993, 6519, [82.7, 13.0, 1.7, 2.6]), (2003, 8075, [82.6, 14.5, 1.9, 1.0])]:
        assert round(sum(values), 1) == 100
        yield 'TR', year, n, dict(zip(labels, values, strict=True))

    # TEPAV, figure 84. The two small segments have no numeric labels.
    for year, n, values in [(2016, 6989, [79, 15, None, None]), (2020, 7280, [86, 10, None, None])]:
        yield 'TR', year, n, dict(zip(labels, values, strict=True))

    # Razumkov Centre, native language table. The bilingual response is
    # mutually exclusive with both single-language responses.
    labels = ['Ukrainian', 'Russian', 'Ukrainian and Russian equally', 'Other', 'Not sure']
    for year, values in [
        (2006, [52.0, 30.7, 15.6, 1.1, 0.5]),
        (2015, [59.9, 15.1, 22.1, 2.1, 0.7]),
        (2017, [67.7, 13.8, 17.4, 0.7, 0.4]),
        (2023, [77.8, 5.2, 15.7, 0.8, 0.5]),
        (2024, [78.4, 6.4, 13.1, 1.0, 1.2]),
    ]:
        assert 99.9 <= round(sum(values), 1) <= 100.1
        yield 'UA', year, UKRAINE_WAVES[year][0], dict(zip(labels, values, strict=True))


def azerbaijan(raw):
    """Reproduce the two weighted shares from the public LiTS IV Stata release."""
    import pyreadstat

    columns = ['country', 'hhid', 'section8_date', 'q813', 'weight']
    with ZipFile(BytesIO(raw)) as z:
        rows, meta = pyreadstat.read_dta(BytesIO(z.read('lits_iv.dta')), usecols=columns, output_format='dict')
    labels = meta.variable_value_labels
    ids, dates, counts, weights = set(), set(), Counter(), Counter()
    for country, household, stamp, answer, weight in zip(*(rows[c] for c in columns), strict=True):
        if labels['country'][country] != 'Azerbaijan':
            continue
        assert household not in ids and weight > 0
        ids.add(household)
        dates.add(date(1960, 1, 1) + timedelta(milliseconds=stamp))
        language = labels['q813'][answer]
        counts[language] += 1
        weights[language if language == 'Azerbaijani' else 'Other recorded answers'] += weight
    assert (min(dates), max(dates)) == (date(2023, 1, 3), date(2023, 7, 5))
    assert counts == {'Azerbaijani': 993, 'Assamese': 13, 'Russian': 3, 'Turkish': 1, 'Other': 2}
    assert abs(sum(weights.values()) - len(ids)) < 1e-6
    return len(ids), {name: round(100 * n / sum(weights.values()), 2) for name, n in weights.most_common()}


def extract(cache):
    from .extract import read
    cache.mkdir(parents=True, exist_ok=True)
    pages = {}
    for doc, digest in PDFS.items():
        pdf = read(cache, f'euro-{doc}.pdf', PORTAL + str(doc))
        assert sha256(pdf).hexdigest() == digest, f'Recheck the column order in document {doc}'
        if doc != 92148:
            text = subprocess.check_output(['pdftotext', '-layout', '-', '-'], input=pdf)
            pages[doc] = [''] + text.decode().split('\f')

    # Special Eurobarometer 540, technical specifications TS2 (image, report p. 95).
    codes = 'BE BG CZ DK DE EE IE EL ES FR HR IT CY LV LT LU HU MT NL AT PL PT RO SI SK FI SE'.split()
    samples = {2023: dict(zip(codes, [
        1011, 1038, 1013, 1010, 1532, 1004, 1015, 1014, 1009, 1003, 1033, 1047, 504, 1000,
        1017, 508, 1020, 510, 1036, 1012, 1015, 1030, 1054, 1002, 1008, 1004, 1074], strict=True))}
    for year, doc, page in [(2005, 37732, 70), (2012, 40201, 4)]:
        sizes = re.findall(r'^ *([A-Z]{2})\s+.*?\s(\d[\d.]*)\s+\d{2}/\d{2}/' + str(year), pages[doc][page], re.M)
        samples[year] = {k: int(v.replace('.', '')) for k, v in sizes}
    samples[2012]['AT'] = 1031  # Austrian entry wraps onto a separate line on p. 4.
    rows = [[code, year, n, json.dumps(values, separators=(',', ':'))]
            for source in (national_surveys, standard_surveys) for code, year, n, values in source()]
    n, values = azerbaijan(read(cache, 'lits_iv_dta.zip', LITS_DATA))
    rows.append(['AZ', 2023, n, json.dumps(values, separators=(',', ':'))])
    for year, (_, doc, first, columns) in WAVES.items():
        sizes = samples[year]
        assert (len(sizes), sum(sizes.values())) == SAMPLES[year], (year, sizes)
        shares = {k: {} for k in sizes}
        for page, column in enumerate(columns, first):
            text = pages[doc][page]
            assert 'D48a' in text
            names = column.split('|')
            seen = set()
            for line in text.splitlines():
                words = line.split()
                if not words or words[0] not in sizes or not words[1].isdigit():
                    continue  # Exclude EU totals and German subdivisions.
                code = words[0]
                assert code not in seen
                seen.add(code)
                if year == 2005:
                    assert int(words[1]) == sizes[code] - (code == 'NL')
                    values = [None if x == '-' else int(x.removesuffix('%')) for x in words[2:]]
                else:
                    # Each percentage is followed by the change since the preceding survey.
                    assert len(words) == 1 + 2 * len(names), (page, words)
                    values = list(map(int, words[1::2]))
                shares[code].update(zip(names, values, strict=True))
            assert seen == sizes.keys(), (page, sizes.keys()-seen)
        for code, values in shares.items():
            rows.append([CODES.get(code, code), year, sizes[code],
                         json.dumps(values, ensure_ascii=False, separators=(',', ':'))])
    with (HERE / 'surveys.csv').open('w', encoding='utf8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['code', 'year', 'interviews', 'percentages'])
        writer.writerows(sorted(rows))


def eurobarometer(name, code, year, values):
    if year in STANDARD:
        number, url, location, page, interviews = STANDARD[year]
        if year == 1995 and code in ('IT', 'LU', 'NL', 'AT', 'PT', 'FI', 'SE', 'GB'):
            page += 1
        scope = 'Resident nationals' if year == 1994 else 'Resident EU citizens'
        note = f'{scope} aged 15 and over. The published percentages are rounded.'
        if code == 'LU':
            note += ' The survey did not list Luxembourgish separately.'
        return (f'{name} · Standard Eurobarometer {number}', 'Mother tongue', PUBLISHER,
                f'{url}#page={page}', location, f'{url}#page={interviews}', note)
    number, doc, first, columns = WAVES[year]
    assert list(values) == '|'.join(columns).split('|')
    title = f'{name} · Special Eurobarometer {number}'
    url = f'{PORTAL}{doc}#page={first}'
    location = f'D48a, PDF pp. {first}–{first+len(columns)-1}'
    sample = PORTAL + {2005: '37732#page=70', 2012: '40201#page=4', 2023: '92148#page=95'}[year]
    question = 'Mother tongue · multiple answers allowed' if year < 2023 else 'Mother tongue · first answer only'
    scope = 'Resident EU citizens aged 15 and over.'
    if year == 2005 and code in ('BG', 'RO', 'HR', 'TR'):
        scope = 'Resident national and EU citizens aged 15 and over.'
    if code == 'CY':
        scope += ' Republic of Cyprus survey area.'
    if code == 'NL' and year == 2005:
        scope += ' Fieldwork lists 1,032 interviews. The D48a table gives a base of 1,031.'
    note = scope + (' Answers can overlap.' if year < 2023 else ' The separate question about a second mother tongue is excluded.')
    return title, question, PUBLISHER, url, location, sample, note


def attach_surveys(data, roster):
    points, catalogue = {}, []
    sample = {year: {} for year in SAMPLES}
    standard = {(code, year): (n, values) for code, year, n, values in standard_surveys()}
    local = {(code, year): (n, values) for code, year, n, values in national_surveys()}
    with (HERE / 'surveys.csv').open(encoding='utf8') as f:
        for row in csv.DictReader(f):
            code, year = row['code'], int(row['year'])
            n = int(row['interviews']) if row['interviews'] else None
            values = json.loads(row['percentages'])
            assert all(v is None or type(v) in (int, float) and 0 <= v <= 100 for v in values.values())
            assert n is not None or (code, year) in local
            assert n is None or n > 0
            name = 'Czechia' if code == 'CZ' else roster[code]['name']
            ages, unit = '15+', 'interviews'
            basis = 'L'
            if (code, year) in local:
                assert local.pop((code, year)) == (n, values)
            if code == 'IT' and year in DOXA_FAMILY:
                title = 'Italy · Doxa'
                basis = 'U'
                question = 'Usual language with family members'
                publisher = 'Doxa · reported by Giuseppe Antonelli'
                url, sample_url = ('https://www.unistrada.it/docenti/24/MaterialeDidattico/'
                                   '2012/56/Giuseppe_Antonelli_Lingua.pdf#page=13', '')
                location = 'Lingua, table 1, p. 27, first question. See age note 14 on p. 28.'
                note = ('Nationwide survey of people aged 15 and over. The mixed response means speaking '
                        'dialect with some relatives and Italian with others. The source gives a range '
                        'of sample sizes across waves without a count for this year. ISTAT asks a '
                        'different question and includes younger children.')
            elif code == 'IT-HOME':
                title = 'Italy · ISTAT'
                basis, ages = 'U', '6+'
                question = 'Usual language at home'
                publisher = 'Istituto Nazionale di Statistica (ISTAT)'
                url, sample_url = ('https://www.istat.it/wp-content/uploads/2026/01/'
                                   'Tavole_Report_lingue-e-dialetti.xlsx', '')
                wave = '1987/88' if year == 1988 else str(year)
                location = f'2024 language report, table 24 (tav24), In famiglia, {wave} national row.'
                note = (f'Italy, ages 6 and over, {wave}. The first two answers include predominant use. '
                        'Using both languages counts as one response. The listed shares fall short of 100%. '
                        'Shares remain as published. These figures measure home use, a different question '
                        'from mother tongue in Eurobarometer.')
            elif (code, year) == ('DK', 1950):
                basis, ages = 'U', '18+'
                title = 'Denmark · Gallup'
                publisher = 'Dansk Gallup Institut · Danmarkshistorien, Lex'
                question = 'Could you answer a visitor in English?'
                url, sample_url = GALLUP_1950, ''
                location = 'Kan De gøre Dem forståelig på engelsk? 27 May 1950, national results.'
                note = ('Respondents judged whether they could make themselves understood when a visitor '
                        'asked for information. The published poll gives percentages without an interview '
                        'count. These answers describe self-assessed ability.')
            elif (code, year) == ('SE-TOR', 1956):
                basis, ages, unit = 'U', 'First grade', 'pupils'
                title = 'Tornedalen · Sweden'
                question = 'Language skills on entering school'
                publisher = 'Swedish Riksdag · Second Chamber'
                url = sample_url = ('https://www.riksdagen.se/sv/dokument-och-lagar/dokument/'
                                    'protokoll/1957-andra-kammaren-nr-4_ei9o4/html/')
                location = '13 February 1957, no. 4, §17, p. 51. Autumn 1956 entry cohort.'
                note = ('First-year pupils in the eastern school inspection district of Norrbotten. '
                        'The report states 838 pupils. Its four counts (61, 302, 236 and 238) sum to 837. '
                        'These are the printed percentages. Limited Swedish meant too little to follow '
                        'lessons in Swedish. Övertorneå marks the district.')
            elif (code, year) == ('DK-TON', 1971):
                basis, ages, unit = 'U', '21+', 'respondents'
                title = 'Tønder area · Denmark'
                publisher = 'Jørgen Elklit, Johan Peter Noack and Ole Tonsgaard · Økonomi & Politik'
                question = 'Daily use of German with close family'
                url, sample_url = TONDER + '#page=16', TONDER + '#page=2'
                location = 'Table 3, p. 390, first column. Sample I on p. 376 and definition on p. 393.'
                note = ('Tønder and seven nearby municipalities in North Schleswig. The same Danish citizens '
                        'took part before and after the September 1971 election. German includes people '
                        'who also used Danish or South Jutlandic. The results describe this sample only.')
            elif year == 1962:
                basis, ages = 'U', '20+'
                place = 'West Germany' if code == 'DE' else name
                title = f'{place} · Attitudes towards Europe'
                question = 'Foreign languages understood · multiple answers allowed'
                publisher = 'European Communities Press and Information Service · GESIS'
                url, sample_url = OPINION + '#page=186', OPINION + '#page=8'
                location = 'ZA0078, Q23, v165–v170, printed pp. 175–180. Sample sizes in table 1.'
                note = ('The percentages use all interviews, including people who named no language '
                        'or did not answer. One person could name several languages. '
                        'Only languages with a separate result are shown.')
                if code == 'DE':
                    question = 'West Germany · Foreign languages understood'
                    note = 'West Germany excluding West Berlin. ' + note
            elif year == 1970:
                basis, ages = 'U', '16+'
                title = 'Belgium · European Communities Study'
                question = 'Usual language of the head of household'
                publisher = 'Commission of the European Communities · GESIS'
                url, sample_url = ECS70 + '#page=35', ECS70 + '#page=10'
                location = 'ZA0626, v9, printed p. 11. Belgian sample in table 1.'
                note = ('The shares use 1,288 valid answers. Eight interviews lacked a valid answer. '
                        'The respondent could report the language of another household member.')
            elif year == 1973:
                basis = 'U'
                title = f'{name} · European Communities Study'
                question = 'Usual household language'
                publisher = 'Mannheim Eurobarometer Trend File · GESIS'
                page = ECS73_PAGES[code]
                url = ECS73 + f'#page={page}'
                sample_url = 'https://access.gesis.org/dbk/16275#page=29'
                location = (f'ZA3521, appendix 5, pp. 244–245 and p. {page}, ECS73 column. '
                            'Codebook pp. 29 and 421, NATION1 and LANGUAGE.')
                note = 'Unweighted shares of all interviews, including missing answers.'
                if code == 'BE':
                    note += ' Both means Dutch and French, counted once.'
            elif year == 1987:
                basis = 'U'
                place = 'West Germany' if code == 'DE' else name
                title = f'{place} · Eurobarometer 28'
                question = 'Could hold a conversation in English'
                publisher = 'Regina Berger-Schmitt · Czech Sociological Review'
                url = 'https://sreview.soc.cas.cz/pdfs/csr/2002/06/03.pdf#page=20'
                sample_url = 'https://access.gesis.org/dbk/16275#page=33'
                location = ('Table 2, p. 740, English in 1987. Eurobarometer 28, question 149. '
                            'Interview counts from ZA3521, p. 33, EB28 column.')
                note = ('Self-reported ability to speak English as a foreign language. The table gives a '
                        'rounded percentage. Other languages could also be named. The interview count '
                        'describes the full sample.')
                if code == 'DE':
                    question = 'West Germany · ' + question
                    note = 'Federal Republic before reunification. ' + note
            elif code == 'AD':
                title = 'Andorra · Coneixements i usos lingüístics'
                question = 'First language · multiple answers allowed'
                publisher = 'Govern d’Andorra'
                url, location = ANDORRA + '#page=12', 'Llengua inicial, printed p. 10. Sample sizes on pp. 44–45.'
                sample_url = ANDORRA + ('#page=46' if year <= 2009 else '#page=47')
                note = 'Residents aged 15 and over in all parishes. Answers can overlap.'
            elif (code, year) == ('LV-RIG-EDU', 1905):
                basis, ages, unit = 'N', 'School pupils', 'pupils'
                title = 'Riga · School pupils'
                publisher = 'Viktor Gushchin · Russian State Historical Archive'
                question = 'Reported group shares among Riga pupils'
                url, sample_url = 'https://www.russkije.lv/ru/pub/read/v-gushchin-school-politic/', ''
                location = ('Liberalisation of language policy in the Riga school district, '
                            '1905 paragraph and note 4. RGIA, fond 733, inventory 180, file 316, leaf 11.')
                note = ('The author reports three groups of pupils in Riga. The source gives neither '
                        'a pupil total nor a method for assigning groups. The separate counts of classes '
                        'describe teaching languages. The shares do not describe the city population.')
            elif (code, year) == ('NL-ZVL', 1935):
                basis, ages, unit = 'U', 'Children and adults', 'profiles'
                title = 'Zeeuws-Vlaanderen · 1933–35 speaker profiles'
                question = 'Everyday speech described in selected dialect profiles'
                publisher = 'E. Blancquaert · Reeks Nederlandse Dialectatlassen III · Ghent University'
                url = ('https://www.dialectzinnen.ugent.be/transcripties/'
                       'noord-oost-vlaanderen-en-zeeuws-vlaanderen/')
                sample_url = 'https://nederlandsedialecten.org/wp-content/uploads/2015/09/1997_het-dialectenboek-4.pdf#page=53'
                location = ('Volume III, introduction pp. IV, VI and numbered Zegslieden in 30 Dutch locations. '
                            'S. Reker, Het Dialectenboek 4 (1997), appendix IV, p. 51, dates the fieldwork to 1933–35.')
                note = ('1935 marks the end of the fieldwork period. The atlas selected dialect speakers. '
                        'These percentages describe their profiles only. Ten mention dialect in a particular '
                        'setting such as outside school. Seven leave usual speech unclear. The sample cannot '
                        'measure language use among residents of Zeeland or the Netherlands.')
            elif (code, year) == ('NL', 1955):
                basis, ages, unit = 'U', 'Primary school', 'pupils'
                title = 'Franeker · School language survey'
                publisher = 'Encyclopedie van Friesland'
                question = 'Franeker · languages spoken by pupils'
                url = sample_url = FRANEKER
                location = 'Franeker, section Taal, F volume, PDF p. 14.'
                note = ('One town in Friesland. The survey covered 1,064 of 1,141 primary school pupils. '
                        'Many spoke both Frisian and Town Frisian. The three percentages overlap.')
            elif (code, year) == ('NL', 1967):
                basis, ages, unit = 'U', '12+', 'respondents'
                title = 'Friesland · Pietersen language survey'
                publisher = 'Fryske Akademy · L. Pietersen'
                question = 'Friesland · language at home'
                url = FRIESLAND
                sample_url = 'https://pure.knaw.nl/portal/files/473070/EH_Derde_rapportage_compleet.pdf#page=23'
                location = 'E. L. Klinkenberg (2017), table 6.1, 1967 column, p. 14. Third Charter report, §3.6.5.'
                note = ('Province of Friesland only. The Frisian category includes people who also spoke '
                        'Dutch or another language at home. Later Eurobarometer surveys cover the Netherlands.')
            elif (code, year) == ('PL-MIE', 1977):
                basis, ages, unit = 'U', 'Grade 8', 'pupils'
                title = 'Miechucino · School survey in Poland'
                publisher = 'Agnieszka Maszke · Pomerania'
                question = 'Use of Kashubian at home'
                url = sample_url = MIECHUCINO
                location = 'Uczniowie z Miechucina o swoim języku, Pomerania 6 (83), 1978, p. 40, first question.'
                note = ('One class in Miechucino, Poland, in the 1977/78 school year. Of 38 pupils, '
                        '34 spoke Kashubian at home and four did not. Pupils could also use Polish. '
                        'The results apply only to this class.')
            elif year == 1995 and code in CEEB6_RESULTS:
                _, days, figure, _ = CEEB6_RESULTS[code]
                basis = 'U'
                title = f'{name} · Central and Eastern Eurobarometer 6'
                question = 'Conversational languages including mother tongue'
                publisher = PUBLISHER
                url = CEEB6 + ('#page=113' if figure == 44 else '#page=114')
                sample_url = CEEB6 + '#page=122'
                location = (f'Annex figure {figure}. Realisation of fieldwork, {days} November 1995. '
                            'Sampling and exclusions on PDF pp. 120–122.')
                note = ('Face-to-face interviews at home, ages 15 and over. People could name several '
                        'languages. The five entries rank reported shares, including mother tongues. '
                        'They cannot measure ethnic composition or identify a first language.')
                if code == 'AM':
                    note += ' The table prints French and German together at 3%. The chart keeps one entry.'
                elif code == 'EE':
                    note += ' The survey excluded the islands of Saaremaa and Hiiumaa.'
                elif code == 'GE':
                    note += ' The survey excluded Abkhazia because of the war.'
            elif (code, year) == ('PL', 1995):
                basis, ages, unit = 'U', '18+', 'questionnaires'
                title = 'Poland · ISSP National Identity'
                publisher = 'University of Warsaw · Polish Academy of Sciences · GESIS'
                question = 'Language at home · first answer'
                url, sample_url = ISSP_1995 + '#page=134', ISSP_1995 + '#page=54'
                location = 'ISSP 1995, ZA2880, V56, PL column, pp. 60–62. Codes on pp. 55–56. Sample on pp. I-54–55.'
                note = ('May–June 1995. Adults in private households. The unweighted shares use 1,564 valid '
                        'first answers. The other 34 questionnaires lacked a valid answer. Second and third '
                        'languages are excluded.')
            elif code == 'AZ':
                assert n == 1012 and values == {'Azerbaijani': 98.66, 'Other recorded answers': 1.34}
                ages = '18+'
                title = 'Azerbaijan · Life in Transition Survey IV'
                publisher = 'European Bank for Reconstruction and Development'
                question = 'Mother tongue · weighted responses'
                url, sample_url = LITS, LITS_METHOD
                location = 'LiTS IV, question 8.13. Stata file, q813 and final weight, technical report pp. 58–59.'
                note = ('January–July 2023. One answer per adult. Of 1,012 interviews, 993 were coded Azerbaijani. '
                        'The other 19 include 13 coded “Assamese” in the file. The atlas groups the smaller '
                        'responses together because that label is uncertain.')
            elif code == 'SM-EAST':
                basis, ages, unit = 'U', 'Selected school texts', 'pupils'
                where = 'Five eastern schools' if year == 1927 else 'Serravalle school'
                title = f'San Marino · {where}'
                publisher = 'Walter Anderson · University of Tartu'
                question = 'Written language in published pupil submissions'
                url = sample_url = 'https://www.etera.ee/api/oai2/download/9847.pdf#page=3'
                location = ('Novelline popolari sammarinesi III (1933), pp. 3–4, 7–8 and 11–87. '
                            'School entries 57–110 and 114–118, dated June 1927 or June 1929.')
                note = (f'{where}. Each pupil counts once in the collection year. The atlas classifies '
                        'the main language of the published stories and excludes translations. One pupil '
                        'in 1929 contributed texts in both languages. These selected writings cannot tell us '
                        'pupils’ home languages or how common either language was among residents.')
            elif (code, year) == ('SM', 2017):
                ages, unit = '55–89', 'speakers'
                title = 'San Marino · Dialect interviews'
                publisher = 'Simona Montanari · Dialectologia et Geolinguistica (2018)'
                question = 'Self-identified variety among selected Sammarinese speakers'
                url = sample_url = 'https://doi.org/10.1515/dialect-2018-0004'
                location = 'Sammarinese, the Endangered Language of the Republic of San Marino, §3, p. 67.'
                note = ('Winter 2017. The study selected 17 first-language speakers. Seven identified with '
                        'the northeastern variety and ten with the southwestern variety. Two also conducted '
                        'interviews. These shares describe this group only. They cannot measure how many '
                        'residents speak Sammarinese.')
            elif (code, year) == ('SM', 2023):
                ages, unit = 'Grades 2–4', 'pupils'
                title = 'San Marino · Primary school study'
                publisher = 'Silvia Stefanelli et al. · Psicologia clinica dello sviluppo (2026)'
                question = 'Mother tongue · pupil sample'
                url = sample_url = SAN_MARINO
                location = 'Il Dettato delle 20 parole, §3.1, p. 6. Primary schools, April–May 2023.'
                note = ('The study recorded Italian as the mother tongue of 367 of the 384 pupils in its '
                        'final sample. It gives no language breakdown for the remaining 17. '
                        'The percentages apply only to this sample.')
            elif (code, year) == ('NO', 2015):
                basis, ages, unit = 'U', 'Grade 5', 'pupils'
                title = 'Norway · Grade 5 · TIMSS'
                publisher = 'IEA · TIMSS & PIRLS International Study Center, Boston College'
                question = 'How often pupils speak the test language at home'
                url = ('https://timssandpirls.bc.edu/timss2015/international-results/wp-content/uploads/'
                       'filebase/science/4.-home-environment-support/'
                       '4_3_science-students-speak-language-of-test-at-home-grade-4.pdf')
                sample_url = ('https://timssandpirls.bc.edu/publications/timss/2015-methods/pdf/'
                              'T15_MP_Exh5-14_Student_Sample_Sizes_G4.pdf#page=2')
                location = ('TIMSS 2015 science, exhibit 4.3, Norway (5). Sample sizes, '
                            'Methods and Procedures, exhibit 5.14, Norway (5).')
                note = ('Norway used grade 5 for this international comparison. The 4,329 pupils assessed '
                        'exclude the separate grade 4 sample. The four published percentages sum to 101% '
                        'after rounding. The question concerns home use.')
            elif code == 'NO':
                basis, ages, unit = 'U', 'Grade 5', 'pupils'
                title = 'Norway · Grade 5 · PIRLS'
                publisher = 'University of Stavanger · Norwegian Directorate for Education and Training'
                question = 'How often pupils speak Norwegian at home'
                url, sample_url = PIRLS + '#page=38', PIRLS + '#page=14'
                location = 'PIRLS 2021, Språklig mangfold, p. 38. Sample on pp. 13–14.'
                note = ('Fifth-grade pupils, May–June 2021. The digital sample excludes 1,673 pupils in the '
                        'paper comparison. The four shares measure frequency of use. No population counts '
                        'or mother tongues are inferred.')
            elif code == 'BA' and year == 2003:
                basis, ages = 'N', '18–90'
                title = 'Bosnia and Herzegovina · South-East European Social Survey Project'
                publisher = 'Ringdal et al. · Croatian Medical Journal'
                question = 'Ethnicity · unweighted sample'
                url, sample_url = SEESSP + '#page=3', SEESSP + '#page=4'
                location = 'Table 1, p. 77, ethnicity rows. Sampling design on pp. 77–78.'
                note = ('December 2003–January 2004. The study oversampled predominantly Croat municipalities. '
                        'These shares describe the respondents only and cannot estimate national proportions.')
            elif code == 'AL':
                basis, ages = 'N', '15–49'
                title = 'Albania · Demographic and Health Survey 2008–09'
                publisher = 'INSTAT, Institute of Public Health and ICF Macro'
                question = 'Ethnicity · women only'
                url, sample_url = ALBANIA_DHS + '#page=71', ALBANIA_DHS + '#page=42'
                location = 'Table 3.1, p. 38, weighted percentages for women. Question 119, p. 360.'
                note = ('October 2008–April 2009. The percentages describe women aged 15–49. '
                        'The smaller male sample has its own weights and remains separate.')
            elif code == 'XK':
                basis, unit, ages = 'N', 'households', '23,695 residents of all ages'
                title = 'Kosovo · Demographic, Social and Reproductive Health Survey'
                publisher = 'Statistical Office of Kosovo'
                question = 'Ethnicity of household members'
                url, sample_url = KOSOVO_DHS + '#page=29', KOSOVO_DHS + '#page=27'
                location = 'Table 2.1, p. 7, total column. Sample description on p. 5.'
                note = ('November 2009. The 3,992 household interviews covered 23,695 resident members. '
                        'Percentages refer to those residents. The figures exclude emigrants and cannot '
                        'establish population totals.')
            elif code == 'KZ':
                unit, ages = 'households', 'national sample'
                title = 'Kazakhstan · Multiple Indicator Cluster Survey'
                publisher = 'Kazakhstan national statistics office and UNICEF'
                doc = f'https://mics.ipums.org/mics/resources/enum_materials_pdf/report_kz{year}a_eng.pdf'
                if year == 2010:
                    question = 'Mother tongue of the household head'
                    url = sample_url = doc + '#page=43'
                    location = 'Table HH.3, pp. 41–42, footnote 7 and question HC1b.'
                    note = ('November 2010–January 2011. Despite the combined table heading, the question '
                            'asked for the mother tongue of the household head. Rounded shares sum to 99.9%.')
                else:
                    basis = 'N'
                    question = 'Ethnicity of the household head'
                    url = sample_url = doc + '#page=52'
                    location = 'Table HH.3, pp. 11–12, footnotes 11 and 12.'
                    note = ('September–November 2015. The question asked for the ethnicity of the '
                            'household head. One missing or unknown answer rounds to 0%.')
                note += ' Weighted percentages describe households by their heads. Members are not counted individually.'
            elif code == 'MK':
                doc, page, table, dates = MACEDONIA_MICS[year]
                basis, unit, ages = 'N', 'households', 'national sample'
                title = 'North Macedonia · Multiple Indicator Cluster Survey'
                publisher = 'Government of Macedonia and UNICEF' if year == 2011 else 'State Statistical Office and UNICEF'
                question = 'Ethnicity of the household head'
                url = sample_url = doc + f'#page={page}'
                location = f'Table {table}, weighted household percentages and unweighted interview count.'
                note = (f'{dates}. Each household enters once according to the ethnicity of its head. '
                        'The shares cannot describe all household members. The separate survey of Roma '
                        'settlements is excluded.')
            elif code == 'BA':
                basis, ages = 'N', '18+'
                title = 'Bosnia and Herzegovina · National Survey of Citizens’ Perceptions'
                publisher = 'USAID · MEASURE II'
                question = 'Ethnic affiliation · adult survey sample'
                url, sample_url = NSCP + '#page=21', NSCP + '#page=16'
                location = 'Exhibit 4, sample bar, p. 13. Sample design on pp. 8–10. Question D6.'
                note = ('Adults in 87 municipalities, one answer per respondent. The main sample excludes '
                        '200 extra interviews used for comparisons between groups. The chart reports 3% '
                        'other or undeclared. The accompanying text says 5%, which would bring the total to 102%.')
            elif (code, year) == ('CH', 2015):
                ages = 'all'
                title = 'Switzerland · Structural Survey'
                publisher = 'Swiss Federal Statistical Office'
                question = 'Main languages · multiple answers allowed'
                url, sample_url = 'https://dam-api.bfs.admin.ch/hub/api/dam/assets/3902098/master#page=32', ''
                location = 'Die Bevölkerung der Schweiz 2016, p. 32, table 11, 2015 column and notes.'
                note = ('The table covers the permanent resident population. Its 8,131,033 people are the '
                        'population base. No interview total is given. Multiple responses overlap. The rounded '
                        'shares sum to 115.8% and the table prints 115.9%. German includes Swiss German. '
                        'Italian includes dialects of Ticino and Graubünden.')
            elif code == 'CH':
                basis = 'U'
                title = 'Switzerland · Language, Religion and Culture Survey'
                publisher = 'Swiss Federal Statistical Office'
                question = 'Weekly language use · multiple answers'
                url, sample_url = ELRC + '#page=10', ELRC + '#page=16'
                location = 'ELRC 2024, pp. 7–8, main languages of regular use, national column. Methods on p. 14.'
                note = ('Permanent residents aged 15+ in private households, April–June 2024. Weighted percentages '
                        'cover speaking, writing, reading or hearing a language at least weekly. The nine published '
                        'groups overlap, including German and Swiss German.')
            elif code == 'IS':
                title = 'Iceland · Íslensk menningarvog'
                question = 'Is Icelandic your mother tongue?'
                publisher = 'University of Iceland, Social Science Research Institute'
                url, sample_url = ICELAND + '#page=8', ICELAND + '#page=4'
                location = 'Figure 3 and table 1. Fieldwork in November 2009, published in January 2010.'
                ages = '18–75'
                note = (f'Nationwide telephone survey of residents aged {ages}. Nine people could not participate '
                        'because they did not speak Icelandic. Other includes all negative answers.')
            elif code == 'TR' and year in TDHS_SAMPLES:
                title = 'Türkiye · Demographic and Health Survey'
                question = 'Mother tongue · ever-married women aged 15–49'
                publisher = 'Sutay Yavuz · Hacettepe University'
                url, sample_url = TDHS, TDHS_SAMPLES[year]
                location = f'Table VI.1.2, p. 181, TDHS-{year} column, citing Koç et al.'
                ages = '15–49'
                dates = 'August–October 1993' if year == 1993 else '2003–2004'
                note = (f'Fieldwork in {dates}. Only women aged 15–49 who had ever married were interviewed. '
                        'The percentages describe this group. They cannot establish shares for the whole population.')
            elif code == 'TR' and year in (2016, 2020):
                title = 'Türkiye · TEPAV'
                question = 'Mother tongue · adults'
                publisher = 'Economic Policy Research Foundation of Turkey'
                url, sample_url = TEPAV + '#page=81', TEPAV + '#page=15'
                dates = 'May 2016' if year == 2016 else 'December 2019–February 2020'
                location = f'Figure 84, p. 80, {year} bar. Fieldwork {dates}.'
                ages = '18+'
                note = ('Face-to-face survey in 49 provinces. The chart prints percentages for Turkish and Kurdish. '
                        'Arabic and Other appear without figures, so both percentages are left blank.')
            elif code == 'BY' and year == 2020:
                title = 'Belarus · urban respondents'
                question = 'Native language · urban survey'
                publisher = 'Centre for East European and International Studies (ZOiS)'
                url, sample_url = ZOIS + '#page=17', ZOIS + '#page=5'
                location = 'Belarus at a crossroads, p. 17, text above figure 14. Methods on p. 5.'
                ages = '16–64'
                note = ('Online quota survey, 16–29 December 2020, in cities over 20,000 inhabitants. '
                        'Rounded shares. The bilingual response counts once. The later surveys allow overlapping answers.')
            elif code == 'BY':
                doc, page, figure, methods, ages, _, _ = BELARUS_FES[year]
                publisher = 'Friedrich-Ebert-Stiftung · Project Belarus'
                title = 'Belarus · urban respondents'
                question = 'Native language · urban survey with overlapping answers'
                url, sample_url = FES + doc + f'#page={page}', FES + doc + f'#page={methods}'
                location = f'Belarusian identity in {year}, figure {figure}, right column. Methods on p. {methods}.'
                scope = ('Cities with at least 20,000 residents, 2–5 November 2023.' if year == 2023 else
                         'Urban residents in the 2024 study. The survey panel changed from 2023.')
                note = (f'Online quota survey. {scope} Shares overlap. English has no published percentage for this '
                        'question. The 2020 survey counted bilingual responses separately.')
            elif year == 1999 and code in TIMSS_PUPILS:
                _, _, ages, group, scope = TIMSS_PUPILS[code]
                basis, unit = 'U', 'pupils'
                title = f'{name} · {group} · TIMSS'
                question = 'How often pupils spoke the test language at home'
                publisher = 'IEA · TIMSS International Study Center, Boston College'
                url, sample_url = TIMSS_1999 + '#page=133', TIMSS_1999 + '#page=365'
                location = ('TIMSS 1999 International Science Report, exhibit 4.2, p. 123. '
                            'Grades on p. 19, coverage on p. 353 and pupils assessed on p. 355.')
                note = (f'{scope} The sample size counts pupils assessed. The rounded percentages '
                        'describe how often pupils used the test language, regardless of their first language.')
            elif code == 'UA-HOME' or (code == 'UA' and year not in UKRAINE_WAVES):
                basis, ages = 'U', 'over 18'
                title = 'Ukraine · monitoring survey' if year == 1992 else 'Ukraine · national monitoring survey'
                question = 'Usual language at home'
                publisher = 'Institute of Sociology · National Academy of Sciences of Ukraine'
                url = 'https://i-soc.com.ua/assets/files/monitoring/dodatki2018.pdf#page=48'
                sample_url = 'https://i-soc.com.ua/assets/files/monitoring/dodatki2016.pdf#page=2'
                location = (f'2018 monitoring appendix, e6, p. 462 and residence table s13, p. 525, '
                            f'{year} column. Sample design in the 2016 appendix.')
                scope = ('Several regions have no entries in the residence table.' if year == 1992 else
                         'The residence table includes Crimea, Donetsk and Luhansk.')
                note = (f'Adults over 18. {scope} The mixed response means either language depending on '
                        'circumstances. Rounded shares can differ from 100% in total. The series averaged '
                        'about 1,800 respondents per wave. The table gives no exact sample size for this year.')
            elif (code, year) == ('RU', 1994):
                basis, ages = 'N', 'all'
                title = 'Russian Federation · 1994 microcensus'
                question = 'Nationality in the microcensus'
                publisher = 'Goskomstat of Russia · Russian Statistical Yearbook 2002'
                url = 'https://istmat.org/files/uploads/43527/rossiyskiy_statisticheskiy_ezhegodnik_2002.pdf#page=94'
                sample_url = 'https://www.demoscope.ru/weekly/knigi/ns_r16/acrobat/nr16.pdf#page=23'
                location = 'Table 5.11, p. 93, both 1994 columns. Sample design in Население России 2016, §1.3.'
                note = ('February 1994 sample of about 5% of residents. Excludes Chechnya, closed towns and '
                        'some institutions. The 23 published rates per 100,000 sum to 97.604%. The remaining '
                        '2.396% is the difference. Some categories combine groups for comparison with earlier censuses.')
            elif code == 'UA':
                _, dates, sample_path = UKRAINE_WAVES[year]
                publisher = 'Razumkov Centre'
                title = 'Ukraine · ' + ('all regions' if year == 2006 else 'surveyed areas')
                question = 'Native language'
                ages = '18+'
                url, sample_url = UKRAINE, RAZUMKOV + sample_path
                location = f'Native language table, {year} column. Fieldwork {dates} {year}.'
                if year == 2006:
                    scope = 'All regions of Ukraine.'
                elif year < 2023:
                    scope = 'Excludes Crimea and the occupied parts of Donetsk and Luhansk.'
                else:
                    scope = ('Kyiv and 22 regions, excluding occupied areas and active combat zones. '
                             'Displacement may affect the results.')
                note = f'Adults aged 18+. {scope} Naming both languages as equally native counts as one answer.'
            else:
                assert code not in sample[year]
                if year in STANDARD:
                    assert standard.pop((code, year)) == (n, values)
                sample[year][code] = n
                title, question, publisher, url, location, sample_url, note = eurobarometer(name, code, year, values)
            source = f'SV{code}{year}'
            assert source not in data['ext']
            kind = 'Ethnicity survey' if basis == 'N' else 'Language survey'
            if code == 'SM-EAST':
                kind = 'Published pupil writing'
            elif code == 'LV-RIG-EDU':
                kind = 'School report'
            data['ext'][source] = [publisher, title, kind, url, 'survey', note, location]
            p = points.setdefault(code, [name, float(roster[code]['longitude']), float(roster[code]['latitude']), []])
            # Store positive percentages, never infer counts from the interview base.
            shares = [(group_id(k, data['extraLabels']), v) for k, v in values.items() if v]
            assert len(dict(shares)) == len(shares) and shares
            ordered = [v for pair in sorted(shares, key=lambda item: -item[1]) for v in pair]
            scope = ages if unit in ('pupils', 'households', 'profiles') else 'ages ' + ages
            if ages == 'all':
                scope = 'all ages'
            p[3].append([year, basis, source, n, ordered, None, question, scope, unit])
            catalogue.append([code, year, title, question, n, publisher, url, location, sample_url, note, values])
    assert not local and not standard
    for year, sizes in sample.items():
        assert (len(sizes), sum(sizes.values())) == SAMPLES[year]
    data['countrySurveys'] = points
    return catalogue


if __name__ == '__main__':
    extract(Path(sys.argv[1]))
