"""Check the matching order and distance ceiling independently of the browser."""
import json
from pathlib import Path
from spatial import named_area,names_by_area
from refine_areas import NAMESAKE_KM


def point(name,x,alias=''):
    return [name,alias,'',x,47,[],'location']


lookup=names_by_area({'m':point('Felsőpatak',20,'Pârâu'),
                      'n':point('Felsopatak',20.06),
                      'other':point('Patak',20.008)})
assert named_area(point('FELSŐPATAK',20.058),lookup,{'n'})[:2]==('m','exact')
assert named_area(point('Felsopatak',20.001),lookup,{'m'})[:2]==('n','exact')
assert named_area(point('Parau',20.12),lookup,{'other'})[:2]==('m','accent')
assert named_area(point('Other',20.05,'Pârâu'),lookup,{'other'})[:2]==('m','exact')
assert named_area(point('Pârâu',20.14),lookup,{'other'}) is None
# The wider radius applies to joining tiles to a historic area. Retain the
# separate point-to-polygon check above for the source settlement register.
assert NAMESAKE_KM==20
assert named_area(point('Pârâu',20.26),lookup,{'other'},max_km=NAMESAKE_KM)[:2]==('m','exact')
assert named_area(point('Pârâu',20.27),lookup,{'other'},max_km=NAMESAKE_KM) is None
assert named_area(point('Alsópatak',20),lookup,{'other'}) is None
assert named_area(point('Іванівка',20),lookup,{'other'}) is None
assert named_area(point('Patak',20.12),lookup,set())[:2]==('other','exact')
s=json.loads(Path('built/spatial.json').read_text())
assert not any(k in s['targets'] for k in ('M3717018','M3717015','CZ3063187','CZ3064689','CZ3073911','CZ3073668'))
assert s['targets']['SK3059870']=='M2203004' and s['named']['SK3059870'][0]=='exact'
assert s['targets']['UA690926']=='GAL5047' and s['named']['UA690926'][0]=='accent'
assert s['targets']['RO679640']=='M6204004' and 'RO679640' not in s['named']
assert all(k not in s['named'] for k in ('BA3203651','BA3203655','BA3203645'))
assert all(k in s['targets'] and method in ('exact','accent') and 0<=km<=10
           for k,(method,km) in s['named'].items())
print('Nearby exact and accent matches, aliases, distance, different names and border homonyms passed')
