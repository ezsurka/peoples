// These sources supply complete boundaries for each census. Index the
// whole vintage, including predecessors without a code after a split.
const nativeCensus=g=>g?.co==='GB'||g?.co==='IE'||g?.unit?.startsWith('DCZ');
const finerVintages=new Set();
const annualGrids=new Map();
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
    // One-to-one district series can also win by survey age.
    if(tiles.length>1)finerVintages.add(g.source+'|'+t);
    const key=g.co+'|'+g.source;
    if(!annualGrids.has(key))annualGrids.set(key,new Map());
    const editions=annualGrids.get(key);
    if(!editions.has(t))editions.set(t,{year:t,size:0,owners:new Set()});
    const layer=editions.get(t);
    layer.size+=tiles.length;
    layer.owners.add(g.fixedID);
    const paths=union?.[1]?union[1].map(rings=>polygon(rings,g.fixedID)):
      union?g.paths:locals[0].paths;
    const shape={...g,base:g,year:t,paths,code:locals.map(item=>item.code).join(' + '),
      fineTiles:union?tiles:null,annual:true};
    g.editions.set(t,{shape});
    for(const f of paths)cellsIn({l:f.a,r:f.c,t:f.b,b:f.d},include)
  }
}
// Annual boundary files are alternatives only where their reporting
// rosters agree. Older, unrelated administrations remain independent.
function nativeStamp(g,t,asWindow){
  if(!asWindow||!g||!officialFirst)return t;
  const layers=annualGrids.get(g.co+'|'+g.source),base=layers?.get(t);
  if(!base)return t;
  if(!base.peers)base.peers=[...layers.values()].filter(q=>q.owners.size===base.owners.size&&
    [...base.owners].every(id=>q.owners.has(id))).sort((a,b)=>b.size-a.size||olderGrid(a,b));
  return base.peers.find(q=>firstYear(q.year)===firstYear(t))?.year??t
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
// A matched comparison can have no precomputed union, for example when
// the original polygon lacks a later code. Collect all claims before
// choosing a drawing. The order of the rows must never decide ownership.
const unmatchedSurveys=new Map(),surveyBySeries=new Map();
function plannedSurvey(region,t,src){
  if(!surveyBySeries.size)for(const [key,[,,series]] of Object.entries(db.refinements.fits)){
    const [country,source,vintage,date]=key.split('|');
    for(const s of series){
      const id=[country,date,s].join('|');
      surveyBySeries.set(id,surveyBySeries.has(id)?null:{source,year:+vintage})
    }
  }
  return surveyBySeries.get([region,t,src].join('|'))
}
function recordSurveyCell(owner,cell,r){
  const [t,,src]=r,plan=tilePlans.get(r);
  const level=areaLevel(db.frontiers.divided?.[cell]?.[0]||cell);
  const district=db.common?.districts[owner]?.[0]===cell||isDistrict(r)&&level;
  if(!district&&officialOutlines.has(cell))return;
  if(plan?.region.startsWith('v')&&!inRegionalSurvey(owner))return;
  const region=comparisonOutline(owner)?.co;
  const local=cell?comparisonOutline(cell):
    plan?.choice.name==='early'&&plannedSurvey(region,t,src);
  if(!local)return;
  const fit=surveyFit(region,local.source,local.year,t);
  // An unmatched district may supply a footprint only when districts
  // won the complete inventory. A village fit cannot promote a district.
  const outer=plan?.choice.name==='outer';
  if(level&&!outer&&!district)return;
  if(!district&&!outer&&!fit?.[2].includes(src))return;
  if(!unmatchedSurveys.has(t))unmatchedSurveys.set(t,{areas:new Map(),claims:new Map()});
  const {areas,claims}=unmatchedSurveys.get(t);
  if(!areas.has(owner))areas.set(owner,{source:local.source,vintage:local.year,series:new Set(),ids:new Set()});
  const entry=areas.get(owner);
  if(entry.source!==local.source||entry.vintage!==local.year)return;
  if(district)entry.district=true;
  entry.series.add(src);
  if(!cell)return;
  entry.ids.add(cell);
  addCandidate(claims,cell,owner)
}
function indexDrawing(g,t,drawing,added){
  (g.drawings??=new Map()).set(t,drawing);
  for(const k of added){
    for(const f of areaShape(k,[t]).paths)cellsIn({l:f.a,r:f.c,t:f.b,b:f.d},key=>{
      const refs=fixedCells.get(key)||[];
      if(!refs.includes(g))refs.push(g);
      fixedCells.set(key,refs)
    })
  }
}
function completeSurveyDrawings(){
  for(const [t,{areas,claims}] of unmatchedSurveys){
    // A table reporting a city just once can still have an established
    // whole-city union on this same survey. Keep its non-reporting cells.
    for(const [owner,entry] of areas){
      const {source,vintage,ids}=entry;
      const g=fixedOutlines.get(owner);
      if(!g?.editions||!ids.size)continue;
      const same=[...g.editions].filter(([date,v])=>v.source===source&&v.vintage===vintage);
      const cells=same[0]?.[1].cells;
      if(!cells||![...ids].every(k=>cells.includes(k))||same.some(([,v])=>v.cells.join()!==cells.join()))continue;
      if(cells.some(k=>tileOwners.get(t)?.has(k)||claims.has(k)&&
          (claims.get(k).size!==1||!claims.get(k).has(owner))))continue;
      entry.union=same[0][0];
      for(const k of cells){
        ids.add(k);addCandidate(claims,k,owner)
      }
    }
    for(const [owner,{source,vintage,series,ids,union,district}] of areas){
      const g=fixedOutlines.get(owner);
      if(!g||!district&&drawingVersion(g,t)?.source||nativeCensus(g))continue;
      const cells=[...ids].filter(k=>!tileOwners.get(t)?.has(k)&&claims.get(k).size===1).sort();
      const drawing={source,vintage,series,cells,tiles:cells};
      if(union&&cells.length===ids.size)drawing.union=union;
      // The reference still owns its complete return and its history.
      // Shared land cannot become a second independently filled polygon.
      if(!cells.length)drawing.shape={...g,base:g,source:null,year:null,pointOnly:true,paths:[]};
      indexDrawing(g,t,drawing,drawing.union?[]:cells)
    }
  }
  unmatchedSurveys.clear()
}
// Keep the geographic correction separate from tileOwners, which is also
// used to resolve the census roster, labels and reporting-land denominator.
// Each dated local cell leaves and enters a drawing in the same operation.
const surveyTransfers=new Map(),surveyPerimeters=new Map();
function indexSurveyTransfers(transfers,reports){
  for(const [t,units] of reports){
    const changes=new Map();
    for(const [cell,move] of transfers.get(t)||[]){
      if(!move)continue;
      const {from,owner}=move;
      if(!changes.has(from))changes.set(from,new Map());
      changes.get(from).set(cell,owner)
    }
    surveyTransfers.set(t,{changes,units})
  }
  if(fixedOutlines.size)applySurveyTransfers()
}
function applySurveyTransfers(){
  for(const [t,{changes,units}] of surveyTransfers){
    const revised=new Map(),edges=new Set();
    function cellsOf(g){
      if(!revised.has(g))revised.set(g,new Set(g.editions.get(t).cells));
      return revised.get(g)
    }
    for(const [from,moves] of changes){
      const g=fixedOutlines.get(from),v=g?.editions?.get(t);
      if(!v?.source||g.common)continue;
      // A reporting unit needs land. An unreported predecessor can
      // transfer all its cells. At a survey edge an independent return
      // can use its own geography once its last borrowed cell leaves.
      if(moves.size===v.cells.length&&units.has(from)&&
          (units.get(from)!=='separate'||!v.cells.every(inRegionalSurvey)))continue;
      for(const [cell,id] of moves){
        const dest=fixedOutlines.get(id),next=dest?.editions?.get(t);
        if(!next||dest.common||dest.territory!==g.territory||
            v.source!==next.source||v.vintage!==next.vintage)continue;
        if(!cellsOf(g).delete(cell))continue;
        cellsOf(dest).add(cell);
        // A link across the edge of two inventories cannot move that
        // edge. Reserve the other dataset's complete reference territory.
        if(!inRegionalSurvey(from)&&inRegionalSurvey(cell))edges.add(g)
      }
    }
    for(const [g,set] of revised){
      const v=g.editions.get(t),cells=[...set].sort();
      const added=cells.filter(k=>!v.cells.includes(k)),removed=v.cells.filter(k=>!set.has(k));
      let drawing={source:v.source,vintage:v.vintage,cut:v.cut,cells,tiles:cells,added,removed};
      if(cells.length)edges.delete(g);
      if(!cells.length){
        if(units.has(g.fixedID))drawing=null;
        else drawing.shape={...g,base:g,paths:[]}
      }
      indexDrawing(g,t,drawing,added)
    }
    // Protect the full perimeter, including neighbours which never
    // exchanged a census member. Only compare coexisting inventories
    // in the same country. Never use a political line to divide a count.
    const countries=new Set();
    for(const id of units.keys())if(inRegionalSurvey(id)){
      const g=fixedOutlines.get(id);
      if(g?.editions?.get(t)?.source)countries.add(g.co)
    }
    if(!countries.size)continue;
    for(const [id,kind] of units){
      if(kind!=='separate'||inRegionalSurvey(id))continue;
      const ref=fixedOutlines.get(id);
      if(ref&&countries.has(ref.co)&&!ref.common&&!drawingVersion(ref,t)?.source)edges.add(ref)
    }
    for(const co of countries){
      const refs=[...edges].filter(g=>g.co===co).map(outline=>({outline}));
      if(refs.length)surveyPerimeters.set(co+'|'+t,{...occupiedLand(refs),cache:new WeakMap()})
    }
  }
  surveyTransfers.clear()
  completeSurveyDrawings()
}
function drawingVersion(g,t,tile=null){
  if(g?.drawings?.has(t)){
    const v=g.drawings.get(t);
    if(!tile||!v?.series||v.series.has(tile.r[2])||
        (tile.roster||tile.parts)?.some(q=>v.series.has(q.r[2])))return v
  }
  return (g?.groupSurveys||g?.editions)?.get(t)
}
function finerInventory(g,t,version,tile){
  if(version.series||version.source==='Swiss FSO')return true;
  if(version.shape?.annual)return finerVintages.has(g.source+'|'+t)||t<g.year;
  const cells=version.cells||version.shape?.fineTiles;
  if(!cells)return false;
  // Compare the same places on both grids. Keep shared survey edges,
  // including one-cell neighbours, where the census uses that grid.
  const fit=version.source&&surveyFit(g.territory,version.source,version.vintage,t);
  const finer=fit&&fit[0]>fit[1];
  if(!tile)return finer;
  // The fit is measured for a complete census dataset. Apply the result
  // to all its members, including a commune reported as a single total.
  // Another series meeting this one at the border has its own inventory.
  if(finer&&(fit[2].includes(tile.r[2])||
    (tile.roster||tile.parts)?.some(q=>fit[2].includes(q.r[2]))))return true;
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
  if(historicBorders==='fixed')return reference;
  if(historicBorders==='auto'&&tile?.drawnFrom)return tile.outline;
  const grid=tile?.grid;
  if(grid?.name==='local'&&historicBorders==='auto')return reference;
  if(grid?.name==='early')return gridOutline(g,grid);
  if(tile?.annualStamp)t=tile.annualStamp;
  const version=drawingVersion(g,t,tile);
  if(!version||historicBorders==='auto'&&!finerInventory(g,t,version,tile))return reference;
  return surveyOutline(g,t,version)
}
function surveyOutline(g,t,version){
  const shape=surveyEdition(g,t,version);
  return version.source&&shape!==(g.display||g)?clipSurvey(g,t,shape):shape
}
function clipSurvey(g,t,shape){
  const edge=surveyPerimeters.get(g.co+'|'+t);
  if(!edge||!inRegionalSurvey(g.fixedID)||shape.pointOnly)return shape;
  if(edge.cache.has(shape))return edge.cache.get(shape);
  const masks=edge.nearby(shape);
  if(!masks.length)return shape;
  if([...shape.paths,...masks].filter(deferShape).length){
    repeatPlan=true;
    return shape
  }
  const paths=unoccupiedPaths(shape,masks);
  const clipped={...shape,paths};
  edge.cache.set(shape,clipped);
  return clipped
}
function gridOutline(g,grid){
  const v=drawingVersion(g,grid.stamp);
  if(v?.source===grid.source&&v.vintage===grid.year&&v.cells.length)
    return surveyOutline(g,grid.stamp,v);
  const missing=grid.missing??=new Map();
  if(missing.has(g))return missing.get(g);
  // A municipal publication can hide an independent village layer in
  // the dated crosswalk. Recover the exact cell before testing for a gap.
  const candidates=new Set();
  for(const [,old] of g.editions||[]){
    if(old.source!==grid.source||old.vintage!==grid.year)continue;
    for(const k of old.cells)if(grid.reported.has(k)&&!tileOwners.get(grid.stamp)?.has(k))candidates.add(k)
  }
  if(candidates.size&&!grid.reserved){
    grid.reserved=new Set();
    for(const ref of fixedOutlines.values()){
      const current=drawingVersion(ref,grid.stamp);
      if(current?.source===grid.source)for(const k of current.cells)grid.reserved.add(k)
    }
  }
  const cells=[...candidates].filter(k=>!grid.reserved.has(k));
  const shape=cells.length?surveyEdition(g,grid.stamp,{source:grid.source,vintage:grid.year,
    cells,tiles:cells,series:true}):surveyGap(g,grid)||{...g,base:g,source:null,year:null,paths:[],pointOnly:true};
  if(!repeatPlan)missing.set(g,shape);
  return shape
}
function unreportedOutline(id){
  const g=fixedOutlines.get(id);
  if(historicBorders!=='fixed'){
    const groups=surveysByOwner.get(id);
    const group=inRegionalSurvey(id)?surveyRegions.get('RO|Transylvania'):
      groups?.size===1?groups.values().next().value:null;
    const choice=periodGrid(group,year);
    const grid=historicBorders==='survey'&&choice?.survey||choice;
    if(grid?.name==='local'&&historicBorders==='auto')return g.display||g;
    if(grid?.name==='early'){
      const v=drawingVersion(g,grid.stamp);
      if(v?.source===grid.source&&v.vintage===grid.year)return surveyOutline(g,grid.stamp,v);
      return {...g,paths:[]}
    }
  }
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
    if(version.union){
      paths=surveyEdition(g,version.union).paths
    }else if(version.series){
      const shapes=cells.map(k=>areaShape(k,[stamp]));
      if(shapes.length===1)paths=shapes[0].paths;
      else{
        if(shapes.flatMap(s=>s.paths).filter(deferShape).length){
          repeatPlan=true;
          return g.display||g
        }
        paths=mapPolygons(id,polygonClipping.union(...shapes.map(g=>g.paths.map(clippingPolygon))))
      }
    }else if(members||version.added){
      // Start with the complete survey union so unreported parcels without
      // a census point and repaired edges survive the transfer.
      const shapes=members?members.map(ref=>surveyEdition(ref,stamp)):
        [surveyEdition(g,stamp),...version.added.map(k=>areaShape(k,[stamp]))];
      const cuts=(version.removed||[]).map(k=>areaShape(k,[stamp]));
      if([...shapes,...cuts].flatMap(s=>s.paths).filter(deferShape).length){
        repeatPlan=true;
        return g.display||g
      }
      const coordinates=s=>s.paths.map(clippingPolygon);
      const union=shapes.length>1?polygonClipping.union(...shapes.map(coordinates)):coordinates(shapes[0]);
      paths=mapPolygons(id,cuts.length?subtractCoveredLand(union,cuts.flatMap(coordinates)):union)
    }else paths=parts?parts.map(rings=>polygon(rings,id)):areaShape(cells[0],[stamp]).paths;
    version.shape={...g,base:g,source:source||g.source,year:source?vintage:g.year,
      fineTiles:tiles||(cells.length>1?cells:null),localCells:cells,paths,trimmed:cut};
    delete version.parts
  }
  return version.shape
}
function drawEdition(tile,asWindow){
  // The return keeps its census date. The grid belongs to the whole window.
  tile.grid=gridForTile(tile,asWindow);
  if(historicBorders==='survey'&&tile.grid?.survey)tile.grid=tile.grid.survey;
  if(nativeCensus(tile.outline)&&historicBorders==='auto')
    tile.annualStamp=nativeStamp(tile.outline,tile.r[0],asWindow);
  const t=tile.r[0],outline=historicOutline(tile.comparisonID,t,tile);
  tile.outline=outline;
  if(outline.common&&tile.landShare<.95)tile.partial=true;
  if(outline.localCells||outline.annual||outline.inferred)tile.edition=tile.grid?.stamp??tile.annualStamp??t;
  return tile
}
// A crosswalk decides ownership. Only polygons in the ordinary Tiles
// layout supply land. Keep the statistical roster and coverage unchanged.
function drawnCells(a){
  return a.context||a.outline.localCells||a.outline.joined||[geometryID(a)]
}
function drawnYear(part){
  // The reconstructed Serbian capital is unchanged in the 1902 subdivision.
  return part.r[2]==='xRS1910L'&&geometryID(part)==='DRS00_6'&&part.outline.year===1900?
    1902:part.outline.year
}
function acceptsSurface(a,part){
  const g=a.outline,q=part.outline;
  // A town supplement may share a seat or a code with a village survey.
  // It cannot supply an extra, incompatible footprint for that survey.
  const first=a.drawnFrom[0];
  if(g.pointOnly)return a.grid?.name==='early'&&a.grid.source===q.source&&a.grid.year===q.year;
  if(!g.localCells&&!g.fineTiles)
    return !first||first.outline.source===q.source&&drawnYear(first)===drawnYear(part);
  return g.year===q.year&&(g.source===q.source||
    q.source.split(' + ').every(s=>g.source.split(' + ').includes(s)))
}
function drawHistoricLayout(tiles,local){
  const areas=new Map(),claims=new Map(),records=new Map();
  for(const a of tiles){
    const g=a.outline;
    areas.set(a.comparisonID,a);
    a.drawnFrom=[];
    for(const k of g.localCells||g.fineTiles||g.components||[]){
      if(!claims.has(k))claims.set(k,a);
      else if(claims.get(k)!==a)claims.set(k,null)
    }
    for(const q of a.roster||a.parts||[a])records.set(q.r,a)
  }
  for(const a of local.tiles){
    if(!a.outline.paths.length)continue;
    const id=geometryID(a);
    const owners=new Set();
    for(const k of drawnCells(a)){
      const owner=claims.get(k);
      if(owner)owners.add(owner)
    }
    // A merger is one indivisible shape. Never paint it once per member.
    if(owners.size>1)continue;
    let owner=owners.values().next().value||areas.get(id);
    if(!owner&&!owners.size){
      // Some editions publish a whole district on the historic side and
      // its subdivisions on the local side. Require a unique assignment.
      for(const q of a.parts||[a])owners.add(records.get(q.r));
      if(owners.size===1)owner=owners.values().next().value
    }
    if(owner&&acceptsSurface(owner,a))owner.drawnFrom.push(a)
  }
  // Striped areas are the actual clipped context shown by Tiles. A blank
  // has no polygon here. A context polygon contributes no observation.
  for(const a of local.gaps){
    const owner=areas.get(a.comparisonID);
    if(owner&&acceptsSurface(owner,a))owner.drawnFrom.push(a)
  }
  for(const a of tiles)applyDrawnOutline(a)
}
// Shared, oppositely directed survey edges cancel exactly. Keep the
// original vertices so both sides retain the detailed survey line. Use
// the polygon overlay for holes, split edges and disconnected pieces.
function simplePerimeter(id,shapes){
  const nodes=new Map();
  function node(x,y){
    const key=Number.isInteger(x)&&Number.isInteger(y)&&Math.abs(y)<2e6?
      x*4e6+y:x+','+y;
    let n=nodes.get(key);
    if(!n){n={x,y,next:[]};nodes.set(key,n)}
    return n
  }
  for(const shape of shapes)for(const f of shape.paths){
    if(f.rings.length!==1)return;
    const r=f.rings[0];
    let area=r.at(-2)*r[1]-r[0]*r.at(-1);
    for(let i=2;i<r.length;i+=2)area+=r[i-2]*r[i+1]-r[i]*r[i-1];
    if(!area)return;
    let prev=node(r.at(-2),r.at(-1));
    for(let i=0;i<r.length;i+=2){
      const curr=node(r[i],r[i+1]);
      if(curr===prev)continue;
      const from=area>0?prev:curr,to=area>0?curr:prev;
      const reverse=to.next.indexOf(from);
      if(reverse>=0)to.next.splice(reverse,1);
      else from.next.push(to);
      prev=curr
    }
  }
  let first,n=0;
  for(const v of nodes.values()){
    if(v.next.length>1)return;
    if(v.next.length){first=v;n++}
  }
  if(n<3)return;
  const ring=[first.x,first.y];
  let v=first;
  do{
    v=v.next.pop();
    if(!v)return;
    ring.push(v.x,v.y);n--
  }while(v!==first);
  if(!n)return [polygon([ring],id)]
}
const drawnUnions=new WeakMap();
function applyDrawnOutline(a){
  const parts=a.drawnFrom,g=a.outline,id=a.comparisonID,base=fixedOutlines.get(id);
  if(!parts.length){
    a.outline={...base,base,source:null,year:null,paths:[],pointOnly:true,unassigned:true};
    delete a.edition;
    return
  }
  const shapes=parts.map(q=>q.outline);
  if(shapes.length===1&&g.paths===shapes[0].paths&&!parts[0].context)return;
  if(!drawnUnions.has(g))drawnUnions.set(g,new Map());
  const variants=drawnUnions.get(g);
  const cells=[...new Set(parts.flatMap(drawnCells))].sort();
  const key=shapes.map(q=>surfaceKey(q.paths)).sort((a,b)=>a-b).join('/')+'|'+cells.join(',');
  if(!variants.has(key)){
    let paths=shapes[0].paths;
    if(shapes.length>1){
      if(shapes.flatMap(q=>q.paths).filter(deferShape).length){
        repeatPlan=true;
        a.outline={...g,base,paths:[]};
        return
      }
      paths=simplePerimeter(id,shapes)||
        mapPolygons(id,polygonClipping.union(...shapes.map(q=>q.paths.map(clippingPolygon))))
    }
    const source=[...new Set(shapes.flatMap(q=>q.source.split(' + ')))].sort().join(' + ');
    const year=drawnYear(parts[0]);
    const fineTiles=g.fineTiles||cells.length>1||g.localCells?cells:null;
    const shape={...g,base,paths,pointOnly:false,source,year,localCells:fineTiles,fineTiles,
      inferred:parts.length===1&&shapes[0].inferred};
    const result=g.localCells?clipSurvey(base,a.edition??a.r[0],shape):shape;
    if(repeatPlan){a.outline=result;return}
    variants.set(key,result)
  }
  a.outline=variants.get(key);
  if(a.outline.localCells||a.outline.inferred)a.edition??=a.grid?.stamp??a.r[0]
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
  if(nativeCensus(g))return 'The outline combines '+n+' local boundaries from '+edition+'. The area ID follows the same group through splits and mergers.';
  if(!g.base?.editions?.get(edition)?.source&&!g.base?.groupSurveys?.has(edition))
    return nameLanguage==='en'?'The outline joins the local units for '+edition+'. Only recorded returns count toward the population.':tr('Historic Tiles join local boundaries.');
  if(nameLanguage!=='en')return tr('Historic Tiles join local boundaries.')+' '+namesakeRule();
  const fit=surveyFit(g.territory,g.source,g.year,edition);
  const reason=fit?'Across this survey in '+edition+', the same places occupy '+fmt(fit[0])+' local tiles or '+fmt(fit[1])+' reference areas. ':'';
  const year=edition||'this census';
  return reason+'The outline joins the local cells from Tiles for '+year+'. '+namesakeRule()+' Each cell contributes land to one area. Only recorded returns count toward the population.'+
    (g.trimmed?' The outline follows the modern national border.':'')
}
