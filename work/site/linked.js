// A dated drawing can contain local returns from a different statistical
// area. Show them on an otherwise empty outline without attributing another
// population to it. Only the aggregate in poolHistoric enters area totals.
const linkedByDate=new Map(),linkedByArea=new Map(),linkedTiles=new Map(),linkedSeats=new Map();
let linkedIndexed=false;
function indexLinkedTiles(){
  if(linkedIndexed||!db.refinements)return;
  for(const [id,g] of fixedOutlines){
    if(!g.editions||nativeCensus(g))continue;
    for(const [t,version] of g.editions){
      if(!version.tiles?.length)continue;
      // Use the points actually assigned to each local cell. Its namesake
      // can be absent, or several reporting places can share one polygon.
      const rows=[];
      let outside=false;
      for(const k of version.tiles)for(const p of localContributors.get(k)||[]){
        for(const r of p[5]){
          if(r[0]!==t||municipalReturn(r)||isDistrict(r)||parallelReturns.has(r))continue;
          const outline=boundaryFor(p,r);
          if(resolvedID(p,r,outline,false)!==k)continue;
          const source=fixedSource(p,r,outline),owner=source&&fixedID(source);
          const country=censusTerritory(r)||fixedOutlines.get(owner)?.co;
          if(country&&country!==g.co)continue;
          if(owner!==id)outside=true;
          rows.push({p,r,outline,owner})
        }
      }
      // A set entirely owned here has already taken the direct test.
      if(!outside)continue;
      const entry={id,t,rows,version};
      addCandidate(linkedByDate,t,entry);
      addCandidate(linkedByArea,id,entry)
    }
  }
  linkedIndexed=true
}
function linkedCoverage(entry,asWindow){
  const {id,t,rows,version}=entry;
  const g=fixedOutlines.get(id);
  if(asWindow&&g.editions.get(windowEdition(g.territory,t))!==version)return;
  const available=rows.filter(({p,r})=>choose(p,t,asWindow,'area')===r);
  if(!available.length)return;
  for(const cells of questionGroups(areaPlan(available,false))){
    const parts=cells.flatMap(a=>a.parts||[a]);
    const share=landShare(id,parts);
    if(meetsLandMinimum(share))return {parts,share,partial:cells.length<version.tiles.length}
  }
}
function planLinkedTiles(){
  linkedTiles.clear();linkedSeats.clear();
  if(!historicTiles||!db.refinements)return;
  indexLinkedTiles();
  // One fill per outline. A specifically selected date can displace an
  // older direct result, otherwise the direct result always takes priority.
  for(const date of shownYears().sort((a,b)=>dateRank(b)-dateRank(a))){
    for(const entry of linkedByDate.get(date)||[]){
      const id=entry.id,direct=tileByID.get(id);
      if(linkedTiles.has(id)||direct&&(direct.r[0]===date||date!==preferredYear))continue;
      const result=linkedCoverage(entry,grouped);
      if(!result)continue;
      const {parts,share,partial}=result;
      const outline=historicOutline(id,date,grouped),p=historicSeat(id,outline),r=mergeArea(parts);
      const tile={p,r,outline,parts,partial,landShare:share,linked:new Set(),comparisonID:id,
        lead:r[4][0],value:selectedValue(r),edition:grouped?windowEdition(outline.territory,date):date};
      linkedTiles.set(id,tile);
      linkedSeats.set(p,tile)
    }
  }
  if(grouped&&preferredYear!=null&&linkedTiles.size){
    const displaced=new Set();
    for(const id of linkedTiles.keys()){
      const prior=tileByID.get(id);
      if(!prior)continue;
      tileByID.delete(id);
      displaced.add(prior);
      for(const q of [prior,...(prior.parts||[])])if(tileByPlace.get(q.p)===prior)tileByPlace.delete(q.p)
    }
    if(displaced.size)mapped=mapped.filter(a=>!displaced.has(a))
  }
  // An owner can itself have failed the land minimum. Link only to a
  // displayed total containing this particular record and census question.
  for(const tile of linkedTiles.values())for(const part of tile.parts){
    const owner=reportingTile(tile,part.p);
    if(owner)tile.linked.add(owner.comparisonID)
  }
}
function linkedHistory(id){
  if(!historicTiles||!linkedByArea.has(id))return '';
  const dates=new Set();
  for(const entry of linkedByArea.get(id)){
    if(!choose(comparison.profile,entry.t,false)&&linkedCoverage(entry,false))dates.add(entry.t)
  }
  if(!dates.size)return '';
  const buttons=[...dates].sort((a,b)=>a-b).map(t=>`<button class="link" data-y="${t}">${t}</button>`).join(' · ');
  return `<details class="incomplete linkedHistory"><summary>Local returns outside the chart (${dates.size})</summary><p class="small">These dates have local evidence only. Select a year to inspect the figures.</p>${buttons}</details>`
}
function reportingTile(tile,p){
  const part=tile.parts.find(q=>q.p===p);
  const a=tileByID.get(part.owner);
  if(a&&(a.parts||[a]).some(q=>q.p===p&&q.r===part.r))return a
}
function linkedSummary(tile,buttons=false){
  if(!tile.linked.size)return 'Local records only. No historic total is added.';
  const labels=[...tile.linked].map(k=>{
    const name=esc(areaName(tileByID.get(k)));
    return buttons?`<button class="link" data-owner="${esc(k)}">${name}</button>`:name
  });
  const all=tile.parts.every(q=>reportingTile(tile,q.p));
  return (all?'Already counted in ':'Some entries already count toward ')+labels.join(' · ')
}
function linkedNote(tile){
  const units=tile.parts.map(({p,r})=>esc(p[0])+' ('+fmt(r[3])+')').join(' · ');
  const note=tile.comparisonID==='URO21_60026'&&tile.r[0]<=1920?
    'Valea Ierii was counted with Hășdate, and Cerc and Plopi with Finișel. '+anchor(kia+'erd2002/cjetn02.pdf#page=157','Cluj, pp. 157–158')+'. ':
    'These local returns supply the shading only. ';
  return `<div class="linkedNote"><b><i></i>Local returns · ${tile.r[0]}</b><p>${units}</p>${note}${linkedSummary(tile,true)}<p>The chart and area totals exclude this display.</p></div>`
}
