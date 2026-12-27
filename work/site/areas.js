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
function placement(p,r,outline){
  // Use one resolution rule for the visible dates, the map and its histories.
  if(outline?.unit)return {fine:outline.unit,visit:outline.unit,native:true};
  const id=p[6],native=outline&&(outline.year===r[0]||r[0]===1910||r[2].startsWith('ksh')||r[2].startsWith('wIT')||['h80','h90','h00','h20','h30','h41'].includes(r[2]));
  const fine=native?id:db.spatial.targets[id]||id;
  if(!outlines.has(fine))return null;
  if(officialFirst&&!native){
    // Border slivers can contain a pin from another country's census.
    // A village outside its local layer cannot repopulate an old polygon
    // whose seat is already being counted in a modern unit.
    if(fine.startsWith('H')&&/^\+(BA|SI)/.test(r[2]))return null;
    if(id!==fine&&officialFor(anchorFor(fine),r))return null
  }
  const parent=native?null:db.spatial.parents[id];
  return {fine,parent,visit:parent||fine,native}
}
function areaPlan(rows){
  const counts=new Map(),pending=[],units=new Map();
  for(const a of rows){
    const place=placement(a.p,a.r,a.outline);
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
      if(r[0]<other[0])continue;
      if(r[0]===other[0]){
        if(group.native&&isDistrict(other))continue;
        if(!(native&&isDistrict(r))){
          if(areaQuestion(r)===areaQuestion(other)){
            group.parts.push(a);continue
          }
          if(areaPriority(r)>=areaPriority(other))continue
        }
      }
    }
    units.set(id,{first:r,parts:[a],large,native})
  }
  const output=[];
  for(const [id,g] of units){
    const local=officialOutlines.get(id),parts=g.parts;
    const seat=local?.seat&&parts.find(a=>a.p[6]===local.seat);
    const p=seat?.p||anchorFor(id);
    if(parts.length===1&&p===parts[0].p&&!g.large){output.push(parts[0]);continue}
    const r=mergeArea(parts),v=key?new Map(pairs(r[4])).get(key)||0:0;
    output.push({p,r,parts,large:g.large,lead:r[4][0],value:v/shareBase(r),outline:local||referenceFor(p,r)})
  }
  return output
}
const areaCount=a=>a.parts?.length||1;
const areaSubtitle=a=>a.parts?fmt(areaCount(a))+' mapped '+(a.parts.length===1?'entry':'entries'):noteBySrc(a.r[2]);
const areaName=a=>formatPlace(a.p)+(a.parts?' area':'');
function planDisplay(){
  tileByPlace.clear();tileByID.clear();
  mapped=all;
  if(mapStyle==='area'){
    mapped=areaPlan(all).sort((a,b)=>b.r[3]-a.r[3]);
    for(const a of mapped){
      tileByID.set(a.p[6],a);
      if(a.outline.unit)tileByID.set(a.outline.unit,a);
      if(a.parts)for(const part of a.parts)tileByPlace.set(part.p,a)
    }
  }
  areaPaintOrder=mapStyle==='area'?mapped.slice().sort((a,b)=>areaLevel(b.p[6])-areaLevel(a.p[6])):[];
  syncTile()
}
const mapSelection=()=>visibleTile?.p||selected;
function areaProfile(tile){
  if(comparison&&tile===selectedTile)return comparison.profile;
  if(!tile)return mapStyle==='pie'?villageProfile(selected):selected;
  if(tile.profile)return tile.profile;
  const p=tile.p,id=p[6],parents=familyOf.get(id);
  if(!parents)return p;
  const candidates=new Set([p]);
  for(const k of parents)for(const q of families.get(k))candidates.add(q);

  const series=new Map();
  for(const q of candidates)for(const r of q[5]){
    if(austrianView==='district'?localReturn(r):actualDistrict(q,r))continue;
    const index=r[0]+'|'+areaQuestion(r);
    if(!series.has(index))series.set(index,[]);
    series.get(index).push({p:q,r,outline:boundaryFor(q,r)})
  }
  const rows=[];
  for(const group of series.values()){
    const item=areaPlan(group).find(a=>geometryID(a)===geometryID(tile));
    if(item)rows.push(item)
  }
  // Use the identical object for the current column, including windows in
  // which a second question was available at only some of the locations.
  const slot=rows.findIndex(a=>a.r[0]===tile.r[0]&&areaQuestion(a.r)===areaQuestion(tile.r));
  if(slot<0)rows.push(tile);else rows[slot]=tile;
  rows.sort((a,b)=>a.r[0]-b.r[0]||areaPriority(a.r)-areaPriority(b.r));
  if(officialFirst)flagLocalFragments(geometryID(tile),rows,tile.outline);
  const result=Object.assign([...p],{x:p.x,y:p.y,nearby:[],areas:new Map(rows.map(a=>[a.r,a]))});
  result[5]=rows.map(a=>a.r);
  tile.profile=result;
  return result
}
function assignmentNote(p,tile){
  if(tile.wider)return 'Village or municipality on the larger commune footprint';
  if(tile.origins)return comparisonNote(p,tile);
  const k=p[6],name=db.spatial.named[k];
  if(tile.outline.unit){
    const why=Object.values(db.official.links[k]||{}).find(link=>link[0]===tile.outline.unit)?.[1];
    const how={parent:'2011 village census · commune',inside:'Inside the boundary',exact:'Exact name',accent:'Name matches without accents'};
    return (how[why]||why+' code')+' · '+tile.outline.co+' '+tile.outline.code
  }
  if(tile.large)return 'Single return in the larger area';
  if(k===tile.p[6])return 'Linked boundary';
  if(!name)return 'Inside the boundary';
  return (name[0]==='exact'?'Exact name':'Name matches without accents')+' · '+name[1].toLocaleString('en-US',{maximumFractionDigits:2})+' km between map points'
}
function entryName(p,r,tile){
  // The GISta modern-name column can give two old settlements the same
  // label. Use the original name next to its contribution in that case.
  if(p[1]&&r[2].startsWith('h')&&tile.parts.some(a=>a.p!==p&&a.p[0]===p[0]))return p[1];
  return p[0]
}
function areaNotes(tile){
  const {r,parts,large}=tile;
  const text=tile.wider?'These entries belong to the larger commune in the 1956 table.':tile.origins?comparisonMethod(tile)+' Percentages show how much of each tile lies inside this outline.':large?'This larger outline has one mapped entry.':parts.length===1?'One entry is assigned to this area.':'This total combines entries assigned to the same area.';
  const weighting=sharesOnly(r[2])&&parts.length>1?' Published shares are weighted by population.':'';
  return `<details id="members"><summary>`+esc(areaSubtitle(tile))+` · View sources</summary>
    <p class="small">`+text+weighting+` This is a geographic estimate. The census may cover a different area.</p>
    <div class="componentList">`+parts.map(({p:q,r:v})=>`<div><button class="link" data-village="${esc(q[6])}" title="See this entry in Pie charts">${esc(entryName(q,v,tile))}<small>${esc(assignmentNote(q,tile))}</small></button><span>${fmt(v[3])}</span><button class="componentSource" data-notes="${esc(q[6])}" title="View census source" aria-label="Source for ${esc(q[0])}">${icon('book')}</button></div>`).join('')+`</div></details>`
}
