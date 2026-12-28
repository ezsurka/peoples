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
function widerNote(p,r){
  const g=r[2]==='RC1956'&&widerByVillage.get(p[6]);
  if(!g||g.seat!==p[6])return '';
  return 'The 1956 counts cover '+Object.keys(g.group.villages).length+' villages across '+g.group.units.length+' present-day municipalities. Group counts are available only for the whole commune.'
}
// Do not insert a commune total into a single village's pie-chart history.
function villageProfile(p){
  if(!p||!p[5].some(r=>r[2][0]==='v'))return p;
  const level=r=>r?.[2]==='RC1956'&&db.communes[p[6]]?'wide':
    r&&noteBySrc(r[2])==='Municipality / commune'?'commune':'village';
  const scope=level(choose(p,year));
  const view=Object.assign([...p],{x:p.x,y:p.y,nearby:p.nearby});
  view[5]=p[5].filter(r=>level(r)===scope);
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
    const link=r?.[0]===1910&&g.seat==='M3705003'?anchor(kia+'erd2002/bhetn02.pdf#page=50','Varga · Geszt boundary note, p. 50'):'';
    const combined=g.components?.length>g.group.units.length;
    const context=combined?'This area also includes a municipality that shared a historic tile. The list below covers the 1956 commune only.':'This chart follows the larger commune in the 1956 table.';
    const list=Object.entries(villages).map(([k,[uid,n]])=>`<div class="share"><span>${esc(byID.get(k)[0])}</span><span>${fmt(n)}</span></div>`).join('');
    return `<p class="small">${context} ${link}</p>
      <details><summary>Village populations in 1956</summary>${list}
      <p class="small">${anchor(kia+'erd2002/'+source.slice(1)+'etn02.pdf#page='+page,'Varga · '+county[source.slice(1)]+' · p. '+page)}</p></details>`
  }
  return ''
}
