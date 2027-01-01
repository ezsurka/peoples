// A census can publish the same people by several questions or on two grids.
// An explicit selection is a complete, isolated edition. Automatic mode keeps
// the settlement returns and prefers ethnicity when the grids differ.
let activeTable='';
const tablePeriods=new Map();
const comparisonTables=new Set(['xSK1980N','xBY2019U']);
const languageTables=new Set(['xBG1926L','xBG2021L','xHR2001L','xHR2021L','xGB2011L','xMK2021L','xBY2019L']);
function tableEligible(r,style=requestedStyle){
  const s=r[2];
  if(activeTable)return s===activeTable;
  if(s==='wUA01'&&r[7]==='separate')return false;
  if(s[0]==='x'){
    if(s.startsWith('xYU')||comparisonTables.has(s))return false;
    // The 1926 ethnicity table covers cities alone. Let each historic
    // district try the full language roster if the cities fail the land test.
    if(s==='xBG1926L'&&style==='historic'&&basis==='auto')return true;
    if(languageTables.has(s))return basis==='lang'
  }
  // The Slovenia table is the complete 1991 municipal retabulation.
  return !(s==='tksi'&&r[0]===1991&&basis!=='lang'&&db.additions)
}
// Choose a single vintage for a complete inventory even when units split,
// merge or move between census questions. Keep unrelated partial surveys.
const turkishProvince=s=>/^wTR(?:1945|195[05]|196[05])L$/.test(s);
// The separate 1989 Latvian municipal inventory has a similar name.
const sovietRegion=s=>db.ext[s]?.[4]==='sovietRegion';
function inventory(s){
  if(sovietRegion(s)||s==='wUA01'||s==='wLV1989N')return s.slice(1,3);
  if(s.startsWith('tkuk'))return 'UA';
  if(s[0]==='x')return s.slice(1,3);
  if(s==='tksi')return 'SI';
  if(s.startsWith('wAT'))return 'AT';
  const m=/^[+w]?(FI|BY|LT|SI|HR|GB|MK|AL|BG|RS|GR|CZ|TR)\d/.exec(s);
  return m?.[1]
}
function indexTablePeriods(){
  if(!db.additions)return;
  const seen=new Set();
  for(const p of places)for(const r of p[5]){
    const group=inventory(r[2]);
    if(!group)continue;
    const id=r[2]+'|'+r[0]+'|'+r[1];
    if(seen.has(id))continue;
    seen.add(id);
    if(!tablePeriods.has(group))tablePeriods.set(group,[]);
    tablePeriods.get(group).push(r)
  }
}
function indexTables(){
  if(!db.additions)return;
  indexTablePeriods();
  for(const [id,m] of Object.entries(db.additions)){
    const label=tableLabel(id)+(m.tiles?'':' · Pies');
    $('censusTable').add(new Option(label,id))
  }
  $('censusTable').onchange=e=>openTable(e.target.value);
  $('clearTable').onclick=()=>openTable('')
}
function useInventory(p,r,start,end,style){
  if(activeTable||!db.additions)return true;
  // The 1910 returns straddle today's borders. Replace only the Burgenland
  // owners and Austrian Carinthian units, keeping the Slovenian villages.
  if(start<=1910&&end>=1920){
    if(preferredYear===1910){
      if(stateReturn(r[2]))return false
    }else if(r[0]===1910){
      if(r[2]==='h10'&&/^[UZ]AT11_1/.test(fixedID(p[6])))return false;
      if(end>=1923&&(r[2]==='at'&&p[6].startsWith('A105')||
          r[2].startsWith('+cari10')&&p[6].startsWith('AT')))return false
    }
  }
  const group=inventory(r[2]),rows=tablePeriods.get(group);
  if(!rows)return true;
  let latest=r[0],competing=false;
  for(const q of rows){
    if(q[0]<start||q[0]>end||!tableEligible(q,style)||!matchMeasure(q)||!resolutionVisible(q,style))continue;
    // In a shifted window, use the 2001 local grid or the 1991
    // state grid across Austria, never both. Earlier partial editions
    // share state IDs and can keep their latest date independently.
    // Czech districts and municipalities can overlap in a shifted
    // window. Choose a single grid whenever a district census competes.
    if(db.additions[q[2]]||q[2].startsWith('wAT01')||czechDistrict(q[2])||turkishProvince(q[2])||sovietRegion(q[2]))competing=true;
    if(dateRank(q[0])>dateRank(latest))latest=q[0]
  }
  return !competing||r[0]===latest
}
function tableLabel(id){
  const m=db.additions[id];
  return db.ext[id][1]+' '+m.year+' · '+m.question
}
function tableNote(id){
  const m=db.additions[id];
  let text=m.note;
  if(m.geography)text+=' '+m.geography;
  if(!m.tiles)text+=' Points locate reporting areas approximately. Census boundaries are unavailable.';
  if(id.startsWith('xBY'))text+=' Tiles combine separate urban and district returns on a common 2005 outline. Minsk is one city tile. Drybin shares the Horki outline.';
  if(id==='xAL1989N'||id==='xSI1991N')text+=' The comparison outlines group later municipalities and approximate the reporting areas.';
  return text
}
function leaveTable(){
  activeTable='';coverageKey='';
  if(location.hash.startsWith('#table-'))history.replaceState(null,'',location.pathname+location.search)
}
// A comparison grid should not leave empty lines or click targets on
// another census inventory (e.g. wards over the ethnic-group MSOAs).
const tableCountries=new Set();
function useReference(g){
  if(g.common)return !activeTable&&!g.fixedID.startsWith('DYU');
  if(commonID(g.fixedID)!==g.fixedID)return false;
  if(g.fixedID.startsWith('D')||activeTable)return false;
  return !tableCountries.has(g.co)
}
function openTable(id,style='pie',territory=''){
  if(id&&requireSettlements(()=>openTable(id,style,territory),style))return;
  if(id&&!db.additions?.[id])return;
  stop();closePops();hideSearch();comparison=null;key='';coverageKey='';
  if(!id){
    leaveTable();
    if(selected&&!choose(selected,year))selected=null;
    updateRecords();return
  }
  activeTable=id;
  leaveRegions('pie');
  const meta=db.additions[id];
  mode='c';basis='auto';grouped=false;preferredYear=null;offsetYear=0;priorView=null;
  requestedStyle=style;officialFirst=true;$('reference').value='official';
  year=meta.year;
  // A direct link can be the first map opened from the coverage index.
  // Wait for this census before choosing a district or framing the map.
  if(territory&&waitForSeries(requestedSeries(),()=>openFeatured(location.hash.slice(1))))return;
  const rows=byYear[year].filter(p=>p[5].some(r=>r[2]===id));
  selected=rows.reduce((a,b)=>choose(a,year)[3]>=choose(b,year)[3]?a:b);
  pin=[selected[3],selected[4],selected[0]];$('inspector').scrollTop=0;
  if(!territory)fitReportingUnits(rows.map(p=>({p,outline:officialFor(p,choose(p,year))})));
  updateRecords();
  if(territory)focusTerritory(territory);
  if(location.protocol!=='file:')history.replaceState(null,'','#table-'+id+(territory?'-'+territory:'')+styleSuffix(style))
}
function tableControls(){
  tableCountries.clear();
  if(historicTiles)for(const a of mapped)if(!a.outline.common&&a.outline.fixedID?.startsWith('D'))tableCountries.add(a.outline.co);
  const m=db.additions?.[activeTable];
  $('tableRow').hidden=!db.additions||mode!=='c'||regionalView();
  $('censusTable').value=activeTable;
  $('clearTable').hidden=!m;
  if(m){
    $('clearTable').textContent=tableLabel(activeTable)+(m.tiles?'':' · Pies only')+' ×';
    $('clearTable').title='Return to all census tables';
    for(const id of ['basisRow','greekRow','austriaRow','referenceRow'])$(id).hidden=true;
    $('areaExplain').textContent=tableNote(activeTable)
  }
  for(const id of ['areas','historic'])$(id).disabled=!!m&&!m.tiles
}

// Assign a displayed unit to one reporting territory. A country total,
// a regional marker or a clipped gap fill never creates another local unit.
function mapTerritory(a){
  const q=a.parts?.[0]||a,s=q.r[2];
  // Keep the imperial reporting grid separate from modern national totals.
  if(s==='xRU1897L')return 'RU';
  const co=censusTerritory(q.r)||q.outline?.co||presentCountry(q.p);
  if(co)return co==='EL'?'GR':co;
  if(/^ksh\d+$/.test(s))return 'HU';
  // Keep uncoded imperial returns separate from modern country claims.
  if(s==='+Gal00')return 'Galicia';
  if(s==='at'||/^\+.*10C$/.test(s))return 'Cisleithania';
  return ''
}

function styleSuffix(style){
  return style==='pie'?'':style==='area'?'-areas':'-historic'
}
function fitReportingUnits(rows){
  free();
  // Include island and rural outlines beyond their markers. Reserve
  // space for the display controls, the table name and the legend.
  let left=180,right=-180,top=180,bottom=-180;
  for(const {p,outline} of rows){
    left=Math.min(left,p.x);right=Math.max(right,p.x);
    top=Math.min(top,p.y);bottom=Math.max(bottom,p.y);
    for(const f of outline?.paths||[]){
      left=Math.min(left,f.a);right=Math.max(right,f.c);
      top=Math.min(top,f.b);bottom=Math.max(bottom,f.d)
    }
  }
  const header=Math.min(H*.36,W<=840?166:116),footer=Math.min(H*.23,104);
  // A phone can need less than four pixels per degree for the 1897 districts.
  z=clamp(Math.min((W-70)/Math.max(.22,right-left),(H-header-footer)/Math.max(.18,bottom-top)),1,1500);
  cx=(left+right)/2;cy=(top+bottom)/2-(header-footer)/(2*z);
}
let pendingTerritory=null;
function focusTerritory(code){
  // A cold Historic Tiles link can have just a handful of areas until
  // their reporting land is loaded. Fit and select from the complete list.
  if(repeatPlan){
    pendingTerritory={code,records:all,signature:recordSignature(),selected};
    return
  }
  pendingTerritory=null;
  const rows=mapped.filter(a=>mapTerritory(a)===code);
  if(!rows.length)return;
  fitReportingUnits(rows);
  select(rows[0].p,false,mapStyle==='pie'?null:rows[0]);
  timeUI()
}
function finishTerritoryFocus(){
  if(!pendingTerritory||repeatPlan)return;
  const pending=pendingTerritory;
  pendingTerritory=null;
  if(pending.records===all&&pending.signature===recordSignature()&&pending.selected===selected)
    focusTerritory(pending.code)
}
function openLocalMap(code,start,width,style){
  if(!localPeriod(db.dataIndex,code,width,start))return;
  stop();closePops();hideSearch();
  if(activeTable)leaveTable();
  leaveRegions('pie');
  selected=comparison=priorView=preferredYear=null;key=coverageKey='';
  mode='c';basis='auto';austrianView='local';greekView='auto';requestedStyle=style;
  officialFirst=true;$('reference').value='official';
  offsetYear=0;grouped=width>1;windowSize=grouped?width:10;
  year=years.filter(t=>t>=start&&t<start+width).at(-1);
  if(waitForSeries(requestedSeries(),()=>openFeatured(location.hash.slice(1))))return;
  changeYear(year);
  focusTerritory(code)
}
