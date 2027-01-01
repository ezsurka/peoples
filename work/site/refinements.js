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

// Start comparisons on one reference grid. Dated surveys remain an
// optional cartographic layer and do not change statistical membership.
let finerBorders=false;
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
function windowEdition(country,t){
  const start=firstYear(t);
  const table=db.refinements.calendars[country];
  if(!table||!country)return t;
  if(preferredYear!=null&&firstYear(preferredYear)===start&&table[preferredYear])return preferredYear;
  const key=country+'|'+start+'|'+windowSize;
  if(editionCache.has(key))return editionCache.get(key);
  // One regional edition per window. Prefer the most widely enumerated
  // date so that a later isolated town cannot reset the whole region.
  let date=start,most=0;
  for(let y=start;y<start+windowSize;y++){
    if(table[y]>=most){date=y;most=table[y]}
  }
  editionCache.set(key,date);
  return date
}
function historicOutline(id,t,asWindow=false,fine=finerBorders){
  const g=fixedOutlines.get(commonID(id));
  if(g?.common)return g.display||g;
  if(!fine||!g?.editions||referenceOnly.has(id))return g;
  const stamp=asWindow?windowEdition(g.territory,t):t;
  return surveyEdition(g,stamp)
}
// The Tiles background uses the actual local inventory, independently
// of the comparison layer and its display preference.
function surveyEdition(g,stamp){
  const id=g.fixedID;
  const version=g.editions.get(stamp);
  if(!version)return g;
  if(!version.shape){
    const {parts,source,vintage,tiles,cells,cut}=version;
    const paths=parts?parts.map(rings=>polygon(rings,id)):areaShape(cells[0],[stamp]).paths;
    version.shape={...g,base:g,source:source||g.source,year:source?vintage:g.year,
      fineTiles:tiles,localCells:cells,paths,trimmed:cut};
    delete version.parts
  }
  return version.shape
}
function drawEdition(tile,windowYear){
  const id=geometryID(tile);
  const t=windowYear??tile.r[0];
  const outline=historicOutline(id,t,windowYear!=null);
  tile.outline=outline;
  if(outline.common&&tile.landShare<.95)tile.partial=true;
  if(outline.localCells||outline.annual)tile.edition=windowYear!=null?windowEdition(outline.territory,t):t;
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
  if(nameLanguage!=='en')return tr('Historic Tiles join local boundaries.')+' '+namesakeRule();
  const fit=db.refinements.fits[[g.territory,g.source,g.year,edition].join('|')];
  const reason=fit?'Across this survey in '+edition+', the same places occupy '+fmt(fit[0])+' local tiles or '+fmt(fit[1])+' reference areas. ':'';
  const year=edition||'this census';
  return reason+'The outline joins the local cells from Tiles for '+year+'. '+namesakeRule()+' Each cell contributes land to one area. Only recorded returns count toward the population.'+
    (g.trimmed?' The outline follows the modern national border.':'')
}
