"""Audit default historic geometry, member uniqueness and window selection in every map."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright


root = Path(sys.argv[1] if len(sys.argv)>1 else '../index.html').resolve().parent
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for name in ('index.html', 'Poland-1921-1931.html', 'Trentino-2001-2021.html'):
        page = browser.new_page()
        page.context.set_offline(True)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto((root/name).as_uri(), timeout=120000)
        page.wait_for_selector('#loading', state='hidden', timeout=120000)
        page.evaluate("""()=>{
          initFixed();planTiling();basis='auto';mapStyle='area';requestedStyle='historic';
          historicTiles=true;preferredYear=null;offsetYear=0;
          if(historicBorders!=='auto')throw Error('Automatic outlines should be the default')
        }""")
        for width in (0, 5, 10, 20):
            result = page.evaluate("""width=>{
              grouped=width!==0;windowSize=width||10;
              const dates=grouped?[...new Set(years.map(firstYear))]:years;
              let areaCount=0,memberCount=0;
              for(const start of dates){
                const interval=grouped?years.filter(t=>firstYear(t)===start):[start];
                year=interval.at(-1);
                const rows=[];
                for(const p of censusPool(interval)){
                  const r=choose(p,year,grouped);
                  if(r)rows.push({p,r,outline:boundaryFor(p,r)})
                }
                rows.sort((a,b)=>b.r[3]-a.r[3]);
                const plan=areaPlan(rows),used=new Set(),places=new Set(),rejected=new Map();
                const tiles=poolHistoric(grouped?latestTiles(plan):plan,rejected);
                for(const tile of tiles){
                  const id=geometryID(tile),ref=fixedOutlines.get(id),r=tile.r;
                  if(used.has(id)||rejected.has(id)||!interval.includes(r[0])||
                     (tile.outline.base||tile.outline)!==ref||tile.outline!==historicOutline(id,r[0],tile)||
                     (tile.outline!==(ref.display||ref)&&(tile.edition!==r[0]||referenceOnly.has(id)))||
                     !meetsLandMinimum(tile.landShare))throw Error('Inconsistent comparison '+id+' '+start);
                  used.add(id);
                  for(const q of tile.roster||tile.parts||[tile]){
                    if(places.has(q.p)||q.r[0]!==r[0]||areaQuestion(q.r)!==areaQuestion(r))
                      throw Error('Repeated or mixed observation '+q.p[6]+' '+start);
                    places.add(q.p)
                  }
                }
                areaCount+=used.size;memberCount+=places.size
              }
              return [dates.length,areaCount,memberCount]
            }""", width)
            assert result[1]>0 and not errors, (name, width, result, errors)
            print(name, width or 'single', *result, flush=True)
        page.close()
    browser.close()
