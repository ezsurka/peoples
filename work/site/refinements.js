// These sources supply complete boundaries for each census. Index the
// whole vintage, including predecessors without a code after a split.
const nativeCensus=g=>g?.co==='GB'||g?.co==='IE'||g?.unit?.startsWith('DCZ');
function prepareVintages(){
  const grouped=new Map();
  if(!db.official.unions)return grouped;
  for(const [key,g] of officialOutlines){
    if(!nativeCensus(g)||key.startsWith('Z'))continue;
    const owner=fixedID(key);
    if(!grouped.has(owner))grouped.set(owner,new Map());
    const dates=grouped.get(owner);
    for(const [t,local] of outlines.get(key)){
      if(!dates.has(t))dates.set(t,[]);
      dates.get(t).push(local)
    }
  }
  return grouped
}
function indexVintages(g,dates,include){
  g.territory=g.co;
  g.editions=new Map();
  for(const [t,locals] of dates){
    const union=db.official.unions[g.fixedID]?.[t];
    const tiles=union?.[0]||[locals[0].unit];
    if(tiles.length!==locals.length)throw Error('Incomplete boundary inventory '+g.fixedID);
    const paths=union?.[1]?union[1].map(rings=>polygon(rings,g.fixedID)):
      union?g.paths:locals[0].paths;
    const shape={...g,base:g,year:t,paths,code:locals.map(item=>item.code).join(' + '),
      fineTiles:union?tiles:null,annual:true};
    g.editions.set(t,{shape});
    for(const f of paths)cellsIn({l:f.a,r:f.c,t:f.b,b:f.d},include)
  }
}

// The drawing preference never changes statistical membership.
let historicBorders=$('finer').value;
const editionCache=new Map();
const compoundEditions=new Map();

// Select a stable label across editions even when the administrative
// seat's local tile belongs to another area.
function indexHistoricLabels(){
  const owners=new Map();
  // Cells that change owner cannot supply a stable name.
  for(const edition of tileOwners.values())for(const [k,id] of edition){
    owners.set(k,owners.has(k)&&owners.get(k)!==id?null:id)
  }
  for(const [id,g] of fixedOutlines){
    if(g.common||!g.editions||nativeCensus(g))continue;
    const seat=historicSeat(id,g),key=seat[6];
    // A borrowed polygon containing a point is insufficient evidence.
    // Use the tile ID or the gazetteer's checked name link.
    const original=db.spatial.named[key]&&!owners.has(key)?db.spatial.targets[key]:key;
    if(!owners.has(original)||owners.get(original)===id)continue;
    const retained=new Set();
    for(const v of g.editions.values())for(const k of v.tiles||[]){
      if(owners.get(k)===id)retained.add(k)
    }
    if([...retained].some(k=>db.refinements.cellNames?.[k]===seat[0]))continue;
    const choices=[];
    for(const k of [...retained].sort()){
      const p=historicSeat(k,comparisonOutline(k));
      if(!p||!p[0]||p[0]==='?'||p[0].startsWith('GISta area '))continue;
      // A separately mapped side of a divided settlement can still
      // carry the original name. Otherwise follow partition.py's
      // historical population ranking, breaking ties by tile ID.
      const priority=p===seat?2:p[0]===seat[0]?1:0;
      const size=p[5].reduce((n,r)=>r[0]<=1910?Math.max(n,r[3]):n,0);
      choices.push({p,priority,size})
    }
    // With no named local remainder, the reference tile keeps its name.
    const best=choices.sort((a,b)=>b.priority-a.priority||b.size-a.size)[0]?.p;
    if(best&&best!==seat)g.labelPlace=best
  }
}

function indexRefinements(g,include){
  const variants=db.refinements?.areas[g.fixedID];
  if(!variants)return;
  g.editions=new Map();
  for(const entry of variants){
    const [dates,source,vintage,cells,parts,bounds,cut,region]=entry;
    const variant={source,vintage,cells,tiles:source?cells:null,parts,cut};
    g.territory=region;
    // A one-cell union has no duplicated rings. Its local edge repair
    // can vary by year even when the bounding box and ID do not.
    const fills=parts?db.borderFills?.areas[g.fixedID]:db.borderFills?.local[cells[0]];
    const repaired=fills&&new Map();
    for(const t of dates){
      const fill=fills?.find(v=>v[0].includes(t));
      if(fill&&!repaired.has(fill)){
        const [l,top,r,b]=fill[2];
        cellsIn({l:l/1e4,t:top/1e4,r:r/1e4,b:b/1e4},include);
        repaired.set(fill,{...variant,parts:parts?fill[1]:null,cut:true})
      }
      g.editions.set(t,fill?repaired.get(fill):parts?variant:{...variant});
      if(cells.length>1)addCandidate(compoundEditions,t,g)
    }
    const [l,t,r,b]=bounds;
    cellsIn({l:l/1e4,t:t/1e4,r:r/1e4,b:b/1e4},include)
  }
}
// A reviewed district can span many reference units. The anchor's own
// edition is insufficient. Require a complete grid of the same vintage.
function indexGroupSurveys(){
  for(const [id,g] of fixedOutlines){
    if(!g.common||g.components.length===1&&g.components[0]===id)continue;
    g.groupSurveys=new Map();
    const members=g.components.map(k=>fixedOutlines.get(k));
    if(!members.every(ref=>ref?.editions))continue;
    for(const [t,{source,vintage}] of members[0].editions){
      if(!source)continue;
      const versions=members.map(ref=>ref.editions.get(t));
      if(!versions.every(v=>v?.source===source&&v.vintage===vintage))continue;
      const cells=versions.flatMap(v=>v.cells);
      g.territory=g.co;
      g.groupSurveys.set(t,{source,vintage,cells,tiles:cells,members,cut:versions.some(v=>v.cut)})
    }
  }
  // A dated member may extend beyond the fixed district at the edge of a
  // viewport. Include its district in the timeline and hit-test index.
  for(const refs of fixedCells.values())for(const ref of refs){
    const group=fixedOutlines.get(commonID(ref.fixedID));
    if(group?.groupSurveys?.size&&!refs.includes(group))refs.push(group)
  }
}
function windowEdition(country,t){
  const start=firstYear(t);
  const table=db.refinements.calendars[country];
  if(!table||!country)return t;
  if(preferredYear!=null&&firstYear(preferredYear)===start&&table[preferredYear])return preferredYear;
  const key=country+'|'+start+'|'+windowSize;
  if(editionCache.has(key))return editionCache.get(key);
  // Only an empty outline lacks a census date of its own.
  let date=start,most=0;
  for(let y=start;y<start+windowSize;y++){
    if(table[y]>=most){date=y;most=table[y]}
  }
  editionCache.set(key,date);
  return date
}
function surveyFit(territory,source,vintage,t){
  return db.refinements.fits[[territory,source,vintage,t].join('|')]
}
function finerInventory(g,t,version,tile){
  const cells=version.cells||version.shape?.fineTiles;
  if(!cells)return false;
  // Compare the same places on both grids. Keep shared survey edges,
  // including one-cell neighbours, where the census uses that grid.
  const fit=version.source&&surveyFit(g.territory,version.source,version.vintage,t);
  const finer=fit&&fit[0]>fit[1];
  if(!tile)return finer;
  if(!finer&&cells.length<2)return false;
  // A new inventory or a union of official units may lack a regional
  // score. Two distinct reporting cells prove the gain locally. Several
  // records on one cell or one return covering several parcels do not.
  let first;
  for(const {p,r} of tile.parts||[tile]){
    const cell=reportingCells(p,r).find(k=>cells.includes(k));
    if(!cell)continue;
    if(finer||first&&cell!==first)return true;
    first=cell
  }
  // Some censuses publish both a whole-area total and a finer local
  // breakdown. Use the latter for geometry only, never add it to the total.
  if(!finer||!g.common)return false;
  const question=areaQuestion(tile.r);
  return cells.some(k=>{
    for(const p of localContributors.get(k)||[])for(const r of p[5]){
      if(r[0]===t&&areaQuestion(r)===question&&!parallelReturns.has(r)&&
         tableEligible(r,'area')&&resolutionVisible(r,'area')&&reportingCells(p,r).includes(k))return true
    }
    return false
  })
}
function historicOutline(id,t,tile=null){
  const g=fixedOutlines.get(commonID(id)),reference=g?.display||g;
  const version=(g?.groupSurveys||g?.editions)?.get(t);
  if(!version||historicBorders==='fixed'||referenceOnly.has(g.fixedID))return reference;
  if(version.members?.some(ref=>referenceOnly.has(ref.fixedID)))return reference;
  if(historicBorders==='auto'&&!finerInventory(g,t,version,tile))return reference;
  return surveyEdition(g,t,version)
}
function unreportedOutline(id){
  const g=fixedOutlines.get(id);
  return historicOutline(id,grouped&&g.territory?windowEdition(g.territory,year):year)
}
// The Tiles background uses the actual local inventory, independently
// of the comparison layer and its display preference.
function surveyEdition(g,stamp,version=g.editions.get(stamp)){
  const id=g.fixedID;
  if(!version)return g;
  if(!version.shape){
    const {parts,source,vintage,tiles,cells,cut,members}=version;
    let paths;
    if(members){
      const shapes=members.map(ref=>surveyEdition(ref,stamp));
      if(shapes.flatMap(s=>s.paths).filter(deferShape).length){
        repeatPlan=true;
        return g.display||g
      }
      paths=mapPolygons(id,polygonClipping.union(...shapes.map(s=>s.paths.map(clippingPolygon))))
    }else paths=parts?parts.map(rings=>polygon(rings,id)):areaShape(cells[0],[stamp]).paths;
    version.shape={...g,base:g,source:source||g.source,year:source?vintage:g.year,
      fineTiles:tiles||(cells.length>1?cells:null),localCells:cells,paths,trimmed:cut};
    delete version.parts
  }
  return version.shape
}
function drawEdition(tile){
  // Even within a window adjacent areas can have different census dates.
  const t=tile.r[0],outline=historicOutline(tile.comparisonID,t,tile);
  tile.outline=outline;
  if(outline.common&&tile.landShare<.95)tile.partial=true;
  if(outline.localCells||outline.annual)tile.edition=t;
  return tile
}
function refinedLabel(g){
  const count=g.fineTiles.length;
  const source=g.year==null?'Modern cadastre':g.year+' '+g.source;
  return count>1?count+' local tiles · '+source:'Local tile · '+source
}
function namesakeRule(km=db.refinements.namesakeKm){
  return tr('A matching full name within {km} km takes priority over land overlap.').replace('{km}',km)
}
function refinedDescription(g,edition){
  const n=g.fineTiles.length;
  if(nativeCensus(g))return 'The outline combines '+n+' local boundaries from this census. The area ID follows the same group through splits and mergers.';
  if(!g.base?.editions?.get(edition)?.source&&!g.base?.groupSurveys?.has(edition))
    return nameLanguage==='en'?'The outline joins the local units for '+edition+'. Only recorded returns count toward the population.':tr('Historic Tiles join local boundaries.');
  if(nameLanguage!=='en')return tr('Historic Tiles join local boundaries.')+' '+namesakeRule();
  const fit=surveyFit(g.territory,g.source,g.year,edition);
  const reason=fit?'Across this survey in '+edition+', the same places occupy '+fmt(fit[0])+' local tiles or '+fmt(fit[1])+' reference areas. ':'';
  const year=edition||'this census';
  return reason+'The outline joins the local cells from Tiles for '+year+'. '+namesakeRule()+' Each cell contributes land to one area. Only recorded returns count toward the population.'+
    (g.trimmed?' The outline follows the modern national border.':'')
}
