"""Rebuild every historic outline from complete layer inventories.

boundary-calendar.json records the reference count per territory and date.
fit_editions.py evaluates each available finer inventory against the censuses. swiss-vintages.json records the official municipal polygon roster
by boundary vintage, including geometries retired after mergers. They
are independent of any currently loaded census observations.
"""
import json
from pathlib import Path
import tempfile
from refine_areas import inventory,match_complete,refine
from pack_refinements import combine


def main():
    choices=json.loads(Path('boundary-calendar.json').read_text())
    choices['swiss']=json.loads(Path('swiss-vintages.json').read_text())
    plan=match_complete(*inventory(),choices)
    from fit_editions import write_fits
    write_fits(plan,'boundary-fit.csv')
    with tempfile.TemporaryDirectory() as temp:
        cache=Path(temp)
        for co in sorted({v[0] for v in plan['sources'].values()}):
            data=refine(plan,[co])
            (cache/(co+'.json')).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
        output=combine(cache.glob('*.json'),True)
    Path('built/refinements.json').write_text(json.dumps(output,separators=(',',':'),ensure_ascii=False))


if __name__=='__main__':
    main()
