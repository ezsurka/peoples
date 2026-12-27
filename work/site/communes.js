// Some 1956 commune returns cover several modern municipalities. The source
// provides village populations but only one breakdown for the whole commune.
const widerByUnit=new Map(),widerByVillage=new Map();
function indexCommunes(){
  for(const [seat,group] of Object.entries(db.communes)){
    const unit='RO56_'+seat,base=byID.get(seat);
    const g={unit,seat,source:'GISCO',year:2021,co:'RO',group,
      code:group.units.map(k=>k.split('_')[1]).join(' + '),
      paths:group.rings.map(rings=>polygon(rings,unit))};
    delete group.rings;
    for(const id of group.units)widerByUnit.set(id,g);
    for(const village of Object.keys(group.villages))widerByVillage.set(village,g);
    anchors.set(unit,base);
    outlines.set(unit,new Map([[g.year,g]]));
    officialOutlines.set(unit,g);
    // Let a viewport entirely in a later subdivision find the original return.
    families.set(unit,[base]);
    familyOf.set(unit,new Set([unit]))
  }
}
function widerHistory(outline){
  const {group,unit:id}=outline,seat=byID.get(outline.seat),series=new Map(),rows=[];
  for(const k of Object.keys(group.villages)){
    const q=byID.get(k);
    for(const r of q[5]){
      const key=r[0]+'|'+areaQuestion(r);
      if(!series.has(key))series.set(key,[]);
      series.get(key).push({p:q,r,outline:boundaryFor(q,r)})
    }
  }
  for(const batch of series.values()){
    const whole=batch.find(a=>a.outline===outline);
    if(whole){rows.push(whole);continue}
    const parts=batch.filter(a=>a.outline?.unit?group.units.includes(a.outline.unit):true);
    if(!parts.length)continue;
    const r=mergeArea(parts);
    const count=parts.length,expected=r[0]===2021?group.units.length:Object.keys(group.villages).length;
    rows.push({p:seat,r,outline,parts,wider:true,comparisonID:id,units:count,
      partial:count<expected?expected:0})
  }
  rows.sort((a,b)=>a.r[0]-b.r[0]||areaPriority(a.r)-areaPriority(b.r));
  const profile=Object.assign([...seat],{x:seat.x,y:seat.y,nearby:[],areas:new Map(rows.map(a=>[a.r,a]))});
  profile[5]=rows.map(a=>a.r);
  return {id,outline,profile,selected,austrianView}
}
function widerNote(p,r){
  const g=r[2]==='RC1956'&&widerByVillage.get(p[6]);
  if(!g||g.seat!==p[6])return '';
  return 'The 1956 counts cover '+Object.keys(g.group.villages).length+' villages across '+g.group.units.length+' present-day municipalities. Group counts are available only for the whole commune.'
}
// Do not insert a commune total into a single village's pie-chart history.
function villageProfile(p){
  if(!p||!db.communes[p[6]])return p;
  const whole=choose(p,year)?.[2]==='RC1956';
  const view=Object.assign([...p],{x:p.x,y:p.y,nearby:p.nearby});
  view[5]=p[5].filter(r=>(r[2]==='RC1956')===whole);
  return view
}
function communeDetails(p,r){
  if(mapStyle==='pie'&&officialFirst&&db.communes[p[6]]){
    const n=db.communes[p[6]].villages[p[6]][1];
    return `<p class="small">Village population in 1956 · ${fmt(n)}. <button class="link" data-commune="${p[6]}">View the 1956 commune</button></p>`
  }
  if(mapStyle!=='area'||!officialFirst)return '';
  const g=selectedTile?.outline||comparison?.outline;
  if(g?.group){
    const {villages,page,source}=g.group;
    const list=Object.entries(villages).map(([k,[uid,n]])=>`<div class="share"><span>${esc(byID.get(k)[0])}</span><span>${fmt(n)}</span></div>`).join('');
    const back=visibleTile&&visibleTile.outline!==g?'<button class="link" id="smaller">View selected tile history</button>':'';
    return `<p class="small">This chart follows the larger commune in the 1956 table. ${back}</p>
      <details><summary>Village populations in 1956</summary>${list}
      <p class="small">${anchor(kia+'erd2002/'+source.slice(1)+'etn02.pdf#page='+page,'Varga · '+county[source.slice(1)]+' · p. '+page)}</p></details>`
  }
  const broader=widerByUnit.get(g?.unit);
  if(!broader)return '';
  const residents=Object.values(broader.group.villages).reduce((s,[id,n])=>s+(id===g.unit?n:0),0);
  return `<p class="small">In 1956, ${fmt(residents)} people lived in this area. The ethnic breakdown covers a larger commune. <button class="link" data-commune="${broader.seat}">View the 1956 commune</button></p>`
}
