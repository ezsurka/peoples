"""Record the actual tile inventory used by the automatic census map.

Run on the local, offline atlas after changes to tiling, geography or the
census tables. The map can be built with a previous outline cache. Only
the Tiles view is read here. Neither populations nor chart selection can
enter the geographic crosswalk.
"""
from collections import defaultdict
from pathlib import Path
import json
import sys
from playwright.sync_api import sync_playwright


def capture(path):
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        p=browser.new_page()
        p.context.set_offline(True)
        p.goto(Path(path).resolve().as_uri(),timeout=120000)
        p.wait_for_selector('#loading',state='hidden',timeout=120000)
        inventory=p.evaluate("""()=>{
          basis='auto';mode='c';selected=null;preferredYear=null;comparison=null;
          grouped=false;requestedStyle='area';historicTiles=false;mapStyle='area';
          const result={};
          for(const t of years){
            year=t;
            all=[];
            for(const p of censusPool(shownYears())){
              const r=choose(p,year);
              if(r)all.push({p,r,outline:boundaryFor(p,r)})
            }
            all.sort((a,b)=>b.r[3]-a.r[3]);
            planDisplay();
            result[t]=mapped.filter(a=>!nativeCensus(a.outline)).map(a=>
              [geometryID(a),censusTerritory(a.r)||''])
          }
          return result
        }""")
        browser.close()
    dates=defaultdict(list)
    for year,tiles in inventory.items():
        for key,territory in tiles:
            dates[key,territory].append(int(year))
    groups=defaultdict(list)
    for (key,territory),years in dates.items():
        groups[territory,tuple(sorted(years))].append(key)
    return [[co,ts,sorted(ids)] for (co,ts),ids in sorted(groups.items())]


if __name__=='__main__':
    data=capture(sys.argv[1])
    target=Path(sys.argv[2] if len(sys.argv)>2 else 'tile-inventory.json')
    target.write_text(json.dumps(data,separators=(',',':'),ensure_ascii=False))
    print(sum(len(ids)*len(ts) for co,ts,ids in data),'local tile-years')
