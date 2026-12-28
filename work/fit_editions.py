"""Choose census geographies by their ability to distinguish local returns.

An eligible layer is a complete survey, never a set of reporting polygons.
Count each source place once despite multiple questions. The statistical
crosswalk stays independent of which boundaries are preferred for display.
"""
from collections import defaultdict
import math, re, csv
from pathlib import Path
import json
import shapely as geo
from collections_atlas import supplements
from fixed_areas import read

def observations():
    db={k:read(k) for k in ('census','official','regional','new_tables','ext','extraLabels','spatial')}
    supplements(db)
    return db

def projected(x,y):
    return geo.Point(1e4*x,-1e4*math.degrees(math.asinh(math.tan(math.radians(y)))))

def survey_index(plan,local):
    """Build the full spatial index before inspecting any population rows."""
    by_cell={}
    for layer,owners in plan['layers'].items():
        if plan['sources'][layer][1]=='Swiss FSO':continue
        for parent,ids in owners.items():
            for child in ids:
                assert child not in by_cell,child
                by_cell[child]=(layer,parent)
    ids=list(by_cell)
    index=geo.STRtree([local(k,None) for k in ids])
    def lookup(point):
        return [ids[i] for i in sorted(index.query(point,predicate='covered_by'))]
    return by_cell,lookup

def locality(tag,ext):
    if tag in ext:
        return ext[tag][2] in ('Settlement','Locality / municipality','Historic commune',
                               'Local committee','Town / urban settlement','Political commune')
    return not tag.startswith(('RC','HU','CZ','SK','ksh')) and tag not in ('RO2021','at','bg','bk','h41')

def territory(tag):
    # Pre-1918 Habsburg surveys span several present-day countries.
    for prefix,country in [('v','RO'),('tksk','SK'),('tksi','SI'),('tkuk','UA'),('tkva','RS'),('wYV','RS')]:
        if tag.startswith(prefix):return country
    m=re.match(r'^[+w]?([A-Z]{2})[0-9]',tag)
    return m[1] if m and m[1] not in ('RC','PM') else None

def score_surveys(plan,fixed,local,db):
    cells,containing=survey_index(plan,local)
    ref=fixed['units']
    owner=fixed['owners']
    spatial=db['spatial']['targets']
    links=db['official']['links']
    # Each source series is evaluated only within the survey's actual extent.
    # An entry can appear in both language and ethnicity tables.
    # No point representing a whole municipality is treated as a village.
    scores=defaultdict(dict)
    for p in db['census']:
        pid=p[6]
        direct=pid if pid in cells else spatial.get(pid)
        near=None
        for r in p[5]:
            year,_,tag=r[:3]
            official=links.get(pid,{}).get(tag,[None])[0]
            primary=official if official in cells else direct
            specific=official in cells or pid in cells and not official
            if not specific and not locality(tag,db['ext']):continue
            if tag=='hr00' and r[8] in db['hrUnions']:
                options=db['hrUnions'][r[8]]
            elif primary in cells:
                options=[primary]
            else:
                if near is None:near=containing(projected(p[3],p[4]))
                options=near
            for child in options:
                if child not in cells:continue
                layer,parent=cells[child]
                co,source,vintage,_=plan['sources'][layer]
                # Exclude points on the opposite side of the frontier.
                if official and official.startswith('U') and official[1:3]!=co:continue
                if territory(tag) not in (co,None):continue
                # A documented municipality remains the statistical owner.
                # Compare both tilings on the identical set of linked rows.
                target=owner.get(official,official)
                if target not in ref:target=parent
                # A return linked to several parcels is one observation.
                scores[layer,year,tag].setdefault(pid,(target,child,specific))
                break
    return scores

def decisions(plan,db,fixed,local):
    scores=score_surveys(plan,fixed,local,db)
    report=[]
    for layer,(_,source,vintage,dates) in sorted(plan['sources'].items()):
        if source=='Swiss FSO':
            dates[:]=[vintage]
            continue
        dates.clear()
        batches=defaultdict(dict)
        for (k,t,tag),entries in sorted(scores.items()):
            if k!=layer:continue
            for pid,entry in entries.items():
                if pid not in batches[t] or entry[2]:batches[t][pid]=entry
        for t,entries in batches.items():
            fine=len({cell for _,cell,_ in entries.values()})
            coarse=len({unit for unit,_,_ in entries.values()})
            explicit=sum(native for _,_,native in entries.values())
            sources=sorted(tag for k,y,tag in scores if k==layer and t==y)
            if fine>coarse:
                dates.append(t)
                plan['calendars'][layer.split('|')[0]].setdefault(str(t),coarse)
            report.append((layer,t,len(entries),fine,coarse,explicit,t in dates,' '.join(sources)))
    return report

def write_fits(plan,path):
    with Path(path).open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['territory','inventory','vintage','census','matched_places','fine_cells',
                      'reference_areas','direct_links','use_fine','source_series'])
        for layer,*row in plan['fits']:
            out.writerow([*layer.split('|'),*row])
