// ONS and CSO supply complete boundaries for each census. Index the whole
// vintage, including predecessors which retained no code after a split.
const nativeCensus=g=>g?.co==='GB'||g?.co==='IE';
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

// The statistical owner and the dated drawing are distinct. An edition
// contains both sides of every revised edge. Never mix them by name,
// filter, population, or the order in which polygons are painted.
let finerBorders=true;
const editionCache=new Map();
const compoundEditions=new Map();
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
    for(const t of dates){
      g.editions.set(t,parts?variant:{...variant});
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
  const g=fixedOutlines.get(id);
  if(!fine||!g?.editions)return g;
  const stamp=asWindow?windowEdition(g.territory,t):t;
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
  if(outline.localCells||outline.annual)tile.edition=windowYear!=null?windowEdition(outline.territory,t):t;
  return tile
}
function refinedLabel(g){
  const count=g.fineTiles.length;
  const source=g.year==null?'Modern cadastre':g.year+' '+g.source;
  return count>1?count+' local tiles · '+source:'Local tile · '+source
}
function refinedDescription(g,edition){
  const n=g.fineTiles.length;
  if(nativeCensus(g))return 'The outline combines '+n+' local boundaries from this census. The area ID follows the same group through splits and mergers.';
  const fit=db.refinements.fits[[g.territory,g.source,g.year,edition].join('|')];
  const reason=fit?'Across this survey in '+edition+', the same places occupy '+fmt(fit[0])+' local tiles or '+fmt(fit[1])+' reference areas. ':'';
  const year=edition||'this census';
  return reason+'The outline joins the local cells from Tiles for '+year+'. Each cell contributes land to one area, normally by greatest overlap. Only recorded returns count toward the population.'+
    (g.trimmed?' The outline follows the frontier in force at that census.':'')
}
