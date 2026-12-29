"""Published language percentages with no headcounts for a population chart."""

from . import group_id


def attach_rates(data, roster):
    points, catalogue = {}, []

    def add(code, country, scope, kind, question, answer, values, publisher, url, location, note):
        place = roster[code]
        title = place['name'] + ' · ' + country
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

    # Hanssen's local count concerns families. The 1921 birthplace table
    # above it and the separate figure about parents have different bases.
    add('DK-AAB', 'Denmark', 'Denmark · families in one town', 'Family language count',
        'Share of families speaking German', 'German-speaking families', [(1925, 20)],
        'Åbenrå Bys Historie III (1974) · Historisk Samfund for Sønderjylland',
        'https://slaegtsbibliotek.dk/2024/943061.pdf#page=158',
        'P. 155 and note on p. 260. H. P. Hanssen reported the 1925 count in Grænsevagten (1927), p. 322 ff.',
        'The figure covers families in Aabenraa. The source gives no family count or number of speakers. '
        'The other families have no separate language breakdown.')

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
    data['countryRates'] = points
    return catalogue
