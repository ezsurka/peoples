// The crosswalk assigns one geographic owner to each underlying tile.
const swissGeometries=new Map();
let comparison=null,visibleTile=null;
const thinCoverage=new Set();
function indexComparisons(){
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
  if(s[0]==='v')return 'RO';
  if(s.startsWith('tksk'))return 'SK';
  if(s.startsWith('tksi'))return 'SI';
  if(s.startsWith('tkva')||s.startsWith('wYV'))return 'RS';
  if(s.startsWith('tkuk'))return 'UA';
  // The Kingdom's 1900 settlement register extends into present-day
  // Austria, Croatia and Poland. It has no single modern country code.
  if(['h20','h30','bg','bk','ksh01'].includes(s))return 'HU';
  if(s.startsWith('RC'))return 'RO';
  const country=/^[+w]?(RO|HU|PL|SK|SI|CZ|HR|BA|RS|UA|AT|ME|XK|MD|FI|AL|GB|IE)\d/.exec(s);
  return country?.[1]
}
// An area owns entire constituent polygons. The wider published commune
// wins over each of its later subdivisions in every year.
const historicMembers=new Map();
const historicID=fixedID;
function indexHistoricAreas(){
  for(const [k,id] of Object.entries(db.fixed.owners))addCandidate(historicMembers,id,k)
}
function historicSeat(id,g){
  return byID.get(g.seat)||swissGeometries.get(id)?.seat||anchorFor(id)
}
// A joined 1900 commune covers the same components as its 1910
// successors. Never count the union as another missing settlement.
const componentIDs=k=>db.hrUnions?.[k]||[k];
function historicLayers(id,g){
  if(nativeCensus(g)||g.partition?.swiss||swissGeometries.has(id))return null;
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
  const p=historicSeat(id,base),layers=historicLayers(id,base);
  // A published complete return replaces a component breakdown. A
  // settlement tagged with a municipal code is still one component.
  const direct=tiles.find(a=>geometryID(a)===id);
  const complete=direct&&(!base.group||base.group.units.length===base.components.length);
  const whole=direct&&(tiles.length===1||(complete&&!['Settlement','Locality / municipality'].includes(noteBySrc(direct.r[2]))))?direct:null;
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
  const modern=layers&&keys.some(k=>layers.modern.includes(k));
  const expected=db.chapter==='districts'?0:layers?(modern?layers.modern:layers.early).length:0;
  const covered=keys.reduce((sum,k)=>sum+componentIDs(k).length,0);
  const partial=covered<expected?expected:0;
  return {p,r,outline,parts,origins,comparisonID:id,units:tiles.length,partial,
    wider:!!base.group,lead:r[4][0],value:selectedValue(r)}
}
function poolHistoric(tiles,windowYear=null){
  const groups=new Map(),output=[];
  for(const a of tiles){
    const k=geometryID(a),id=historicID(k);
    const fixed=fixedOutlines.get(id);
    if(!fixed||db.incomplete?.[id]===a.r[0])continue;
    if(!historicMembers.has(id)){output.push({...a,outline:fixed,comparisonID:id});continue}
    const country=censusTerritory(a.r),base=comparisonOutline(id);
    if(country&&base.co&&country!==base.co)continue;
    const prior=groups.get(id),r=a.r;
    if(prior){
      const other=prior[0].r;
      if(dateRank(r[0])<dateRank(other[0]))continue;
      if(r[0]===other[0]){
        if(areaQuestion(other)===areaQuestion(r)){prior.push(a);continue}
        if(areaPriority(other)<=areaPriority(r))continue
      }
    }
    groups.set(id,[a])
  }
  for(const [id,items] of groups)output.push(comparableTile(id,items));
  for(const tile of output)drawEdition(tile,windowYear);
  return output
}
function membersOf(a){
  return (a.parts||[a]).map(q=>q.p[6])
}
function missingSeat(a,rows,main,historic){
  if(a.wider)return false;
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
  // totals through 1920. Șinteu was then included in Peștiș. Keep the
  // early series visible but mark the territorial limitation explicitly.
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
  const [historic,modern]=core;
  const main=officialOutlines.get(modern)?.seat;
  for(const a of rows){
    const units=a.origins?new Set([...a.origins.values()].flatMap(componentIDs)):new Set([id]);
    const current=units.has(modern)||outline.partition?.units.some(u=>units.has(u));
    if(!current){
      if(thinCoverage.has(id)||!units.has(historic)||missingSeat(a,rows,main,historic))a.fragment=true
    }else if(!units.has(modern)||missingSeat(a,rows,main,historic)){
      a.fragment=true
    }
  }
}
// A fixed drawing cannot make unequally enumerated areas comparable.
// Keep verified fragments accessible outside the trend. Distinguish
// historical catchments with uncertain extents from known omissions.
function checkReportingScope(id,rows){
  for(const a of rows){
    const [year,,src]=a.r;
    if(id==='URS21_belgrade'&&year<=1910){
      a.fragment=true;
      a.scopeNote='The early returns cover only the former Hungarian and Croatia-Slavonia portions of this area. Belgrade city is missing.'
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
    }else if(['URS21_70963','URS21_70351'].includes(id)&&[1991,2011].includes(year)){
      a.fragment=true;
      a.scopeNote='Many residents did not participate. These are enumerated returns only.'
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
  const seat=historic?historicSeat(id,outline):seed.p;
  const series=new Map(),rows=[];
  const candidates=officialFirst?(historic?historicContributors:localContributors).get(id):
    groupCandidates([id,seed.p[6]]);
  for(const q of candidates||[])for(const r of q[5]){
    if(!resolutionVisible(r)||(austrianView==='district'?localReturn(r):actualDistrict(q,r)))continue;
    const g=boundaryFor(q,r);
    if(officialFirst){
      const k=resolvedID(q,r,g,historic);
      if((historic?historicID(k):k)!==id)continue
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
  const profile=Object.assign([...seat],{x:seat.x,y:seat.y,nearby:[],areas:new Map(rows.map(a=>[a.r,a]))});
  profile[5]=rows.map(a=>a.r);
  return {id,outline,profile,selected,austrianView,historic,officialFirst,finerBorders}
}
function syncTile(){
  selectedTile=visibleTile=null;
  if(mapStyle!=='area'||!selected){comparison=null;return}
  if(comparison?.selected!==selected||comparison?.austrianView!==austrianView||
     comparison?.historic!==historicTiles||comparison?.finerBorders!==finerBorders||comparison?.officialFirst!==officialFirst)comparison=null;
  if(!comparison){
    let first=tileByPlace.get(selected)||tileByID.get(selected[6]);
    // A village selected in Pie charts still addresses its municipality
    // when the area view switches to the complete published total.
    if(!first&&useMunicipal()){
      for(const [unit] of Object.values(db.official.links[selected[6]]||{})){
        const id=historicTiles?fixedID(unit):unit;
        if(!db.municipal[unit]&&!db.municipal[id])continue;
        const current=tileByID.get(id)||tileByID.get(fixedID(unit));
        if(current){first=current;break}
      }
    }
    if(!first)return;
    comparison=tileHistory(geometryID(first),first,historicTiles)
  }
  const {id,profile}=comparison;
  const direct=tileByID.get(id);
  if(historicTiles)comparison.outline=direct?.outline||historicOutline(id,year,grouped);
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
  if(nativeCensus(g)){
    const n=g.fineTiles?.length||(g.annual?1:g.components.length);
    return (n>1?n+' local areas · ':'')+g.year+' '+g.source+' outline'
  }
  if(g.fineTiles)return refinedLabel(g)+(a.edition!==a.r[0]?' · '+a.edition+' layer':'');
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
  if(nativeCensus(tile.outline))return 'The area joins whole census units across boundary changes. Earlier and later returns use the same comparison ID.';
  if(db.chapter==='districts')return 'Whole districts are pooled to cover the same area in both censuses.';
  if(db.chapter==='trentino')return 'Earlier municipalities are grouped on the 2021 boundary.';
  if(tile.outline.partition)return 'The historic area combines the same municipalities across years.';
  if([...tile.origins.values()].some(k=>db.partition.seats[k]))return 'The municipal seat matches by place identifier, name and location. Other tiles use the largest land overlap.';
  return [...tile.origins.values()].some(k=>db.villageRefs.owners[k])?
    'Published village membership takes precedence where names, population and three language counts match. Other tiles use the largest land overlap.':
    'Tiles are grouped by largest land overlap.'
}
function comparisonNote(p,tile){
  const id=tile.origins.get(p),pct=db.comparisons[tile.comparisonID]?.[id];
  const source=outlines.get(id)?.get(tile.r[0])||comparisonOutline(id);
  const ref=db.villageRefs.owners[id];
  const why=ref?'Village confirmed · Varga p. '+ref[3]+' · ':db.partition.seats[id]?'Seat confirmed · ':'';
  return why+(source.year?source.year+' ':'')+source.source+(pct==null?'':' · '+pct+'% of tile inside reference area')
}
