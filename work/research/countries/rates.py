"""Single percentages from published sources, separate from population counts."""

from . import group_id


def attach_rates(data, roster):
    points, catalogue = {}, []

    def add(code, country, scope, kind, question, answer, values, publisher, url, location, note):
        place = roster[code]
        title = place['name'] + ' · ' + country if '-' in code else country
        group = group_id(answer, data['extraLabels'])
        rows = []
        assert code not in data['countrySurveys'] and code not in points
        points[code] = [place['name'], float(place['longitude']), float(place['latitude']), rows]
        for year, value in values:
            source = f'CR{code}{year}'
            assert source not in data['ext'] and 0 < value <= 100
            data['ext'][source] = [publisher, title, kind, url, 'census-rate', note, location]
            rows.append([year, 'U', source, None, [group, value], None, question, scope])
            catalogue.append((code, year, title, question, answer, value, publisher, url, location, note))

    # Table 2 dates the estimates to 1894–97. Use its closing year,
    # not the 1900 publication date. The text disputes three other village
    # rows, but it agrees with the table on Lin's mixed population.
    bulgarian, albanian = 300, 300
    add('AL-LIN', 'Albania', 'Lin · 1894–1897', 'Village estimate',
        'Share classified as Albanian in Lin, 1894–1897', 'Classified as Albanian',
        [(1897, 100 * albanian / (bulgarian + albanian))],
        'Vasil Kanchov · reproduced by Spas Tashev',
        'https://voinaimir.info/wp-content/uploads/2020/06/Spas_Tashev_Bulgarski_obsthnosti_tom_1_Albania.pdf#page=219',
        'Table 2, p. 218, Ohrid district, Lin. See pp. 43–44 on the classifications.',
        'Kanchov classified 300 residents as Albanian and 300 as Bulgarian, relying mainly on language. '
        'These are historical estimates for one Ottoman village on Lake Ohrid. The map uses the end of '
        'the 1894–1897 period. The source gives no single observation year or self-reported identities.')

    # Atten uses separate categories for local bilinguals and Belgian
    # Walloons. Use only the hatched group on both charts. The first
    # classification is retrospective, never a census language answer.
    bilingual = [(1880, 206, 168 + 163), (1980, 3, 90 + 92)]
    add('LU-DON', 'Luxembourg', 'Luxembourg · two villages', 'Local language study',
        'Local bilingual Walloons as a share of residents', 'Local bilingual Walloons',
        [(year, round(100 * n / total, 1)) for year, n, total in bilingual],
        'Alain Atten · Le wallon frontalier de Doncols-Sonlez (1980)',
        'https://lucyin.walon.org/diccionairaedje/wf/S44.pdf#page=10',
        'Doncols and Sonlez, p. X, hatched groups in the two charts. See also pp. IX and XI.',
        'Atten reconstructed the 1880 figure (206 of 331 residents). There was no precise language '
        'survey then. His 1980 chart gives 3 of 182. He classified Walloons from Belgium separately. '
        'These percentages cover one group in two villages. They cannot measure all Walloon speakers.')

    # Use only the town row and the separate figure in the same report.
    # Neither the surrounding villages nor any persons-per-house multiplier
    # belong in this comparison.
    serbian_speaking, aromanian = 800, 200
    add('XK-PZR', 'Kosovo', 'Prizren · two Orthodox house counts', 'Household comparison',
        'Share of the two reported house counts', 'Aromanian houses',
        [(1887, 100 * aromanian / (serbian_speaking + aromanian))],
        'Austrian Academy of Sciences · Schmitt and Frantz, eds. (2020)',
        'https://austriaca.at/0xc1aa5572_0x003bbdc1.pdf#page=85',
        'Hickel to Kálnoky, 2 August 1887, report 18, pp. 83–86, note 219 and the Prisren (Hauptort) row.',
        'Calculated from 200 Aromanian and 800 Serbian-speaking Orthodox houses. '
        'The church list omitted houses whose tax payments were uncertain. '
        'These figures describe only the two counts in this report. They cannot establish '
        'the composition of the town or the number of people.')

    # Hanssen's local count concerns families. The 1921 birthplace table
    # above it and the separate figure about parents have different bases.
    add('DK-AAB', 'Denmark', 'Denmark · families in one town', 'Family language count',
        'Share of families speaking German', 'German-speaking families', [(1925, 20)],
        'Åbenrå Bys Historie III (1974) · Historisk Samfund for Sønderjylland',
        'https://slaegtsbibliotek.dk/2024/943061.pdf#page=158',
        'P. 155 and note on p. 260. H. P. Hanssen reported the 1925 count in Grænsevagten (1927), p. 322 ff.',
        'The figure covers families in Aabenraa. The source gives no family count or number of speakers. '
        'The other families have no separate language breakdown.')

    add('FR-FIN', 'France', 'Finistère · 300 court participants', 'Court records',
        'Use of an interpreter in court', 'Requested an interpreter', [(1890, 57)],
        'Fañch Broudic · Société d’histoire et d’archéologie de Bretagne',
        'https://m.shabretagne.com/scripts/files/6810f6cb554f39.88601515/2021_12.pdf#page=6',
        'Choléra, l’affiche bilingue du préfet Henri Monod (2021), p. 264 and note 9, '
        'citing La pratique du breton (1995), pp. 69–70.',
        'Among 300 people appearing in court in Finistère, 57% requested an interpreter. '
        'This measures language use in court only. It cannot establish how many residents '
        'spoke Breton or French. The marker is at Quimper.')

    publisher = 'INSEE · reproduced by Gérard Diwo'
    url = 'https://docnum.univ-lorraine.fr/public/UPV-M/Theses/1992/Diwo.Gerard_1.LMZ927.pdf#page=12'
    location = ('Gérard Diwo (1992), vol. 1, §2.3, p. 11, citing INSEE, Aspects particuliers '
                'des populations alsacienne et mosellane (1956), p. 14.')
    question = 'Reported ability to speak French'
    answer = 'Can speak French'
    note = ('One department only. Includes people who spoke French alone or alongside German, '
            'a regional dialect or both. The table gives rounded percentages. No department '
            'headcounts or national averages are inferred.')
    # Read each department across Diwo’s three census columns. These are
    # individual rates, never parts of a single language distribution.
    for code, values in [
        ('FR-BR', (50.2, 57.4, 65.2)),
        ('FR-HR', (54.6, 61.0, 68.2)),
        ('FR-MOS', (64.7, 74.4, 80.8)),
    ]:
        add(code, 'France', 'France · departmental census', 'Census percentage', question, answer,
            zip((1931, 1936, 1946), values, strict=True), publisher, url, location, note)
    # The author gives a fraction, not a count. The enrolment total is
    # independently checkable as 49 + 106 + 26 across three school levels.
    add('PT-POR-EDU', 'Portugal', 'Porto · 181 pupils', 'School report',
        'Portuguese as mother tongue', 'Portuguese', [(1955, 75)],
        'Der Deutsche Lehrer im Ausland',
        'https://www.aschendorff-buchverlag.de/lesen/titel/12240/datei/#page=160',
        'Volume 3 (1956), p. 144, Portugal, October 1955 enrolment.',
        'The German school in Porto reported that three quarters of its 181 pupils had '
        'Portuguese as their mother tongue. The share is approximate. No exact language '
        'counts or citywide figures are available from this report.')

    # The 2022 and 2024 estimates carry this 2016 percentage forward.
    # Only the original reporting year contributes to coverage.
    french = round(100 * 37308 / 38499, 2)
    assert french == 96.91
    add('MC', 'Monaco', 'Monaco · national estimate', 'OIF questionnaire',
        'Reported share of French speakers', 'French speakers', [(2016, french)],
        'ODSEF · Université Laval and Organisation internationale de la Francophonie',
        'https://www.odsef.fss.ulaval.ca/sites/odsef.fss.ulaval.ca/files/uploads/odsef-lfdm-2022.pdf#page=100',
        'Marcoux, Richard and Wolff (2022), Monaco, pp. 87–88. OIF questionnaire of 2017, 2016 figures.',
        'The national return reports 37,308 French speakers among 38,499 residents. '
        'It does not specify their first language or whether they spoke other languages. '
        'Later projections reuse the 2016 share and provide no new observation.')

    data['countryRates'] = points
    return catalogue
