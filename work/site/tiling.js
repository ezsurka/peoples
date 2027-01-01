// Compare complete inventories of the same coverage region. These decisions
// depend on the census, never on a selection or the current viewport.
const resolutionPlans=new Map(),regionsByUnit=new Map(),unitsByRegion=new Map();
const tileChoices=new WeakMap(),tilePlans=new WeakMap(),localContributors=new Map(),historicContributors=new Map();
const parallelReturns=new WeakSet();
let planned=false,historicTiles=false;
const minimumCoverage=.75;
// The survey date and the ownership table date are different. On the very
// same survey prefer a table assigning land to more of the reporting areas.
const olderGrid=(a,b)=>(a.year??Infinity)-(b.year??Infinity)||
  (a.source||a.name||'').localeCompare(b.source||b.name||'')||
  (b.assigned||0)-(a.assigned||0)||(a.stamp??0)-(b.stamp??0);
const finerGrid=(a,b)=>b.size-a.size||olderGrid(a,b);
function chooseLayer(layers,census){
  const ranked=layers.filter(a=>a.size).sort(finerGrid);
  // Only prefer a contemporary grid at the same reporting level and with
  // enough actual links. A publication date alone does not date a survey.
  const fits=a=>a.total&&a.matched/a.total>=minimumCoverage;
  return ranked.find(a=>census!=null&&(a.contemporary??a.year===census)&&fits(a))||ranked.find(fits)||
    ranked.find(a=>a.size===ranked.at(-1).size)
}
// Establish the dated crosswalk before combining inventories for a window.
// Preserve these links for census membership and measured reporting land.
function chooseGrid(key,batch,inventory,names){
  const census=batch.entries[0]?.rows[0][0];
  const layers=names.map(name=>({
    name,size:inventory[name].size,year:comparisonOutline(inventory[name].values().next().value)?.year,
    total:batch.entries.length,
    contemporary:batch.entries.every(e=>!e[name]||outlines.get(e[name])?.has(census)),
    matched:batch.entries.reduce((n,e)=>n+Number(!!e[name]),0)
  }));
  const choice=chooseLayer(layers,names.includes('outer')?null:census);
  if(!choice)return;
  const plan={region:batch.region,layers,choice};
  resolutionPlans.set(key,plan);
  for(const entry of batch.entries)for(const r of entry.rows){
    tilePlans.set(r,plan);
    if(inventory.local&&entry.local)municipalLinks.set(r,entry.local);
    if(inventory.local&&entry.early)surveyLinks.set(r,entry.early);
    tileChoices.set(r,entry[choice.name]||null)
  }
}
// A publication split into county volumes is one survey. Keep neighbouring
// publications independent, even when both lie inside the same country.
const municipalLinks=new WeakMap(),surveyLinks=new WeakMap(),surveyRegions=new Map(),surveyForRow=new WeakMap();
const surveysByOwner=new Map();
function surveyRegion(r,regional){
  if(regional)return 'RO|Transylvania';
  return censusTerritory(r)+'|'+r[2].replace(/^tksk\d+$/,'tksk')
}
function indexSurveyRow(r,id,owner){
  const plan=tilePlans.get(r);
  const regional=plan?.region.startsWith('v')||!plan&&censusTerritory(r)==='RO'&&inRegionalSurvey(owner);
  if(!regional&&(!plan||!unitsByRegion.has(plan.region)))return;
  const key=surveyRegion(r,regional);
  if(!surveyRegions.has(key))surveyRegions.set(key,{dates:new Map(),periods:new Map()});
  const group=surveyRegions.get(key),t=r[0];
  surveyForRow.set(r,group);
  if(!group.dates.has(t))group.dates.set(t,{reported:new Set(),owners:new Set(),local:new Set()});
  const data=group.dates.get(t);
  const local=municipalLinks.get(r)||(!plan&&id);
  if(local)data.local.add(local);
  if(owner){
    data.owners.add(owner);
    addCandidate(surveysByOwner,owner,group)
  }
  const cell=surveyLinks.get(r);
  if(cell){
    data.reported.add(cell);
    for(const k of incorporatedCells(cell,t))data.reported.add(k)
  }
  if(plan?.choice.name==='early')data.available=true;
}
// Score distinct cells over the same reporting territory. Every parcel of
// a participating owner counts, including those with no census observation.
// A repeated question, repeated village or second date fills a cell once.
function periodGrid(group,t,asWindow=grouped){
  if(!group||!officialFirst||!fixedOutlines.size)return;
  const start=asWindow?firstYear(t):t,end=start+(asWindow?windowSize:1);
  const key=start+'|'+end;
  if(group.periods.has(key))return group.periods.get(key);
  const dates=[...group.dates].filter(([y])=>y>=start&&y<end);
  const reported=new Set(),owners=new Set(),local=new Set();
  for(const [,d] of dates){
    for(const k of d.reported)reported.add(k);
    for(const k of d.owners)owners.add(k);
    for(const k of d.local)local.add(k)
  }
  const layers=[];
  if(reported.size&&local.size){
    const ref=comparisonOutline(local.values().next().value);
    const size=Math.max(owners.size,local.size);
    layers.push({name:'local',size,matched:local.size,total:size,year:ref?.year,
      contemporary:dates.length===1&&[...local].every(id=>outlines.get(id)?.has(t))});
    for(const [stamp,d] of dates){
      if(!d.available)continue;
      const surveys=new Map();
      for(const id of owners){
        const v=drawingVersion(fixedOutlines.get(id),stamp);
        if(!v?.source||!v.cells.length)continue;
        const key=v.source+'|'+v.vintage;
        if(!surveys.has(key))surveys.set(key,{cells:new Set(),source:v.source,year:v.vintage,assigned:0});
        const survey=surveys.get(key);
        survey.assigned++;
        for(const k of v.cells)survey.cells.add(k)
      }
      for(const {cells,source,year,assigned} of surveys.values()){
        let matched=0;
        for(const k of cells)if(reported.has(k))matched++;
        if(matched)layers.push({name:'early',size:cells.size,total:cells.size,matched,year,source,stamp,assigned})
      }
    }
  }
  const choice=layers.length>1?chooseLayer(layers,dates.length===1?dates[0][0]:null):null;
  for(const layer of layers)if(layer.name==='early')layer.reported=reported;
  if(choice?.name==='local')choice.survey=layers.filter(a=>a.name==='early').sort(finerGrid)[0];
  group.periods.set(key,choice);
  return choice
}
function gridForTile(tile,asWindow){
  const row=tile.roster?.[0]||tile.parts?.[0]||tile;
  return periodGrid(surveyForRow.get(row.r),row.r[0],asWindow)
}
function localGridID(p,r,g,asWindow=grouped){
  const id=localSource(p,r,g);
  if(!officialFirst||tilePlans.get(r)?.choice.name!=='early')return id;
  const grid=periodGrid(surveyForRow.get(r),r[0],asWindow);
  return grid?.name==='local'?municipalLinks.get(r)||null:id
}
// A later municipal return is indivisible. Draw its whole footprint on
// the winning survey, reserving any independently reported local cells.
function drawLocalGrid(tiles,asWindow=grouped){
  if(!officialFirst)return tiles;
  const pending=new Map(),used=new Set();
  for(const a of tiles){
    const grid=gridForTile(a,asWindow),id=geometryID(a);
    if(grid?.name!=='early'||a.outline.source===grid.source&&a.outline.year===grid.year){
      for(const k of a.outline.joined||[id])used.add(k);
      continue
    }
    const {p,r}=a.parts?.[0]||a;
    const owner=historicID(fixedSource(p,r,boundaryFor(p,r),id),r);
    const ref=fixedOutlines.get(owner);
    if(!pending.has(ref))pending.set(ref,[]);
    pending.get(ref).push({a,id,grid})
  }
  for(const [ref,entries] of pending){
    // A unit without an independent parcel cannot take a neighbour's land.
    const drawing=ref&&gridOutline(ref,entries[0].grid);
    const cells=drawing?.localCells||[];
    const units=new Map(),claims=new Map();
    for(const {a,id} of entries){
      for(const unit of a.outline.group?.units||[id])addCandidate(units,unit,id)
    }
    if(entries.length>1)for(const k of cells){
      for(const [unit] of Object.values(db.official.links[k]||{})){
        for(const id of units.get(unit)||[])addCandidate(claims,k,id)
      }
    }
    for(const {a,id,grid} of entries){
      const local=cells.filter(k=>!used.has(k)&&(entries.length===1||
        claims.get(k)?.size===1&&claims.get(k).has(id)));
      for(const k of local)used.add(k);
      // Pie selection and Tiles must point at the same outline. A filter
      // can reserve different parcels, so key by the exact unclaimed set.
      const whole=local.length===cells.length&&(cells.length||entries.length===1);
      const variants=grid.localShapes??=new WeakMap();
      const base=a.outline;
      if(!variants.has(base))variants.set(base,new Map());
      const cache=variants.get(base),key=[id,ref?.fixedID,!!whole,...local].join('|');
      if(!cache.has(key)){
        const shape=whole?drawing:local.length?surveyEdition(ref,grid.stamp,
          {source:grid.source,vintage:grid.year,series:true,cells:local,tiles:local}):null;
        const paths=shape?.paths||[];
        a.outline={...base,unit:id,paths,pointOnly:!paths.length,inferred:shape?.inferred,
          source:paths.length?grid.source:null,year:paths.length?grid.year:null,localCells:local};
        if(!repeatPlan)cache.set(key,a.outline)
      }else a.outline=cache.get(key);
      a.grid=grid;
      if(a.outline.paths.length)a.edition=grid.stamp
    }
  }
  return tiles
}
function addCandidate(index,id,p){
  if(!index.has(id))index.set(id,new Set());
  index.get(id).add(p)
}
function inRegionalSurvey(id){
  const regional=k=>regionsByUnit.get(k)?.startsWith('v');
  return regional(id)||db.fixed.units[id]?.some(regional)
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
  // A full register of settlements can cover territory where only
  // a subset of old cells has a valid long-run statistical owner.
  // Count both complete inventories here, including border cells.
  for(const p of places){
    const id=p[6],old=db.spatial.targets[id]||id;
    for(const [src,[unit]] of Object.entries(db.official.links[id]||{})){
      if(!src.startsWith('tk'))continue;
      const co=censusTerritory([0,'',src]);
      if(!co||!officialOutlines.has(unit))continue;
      if(!unitsByRegion.has(co))unitsByRegion.set(co,{early:new Set(),local:new Set()});
      const inventory=unitsByRegion.get(co);
      if(outlines.has(old)&&!areaLevel(old)&&!officialOutlines.has(old))inventory.early.add(old);
      inventory.local.add(unit)
    }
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
    if(!p||!outlines.has(outer))continue;
    if(!regions.has(region))regions.set(region,{early:new Set(),outer:new Set(),batches:new Map()});
    const group=regions.get(region);
    if(outlines.has(early))group.early.add(early);
    group.outer.add(outer);
    for(const r of p[5]){
      if(tileChoices.has(r)||officialFor(p,r)||isDistrict(r)||r[0]===1910||['+Gal00','h00','h80','h90'].includes(r[2])||
        r[2].startsWith('wIT')||noteBySrc(r[2])!=='Settlement')continue;
      const key=region+'|'+r[0];
      if(!group.batches.has(key))group.batches.set(key,{region,entries:[]});
      group.batches.get(key).entries.push({rows:[r],early:group.early.has(early)?early:null,outer})
    }
  }
  for(const group of regions.values())for(const [key,b] of group.batches){
    chooseGrid(key,b,group,['early','outer'])
  }
}
// These two surveys combine local boundary matches with points whose
// only reference is a district. Never lay that district across a chosen
// cadastral grid. Include the district-only points in the coverage test.
function districtSurveys(){
  const groups=new Map();
  for(const p of places){
    const id=p[6],old=db.spatial.targets[id]||id;
    for(const r of p[5]){
      const src=r[2];
      if(src!=='+Gal00'&&!src.startsWith('+tyrovora10'))continue;
      const region=src==='+Gal00'?'Galicia':'Tyrol',key=region+'|'+r[0];
      if(!groups.has(key))groups.set(key,{region,early:new Set(),outer:new Set(),points:new Map()});
      const b=groups.get(key);
      const early=outlines.has(old)&&!areaLevel(old)?old:null;
      const outer=areaLevel(old)?old:db.spatial.parents[id]||db.spatial.parents[old];
      if(!b.points.has(id))b.points.set(id,{early,outer:outlines.has(outer)?outer:null,rows:[]});
      if(early)b.early.add(early);
      if(outlines.has(outer))b.outer.add(outer);
      b.points.get(id).rows.push(r)
    }
  }
  for(const [key,b] of groups){
    b.entries=[...b.points.values()];
    chooseGrid(key,b,b,['early','outer'])
  }
}
function planTiling(prepareSurvey=false){
  if(planned)return;
  regionInventory();
  // Build once against the automatic inventory, including when the first
  // visit happens to be a manual historical-reference comparison.
  const preference=officialFirst;officialFirst=true;
  const batches=new Map(),published=new Map(),unlinked=[];
  // The Slovak longitudinal series can repeat a municipal return under
  // the old settlement ID. Match on municipality, census, question AND
  // population. A name match or a shared outline alone is insufficient.
  const municipalities=new Map(),series=[];
  const pointLevels=new Set(['Settlement','Locality / municipality','Historic commune','Local committee']);
  for(const p of places){
    const id=p[6],refs=db.official.links[id],old=db.spatial.targets[id]||id;
    const owner=historicID(old),parent=officialOutlines.get(owner);
    for(const r of p[5]){
      const source=r[2],co=censusTerritory(r)||officialOutlines.get(refs?.[source]?.[0])?.co;
      if(co==='SK'){
        const unit=officialFor(p,r)?.unit||(officialOutlines.has(id)?id:null);
        if(unit){
          const key=[unit,r[0],areaQuestion(r),r[3]].join('|');
          if(source.startsWith('tksk'))series.push({key,id,r,unit});
          else if(noteBySrc(source)==='Municipality')municipalities.set(key,id)
        }
      }
      // A published municipality cannot be disaggregated to its seat.
      // Keep supplementary towns on its grid for that entire edition.
      if(!pointLevels.has(noteBySrc(source))){
        const region=co&&regionsByUnit.get(officialFor(p,r)?.unit);
        if(region&&!isDistrict(r))addCandidate(published,region+'|'+r[0],id);
        else if(co&&!refs?.[source]&&noteBySrc(source)==='Municipality'&&outlines.has(old)&&!officialOutlines.has(old))
          unlinked.push([co+'|'+r[0],r]);
        continue
      }
      if(r[0]===1910||['hr00','h00','h80','h90','h20','h30','h41','+Gal00'].includes(source))continue;
      let unit=refs?.[source]?.[0];
      if(!unit&&parent&&co===parent.co&&!parent.partition&&!parent.group&&!thinCoverage.has(owner))unit=owner;
      const city=regionsByUnit.get(unit),early=regionsByUnit.get(old);
      const survey=source[0]==='v'?source:city||early;
      // Map border villages with the rest of their own survey even if
      // their old cell straddles the present international border.
      const region=co==='RO'&&survey?.startsWith('v')?survey:co;
      const inventory=unitsByRegion.get(region);
      if(!inventory||!co){
        // A projected district from a neighbouring country must not
        // cover a hole in a national settlement register.
        if(co&&areaLevel(old)&&source[0]==='+'&&!unit)tileChoices.set(r,null);
        continue
      }
      // The reporting footprint can include several tables and parallel
      // questions. Pick one layer for all of them before applying any
      // filters. A point contributes once, even when both questions exist.
      const key=region+'|'+r[0];
      if(!batches.has(key))batches.set(key,{region,inventory,points:new Map()});
      const b=batches.get(key);
      const direct=id===old&&outlines.has(old)&&!officialOutlines.has(old)&&!areaLevel(old);
      const local=officialOutlines.get(unit)?.co===co?unit:null;
      // Some linked towns (Senj, for example) have a verified cell in
      // this census inventory even though the static overlap list lacks
      // their municipality. Require agreement with the dated owner.
      const linked=local&&id!==old&&!areaLevel(old)&&outlines.has(old)&&
        !officialOutlines.has(old)&&tileOwner(old,r)===fixedID(local);
      const fine=inventory.early.has(old)||direct||linked?old:null;
      let entry=b.points.get(id);
      if(!entry){
        entry={early:fine,local,rows:[]};b.points.set(id,entry)
      }
      if(!entry.local&&local)entry.local=local;
      entry.rows.push(r)
    }
  }
  for(const [key,b] of batches){
    // A native regional series supplies the grid for accompanying
    // town supplements. A boundary-crossing unit from an adjacent
    // survey does not define the grid for this whole territory.
    b.entries=[...b.points.values()];
    const publishedGrid=(published.get(key)?.size||0)>=b.entries.length;
    chooseGrid(key,b,b.inventory,publishedGrid?['local']:['local','early'])
  }
  // An unmatched municipal row is still a pie. Do not reintroduce a
  // historical polygon in a register that uses official municipalities.
  for(const [key,r] of unlinked)if(published.has(key))tileChoices.set(r,null);
  districtSurveys();
  nestedTiling();
  for(const {key,id,r,unit} of series){
    const primary=municipalities.get(key);
    if(!primary||primary===id)continue;
    parallelReturns.add(r);
    tileChoices.set(r,unit)
  }
  indexHistoricAreas();
  officialFirst=preference;
  if(prepareSurvey){
    for(const p of places)for(const r of p[5]){
      const g=boundaryFor(p,r),id=localSource(p,r,g);
      if(id)laterMunicipality(p,r,id,true)
    }
    return
  }
  indexContributors()
}
function indexContributors(){
  const preference=officialFirst;officialFirst=true;
  const transfers=new Map(),reports=new Map();
  const assigned=new Map([...tileOwners].map(([t,cells])=>[t,new Set(cells.values())]));
  for(const p of places)for(const r of p[5]){
    const g=boundaryFor(p,r),id=localSource(p,r,g);
    if(id)addCandidate(localContributors,id,p);
    const local=municipalLinks.get(r);
    if(local&&local!==id)addCandidate(localContributors,local,p);
    const ref=fixedSource(p,r,g,id);
    indexSurveyRow(r,id,ref&&historicID(ref,r));
    if(ref){
      const owner=historicID(ref,r);
      addCandidate(historicContributors,owner,p);
      // Remember which areas need a drawing in this census, including
      // independent area returns from outside the regional inventory.
      if(!reports.has(r[0]))reports.set(r[0],new Map());
      const units=reports.get(r[0]);
      if(!units.has(owner)||id===owner)
        units.set(owner,id===owner&&!inRegionalSurvey(owner)?'separate':'local');
      if(!db.chapter&&owner!==id&&(!assigned.get(r[0])?.has(owner)||isDistrict(r)))
        recordSurveyCell(owner,id,r);
      // Only a direct link for the surveyed unit can move its whole
      // polygon. A village borrowing that polygon moves its count alone.
      if(id===p[6]&&verifiedMember(p,r)){
        const from=tileOwner(id,r);
        if(!from||commonID(from)===owner)continue;
        if(!transfers.has(r[0]))transfers.set(r[0],new Map());
        const cells=transfers.get(r[0]);
        const prior=cells.get(id);
        cells.set(id,prior===undefined||prior?.owner===owner?{from,owner}:null)
      }
    }
  }
  indexSurveyTransfers(transfers,reports);
  officialFirst=preference;planned=true
}
function resolvedID(p,r,outline=boundaryFor(p,r),historic=historicTiles,asWindow=grouped){
  return historic?fixedSource(p,r,outline):localGridID(p,r,outline,asWindow)
}
function localSource(p,r,outline){
  if(officialFirst&&tileChoices.has(r)){
    const id=tileChoices.get(r);
    return id?borderOwner(p[6],id):null
  }
  return sourceID(p,r,outline)
}
// Fallback for returns without a matching dated local inventory.
function sourceID(p,r,outline){
  if(r[2]==='hr00')return r[8];
  if(outline?.shape)return outline.shape;
  if(outline?.unit)return outline.unit;
  const id=p[6],fine=db.spatial.targets[id]||id;
  if(!outlines.has(fine))return null;
  if(officialFirst&&id!==fine){
    if(fine.startsWith('H')&&/^\+(BA|SI)/.test(r[2]))return null;
    if(officialFor(anchorFor(fine),r))return null
  }
  return borderOwner(id,fine)
}
// A repair and its resulting outline share the source metadata.
function adjustedShape(id,base,patch,trimmed){
  if(!patch)return base;
  // The same repaired rings can serve several census editions. Reuse
  // the coordinates, keeping each edition's original date and metadata.
  if(!patch.shapes){
    patch.shapes=new WeakMap();
    patch.paths=patch[1].map(rings=>polygon(rings,id));
    patch[1]=null
  }
  if(!patch.shapes.has(base))patch.shapes.set(base,{...base,trimmed:trimmed||base.trimmed,paths:patch.paths});
  return patch.shapes.get(base)
}
function areaShape(id,r){
  // An exact reporting vintage takes precedence over a later national cut.
  // Wait for the full roster before reuniting a potentially divided cell.
  const exact=outlines.get(id)?.get(r[0]);
  if(exact&&r[2]&&!dividedParents.has(id)&&!exact.divided&&
     (db.seamless?.[id]!=null||db.frontiers.edits[id]||db.borderFills?.local[id]))return wholeSurvey(id,exact);
  const fill=db.borderFills?.local[id]?.find(v=>v[0].includes(r[0]));
  return adjustedShape(id,surveyShape(id,r),fill,true)
}
// A frontier repair changes the drawing, never the land for which
// a census actually reported. Keep that footprint for the 20% test.
function surveyShape(id,r){
  const t=r[0];
  const swiss=swissGeometries.get(id);
  const g=db.frontiers.divided?.[id]?comparisonOutline(id):
    swiss?swiss.dates.get(t)||swiss.outline:
    officialOutlines.get(id)||referenceFor(anchorFor(id),r);
  const edition=outlines.get(id)?.get(t)||g;
  const base=borderShape(id,edition);
  const patch=db.refinements?.local?.[id]?.find(entry=>entry[0].includes(t));
  return adjustedShape(id,base,patch,false)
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
function latestTiles(tiles,historic=historicTiles){
  const dates=new Map(),absorbed=new Set();
  function edition(a){
    return nativeCensus(a.outline)?a.r[2]:a.outline.shape?'Swiss':a.outline.unit?'local':'early'
  }
  for(const a of tiles){
    const t=a.r[0],id=historicID(geometryID(a),historic&&a.r),country=censusTerritory(a.r);
    if(country&&comparisonOutline(id)?.co&&country!==comparisonOutline(id).co)continue;
    if(dateRank(dates.get(id)?.t||0)<dateRank(t))dates.set(id,{t,edition:edition(a)})
  }
  const current=tiles.filter(a=>{
    const id=historicID(geometryID(a),historic&&a.r),country=censusTerritory(a.r);
    if(country&&comparisonOutline(id)?.co&&country!==comparisonOutline(id).co)return !historic;
    const ref=dates.get(id);
    return !ref||a.r[0]===ref.t||!historic&&ref.t!==preferredYear&&edition(a)===ref.edition
  });
  // A window can straddle a merger. An older constituent already
  // included by a selected seat cannot also appear independently.
  for(const a of current)if(a.outline.joined){
    for(const k of a.outline.joined.slice(1))absorbed.add(k)
  }
  return absorbed.size?current.filter(a=>!absorbed.has(geometryID(a))):current
}
