"""Census percentages published without the counts needed for a population chart."""

from . import group_id


def attach_rates(data, roster):
    publisher = 'INSEE · reproduced by Gérard Diwo'
    url = 'https://docnum.univ-lorraine.fr/public/UPV-M/Theses/1992/Diwo.Gerard_1.LMZ927.pdf#page=12'
    location = ('Gérard Diwo (1992), vol. 1, §2.3, p. 11, citing INSEE, Aspects particuliers '
                'des populations alsacienne et mosellane (1956), p. 14.')
    question = 'Reported ability to speak French'
    answer = 'Can speak French'
    group = group_id(answer, data['extraLabels'])
    note = ('One department only. Includes people who spoke French alone or alongside German, '
            'a regional dialect or both. The table gives rounded percentages. No department '
            'headcounts or national averages are inferred.')
    # Read each department across Diwo’s three census columns. These are
    # individual rates, never parts of a single language distribution.
    points, catalogue = {}, []
    for code, values in [
        ('FR-BR', (50.2, 57.4, 65.2)),
        ('FR-HR', (54.6, 61.0, 68.2)),
        ('FR-MOS', (64.7, 74.4, 80.8)),
    ]:
        place = roster[code]
        title = place['name'] + ' · France'
        rows = []
        assert code not in data['countrySurveys'] and code not in points
        points[code] = [place['name'], float(place['longitude']), float(place['latitude']), rows]
        for year, value in zip((1931, 1936, 1946), values, strict=True):
            source = f'CR{code}{year}'
            assert source not in data['ext'] and 0 < value <= 100
            data['ext'][source] = [publisher, title, 'Census percentage', url, 'census-rate', note, location]
            rows.append([year, 'U', source, None, [group, value], None, question])
            catalogue.append((code, year, title, question, answer, value, publisher, url, location, note))
    data['countryRates'] = points
    return catalogue
