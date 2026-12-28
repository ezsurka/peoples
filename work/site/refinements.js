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
function indexRefinements(g,include){
  const variants=db.refinements?.areas[g.fixedID];
  if(!variants)return;
  g.editions=new Map();
  for(const entry of variants){
    const [dates,source,vintage,tiles,parts,bounds]=entry;
    const variant={source,vintage,tiles,parts};
    for(const t of dates)g.editions.set(t,variant);
    const [l,t,r,b]=bounds;
    cellsIn({l:l/1e4,t:t/1e4,r:r/1e4,b:b/1e4},include)
  }
  g.territory=g.components[0].startsWith('F')?'CH':g.components[0].slice(1,3)
}
function windowEdition(country,t){
  const start=firstYear(t);
  const table=db.refinements.calendars[country];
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
function historicOutline(id,t,asWindow=false){
  const g=fixedOutlines.get(id);
  if(!finerBorders||!g?.editions)return g;
  const stamp=asWindow?windowEdition(g.territory,t):t;
  const version=g.editions.get(stamp);
  if(!version)return g;
  if(!version.shape){
    const {parts,source,vintage,tiles}=version;
    const paths=parts.map(rings=>polygon(rings,id));
    version.shape={...g,base:g,source,year:vintage,fineTiles:tiles,paths,trimmed:true};
    delete version.parts
  }
  return version.shape
}
function drawEdition(tile,windowYear){
  const id=geometryID(tile);
  const t=windowYear??tile.r[0];
  const outline=historicOutline(id,t,windowYear!=null);
  tile.outline=outline;
  if(outline.fineTiles||outline.annual)tile.edition=windowYear!=null?windowEdition(outline.territory,t):t;
  return tile
}
function refinedLabel(g){
  const count=g.fineTiles.length;
  const source=g.year==null?'Modern cadastre':g.year+' '+g.source;
  return count>1?count+' local tiles · '+source:'Local tile · '+source
}
function refinedDescription(g,edition){
  const n=g.fineTiles.length;
  const ref=g.base.year?g.base.year+' '+g.base.source:'the reference map';
  if(nativeCensus(g))return 'The outline combines '+n+' local boundaries from this census. The area ID follows the same group through splits and mergers.';
  const fit=db.refinements.fits[[g.territory,g.source,g.year,edition].join('|')];
  const reason=fit?'Across this survey in '+edition+', the same places occupy '+fmt(fit[0])+' local tiles or '+fmt(fit[1])+' reference areas. ':'';
  return reason+'Each local tile joins the historic area it overlaps most, even when it has no return. '+ref+' fills land outside the finer coverage. Only recorded returns count toward the population.'
}
