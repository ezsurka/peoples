// The crosswalk assigns one geographic owner to each underlying tile.
const swissGeometries=new Map();
let comparison=null,visibleTile=null;
const thinCoverage=new Set();
function indexComparisons(){
  indexTileOwners();
  for(const id of db.partition.thin)thinCoverage.add(id);
  for(const [unit,group] of Object.entries(db.partition.unions)){
    if(group.swiss){
      officialOutlines.set(unit,{unit,seat:group.seat,source:'Swiss FSO',year:group.swiss,co:'CH',
        partition:group,paths:group.rings.map(rings=>polygon(rings,unit))});
      delete group.rings;
      continue
    }
    const a=officialOutlines.get(group.anchor);
    // Where two historic places acquired a shared modern name, show
    // the distinct period name of the annexed place on the source map.
    const seat=byID.get(group.seat);
    for(const k of group.old){
      const p=byID.get(k);
      if(seat&&p&&p!==seat&&p[0]===seat[0]&&p[1]&&!p[5].some(r=>r[0]>1945))p.censusName=p[1]
    }
    const outline={unit,seat:group.seat,source:a.source,year:a.year,co:a.co,
      code:group.units.map(k=>officialOutlines.get(k).code).join(' + '),partition:group,
      paths:group.rings.map(rings=>polygon(rings,unit))};
    delete group.rings;
    officialOutlines.set(unit,outline)
  }
  delete db.partition.clipped;
}
function geometryID(tile){
  return tile.outline.fixedID||tile.outline.unit||tile.outline.shape||tile.outline.paths[0].match
}
function comparisonOutline(id){
  return officialOutlines.get(id)||swissGeometries.get(id)?.outline||outlines.get(id)?.values().next().value
}
function groupCandidates(ids){
  const pool=new Set();
  for(const id of ids){
    const swiss=swissGeometries.get(id);
    if(swiss){for(const p of swiss.places)pool.add(p);continue}
    const p=byID.get(id);
    if(p)pool.add(p);
    for(const q of families.get(id)||[])pool.add(q);
    // Include the other points in the same historical district so that the
    // resolution rule sees the same alternatives as it sees on the map.
    for(const parent of familyOf.get(id)||[]){
      if(!officialOutlines.has(parent))for(const q of families.get(parent))pool.add(q)
    }
  }
  return pool
}
// A historical polygon can extend beyond a contemporary frontier.
// A later census in the neighbouring country cannot supply a missing city.
function censusTerritory(r){
  const s=r[2];
  if(sovietRegion(s))return s.slice(1,3);
  if(s[0]==='v')return 'RO';
  if(s.startsWith('tksk'))return 'SK';
  if(s.startsWith('tksi'))return 'SI';
  if(s.startsWith('tkva')||s.startsWith('wYV'))return 'RS';
  if(s.startsWith('tkuk'))return 'UA';
  // The Kingdom's 1900 settlement register extends into present-day
  // Austria, Croatia and Poland. It has no single modern country code.
  if(['h20','h30','bg','bk','ksh01'].includes(s))return 'HU';
  if(s.startsWith('RC'))return 'RO';
  const country=/^[+w]?(RO|HU|PL|SK|SI|CZ|HR|BA|RS|UA|AT|ME|XK|MD|FI|AL|GB|IE|TR)\d/.exec(s);
  return country?.[1]
}
// An area owns entire constituent polygons. The wider published commune
// wins over each of its later subdivisions in every year.
const historicMembers=new Map();
function indexHistoricAreas(){
  for(const [k,id] of Object.entries(db.fixed.owners))addCandidate(historicMembers,id,k)
}
function historicSeat(id,g){
  return byID.get(g?.seat)||swissGeometries.get(id)?.seat||anchorFor(id)
}
function historicLabel(g){
  return g.labelPlace||historicSeat(g.fixedID,g)
}
// A joined 1900 commune covers the same components as its 1910
// successors. Never count the union as another missing settlement.
const componentIDs=k=>db.hrUnions?.[k]||[k];
function historicLayers(id,g){
  if(g.common||nativeCensus(g)||g.partition?.swiss||swissGeometries.has(id))return null;
  const modern=db.fixed.units[id]||[id];
  if(g.co==='SK'&&db.municipalGroups[id]){
    const early=[...(historicMembers.get(id)||[])].filter(k=>k.startsWith('M'));
    return {modern,early}
  }
  const early=[...(historicMembers.get(id)||[])].filter(k=>!modern.includes(k)&&!db.hrUnions?.[k]);
  return {modern,early}
}
function comparableTile(id,tiles){
  const base=fixedOutlines.get(id);
  const p=historicLabel(base),layers=historicLayers(id,base);
  const sample=tiles[0].r;
  const total=db.communeReturns?.[id]?.[sample[0]+sample[1]];
  if(total&&areaQuestion(total)===areaQuestion(sample)){
    // The administrative heading is a single sourced return. Preserve
    // its village lookups for selection without adding their subtotals.
    const roster=tiles.flatMap(a=>a.parts||[a]).filter(a=>!communeUnits.has(a.r));
    return {p,r:total,outline:base,comparisonID:id,roster,landShare:1,
      lead:total[4][0],value:selectedValue(total)}
  }
  // A published complete return replaces a component breakdown. A
  // settlement tagged with a municipal code is still one component.
  const direct=tiles.find(a=>geometryID(a)===id);
  // Reusing a later municipal link locates a component, not a census
  // total for the whole reference area. Keep the original city as well.
  // An unmatched commune can inherit the district ID for comparison only.
  // It must not replace the other communes that actually have local tiles.
  const complete=direct&&tiles.length>1&&(direct.parts||[direct]).every(q=>
    !laterMunicipalities.has(q.r)&&localSource(q.p,q.r,boundaryFor(q.p,q.r))===id)&&
    (!base.group||base.group.units.length===base.components.length);
  const whole=direct&&(tiles.length===1||(!base.common&&complete&&!['Settlement','Locality / municipality'].includes(noteBySrc(direct.r[2]))))?direct:null;
  const keys=tiles.map(geometryID);
  const outline=base;
  if(whole){
    const parts=whole.parts||(p!==whole.p?[whole]:undefined);
    return {...whole,p,parts,outline,comparisonID:id}
  }
  const parts=[],origins=new Map();
  for(const a of tiles){
    for(const entry of a.parts||[a]){
      if(origins.has(entry.p))continue;
      origins.set(entry.p,geometryID(a));parts.push(entry)
    }
  }
  const r=mergeArea(parts);
  // The detailed inventory of a single member cannot describe the entire
  // group. Only count missing modern units on their own grid.
  const cells=base.common?(keys.every(k=>base.components.includes(k))?base.components:null):
    base.editions?.get(r[0])?.tiles;
  const modern=layers&&keys.some(k=>layers.modern.includes(k));
  const expected=cells?cells.length:layers?(modern?layers.modern:layers.early).length:0;
  const coveredCells=new Set();
  for(const k of keys){
    for(const cell of componentIDs(k))coveredCells.add(cell);
    if(cells)for(const cell of incorporatedCells(k,r[0]))coveredCells.add(cell)
  }
  const covered=cells?cells.filter(k=>coveredCells.has(k)).length:coveredCells.size;
  // A dated cell list can still contain a transferred village. Check
  // the roster and its published population before marking a shortfall.
  const control=db.rosterChecks?.[id]?.[r[2]];
  const verified=control&&control[0]===r[3]&&parts.length===control[1]&&
    parts.every(q=>q.r[2]===r[2]&&verifiedMember(q.p,q.r)===id);
  const partial=db.chapter==='districts'?db.incomplete?.[id]===r[0]:!verified&&covered<expected?expected:0;
  return {p,r,outline,parts,origins,comparisonID:id,units:tiles.length,partial,
    wider:!!base.group&&!cells,lead:r[4][0],value:selectedValue(r)}
}
// Different census questions can cover different amounts of the same
// area. Prefer the usual measure only among independently eligible groups.
function questionGroups(tiles){
  if(tiles.length<2)return [tiles];
  const groups=new Map();
  for(const a of tiles){
    const key=areaQuestion(a.r);
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(a)
  }
  return [...groups.values()].sort((a,b)=>areaPriority(a[0].r)-areaPriority(b[0].r))
}
function poolHistoric(tiles,rejected=null,{allowNamesake=true,asWindow=grouped}={}){
  const groups=new Map(),eligible=[];
  for(const a of tiles){
    const id=historicID(geometryID(a),a.r),fixed=fixedOutlines.get(id);
    if(!fixed)continue;
    if(!fixed.common&&!historicMembers.has(id)&&!db.communeReturns?.[id]&&!fixed.editions?.get(a.r[0])?.tiles){
      const tile={...a,outline:fixed,comparisonID:id};
      if(measuredCoverage(tile,rejected,allowNamesake))eligible.push(tile);
      continue
    }
    const country=censusTerritory(a.r),base=comparisonOutline(id);
    if(country&&base.co&&country!==base.co)continue;
    const prior=groups.get(id),t=a.r[0];
    if(prior){
      const other=prior[0].r[0];
      if(dateRank(t)<dateRank(other))continue;
      if(t===other){prior.push(a);continue}
    }
    groups.set(id,[a])
  }
  for(const [id,items] of groups){
    let best;
    for(const batch of questionGroups(items)){
      const tile=comparableTile(id,batch);
      if(measuredCoverage(tile,null,allowNamesake)){best=tile;break}
      if(!best||tile.landShare>best.landShare)best=tile
    }
    if(measuredCoverage(best,rejected,allowNamesake))eligible.push(best)
  }
  for(const tile of eligible){
    markSettlementCoverage(tile);
    for(const {p,r} of tile.parts||[]){
      const link=laterMunicipalities.get(r);
      if(!link)continue;
      (tile.laterLinks??=new Map()).set(p,link);
      tile.fragment=true
    }
    drawEdition(tile,asWindow)
  }
  return eligible
}
function membersOf(a){
  return (a.roster?.length?a.roster:a.parts||[a]).map(q=>q.p[6])
}
function missingSeat(a,rows,main,historic){
  if(a.wider||a.roster)return false;
  const ids=membersOf(a);
  if(ids.includes(main)||ids.includes(historic))return false;
  // A village appearing together with the seat in another year cannot
  // stand for the entire municipality on its own. Check membership, not
  // the change in population. Some gazetteers have no formal seat ID.
  for(const other of rows){
    if(!other.parts||other===a)continue;
    const peers=new Set(membersOf(other));
    if(!peers.has(main)&&!peers.has(historic))continue;
    if(ids.every(k=>peers.has(k)))return true;
    if(!main&&!other.origins&&ids.length>1){
      // Check for a city missing from a return for surrounding villages.
      // An earlier mother-tongue census can confirm the same village IDs.
      if(ids.filter(k=>peers.has(k)).length>ids.length/2)return true
    }
  }
  return false
}
function flagLocalFragments(id,rows,outline){
  const main=outline?.seat||byID.get(id)?.[6];
  if(main){
    for(const a of rows)if(missingSeat(a,rows,main,null))a.fragment=true
  }else if(areaLevel(id)){
    // A district polygon borrowed for a single village is not itself a
    // district return. The original observation stays available on the map.
    for(const a of rows){
      if(!isDistrict(a.r)&&areaCount(a)===1&&a.parts?.[0].p[6]!==id)a.fragment=true
    }
  }
}
function flagFragments(id,rows,outline){
  // The Bihor tables on pp. 143–144 reproduce the three-village
  // totals through 1920. Șinteu was then included in Peștiș. Mark
  // partial returns only after checking the common territorial minimum.
  if(id==='URO21_31379'){
    for(const a of rows){
      const ids=membersOf(a);
      if(a.r[0]<1930){
        if(['M3711003','M3711021','M4203008'].every(k=>ids.includes(k)))a.partial=4;
        else a.fragment=true
      }
    }
    return
  }
  if(id==='URO21_26564'){
    for(const a of rows)if(a.r[0]===1948&&areaCount(a)===1)a.partial=3
  }
  const core=db.partition.cores[id];
  if(!core){
    if(thinCoverage.has(id))for(const a of rows)if(a.origins)a.fragment=true;
    return
  }
  const [original,modern]=core;
  const historic=outline.labelPlace?.[6]||original;
  const main=officialOutlines.get(modern)?.seat;
  for(const a of rows){
    if(a.roster)continue;
    const units=a.origins?new Set([...a.origins.values()].flatMap(componentIDs)):new Set([id]);
    const current=units.has(modern)||outline.partition?.units.some(u=>units.has(u));
    if(!current){
      if(thinCoverage.has(id)||!units.has(historic)||missingSeat(a,rows,main,historic))a.fragment=true
    }else if(!units.has(modern)||missingSeat(a,rows,main,historic)){
      a.fragment=true
    }
  }
}
// Mark changes in reporting scope, including known omissions and historical
// catchments with uncertain extents.
function checkReportingScope(id,rows){
  for(const a of rows){
    const [year,,src]=a.r;
    if(id==='URS21_belgrade'&&[1900,1910].includes(year)){
      a.scopeNote='The capital and the surrounding district are combined. Separate returns across the Sava and Danube are outside this census.'
    }else if(a.outline.common&&a.outline.co==='FI'&&year<=1940){
      a.scopeNote='The province totals follow the census roster. Earlier territory can extend beyond the modern comparison outline.'
    }else if(id==='DCY81_1'&&year>=2011){
      a.scopeNote='The recent return covers only the enumerated part of Nicosia district.'
    }else if(id==='UHR21_03123'&&year<1900){
      a.fragment=true;
      a.scopeNote='Only settlements across the Drava contribute here. Osijek city first appears in the 1900 table.'
    }else if(id==='URO21_86810'&&src==='vhd'&&(year===1948||year===1956)){
      a.partial=true;
      a.scopeNote=year===1948?'Only the town has a return in 1948. The 1956 city count includes additional settlements.':
        'This town return excludes Hășdat and Peștișu Mare. The municipal nationality table includes both.'
    }else if(id==='URO21_87219'&&year<=1920&&membersOf(a).every(k=>k==='M5507001')){
      a.fragment=true;
      a.scopeNote='Only Iscroni has a separate return here. Aninoasa was counted with Livezeni.'
    }else if(id==='DRS00_14'&&[1991,2011].includes(year)){
      a.fragment=true;
      a.scopeNote='Participation was incomplete in Bujanovac and Preševo. Only returns available for this question contribute.'
    }else if(id==='USI21_050'&&year===1953&&!membersOf(a).includes('SI3197753')){
      a.fragment=true;
      a.scopeNote='The mapped 1953 returns omit Koper itself.'
    }else if(id==='UBA13_43093233B33554401135407'&&year>=1961&&year<=1991&&areaCount(a)===1){
      a.fragment=true;
      a.scopeNote='Only the settlement of Bužim is represented here.'
    }else if(/^\+(HR|BA|SI|XK|RS|MK|ME)(1921|1948|1953)[NL]$/.test(src)||src==='wYV53'){
      const label=year===1948?'local committees':'communes';
      a.scopeNote='The '+year+' census counted '+label+'. Their seats locate the returns. Their boundaries may differ from this outline.'
    }
  }
}
// Pin the polygon identity on click. Equal names, shared seats and nearby
// coordinates are insufficient to join two different local geometries.
function tileHistory(id,seed,historic){
  if(historic)initFixed();
  const outline=historic?fixedOutlines.get(id):seed.outline;
  const label=historic?historicLabel(outline):seed.p;
  const series=new Map(),rows=[];
  const candidates=officialFirst?(historic?historicContributors:localContributors).get(id):
    groupCandidates([id,seed.p[6]]);
  // A local outline can pool records from several places, even when
  // only one of them reports in the current window.
  if(pendingSeries.size&&!historic){
    const missing=new Set();
    for(const q of candidates||[]){
      const key=selectedSeries(q);
      if(key!==null)missing.add(key)
    }
    if(waitForSeries([...missing],updateRecords))return null
  }
  for(const q of candidates||[])for(const r of censusSeries(q,historic)){
    if(!resolutionVisible(r)||(austrianView==='district'?localReturn(r):actualDistrict(q,r)))continue;
    const g=boundaryFor(q,r);
    if(officialFirst){
      const k=resolvedID(q,r,g,historic);
      if((historic?historicID(k,r):k)!==id)continue
    }
    const key=r[0]+'|'+areaQuestion(r);
    if(!series.has(key))series.set(key,[]);
    series.get(key).push({p:q,r,outline:g})
  }
  for(const batch of series.values()){
    const local=areaPlan(batch,historic);
    const item=(historic?poolHistoric(local):local).find(a=>geometryID(a)===id);
    if(item)rows.push(item)
  }
  if(historic&&historicMembers.has(id))flagFragments(id,rows,outline);
  else if(officialFirst)flagLocalFragments(id,rows,outline);
  checkReportingScope(id,rows);
  rows.sort((a,b)=>a.r[0]-b.r[0]||areaPriority(a.r)-areaPriority(b.r));
  const profile=Object.assign([...label],{x:label.x,y:label.y,nearby:[],areas:new Map(rows.map(a=>[a.r,a]))});
  profile[5]=rows.map(a=>a.r);
  return {id,outline,profile,selected,austrianView,historic,officialFirst,historicBorders}
}
function syncTile(){
  if(regionalView()){syncRegion();return}
  selectedTile=visibleTile=null;
  if(mapStyle!=='area'||!selected){comparison=null;return}
  if(comparison?.selected===selected&&historicTiles&&comparison.historic&&comparison.historicBorders!==historicBorders){
    comparison=tileHistory(comparison.id,null,true)
  }
  if(comparison?.selected!==selected||comparison?.austrianView!==austrianView||
     comparison?.historic!==historicTiles||comparison?.historicBorders!==historicBorders||comparison?.officialFirst!==officialFirst)comparison=null;
  if(!comparison){
    const first=historicTiles?
      tileByPlace.get(selected)||tileByID.get(selected[6])||municipalSelection(selected,tileByID,true):
      localTile(selected);
    const id=first?geometryID(first):historicTiles&&rejectedSeats.get(selected);
    if(!id)return;
    comparison=tileHistory(id,first,historicTiles)
    if(!comparison)return
  }
  const {id,profile}=comparison;
  const direct=tileByID.get(id);
  if(direct)comparison.outline=direct.outline;
  else if(historicTiles)comparison.outline=unreportedOutline(id);
  if(!direct)return;
  visibleTile=selectedTile=direct;
  const row=profile[5].find(r=>r[0]===direct.r[0]&&areaQuestion(r)===areaQuestion(direct.r));
  const item=profile.areas.get(row);
  if(item?.fragment)direct.fragment=true;
  if(item?.partial)direct.partial=item.partial;
  if(item?.scopeNote)direct.scopeNote=item.scopeNote
}
function comparisonLabel(a){
  const g=a.outline;
  if(g.pointOnly)return 'Location only · no separate survey boundary';
  if(g.inferred)return 'Inferred boundary · '+g.year+' '+g.source;
  if(nativeCensus(g)){
    const n=g.fineTiles?.length||(g.annual?1:g.components.length);
    return (n>1?n+' local areas · ':'')+g.year+' '+g.source+' outline'
  }
  if(g.fineTiles)return refinedLabel(g);
  if(g.common)return 'Fixed '+g.year+' '+g.source+' outline';
  const ref=g.year?g.year+' '+g.source:'Modern cadastre';
  if(db.chapter==='districts'&&g.components.length>1)return g.components.length+' districts · fixed '+ref+' outline';
  if(g.co==='SK'&&db.municipalGroups[g.fixedID])return db.municipalGroups[g.fixedID].length+' boroughs · fixed '+ref+' outline';
  if(g.co==='AL')return 'Fixed '+ref+' county outline';
  if(g.co==='MK'&&db.municipalGroups[g.fixedID])return 'Fixed '+ref+' settlement union';
  if(db.municipalGroups[g.fixedID])return db.municipalGroups[g.fixedID].length+' municipalities · fixed '+ref+' outline';
  if(g.components?.length>1)return g.components.length+' municipalities · fixed '+ref+' outline';
  return 'Fixed '+ref+' outline'
}
function comparisonMethod(tile){
  const match=db.common?.districts?.[tile.comparisonID];
  if(match&&nameLanguage==='en'){
    const [key,district,union]=match;
    return 'Whole later units cover '+district+'% of the '+comparisonOutline(key).year+' district. '+union+'% of their combined area lies inside it. Each census contributes its own recorded population.'
  }
  if(tile.outline.common){
    if(nameLanguage!=='en')return tr('Historic Tiles join local boundaries.');
    const co=tile.outline.co;
    if(co==='RS'&&!tile.comparisonID.startsWith('URS21_8'))
      return 'Whole municipalities approximate the 1900 districts. Belgrade includes its district. The 1910 subdivisions follow their published districts. Counts cover only the territory enumerated in each census.';
    if(co==='FI'||co==='BG')return 'Whole municipalities approximate the earlier '+(co==='FI'?'provinces.':'districts.')+' The counts follow the census roster for each date.';
    return 'This comparison follows the same area across censuses. Only whole returns for the selected date and question contribute.'
  }
  const geography=db.additions?.[tile.r[2]]?.geography;
  if(geography)return geography;
  if(tile.laterLinks&&[...tile.laterLinks.values()].some(link=>link.byLocation))
    return 'Partial coverage. These settlements fall inside both the reporting district and the later municipal boundary. Only their original returns contribute.';
  if(tile.laterLinks)return nameLanguage==='en'?
    'Partial coverage. Local returns are linked by place and location to a municipality in a later census. Counts come from the original census.':
    tr('Linked boundary')+' · '+tr('Partial coverage. This return covers only part of the area.');
  if(tile.origins&&[...tile.origins.values()].some(k=>tileOwner(k,tile.r)===tile.comparisonID))
    return nameLanguage==='en'?'Published village links take priority. Other returns follow nearby namesakes and then land overlap.':tr('Historic Tiles join local boundaries.');
  if(sovietRegion(tile.r[2])||turkishProvince(tile.r[2])||['wTR1927L','wMD1930N'].includes(tile.r[2]))return geometryDetails(tile.outline,tile.r);
  if(tile.r[2]==='wBG1956N')return 'The 1956 district total includes every town and village. Its outline comes from the 1951–1959 district map.';
  if(czechDistrict(tile.r[2]))return tile.r[0]<1961?'The district uses its own census boundary.':'The district follows the 1991 identifier. Its reported population refers to the boundary at the census date.';
  if(nativeCensus(tile.outline))return 'The area joins whole census units across boundary changes. Earlier and later returns use the same comparison ID.';
  if(db.chapter==='districts')return 'Only districts with a census return contribute to the fixed comparison area.';
  if(db.chapter==='trentino')return 'Earlier municipalities are grouped on the 2021 boundary.';
  if(tile.outline.partition)return 'The historic area combines the same municipalities across years.';
  if([...tile.origins.values()].some(k=>db.partition.seats[k]))return 'The municipal seat matches by place identifier, name and location. Other tiles use the largest land overlap.';
  return [...tile.origins.values()].some(k=>db.villageRefs.owners[k])?
    'Published village membership takes precedence where names, population and three language counts match. Other tiles use the largest land overlap.':
    'Tiles are grouped by largest land overlap.'
}
function comparisonNote(p,tile,formatOverlap=value=>value+'% of tile inside reference area'){
  const id=tile.origins.get(p),pct=tileOverlap(tile.comparisonID,id);
  const source=outlines.get(id)?.get(tile.r[0])||comparisonOutline(id);
  const ref=db.villageRefs.owners[p[6]];
  const entry=tile.parts.find(q=>q.p===p);
  if(entry&&verifiedMember(p,entry.r)&&!ref&&nameLanguage==='en'&&id!==p[6])
    return 'Published municipal membership · '+entry.r[0];
  const match=namesakeMatch(tile.comparisonID,id);
  const nameReason=match?tr('Name match')+' · '+match[1].toLocaleString(nameLanguage,{maximumFractionDigits:2})+' km · ':'';
  const why=ref?'Village confirmed · Varga p. '+ref[3]+' · ':db.partition.seats[id]?'Seat confirmed · ':'';
  return nameReason+why+(source.year?source.year+' ':'')+source.source+(pct==null?'':' · '+formatOverlap(pct))
}
