// Census entries keep their original IDs. A second index groups point locations
// by linked ID, nearby name or containment, including unobserved outlines.
const anchors=new Map(), families=new Map(), familyOf=new Map();
let mapped=[], areaPaintOrder=[], selectedTile=null, tileByPlace=new Map(), tileByID=new Map();
const anchorFor=id=>byID.get(id)||anchors.get(id);
const districtID=id=>/^A\d{6}$/.test(id);
const areaLevel=id=>districtID(id)?2:/^J\d{9}$/.test(id)?1:0;
function indexLocations(){
  const {targets,parents,anchors:missing}=db.spatial;
  for(const [id,[name,x,y]] of Object.entries(missing)){
    const p=[name,'','',x,y,[],id,''];
    Object.assign(p,{x,y:merc(y),nearby:[]});anchors.set(id,p)
  }
  // An area profile needs all potential contributors and the other points
  // in the parent district to make the same resolution choice as the map.
  for(const p of places){
    if(p.swiss)continue;
    const refs=db.official.links[p[6]];
    if(refs)for(const unit of new Set(Object.values(refs).map(ref=>ref[0]))){
      if(!families.has(unit))families.set(unit,[]);
      families.get(unit).push(p);
      for(const k of [unit,p[6]]){
        if(!familyOf.has(k))familyOf.set(k,new Set());
        familyOf.get(k).add(unit)
      }
    }
    for(const r of p[5])if(r[2]==='hr00'&&db.hrUnions?.[r[8]]){
      if(!families.has(r[8]))families.set(r[8],[]);
      families.get(r[8]).push(p)
    }
    const id=p[6],fine=targets[id]||id,parent=parents[id]||fine;
    if(!outlines.has(fine))continue;
    if(!families.has(parent))families.set(parent,[]);
    families.get(parent).push(p);
    for(const k of new Set([fine,parent,id])){
      if(!familyOf.has(k))familyOf.set(k,new Set());
      familyOf.get(k).add(parent)
    }
  }
}
function mergeArea(parts){
  const first=parts[0].r;
  if(parts.length===1)return first;
  const shares=sharesOnly(first[2]),counts=new Map();
  let total=0;
  for(const {r} of parts){
    total+=r[3];
    for(const [k,v] of pairs(r[4]))counts.set(k,(counts.get(k)||0)+v*(shares?r[3]:1))
  }
  // Where only shares were published, weight shares by resident population.
  // Never emit those weighted percentages as group headcounts.
  const sorted=[...counts].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0]));
  return [first[0],first[1],first[2],total,sorted.flatMap(([k,v])=>[k,shares?v/total:v])]
}
function areaQuestion(r){
  return r[1]+' '+question(r)+' '+(sharesOnly(r[2])?'shares':multiple(r[1],r[2])?'multiple':'counts')
}
function areaPriority(r){return ['N','X','L','U'].indexOf(r[1])}
function settlementScope(r){
  if(r[2]==='wBY09')return 'Only the listed urban settlements contribute. The district outline includes unreported rural areas.';
  if(r[2].startsWith('wPL')&&[1919,1921].includes(r[0]))return 'Only the listed towns and communes contribute. The comparison outline may include other settlements.';
  return ''
}
function markSettlementCoverage(a){
  const note=settlementScope(a.r);
  if(note){a.scopeNote=note;a.fragment=true}
}
function placement(p,r,outline,historic=historicTiles,asWindow=grouped){
  const fine=resolvedID(p,r,outline,historic,asWindow);
  if(!fine)return null;
  const native=!!outline&&(outline.unit||outline.shape||outline.year===r[0]||r[0]===1910||
    r[2].startsWith('ksh')||r[2].startsWith('wIT')||['h80','h90','h00','hr00','h20','h30','h41'].includes(r[2]));
  const parent=native||officialFirst?null:db.spatial.parents[p[6]];
  return {fine,parent,visit:parent||fine,native:!!native}
}
function areaPlan(rows,historic=historicTiles,asWindow=grouped){
  planTiling();
  const counts=new Map(),pending=[],units=new Map();
  for(const a of rows){
    if(officialFirst&&parallelReturns.has(a.r))continue;
    const place=placement(a.p,a.r,a.outline,historic,asWindow);
    if(!place)continue;
    const {fine,parent,visit,native}=place;
    counts.set(visit,(counts.get(visit)||0)+1);
    pending.push({a,fine,parent,visit,native})
  }
  for(const {a,fine,parent,visit,native} of pending){
    // A lone return cannot justify a split. With several geocoded returns,
    // group by the finer polygon. Each entry contributes exactly once.
    const large=!!parent&&counts.get(visit)===1;
    const id=large?parent:fine;
    const group=units.get(id),r=a.r;
    // Keep windows comparable. An original district total takes precedence
    // over a point assigned to it from an overlapping local transcription.
    // Successive dates and parallel questions are never added together.
    if(group){
      const other=group.first;
      if(dateRank(r[0])<dateRank(other[0]))continue;
      if(r[0]===other[0]){
        if(group.native&&isDistrict(other))continue;
        if(!(native&&isDistrict(r))){
          if(areaQuestion(r)===areaQuestion(other)){
            // Replace a settlement subtotal with the whole municipality
            // regardless of the input order. Never sum both levels.
            if(municipalReturn(r)===municipalReturn(other))group.parts.push(a);
            else if(municipalReturn(r))units.set(id,{first:r,parts:[a],large,native});
            continue
          }
          if(areaPriority(r)>=areaPriority(other))continue
        }
      }
    }
    units.set(id,{first:r,parts:[a],large,native})
  }
  const output=[];
  for(const [id,g] of units){
    const parts=g.parts,base=areaShape(id,g.first),p=localSeat(id,base,parts);
    const outline=!historic&&parts.some(a=>a.p[6]===id)?reportingOutline(id,g.first,base,units):base;
    // Keep even a lone linked settlement in the source list. Its name
    // can coincide with that of the municipality without covering it.
    if(parts.length===1&&p===parts[0].p&&!g.large&&!(historic&&laterMunicipalities.has(g.first))){
      const a=parts[0];
      output.push({...a,outline,lead:a.r[4][0],value:selectedValue(a.r)});continue
    }
    const r=mergeArea(parts);
    output.push({p,r,parts,large:g.large,lead:r[4][0],value:selectedValue(r),outline})
  }
  for(const a of output)markSettlementCoverage(a);
  return output
}
const areaCount=a=>a.parts?.length||1;
const areaSubtitle=a=>settlementScope(a.r)?'Partial coverage':a.parts?fmt(areaCount(a))+' mapped '+(a.parts.length===1?'entry':'entries'):noteBySrc(a.r[2]);
const areaPlace=a=>a.outline?.fixedID?historicLabel(a.outline):a.p;
const areaName=a=>countryPoint(a.p)?db.ext[a.r[2]][1]:formatPlace(areaPlace(a));
function censusPool(dates){
  return dates.length===1?byYear[dates[0]]:new Set(dates.flatMap(t=>byYear[t]))
}
// Pie Charts retain individual observations even where Tiles displays a
// complete municipal table. Build the map of outlines once per edition,
// never while hovering, drawing, panning or inspecting a different point.
function tileRows(){
  const dates=shownYears();
  if(!historicTiles&&(mapStyle==='area'||!dates.some(t=>municipalDates.has(t)||[1907,1920,1928].includes(t))))return all;
  const rows=[];
  for(const p of censusPool(dates)){
    const r=choose(p,year,grouped,'area');
    if(r)rows.push({p,r,outline:boundaryFor(p,r)})
  }
  return rows.sort((a,b)=>b.r[3]-a.r[3])
}
// Resolve the ordinary Tiles layer even on a direct link to Historic Tiles.
// The historical census roster can differ from the local publication.
function localLayout(){
  const plan=areaPlan(tileRows(),false);
  const tiles=grouped&&officialFirst?latestTiles(plan,false):plan;
  drawLocalGrid(tiles);
  const mixed=resolveFrontiers(tiles);
  tiles.sort((a,b)=>b.r[3]-a.r[3]);
  const index=new Map(tiles.map(a=>[geometryID(a),a]));
  return {tiles,index,mixed,gaps:planGaps(index)}
}
// When a national return replaces village rows, the municipality link
// may be on a different table for the same place. Require one displayed
// parent. An ambiguous crosswalk cannot choose a polygon by list order.
function municipalSelection(p,index,historic){
  if(!useMunicipal(historic?'historic':'area'))return;
  let found;
  for(const [unit] of Object.values(db.official.links[p[6]]||{})){
    const ref=fixedID(unit);
    if(!db.municipal[unit]&&!db.municipal[ref])continue;
    const match=index.get(historic?commonID(ref):unit)||index.get(ref);
    if(match&&found&&match!==found)return;
    if(match)found=match
  }
  return found
}
// The census member, not the label used to name a polygon, owns the
// point-to-tile link. Both map styles resolve selections through this index.
function localTile(p,r=choose(p,year,grouped,'pie')){
  const id=p[6],point=byID.get(id)||p;
  const direct=tileByPlace.get(point);
  if(direct)return direct;
  if(!r)return tileByID.get(id)||municipalSelection(point,tileByID,false);
  const greek=db.greekParents?.[id]?.[r[0]];
  if(greek&&greekRegional('area'))return tileByPlace.get(byID.get(greek));
  if(!resolutionVisible(r,'area')){
    const parent=tileByID.get(officialFor(point,r)?.unit)||municipalSelection(point,tileByID,false);
    if(parent)return parent
  }
  const key=resolvedID(point,r,undefined,false);
  return tileByID.get(key)||municipalSelection(point,tileByID,false)
}
function displayBoundary(p,r){
  if(countryPoint(p))return null;
  if(mapStyle!=='pie'||!r)return boundaryFor(p,r);
  const point=byID.get(p[6])||p;
  if(choose(point,year)===r)return localTile(point,r)?.outline;
  // Other dates in a download use the same precomputed regional rule.
  const key=resolvedID(point,r,undefined,false);
  return key?reportingOutline(key,r,areaShape(key,r)):null
}
// Keep a few recent editions for backtracking. The maps of rejected seats
// belong to the same edition as its accepted tiles and comparison targets.
const recentLayouts=new Map();
function planDisplay(){
  if(historicTiles||officialFirst&&db.refinements&&!regionalView())initFixed();
  const signature=mode==='c'&&!regionalView()?[recordSignature(),year,key].join('/'):null;
  const cached=recentLayouts.get(signature);
  if(cached){
    recentLayouts.delete(signature);
    recentLayouts.set(signature,cached);
    ({tileByPlace,tileByID,rejectedAreas,rejectedSeats,gapTiles,areaPaintOrder}=cached);
    mapped=mapStyle==='pie'?all:cached.tiles;
    syncTile();
    return
  }
  tileByPlace=new Map();tileByID=new Map();
  rejectedAreas=new Map();rejectedSeats=new Map();
  if(countryView()){
    mapped=all;
    gapTiles=[];areaPaintOrder=[];
    syncRegion();return
  }
  let tiles=[],mixed;
  gapTiles=[];
  if(regionalView())tiles=all;
  else if(mode==='c'){
    if(historicTiles){
      const plan=areaPlan(all,true);
      tiles=poolHistoric(grouped?latestTiles(plan,true):plan,rejectedAreas);
      if(historicBorders==='auto')drawHistoricLayout(tiles,localLayout());
      tiles.sort((a,b)=>b.r[3]-a.r[3])
    }else{
      const local=localLayout();
      tiles=local.tiles;gapTiles=local.gaps;tileByID=local.index;mixed=local.mixed
    }
  }
  mapped=mapStyle==='pie'?all:tiles;
  for(const a of tiles){
    tileByID.set(geometryID(a),a);
    if(!a.parts||historicTiles&&!tileByPlace.has(a.p))tileByPlace.set(a.p,a);
    if(a.parts)for(const part of a.parts)tileByPlace.set(part.p,a)
    if(a.roster)for(const part of a.roster)tileByPlace.set(part.p,a)
    if(a.outline.joined)for(const k of a.outline.joined)tileByPlace.set(anchorFor(k),a)
  }
  areaPaintOrder=[...(historicTiles?mapped:tiles),...gapTiles].sort((a,b)=>areaLevel(b.p[6])-areaLevel(a.p[6]));
  areaPaintOrder.mixed=mixed;
  if(signature){
    recentLayouts.set(signature,{tiles,tileByPlace,tileByID,rejectedAreas,rejectedSeats,gapTiles,areaPaintOrder});
    let rows=0;
    for(const entry of recentLayouts.values())rows+=entry.tileByPlace.size;
    while(recentLayouts.size>4||rows>90000){
      const oldest=recentLayouts.keys().next().value;
      rows-=recentLayouts.get(oldest).tileByPlace.size;
      recentLayouts.delete(oldest)
    }
  }
  syncTile()
}
const mapSelection=()=>mapStyle==='area'?visibleTile?.p:selected;
function areaProfile(tile){
  if(mapStyle==='pie')return villageProfile(selected);
  if(comparison)return comparison.profile;
  if(!selected)return null;
  // A selected point with no polygon must never fall back to a
  // same-named settlement series in either map of areas.
  return Object.assign([...selected],{5:[],x:selected.x,y:selected.y,nearby:[]})
}
function assignmentNote(p,tile,formatOverlap){
  const link=tile.laterLinks?.get(p);
  if(link){
    const g=officialOutlines.get(link.unit);
    return tr('Linked boundary')+' · '+link.year+' · '+g.co+' '+g.code+' · '+tr('Inside the boundary')
  }
  if(tile.wider)return 'Village or municipality on the larger commune footprint';
  if(tile.origins)return comparisonNote(p,tile,formatOverlap);
  if(db.hrUnions?.[tile.outline.unit])return 'Grouped 1910 communes';
  if(tile.outline.divided)return 'On this side of the modern border';
  const k=p[6],name=db.spatial.named[k];
  if(tile.outline.unit){
    const why=Object.values(db.official.links[k]||{}).find(link=>link[0]===tile.outline.unit)?.[1];
    const how={city:'Published city return',municipality:'Published local total',parent:'2011 village census · commune',inside:'Inside the boundary',exact:'Exact name',accent:'Name matches without accents',roster:'Municipal membership',council:'Census reporting area','census crosswalk':'Census crosswalk'};
    return (how[why]||why+' code')+' · '+tile.outline.co+' '+tile.outline.code
  }
  if(tile.large)return 'Single return in the larger area';
  if(k===tile.p[6])return 'Linked boundary';
  if(!name)return 'Inside the boundary';
  return (name[0]==='exact'?'Exact name':'Name matches without accents')+' · '+name[1].toLocaleString(nameLanguage,{maximumFractionDigits:2})+' km between map points'
}
function entryName(p,r,tile){
  const cell=tile.origins?.get(p);
  if(cell&&nameLanguage==='en'&&db.refinements?.cellNames?.[cell])return db.refinements.cellNames[cell];
  // The GISta modern-name column can give two old settlements the same
  // label. Use the original name next to its contribution in that case.
  if(p[1]&&r[2].startsWith('h')&&tile.parts.some(a=>a.p!==p&&a.p[0]===p[0]))return p[1];
  return formatPlace(p)
}
function areaNotes(tile){
  const {r,parts,large}=tile;
  // Keep the messages separate so each has an exact catalogue entry.
  const notes=[];
  if(tile.outline.common||tile.laterLinks||db.chapter||nativeCensus(tile.outline)||db.additions?.[r[2]]?.geography)notes.push(comparisonMethod(tile));
  else if(tile.wider)notes.push('These entries belong to the larger commune in the 1956 table.');
  else if(tile.origins)notes.push(comparisonMethod(tile),'Percentages measure overlap with the reference boundary.');
  else notes.push(large?'This larger outline has one mapped entry.':parts.length===1?'One entry is assigned to this area.':'This total combines entries assigned to the same area.');
  if(sharesOnly(r[2])&&parts.length>1)notes.push('Published shares are weighted by population.');
  notes.push('The reporting area can differ from the displayed outline.');
  const overlap=nameLanguage==='en'?undefined:value=>tr('{share} of tile inside reference area').replace('{share}',fmt(value)+'%');
  return `<details id="members"><summary>`+esc(areaSubtitle(tile))+` · View sources</summary>
    <p class="small">${notes.map(note=>`<span>${esc(note)}</span>`).join(' ')}</p>
    <div class="componentList">`+parts.map(({p:q,r:v})=>`<div><button class="link" data-village="${esc(q[6])}" title="See this entry in Pie Charts"><bdi>${esc(entryName(q,v,tile))}</bdi><small>${esc(assignmentNote(q,tile,overlap))}</small></button><span>${fmt(v[3])}</span><button class="componentSource" data-notes="${esc(q[6])}" title="View census source" aria-label="Source for ${esc(q[0])}">${icon('book')}</button></div>`).join('')+`</div></details>`
}
