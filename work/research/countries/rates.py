"""Published and estimated percentages, separate from population counts."""

from . import group_id
from .estimates import attach_estimates


def attach_rates(data, roster):
    points, catalogue = {}, []

    def add(code, country, scope, kind, question, answer, values, publisher, url, location, note,
            *, basis='U'):
        place = roster[code]
        title = place['name'] + ' · ' + country if '-' in code and place['name'] != country else country
        assert code not in data['countrySurveys']
        # A place can have different questions and sources over time.
        rows = points.setdefault(code, [place['name'], float(place['longitude']), float(place['latitude']), []])[3]
        for year, value in values:
            source = f'CR{code}{year}'
            # Single-answer series have one label for all their dates.
            # Multi-answer rates bring a mapping of language to share.
            shares = {answer: value} if answer is not None else value
            assert source not in data['ext'] and shares and all(0 < v <= 100 for v in shares.values())
            pairs = sorted(shares.items(), key=lambda pair: -pair[1])
            groups = [(group_id(k, data['extraLabels']), v) for k, v in pairs]
            assert len(dict(groups)) == len(shares)
            data['ext'][source] = [publisher, title, kind, url, 'census-rate', note, location]
            rows.append([year, basis, source, None, [x for pair in groups for x in pair], None, question, scope])
            for label, share in pairs:
                catalogue.append((code, year, title, question, label, share, publisher, url, location, note))

    # Two independent tabulations give these totals for the historic
    # Albanian-speaking communities. Divide by the Kingdom's population
    # in the same year, never by the population of just the settlements.
    for year, speakers, total, status in (
        (1881, 83508, 28459628, 'The population denominator is the census total.'),
        (1894, 98798, 30913663, 'The denominator is the yearbook estimate. Rother cautions '
                              'that Thallóczy’s 1894 figure may be too high.'),
    ):
        add('IT-USE', 'Italy', 'Kingdom of Italy · one language group', 'Language estimate',
            'Albanian-speaking communities as a share of Italy', 'Arbëresh communities',
            [(year, round(100 * speakers / total, 2))],
            'Lulëzim Lajçi · Italian statistical yearbook',
            'https://albanica.al/gjurmealbanlogjike/en/article/download/9119/12357/15808#page=12',
            'Lajçi (1994), p. 60, note 63. Rother, Die Albaner in Süditalien, table 1. '
            'Annuario statistico italiano 1895, p. 76, table V.',
            f'The estimate compares {speakers:,} people in the historic Albanian language group '
            f'of southern Italy and Sicily with all {total:,} people in the kingdom on 31 December '
            f'{year}. {status} The sources do not describe the language of the remaining population. '
            'These figures cannot locate individual speakers.')

    # The Kingdom's special inquiries recorded selected language groups.
    # Use all census households (including collective households) as the
    # national base. The unexamined remainder has no language assignment.
    censuses = 'https://ebiblio.istat.it/digibib/Censimenti%20popolazione/'
    for year, households, municipalities, groups, volume, pages in [
        # French, German, Slavic, Albanian, Greek and Catalan rows of table XXI.
        (1901, 7027524, 183, (18958, 2272, 6781, 21554, 7362, 2055),
         '1901/ist7957cp1901_v5_Relazione_sul_metodo_di_esecuzione_e_sui_risultati_del_censimento'
         '%2BOCR_ottimizzato.pdf#page=73', '1901, vol. V, pp. XXXII and LVII, tables XIII and XXIX.'),
        (1911, 7572760, 189, (20272, 2201, 7319, 20467, 7205, 2552),
         '1911/ist7963censpop11vol7%2BOCR%2Bottimizzato.pdf#page=42',
         '1911, vol. VII, pp. 32–33, tables XXI and XXII.'),
    ]:
        ministry = ('Ministero di Agricoltura, Industria e Commercio' if year == 1901 else
                    'Ministero per l’Industria, il Commercio e il Lavoro')
        n = sum(groups)
        add('IT-USE', 'Italy', 'Kingdom of Italy · census households', 'Census percentage',
            'Households recorded using a non-Italian language or dialect',
            'Recorded households', [(year, round(100 * n / households, 2))], ministry,
            censuses + 'censpop' + volume, pages,
            f'The inquiry recorded {n:,} Italian-citizen households in {municipalities} municipalities. '
            f'The national denominator includes all {households:,} census households, including collective '
            'households. Officials targeted communities known to use other languages. A household could '
            'also speak Italian. The language of other households cannot be inferred.' +
            (' The later 1921 comparison gives 57,715. This entry uses the original 1911 table.'
             if year == 1911 else ''))

    # The old kingdom excludes both newly incorporated areas. In the two
    # regional tables leave the combined Italian/Ladin row intact and out.
    old = sum((80282, 12236, 90700, 19672, 37475, 8335))
    trentino = 195650
    giulia = 4185 + 92800 + 258944 + 1644
    present = 37142886 + 647703 + 919987
    assert old == 248700 and trentino + 426638 == 622288 and giulia + 530180 == 887753
    assert present == 38710576
    add('IT-USE', 'Italy', 'Kingdom of Italy · people present', 'Census percentage',
        'People recorded in selected language groups', 'Recorded language groups',
        [(1921, round(100 * (old + trentino + giulia) / present, 2))],
        'Istituto Centrale di Statistica del Regno d’Italia',
        censuses + 'censpop1921/VolumeII_Regioni/UBO0296435_XIX_Relazione_generale%2BOCR_ottimizzato.pdf#page=280',
        '1921, vol. XIX, pp. 37 and 268–269. Regno, Venezia Tridentina, Venezia Giulia and old borders.',
        f'The inquiry recorded {old + trentino + giulia:,} people, including {old:,} within the old borders, '
        f'{trentino:,} in Venezia Tridentina '
        f'and {giulia:,} in Venezia Giulia outside the combined Italian or Ladin category. The share uses '
        f'all {present:,} people present in the kingdom. The inquiry targeted Italian citizens in selected '
        'communities. It cannot establish the language of everyone else. Trieste is already included.')

    add('IT-USE', 'Italy', 'Italy · around 1948', 'Language estimate',
        'Estimated share speaking a minority language', 'Minority language', [(1948, 5.3)],
        'Alessandro Michelucci · Land un Sproch (2019)',
        'https://badische-heimat.de/wp-content/uploads/2021/01/LUS%E2%80%A2209%E2%80%A2-Maerz-2019.pdf#page=9',
        'La protection asymétrique des langues minoritaires en Italie, p. 9, first paragraph.',
        'Michelucci estimates that speakers of minority languages in 14 of the 19 regions accounted '
        'for 5.3% of Italy’s population around the time the Constitution took effect in 1948. '
        'He gives no survey date or breakdown by language. Speakers could also use Italian.')

    # Table date and percentage from the Andorra row. Note 207 gives
    # other language figures that cannot form an exclusive breakdown.
    add('AD-USE', 'Andorra', 'Andorra · 1975 estimate', 'Language estimate',
        'Estimated share speaking Catalan', 'Catalan', [(1975, 55)],
        'Toni Artigues i Bonet · University of Barcelona (1980)',
        'https://www.equitat.org/app/uploads/2025/03/0017_1_0_0.pdf#page=101',
        'La llengua catalana dins l’ensenyança a Eivissa, Formentera, Mallorca i Menorca, '
        'p. 97, 1975 table, Andorra, Parlen català. See note 207 on p. 141.',
        'The table estimates that 55% spoke Catalan in 1975. It leaves the separate column '
        'for ability to speak it blank. This estimate draws on earlier surveys with no single '
        'fieldwork date. The other percentages in note 207 do not form a consistent breakdown '
        'with this one. No other shares or headcounts are inferred.')

    # Each dated entry supplies independent speaker percentages. There
    # is no common survey base or evidence for a complementary category.
    source = ('https://github.com/ontologyportal/sumo/blob/'
              '8d921b5e023ece7ea75ff2aa0d555c4947397113/Languages.kif')
    sil = 'Ethnologue (SIL International) · archived in SUMO'
    add('AD-USE', 'Andorra', 'Andorra · 1986 estimates', 'Language estimates',
        'Estimated speaker shares', None, [(1986, {'Spanish': 60, 'French': 6})],
        sil, source + '#L10420-L10422',
        'Languages.kif, Andorra entries for Spanish (lines 10420–10422) and French (9837–9839).',
        'The separate estimates give 24,600 Spanish speakers and 2,400 French speakers. '
        'The printed percentages are rounded and can overlap. The Catalan entry refers to 1990. '
        'No share for Catalan or other languages is inferred for 1986.')
    add('MC', 'Monaco', 'Monaco · 1988 estimates', 'Language estimates',
        'Estimated speaker shares', None, [(1988, {'French': 58, 'Ligurian': 17, 'Provençal': 15})],
        sil, source + '#L9909-L9911',
        'Languages.kif, Monaco entries for French (lines 9909–9911), Ligurian (9715–9719) '
        'and Provençal (10225–10227).',
        'The separate estimates give 17,400 French speakers, 5,100 Ligurian speakers and 4,500 '
        'Provençal speakers. Ligurian includes Monégasque and Genoese. The shares may overlap. '
        'The 1991 source uses a different definition of French use.')
    add('SM-USE', 'San Marino', 'San Marino · 1993 estimate', 'Language estimate',
        'Estimated share speaking Sammarinese', 'Sammarinese', [(1993, 83)],
        sil, source + '#L9699-L9701',
        'Languages.kif, Emiliano-Romagnolo, San Marino entry, lines 9699–9701, citing Johnstone (1993).',
        'The historical entry gives 20,112 speakers and 83% under Emiliano-Romagnolo, '
        'naming the local variety Sammarinese. The source gives no survey method. '
        'A speaker may also use Italian. No complementary Italian share is implied.')

    add('SM-PRI', 'San Marino', 'Primary pupils · 2001–02', 'School report',
        'Mother tongue other than Italian · approximate', 'Other than Italian', [(2002, 2)],
        'European Commission against Racism and Intolerance · Council of Europe',
        'https://rm.coe.int/second-report-on-san-marino/16808b5bcd#page=14',
        'Second report on San Marino, CRI (2003) 42, paragraph 26, Access to education.',
        'Around 2% of primary pupils had a mother tongue other than Italian in 2001–02. '
        'The date marks the end of the school year. The report gives no breakdown by '
        'language and no pupil total for this figure.', basis='L')

    add('PL-RUM', 'Poland', 'Rumia · 1987–88 study', 'Local survey',
        'Identified fully as Kashubian', 'Kashubian', [(1988, 54.9)],
        'Marek Latoszek · cited in Historia Rumi w latach 1945–1990',
        'https://rumia.eu/assets/historia_rumi_II_ebook.pdf#page=70',
        'Vol. II, p. 69, note 184, citing Pomorze (1996), p. 118. Fieldwork dates in '
        'Kaszubski portret, Dziennik Bałtycki, 2 December 1991, p. 3.',
        '1988 marks the end of the 1987–88 study. The local history reports 54.9% in Rumia. '
        'It distinguishes partial Kashubian identity and gives no local sample size. '
        'This share cannot describe all of Poland or measure language use.', basis='N')

    add('LT-KLA', 'Lithuania', 'Klaipėda region · 1932', 'Regional estimate',
        'Estimated share classified as Lithuanian', 'Lithuanian', [(1932, 58.5)],
        'Mindaugas Nefas · Lithuanian University of Educational Sciences',
        'https://portalcris.vdu.lt/server/api/core/bitstreams/f5f2090b-3a07-489d-8470-ef866d391df5/content#page=79',
        'Section 5.1, p. 79, note 406, citing R. Valsonokas, Klaipėdos problema, p. 274.',
        'The author reports about 81,800 Lithuanians in the Klaipėda region in 1932. '
        'The classification of people identifying with the region was contested. '
        'The totals for the 1925 census and for 1938 refer to different years.', basis='N')

    add('LV-REG', 'Latvia', 'Latvia · 1943 register', 'Wartime registration',
        'Recorded as Latvian · Jewish residents excluded', 'Latvian', [(1943, 80.1)],
        'Pēteris Veģis · Latvian National Encyclopedia',
        'https://enciklopedija.lv/skirklis/98697-1943-gada-iedz%C4%ABvot%C4%81ju-uzskaite-Latvij%C4%81',
        '24 February 1943 registration, methodology and results, updated 27 March 2025.',
        'The Nazi occupation authorities excluded Jewish residents, prisoners of war, members of the '
        'armed forces, police and labour service, among others. This is the published share of the '
        '1,803,104 people registered. The Latvian count is rounded and other shares have inconsistent '
        'denominators. Only the Latvian percentage is shown.', basis='N')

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

    # Table date, census year and questionnaire reference year are
    # distinct. Do not treat the Senate publication as a new survey.
    add('MC', 'Monaco', 'Monaco · 1991 estimate', 'Language estimate',
        'Estimated regular users of French', 'Regular French users', [(1991, 100 * 27 / 30)],
        'Xavier Michel · Haut Conseil de la francophonie, reproduced by the French Senate',
        'https://www.senat.fr/rap/1993-1994/i1993_1994_0102_12.pdf#page=38',
        'Senate report 102, annex II, pp. 38–39, Europe, Monaco. See also p. 27.',
        'The table prepared in 1991 estimates 27,000 regular French users among 30,000 residents. '
        'Both numbers are in rounded thousands. The date identifies the estimate. '
        'The table supplies no separate fieldwork date or mother-tongue breakdown.')
    add('MC', 'Monaco', 'Monaco · 2008 census', 'Census percentage',
        'French as mother tongue', 'French', [(2008, 57.2)],
        'Organisation internationale de la Francophonie · La langue française dans le monde (2010)',
        'https://www.odsef.fss.ulaval.ca/sites/odsef.fss.ulaval.ca/files/uploads/'
        'langue_francaise_monde_integral.pdf#page=16',
        'Chapter 1, p. 16, note 6, Monaco census of 2008.',
        'The census recorded 17,808 people with French as a mother tongue. The 57.2% applies to that '
        'question only. Page 15 carries forward an older 78% estimate of French speakers. '
        'The two measures cannot be compared directly.', basis='L')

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

    navarre = 'Miguel José Izu Belloso · El régimen lingüístico de la Comunidad Foral de Navarra'
    izu = 'https://www.researchgate.net/publication/304525418_El_regimen_linguistico_de_la_Comunidad_Foral_de_Navarra'
    add('ES-NAV', 'Spain', 'Navarre · historical estimate', 'Historical estimate',
        'Estimated share with Basque as a native language', 'Native Basque speakers', [(1884, 28)],
        navarre, izu, 'P. 282, note 376, citing Arturo Campión (1884), p. 29.',
        'Campión estimated 85,000 native Basque speakers in Navarre. Izu gives their share as '
        'about 28%. This is a contemporary estimate, separate from the earlier figure of 60,000 '
        'which Campión disputed. The marker is at Pamplona.')
    add('ES-NAV', 'Spain', 'Navarre · historical reconstruction', 'Historical reconstruction',
        'Estimated share speaking Basque', 'Basque speakers', [(1935, 17)],
        'Fernando Mikelarena Peña · reconstruction from Xabier Erize',
        'https://dialnet.unirioja.es/descarga/articulo/324143.pdf#page=10',
        'La evolución demográfica de la población vascoparlante en Navarra, table 1, 1935 row.',
        'An estimate of 60,724 Basque speakers among 357,751 residents of Navarre. The table '
        'and Izu (p. 283) give 1935. The paragraph just before the table says 1936. '
        'The two dates refer to the same estimate, included once.')
    add('ES-NAV', 'Spain', 'Navarre · regional survey result', 'Published survey result',
        'Reported share speaking Basque', 'Basque speakers', [(1975, 11)],
        navarre, izu, 'P. 283, note 378, citing the 1975 Euskaltzaindia survey and the SIADECO report.',
        'Izu reports 53,340 Basque speakers in Navarre, about 11% of its population. '
        'This is a population estimate from a survey. The seven-territory total includes '
        'Navarre and is excluded here. The question and method differ from the earlier estimates.')

    # Retain only the Miranda part. The three Vimioso parishes are outside
    # the reconstructed base, and the city deduction is itself approximate.
    miranda = 8635
    add('PT-MIR', 'Portugal', 'Miranda · locally born residents', 'Historical estimate',
        'Estimated habitual use of Mirandese among locally born residents', 'Estimated Mirandese speakers',
        [(1890, round(100 * miranda / (miranda + 385 + 800)))],
        'José Leite de Vasconcellos · Estudos de philologia mirandesa, vol. I',
        'https://www.iel.unicamp.br/wp-content/uploads/2025/12/Estudos-de-philologia-mirandesa-I-texto-completo.pdf#page=81',
        'Pp. 60–61. Calculation from the 1890 population statistics, excluding the Vimioso parishes.',
        'About 88% on the author’s assumptions. He inferred 8,635 speakers from residence, '
        'excluding 385 people in Atenor and Teixeira and roughly 800 in the town. '
        'The map restores these exclusions to the base. The census supplied population figures only. '
        'The estimate omits 1,322 outside the municipality and is separate from the 1898 parish figures.')

    # Schepers estimated residence relative to a language boundary. Do
    # not turn the remainder into an estimate of individual speakers.
    add('NL-FRY', 'Netherlands', 'Friesland · residence only', 'Language area estimate',
        'Estimated share living outside the Frisian language area', 'Outside the language area',
        [(1890, round(100 * 100000 / 336000))],
        'J. B. Schepers · Tijdschrift van het Willems-Fonds',
        'https://www.dbnl.org/tekst/_tij019189701_01/_tij019189701_01_0118.php',
        'Het Nederlandsche Friesch (1897), p. 150, population at 1 January 1890.',
        'Schepers placed about 100,000 of 336,000 residents of Friesland outside the Frisian '
        'language area, including residents of the eleven towns. This rough geographical '
        'estimate measures where people lived. It cannot tell us whether they spoke Frisian. '
        'Leeuwarden marks the province.')

    # The 1956 inquiry used a separate form completed with a household
    # head. The follow-up inspection is a check, never a second sample to add.
    for marker, district, share in [('IE-BAL', 'Ballina', 11), ('IE-BEL', 'Belmullet', 19),
                                    ('IE-CAS', 'Castlebar', 58)]:
        ability = marker == 'IE-CAS'
        add(marker, 'Ireland', district + ' · Gaeltacht portion only', 'Household inquiry',
            'Residents reported to speak Irish' if ability else 'Households using Irish alone or mainly at home',
            'Reported Irish speakers' if ability else 'Irish alone or mainly', [(1956, share)],
            'Irish Central Statistics Office · cited by University of Galway',
            'https://gaeloideachas.ie/wp-content/uploads/2017/06/Staide%CC%81ar-Cuimsitheach-Teangeolai%CC%81och.pdf#page=30',
            'Staidéar Cuimsitheach Teangeolaíoch (2007), pp. 15–16, citing the 1956 Irish Language Inquiry.',
            f'Only the Gaeltacht part of {district} rural district in Mayo. Household heads answered '
            'a separate inquiry during the 1956 census. '
            + ('Includes bilingual residents. Ability differs from daily home use. ' if ability else
               'The unit is a household, regardless of how many people lived there. ')
            + 'Inspectors reported lower results on follow-up. The statistics office questioned '
            'the reliability of small-area comparisons. No district totals are inferred.')

    attach_estimates(data, roster, points, catalogue)
    for point in points.values():
        point[3].sort(key=lambda row: row[0])
    data['countryRates'] = points
    return catalogue
