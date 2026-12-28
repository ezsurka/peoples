// Compare complete inventories of the same coverage region. These decisions
// depend on the census, never on a selection or the current viewport.
const resolutionPlans=new Map(),regionsByUnit=new Map(),unitsByRegion=new Map();
const tileChoices=new WeakMap(),localContributors=new Map(),historicContributors=new Map();
let planned=false,historicTiles=false;
const minimumCoverage=.75;
function chooseLayer(layers){
  const ranked=layers.filter(a=>a.size).sort((a,b)=>b.size-a.size);
  // A sparse final layer remains useful where there is no coarser alternative.
  return ranked.find(a=>a.used/a.size>=minimumCoverage)||ranked.at(-1)
}
function addCandidate(index,id,p){
  if(!index.has(id))index.set(id,new Set());
  index.get(id).add(p)
}
function regionInventory(){
  // Country subdivisions with overlapping inventories. A county is the
  // reporting region in the Varga volumes. Its assignment persists across
  // editions, even when a village did not report in a given year.
  for(const p of places){
    const ref=db.official.links[p[6]];
    if(!ref)continue;
    const county=Object.keys(ref).find(s=>s[0]==='v');
    if(county)regionsByUnit.set(ref[county][0],county)
  }
  for(const [id,children] of Object.entries(db.comparisons)){
    const outline=comparisonOutline(id);
    if(!outline?.co||outline.co==='CH'||thinCoverage.has(id)&&outline.co!=='RO')continue;
    const modern=outline.partition?.units||[id];
    const old=Object.keys(children).filter(k=>!modern.includes(k)&&outlines.has(k));
    if(!old.length)continue;
    const region=modern.map(k=>regionsByUnit.get(k)).find(Boolean)||outline.co;
    if(!unitsByRegion.has(region))unitsByRegion.set(region,{early:new Set(),local:new Set()});
    const {early,local}=unitsByRegion.get(region);
    for(const k of old){early.add(k);regionsByUnit.set(k,region)}
    for(const k of modern){local.add(k);regionsByUnit.set(k,region)}
  }
  // The regional village volumes also contain verified historical units
  // cut by a later international boundary. Include these in the inventory
  // even when a cross-border merger is unsuitable for a historic series.
  for(const p of places){
    const id=p[6],refs=db.official.links[id];
    if(!refs)continue;
    for(const src of Object.keys(refs)){
      if(!src.startsWith('v'))continue;
      const inventory=unitsByRegion.get(src),old=db.spatial.targets[id]||id;
      if(!inventory||!outlines.has(old))continue;
      // A point just over a county boundary can sit in a historic
      // polygon already used by another regional series. Keep direct
      // links, but never borrow that exterior polygon by proximity.
      if(old!==id&&regionsByUnit.has(old)&&regionsByUnit.get(old)!==src)continue;
      inventory.early.add(old);
      inventory.local.add(refs[src][0])
    }
  }
}
function nestedTiling(){
  // Where no matched local units exist, test the historic lower tier
  // against the associated district inventory. A district's entire
  // population must never be shown in its seat alone.
  const regions=new Map();
  for(const [k,outer] of Object.entries(db.spatial.parents)){
    const early=db.spatial.targets[k]||k;
    const p=byID.get(k),region=outer.slice(0,4);
    if(!p||!outlines.has(early)||!outlines.has(outer))continue;
    if(!regions.has(region))regions.set(region,{early:new Set(),outer:new Set(),batches:new Map()});
    const group=regions.get(region);
    group.early.add(early);group.outer.add(outer);
    for(const r of p[5]){
      if(officialFor(p,r)||isDistrict(r)||r[0]===1910||['+Gal00','h00','h80','h90'].includes(r[2])||
        r[2].startsWith('wIT')||noteBySrc(r[2])!=='Settlement')continue;
      const key=[region,r[0],areaQuestion(r)].join('|');
      if(!group.batches.has(key))group.batches.set(key,{early:new Set(),outer:new Set(),entries:[]});
      const b=group.batches.get(key);
      b.early.add(early);b.outer.add(outer);b.entries.push([r,outer])
    }
  }
  for(const [region,group] of regions)for(const [key,b] of group.batches){
    const layers=['early','outer'].map(name=>({name,size:group[name].size,used:b[name].size}));
    const choice=chooseLayer(layers);
    resolutionPlans.set(key,{region,layers,choice});
    if(choice.name==='outer')for(const [r,outer] of b.entries)tileChoices.set(r,outer)
  }
}
function planTiling(){
  if(planned)return;
  regionInventory();
  // Build once against the automatic inventory, including when the first
  // visit happens to be a manual historical-reference comparison.
  const preference=officialFirst;officialFirst=true;
  const batches=new Map();
  for(const p of places){
    const id=p[6],refs=db.official.links[id];
    if(!refs)continue;
    const old=db.spatial.targets[id]||id;
    for(const r of p[5]){
      const source=r[2],unit=refs[source]?.[0];
      // A reported municipal/district unit, Swiss boundary, or linked
      // cadastral return is never downscaled to a location at its seat.
      if(!unit||!['Settlement','Locality / municipality','Historic commune','Local committee'].includes(noteBySrc(source)))continue;
      const city=regionsByUnit.get(unit),early=regionsByUnit.get(old);
      // The tables can be supplied by several publishers, including
      // supplements. Assess them together, by geography, date and question.
      const region=source[0]==='v'?source:early?.startsWith('v')&&city?.startsWith('v')?early:city;
      const inventory=unitsByRegion.get(region);
      if(!inventory?.early.has(old)&&!inventory?.local.has(unit))continue;
      const key=[region,r[0],areaQuestion(r)].join('|');
      if(!batches.has(key))batches.set(key,{region,inventory,entries:[],early:new Set(),local:new Set()});
      const b=batches.get(key);
      const fine=inventory.early.has(old)?old:null;
      if(fine)b.early.add(fine);
      if(inventory.local.has(unit))b.local.add(unit);
      b.entries.push([r,fine])
    }
  }
  for(const [key,b] of batches){
    const layers=['local','early'].map(name=>({name,size:b.inventory[name].size,used:b[name].size}));
    const choice=chooseLayer(layers);
    resolutionPlans.set(key,{region:b.region,layers,choice});
    if(choice.name==='early')for(const [r,old] of b.entries)tileChoices.set(r,old)
  }
  nestedTiling();
  indexHistoricAreas();
  // Some settlements have a linked historical polygon but lack a direct
  // municipal code. Follow the regional plan when the overlap crosswalk
  // identifies a single parent in this census's territory.
  for(const p of places){
    const id=p[6],owner=historicID(id);
    if(owner===id||thinCoverage.has(owner)||!outlines.has(id))continue;
    const g=officialOutlines.get(owner),region=regionsByUnit.get(owner);
    if(!region||!g||g.partition||g.group)continue;
    for(const r of p[5]){
      if(tileChoices.has(r)||officialFor(p,r)||r[0]===1910||noteBySrc(r[2])!=='Settlement')continue;
      if(censusTerritory(r)!==g.co)continue;
      const plan=resolutionPlans.get([region,r[0],areaQuestion(r)].join('|'));
      if(plan?.choice.name==='local')tileChoices.set(r,owner)
    }
  }
  for(const p of places)for(const r of p[5]){
    const g=boundaryFor(p,r),id=resolvedID(p,r,g,false);
    if(id)addCandidate(localContributors,id,p);
    const ref=fixedSource(p,r,g);
    if(ref)addCandidate(historicContributors,fixedID(ref),p)
  }
  officialFirst=preference;planned=true
}
function resolvedID(p,r,outline=boundaryFor(p,r),historic=historicTiles){
  if(historic)return fixedSource(p,r,outline);
  if(r[2]==='hr00')return r[8];
  if(officialFirst&&tileChoices.has(r))return datedOwner(p[6],r[0],tileChoices.get(r));
  if(outline?.shape)return outline.shape;
  if(outline?.unit)return outline.unit;
  const id=p[6],fine=db.spatial.targets[id]||id;
  if(!outlines.has(fine))return null;
  if(officialFirst&&id!==fine){
    if(fine.startsWith('H')&&/^\+(BA|SI)/.test(r[2]))return null;
    if(officialFor(anchorFor(fine),r))return null
  }
  return datedOwner(id,r[0],fine)
}
function areaShape(id,r){
  if(db.frontiers.divided?.[id])return comparisonOutline(id);
  const swiss=swissGeometries.get(id);
  const g=swiss?(swiss.places.size===1?referenceFor(swiss.seat,r):swiss.outline):
    officialOutlines.get(id)||referenceFor(anchorFor(id),r);
  return datedShape(id,nativeCensus(g)?outlines.get(id).get(r[0])||g:g,r[0])
}
function localSeat(id,g,parts){
  if(g.divided)return parts.find(a=>a.p[6]===g.seat)?.p||parts[0].p;
  if(parts.length===1&&municipalReturn(parts[0].r))return parts[0].p;
  return parts.find(a=>a.p[6]===(g.seat||id))?.p||
    (g.shape?parts[0].p:anchorFor(id))
}
function selectedValue(r){
  return key?(new Map(pairs(r[4])).get(key)||0)/shareBase(r):0
}
// A window may include a new administrative edition. Never fill gaps in
// that edition with earlier, overlapping units in the same comparison.
function latestTiles(tiles){
  const dates=new Map();
  function edition(a){
    return nativeCensus(a.outline)?a.r[2]:a.outline.shape?'Swiss':a.outline.unit?'local':'early'
  }
  for(const a of tiles){
    const id=historicID(geometryID(a)),t=a.r[0],country=censusTerritory(a.r);
    if(country&&comparisonOutline(id)?.co&&country!==comparisonOutline(id).co)continue;
    if(dateRank(dates.get(id)?.t||0)<dateRank(t))dates.set(id,{t,edition:edition(a)})
  }
  return tiles.filter(a=>{
    const id=historicID(geometryID(a)),country=censusTerritory(a.r);
    if(country&&comparisonOutline(id)?.co&&country!==comparisonOutline(id).co)return !historicTiles;
    const ref=dates.get(id);
    return !ref||a.r[0]===ref.t||!historicTiles&&ref.t!==preferredYear&&edition(a)===ref.edition
  })
}
