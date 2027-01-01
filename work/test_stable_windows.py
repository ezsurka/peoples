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
        if name=='index.html':
            # The Coverage tables publish 1, 10 and 20 years. Apply the
            # same independent grid and parcel checks to the five-year UI.
            audit = page.evaluate_handle((Path(__file__).parent/'research/map_audit.js').read_text())
            audit.evaluate("a=>a.period(5,'auto')")
            audit.dispose()
        page.evaluate("""()=>{
          initFixed();planTiling();basis='auto';mapStyle='area';requestedStyle='historic';
          historicTiles=true;preferredYear=null;offsetYear=0;
          if(historicBorders!=='auto')throw Error('Automatic outlines should be the default');
          // Include land with no return. A survey correction may only
          // transfer a parcel between owners in that survey and year.
          const before=new Set(),after=new Set();
          for(const [id,g] of fixedOutlines)for(const [t,v] of g.drawings||[]){
            if(v?.series){
              if(v.cells.some(k=>tileOwners.get(t)?.has(k)))throw Error('Reused owned cell '+id+' '+t);
              continue
            }
            const old=g.editions.get(t),prefix=[t,g.territory,old.source,old.vintage].join('|')+'|';
            if(!v&&inRegionalSurvey(id))throw Error('Emptied a surveyed area '+id+' '+t);
            for(const k of old.cells)before.add(prefix+k);
            for(const k of v?.cells||[]){
              if(after.has(prefix+k))throw Error('Duplicate transferred cell '+k+' '+t);
              after.add(prefix+k)
            }
          }
          if(before.size!==after.size||[...before].some(k=>!after.has(k)))
            throw Error('A transfer changed the survey inventory')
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
                const plan=areaPlan(rows),used=new Set(),places=new Set(),rejected=new Map(),claimed=new Set();
                const tiles=poolHistoric(grouped?latestTiles(plan):plan,rejected);
                if(!db.chapter&&width===20&&start===1920){
                  // Both dated lists use the same 1910 survey. The more
                  // complete crosswalk retains two independent communes.
                  for(const [id,cells] of [['URO21_65099','M5404018'],['URO21_60026','M6201009,M6201015']]){
                    const area=tiles.find(a=>geometryID(a)===id);
                    if(area?.outline.localCells?.join()!==cells)throw Error('Missing local parcels '+id)
                  }
                }
                for(const tile of tiles){
                  const id=geometryID(tile),ref=fixedOutlines.get(id),r=tile.r;
                  const stamp=tile.grid?.stamp??tile.annualStamp??r[0];
                  if(used.has(id)||rejected.has(id)||!interval.includes(r[0])||
                     (tile.outline.base||tile.outline)!==ref||tile.outline!==historicOutline(id,r[0],tile)||
                     (tile.outline.pointOnly?tile.outline.paths.length||tile.edition!=null:
                       tile.outline!==(ref.display||ref)&&tile.edition!==stamp)||
                     !meetsLandMinimum(tile.landShare)&&!(tile.namesakeCoverage&&tile.landShare>0&&
                       reportingNamesake(id,tile.parts||[tile])))throw Error('Inconsistent comparison '+id+' '+start);
                  const v=drawingVersion(ref,stamp,tile),fit=v?.source&&surveyFit(ref.territory,v.source,v.vintage,stamp);
                  if(tile.grid?.name==='local'&&tile.outline!==(ref.display||ref))throw Error('Coarse grid '+id);
                  if(tile.grid?.name==='early'&&tile.grid.matched<.75*tile.grid.total)throw Error('Sparse grid '+id);
                  if((tile.grid?.name==='early'||!tile.grid&&fit&&fit[2].includes(r[2]))&&!tile.outline.pointOnly&&
                     (tile.edition!==stamp||tile.outline.year!==(tile.grid?.year??v.vintage)||
                       tile.outline.source!==(tile.grid?.source??v.source)))
                    throw Error('Mixed survey '+id+' '+r[0]);
                  if(v?.source)for(const cell of tile.outline.fineTiles||[]){
                    const k=[v.source,v.vintage,cell].join('|');
                    if(claimed.has(k))throw Error('Repeated survey cell '+k);
                    claimed.add(k)
                  }
                  used.add(id);
                  for(const q of tile.roster||tile.parts||[tile]){
                    if(places.has(q.p)||q.r[0]!==r[0]||areaQuestion(q.r)!==areaQuestion(r))
                      throw Error('Repeated or mixed observation '+q.p[6]+' '+start);
                    places.add(q.p)
                  }
                }
                // Check the final map as well as the reference crosswalk.
                // Survey clipping at a frontier may remove land, but an
                // automatic union must never add land outside its inputs.
                drawHistoricLayout(tiles,localLayout());
                const usedInputs=new Set();
                for(const a of tiles){
                  const parts=a.drawnFrom;
                  for(const q of parts){
                    if(usedInputs.has(q))throw Error('Reused input '+geometryID(q));
                    usedInputs.add(q)
                  }
                  if(!parts.length){
                    if(!a.outline.pointOnly||a.outline.paths.length)
                      throw Error('Shape without inputs '+geometryID(a));
                    continue
                  }
                  if(parts.length===1&&parts[0].outline.paths===a.outline.paths)continue;
                  const share=landIntersection(a.outline,parts.map(q=>q.outline),v=>v);
                  if(!(share>=.99999999))
                    throw Error('Outside Tiles '+geometryID(a)+' '+start+' '+share)
                }
                // Where separate returns meet a regional village survey,
                // check the entire shared perimeter in drawing coordinates.
                // Each year may have a different set of reporting neighbours.
                if(!width&&!db.chapter){
                  const national=tiles.filter(a=>mapTerritory(a)==='RO'&&
                    !inRegionalSurvey(geometryID(a))&&a.outline.source==='GISCO'&&
                    (a.parts||[a]).some(({p,r})=>localSource(p,r,boundaryFor(p,r))===geometryID(a)));
                  const land=occupiedLand(national);
                  for(const a of tiles){
                    const id=geometryID(a);
                    if(mapTerritory(a)!=='RO'||!inRegionalSurvey(id)||a.outline.source!=='GISta')continue;
                    const paths=land.nearby(a.outline);
                    if(paths.length&&landIntersection(a.outline,[{paths}],v=>v)>1e-8)
                      throw Error('Survey crosses a neighbouring census boundary '+id+' '+start)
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
