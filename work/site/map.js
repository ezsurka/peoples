let cPaths,hydroPaths,adminPaths,localPaths,townPaths,borderMode,gridCanvas,gridData,gridSteps,cellIndex,gridGroups,palette;
let borderCanvas=document.createElement('canvas');
const previewBorders=document.createElement('canvas'),queryPath=document.createElement('canvas').getContext('2d');
const modernInk=getComputedStyle(document.documentElement).getPropertyValue('--modern').trim();
const oakInk=getComputedStyle(document.documentElement).getPropertyValue('--oak').trim();
// Link geometry to the reporting unit, independent of the census publisher.
// For a reference area with several editions, ties favor the earlier map.
const outlines=new Map(),officialOutlines=new Map();
let officialFirst=true;
function officialFor(p,r){
  // The KSH city return is the entire capital after the 1950 enlargement.
  if(r?.[2]==='ksh01')return officialOutlines.get('UHU21_13578');
  if(!officialFirst||!p||!r)return null;
  if(r[2]==='RC1956'&&db.communes[p[6]])return widerByVillage.get(p[6]);
  const target=db.official.links[p[6]]?.[r[2]];
  if(target&&r[0]<1970&&r[2].startsWith('tksk')&&db.municipalGroups[target[0]]&&referenceFor(p,r)){
    // Bratislava and Košice have separate settlement records in the
    // earlier tables. Whole-city returns on the borough union come later.
    return null
  }
  return target&&(outlines.get(target[0])?.get(r[0])||officialOutlines.get(target[0]))
}
function indexOfficial(){
  const borderTiles=new Set(db.tableBorderTiles);
  for(const [unit,[name,x,y,year,co,code,seat,parts]] of Object.entries(db.official.tiles)){
    const p=[name,'',co,x,y,[],unit,''];
    Object.assign(p,{x,y:merc(y),nearby:[]});anchors.set(unit,p);
    const source=db.tableMapSources?.[unit.slice(0,3)]||
      (unit.startsWith('DBY')?'CIESIN':unit.startsWith('DAL')?'GISCO':co==='GB'?'ONS':co==='IE'?'CSO':unit.startsWith('C00H')?'GISta':db.chapter==='districts'?'Atlas Fontium':co==='AL'?'INSTAT':co==='LV'?'VZD':['BA','ME','XK','UA','MD'].includes(co)?'geoBoundaries':'GISCO');
    const dates=new Map();
    function add(year,code,parts){
      for(const poly of parts)if(typeof poly[0]!=='number')for(const ring of poly){
        for(let i=2;i<ring.length;i++)ring[i]+=ring[i-2];
        if(db.chapter)for(let i=0;i<ring.length;i++)ring[i]/=10
      }
      const outline={unit,year,co,code,seat,source,paths:parts.map(rings=>polygon(rings,unit))};
      if(borderTiles.has(unit))outline.trimmed=true;
      dates.set(year,outline)
    }
    add(year,code,parts);
    for(const vintage of db.official.vintages?.[unit]||[])add(...vintage);
    outlines.set(unit,dates);officialOutlines.set(unit,dates.get(year))
  }
  delete db.official.tiles;delete db.official.vintages
}
function attachBoundary(id,year,source,paths){
  if(!outlines.has(id))outlines.set(id,new Map());
  const dates=outlines.get(id);
  if(!dates.has(year))dates.set(year,{year,source,paths:[]});
  dates.get(year).paths.push(...paths)
}
function boundaryFor(p,r){
  if(countryPoint(p))return null;
  if(p?.outline?.region!=null)return p.outline;
  if(r?.[2]==='hr00')return r[8]?comparisonOutline(r[8]):null;
  // A city such as Senj has a modern point ID with its 1910 commune
  // registered in the same crosswalk that the Tiles view uses.
  return officialFor(p,r)||referenceFor(p,r)||
    (r?.[2]==='hr'?comparisonOutline(db.spatial.targets[p[6]]):null)
}
function referenceFor(p,r){
  const dates=outlines.get(p[6]);
  if(!dates||!r)return null;
  if(dates.has(r[0]))return dates.get(r[0]);
  let best=null,delta=Infinity;
  for(const entry of dates.values()){
    if(entry.year===null)continue;
    const diff=Math.abs(entry.year-r[0]);
    if(diff<delta||diff===delta&&entry.year<best.year){best=entry;delta=diff}
  }
  return best??dates.get(null)??null
}
const hasArea=a=>!!a.outline;
const borrowed=a=>hasArea(a)&&a.outline.year!==a.r[0];
function geometryNote(g,r){
  if(g?.joined)return g.joined.length+' local cells · '+g.year+' '+g.source+' outline for '+r[0]+' data';
  if(!g||g.year===r[0])return '';
  if(g.year===null)return 'Modern cadastre · 1910 units';
  return g.year+' '+g.source+' outline for '+r[0]+' data'
}
function geometryDetails(g,r){
  if(!g)return '';
  if(db.additions?.[r[2]]?.geography)return db.additions[r[2]].geography;
  if(g.joined)return 'The '+r[0]+' return for '+anchorFor(g.joined[0])[0]+' includes '+g.joined.slice(1).map(k=>anchorFor(k)[0]).join(', ')+'. These places share one total.';
  if(g.divided)return 'The modern border divides the 1910 survey area. Each side has its own returns.';
  if(g.fineTiles)return refinedDescription(g);
  if(g.unit?.startsWith('DGB'))return 'ONS · 2011 electoral ward '+g.code+'. Main language of residents aged three and over.';
  if(nativeCensus(g))return g.year+' '+g.source+' · '+(g.co==='GB'?'Middle layer Super Output Area':'electoral division')+' '+g.code+'. Each symbol represents the whole statistical unit.';
  if(stateReturn(r[2]))return 'State total on a 2010 Eurostat GISCO outline. State boundaries and language questions changed between censuses.';
  if(g.fixedID)return 'Reference outline. The reporting territory may differ from this boundary.';
  if(g.source==='Atlas Fontium')return g.year+' district reconstruction · Atlas Fontium. A shared district can use its identical 1921 outline in 1931.';
  if(g.year===2010&&r[2].startsWith('ksh'))return 'Eurostat GISCO · NUTS 3, 2010. The county outlines are a reference for the earlier KSH figures. Municipalities may have changed counties.';
  if(g.group)return '1956 census on 1992 commune geography. Reconstructed from the listed villages and the union of their 2021 GISCO municipalities.';
  if(g.partition?.swiss)return 'Swiss Federal Statistical Office · Combined municipal boundaries from '+g.year+'.';
  if(g.source==='GISta'&&g.unit)return 'Combined 1910 political communes · GISta '+g.code+'. These successors approximate one earlier reporting area.';
  if(g.source==='INSTAT')return g.year===2011?
    'INSTAT · 2011 local government unit '+g.code+'. A point locates the commune. Its figures cover the entire outline.':
    'INSTAT · 2023 county '+g.code+'. The same county outline covers the 2011 and 2023 county totals in Historic Tiles.';
  if(g.source==='CIESIN')return '2005 Belarus districts · CIESIN via geoBoundaries. Cities and surrounding districts share a comparison outline.';
  if(g.source==='geoBoundaries')return g.year+' geoBoundaries · '+g.co+' '+g.code+'. The area combines recorded places. Their coverage varies by census.';
  if(g.unit)return g.year+' '+(g.co==='LV'?'Latvian State Land Service':'Eurostat GISCO')+' · '+g.co+' '+g.code+'. The totals cover the available returns in this unit. Historical boundaries and settlement coverage may differ.';
  if(g.year===null)return 'The shape groups modern ČÚZK cadastral areas according to the 1910 municipality. It approximates the historical unit. Later censuses can cover a larger or smaller territory.';
  const source=g.source==='Galicia'? 'Ostafin et al. · Galicia cadastre':g.source;
  return source+' · '+g.year+' local outline. '+(g.year===r[0]?'The boundary and census refer to the same year.':'The shape may differ from the area counted in '+r[0]+'. Only the geometry is reused.')
}
const referenceInk='#604669';
let reusedKey='';
let areaHits=[];
const screen=(x,y)=>[(x-cx)*z+W/2,(y-cy)*z+H/2];
function path(arr,closed=false){
  const p=new Path2D();
  let a=180,b=180,c=-180,d=-180;
  for(let i=0;i<arr.length;i+=2){
    let x=arr[i]/1e4,y=arr[i+1]/1e4;
    if(i===0)p.moveTo(x,y);else p.lineTo(x,y);
    a=Math.min(a,x);b=Math.min(b,y);c=Math.max(c,x);d=Math.max(d,y)
  }
  if(closed)p.closePath();
  return {p,a,b,c,d};
}
// The detailed ink, fill and hit test all follow the same surveyed edge.
// Original rings remain the basis for coverage and statistical operations.
const surveyEdges=new Map();
// Integer anchors are in 1/10,000 projected degrees. A fractional
// endpoint belongs to a later cut and must never match by rounding.
const vertexID=(x,y)=>Number.isInteger(x)&&Number.isInteger(y)?x*2000000+y:NaN;
function indexSurveyEdges(lines){
  for(const row of lines){
    const first=vertexID(row[0],row[1]),last=vertexID(row[2],row[3]);
    let x=row[0]*coordinateScale/1e4,y=row[1]*coordinateScale/1e4;
    for(let i=4;i<row.length;i+=2){
      x+=row[i];y+=row[i+1];
      row[i]=x*1e4/coordinateScale;row[i+1]=y*1e4/coordinateScale
    }
    if(!surveyEdges.has(first))surveyEdges.set(first,new Map());
    surveyEdges.get(first).set(last,row)
  }
}
function surveyRing(ring){
  if(!surveyEdges.size)return ring;
  let points=null,start=0;
  let prev=vertexID(ring[0],ring[1]);
  for(let i=2;i<ring.length;i+=2){
    const a=prev;
    prev=vertexID(ring[i],ring[i+1]);
    const edge=surveyEdges.get(Math.min(a,prev))?.get(Math.max(a,prev));
    if(!edge)continue;
    if(!points)points=[];
    for(;start<i;start++)points.push(ring[start]);
    // A clipped edge no longer has the two original anchors. Only intact
    // pairs match, and both neighboring polygons use the same bends.
    if(a<prev)for(let j=4;j<edge.length;j+=2)points.push(edge[j],edge[j+1]);
    else for(let j=edge.length-2;j>=4;j-=2)points.push(edge[j],edge[j+1])
  }
  if(!points)return ring;
  for(;start<ring.length;start++)points.push(ring[start]);
  return points
}
function polygon(rings,id){
  if(typeof rings[0]==='number')return indexedPolygon(rings,id);
  const outer=path(surveyRing(rings[0]),true);
  for(let i=1;i<rings.length;i++)outer.p.addPath(path(surveyRing(rings[i]),true).p);
  const match=/^\d{6}$/.test(id)?'A'+id:id;

  return {...outer,id,match,rings}
}
function buildPaths(){
  readModern(db.modern,db.modernInfo);
  cPaths=historicBlocks(db.historicLines);

  hydroPaths=db.hydro.map(([lake,rank,arr])=>({...path(arr,lake),lake,rank}));
  adminPaths=db.admin.map(a=>path(a));
  for(let key of ['modern','historicLines','hydro','admin'])delete db[key];
}
function buildSurveyPaths(){
  indexSurveyEdges(db.surveyLines||[]);
  delete db.surveyLines;
  localPaths=db.prov.flatMap(([id,polys])=>polys.map(a=>polygon(a,id)));
  townPaths=db.detail.map(([id,a])=>polygon(a,id));
  for(const f of [...localPaths,...townPaths]){
    if(byID.has(f.match)||Object.hasOwn(db.spatial.anchors,f.match))attachBoundary(f.match,1910,'GISta',[f])
  }
  // The cadastral concordance groups present-day parcels by 1910 unit.
  // Leave their survey year unset and identify them as modern proxies.
  for(const [type,year,source] of [['czech',null,'ČÚZK · modern cadastre grouped by 1910 unit'],['galicia',1910,'Galicia'],['courts',1910,'GISta'],['tyrol',2021,'GISCO'],['counties',2010,'GISCO']]){
    for(const [id,pieces] of Object.entries(db.localAreas[type])){
      attachBoundary(id,year,source,pieces.map(rings=>polygon(rings,id)))
    }
  }
  delete db.localAreas;indexOfficial();
  const dated=new Map();
  for(const p of places)if(p.swiss){
    for(const r of p[5]){
      const index=r[7],unit=db.swiss[index];
      if(!unit)continue;
      if(!dated.has(index))dated.set(index,unit[3].map(rings=>polygon(rings,p[6])));
      attachBoundary(p[6],r[0],'Swiss FSO',dated.get(index));
      const outline=outlines.get(p[6]).get(r[0]),id='F'+index;
      outline.shape=id;
      if(!swissGeometries.has(id))swissGeometries.set(id,{places:new Set()});
      const g=swissGeometries.get(id);
      g.places.add(p);
      if(!g.outline||r[0]>g.outline.year){g.outline=outline;g.seat=p}
    }
  }
  for(const unit of Object.values(db.swiss))unit.length=3;
  for(let key of ['prov','detail'])delete db[key];
}
function prepareGrid(){
  const raw=db.heg[0],grid=db.heg[1];
  gridGroups=raw.map((s,i)=>{
    let n=s.split(' [')[0];n=n[0].toUpperCase()+n.slice(1);
    let g=Object.keys(labels).find(k=>labels[k]===n)||({Rusyn:'rt',Romani:'rm',Belarusan:'by',Bosnian:'bn'}[n]);
    if(!g){g='e'+i;labels[g]=n}
    return g
  });
  const a=db.binary,cell=new Uint32Array(1121*564);let ptr=0;
  gridSteps=[];
  for(let i=0;i<135;i++){
    const len=a[ptr++],sub=a.subarray(ptr,ptr+len*2);
    let pos=0;
    for(let k=0;k<sub.length;k+=2)sub[k]=pos+=sub[k];
    gridSteps.push(sub);ptr+=len*2
  }
  cellIndex=cell;gridData=grid;
  gridCanvas=document.createElement('canvas');gridCanvas.width=1121;gridCanvas.height=2160;
  palette=gridGroups.map(k=>rgb(k));
}
// Share the atlas palette (including computed HSL colors) with the HEG grid.
const rgbCache=new Map();
let mixCache=new WeakMap();
const well=document.createElement('canvas').getContext('2d',{willReadFrequently:true});
function rgb(k,m){
  const ink=color(k,m);
  if(!rgbCache.has(ink)){
    well.fillStyle=ink;well.fillRect(0,0,1,1);
    rgbCache.set(ink,well.getImageData(0,0,1,1).data)
  }
  return rgbCache.get(ink)
}
// Only the paint weights change. The legend, inspector and share highlights
// still have every observation, including multiple answers and rounded HEG shares.
const excludedColors=new Set(),emptyBlend=[209,212,210];
const blendStorage='peoples.excludedColors';
function loadBlend(){
  try{
    for(const k of JSON.parse(sessionStorage.getItem(blendStorage)||'[]')){
      if(typeof k==='string'&&Object.hasOwn(labels,k))excludedColors.add(k)
    }
  }catch{}
}
function changeBlend(k,include){
  if(!k)excludedColors.clear();
  else if(include)excludedColors.delete(k);
  else excludedColors.add(k);
  try{sessionStorage.setItem(blendStorage,JSON.stringify([...excludedColors]))}catch{}
  mixCache=new WeakMap();
  contextView=null;
  if(mode==='e')drawGrid();
  legend();requestMap(true)
}
function blendChannels(v,grid=false,m){
  let r=0,g=0,b=0,sum=0,removed=false;
  for(let i=0;i<v.length;i+=2){
    const id=v[i],name=grid?gridGroups[id]:id;
    if(excludedColors.has(name)){removed=true;continue}
    const n=grid?v[i+1]/1000:v[i+1],channels=grid?palette[id]:rgb(name,m);
    r+=n*channels[0];g+=n*channels[1];b+=n*channels[2];sum+=n
  }
  if(!sum)return removed?emptyBlend:rgb('na').slice(0,3);
  // Preserve the published thousandths in cells untouched by the filter.
  const base=grid&&!removed?1:sum;
  return [Math.round(r/base),Math.round(g/base),Math.round(b/base)]
}
function mixColor(record){
  const v=record[4];
  if(v.length===2&&!excludedColors.has(v[0]))return color(v[0],record[1]);
  if(mixCache.has(record))return mixCache.get(record);
  const fill='rgb('+blendChannels(v,false,record[1]).join(',')+')';
  mixCache.set(record,fill);return fill
}
const populationRadius=(n,unit)=>Math.sqrt(n)*unit;
const circleUnit=()=>(countryView() ? .008 : .041)*clamp((z/65)**.73,.28,5.2)*Number($('size').value)/100;
function populationSamples(unit){
  const big=10**Math.floor(Math.log10((19/unit)**2));
  return [big/100,big/10,big].map(n=>Math.max(1,Math.round(n)))
}
function populationKey(){
  const el=$('samples');el.hidden=$('sizeRow').hidden;
  $('sizeValue').textContent=$('size').value+'%';
  if(el.hidden)return;
  const unit=circleUnit();
  const samples=populationSamples(unit);
  el.setAttribute('aria-label','People per circle, at this scale. '+samples.map(fmt).join(', '));
  localize(el);
  el.innerHTML=samples.map(n=>`<span><i style="--d:${2*populationRadius(n,unit)}px"></i>${fmt(n)}</span>`).join('')
}
function cellAt(x,y){
  let j=Math.floor((x+24.5000622)/.0833333),k=Math.floor((76.9999332-y)/.0833333);
  return j>=0&&j<1121&&k>=0&&k<564?k*1121+j:-1
}
function gridInfo(x,y){
  const idx=cellAt(x,y),v=gridData[cellIndex[idx]];
  if(!v||v.length===0)return [];
  return pairs(v).map(([k,n])=>[gridGroups[k],n])
}
function cellHistory(x,y){
  const idx=cellAt(x,y);let last=0,steps=[];
  if(idx<0)return [];
  gridSteps.forEach((s,j)=>{
    let lo=0,hi=s.length/2-1;
    while(lo<=hi){
      let m=(lo+hi)>>1;
      if(s[2*m]<idx)lo=m+1;else if(s[2*m]>idx)hi=m-1;
      else{last=s[2*m+1];break}
    }
    if(!j||last!==steps.at(-1)[1])steps.push([j+1886,last])
  });
  return steps.map(([t,id],j)=>[t,(steps[j+1]?.[0]||2021)-1,pairs(gridData[id]).map(([k,n])=>[gridGroups[k],n])])
}
function drawGrid(){
  ranked={};
  cellIndex.fill(0);
  for(let t=0;t<=year-1886;t++){
    let s=gridSteps[t];
    for(let j=0;j<s.length;j+=2)cellIndex[s[j]]=s[j+1]
  }
  let lut=new Uint32Array(gridData.length),counts=new Uint32Array(gridData.length);
  for(let k of cellIndex)counts[k]++;
  for(let k=1;k<counts.length;k++){
    if(!counts[k])continue;
    const v=gridData[k];
    let [r,g,b]=key?[0,0,0]:blendChannels(v,true),a=key?0:216;
    for(let j=0;j<v.length;j+=2){
      let id=v[j],w=v[j+1],name=gridGroups[id];
      ranked[name]=(ranked[name]||0)+w*counts[k];
      if(key===name){[r,g,b]=palette[id];a=30+220*w/1000}
    }
    lut[k]=(a<<24)|(b<<16)|(g<<8)|r
  }
  links=Object.keys(ranked).sort((a,b)=>ranked[b]-ranked[a]);
  if(key&&!links.includes(key)){key='';return drawGrid()}
  let c=gridCanvas.getContext('2d'),im=c.createImageData(1121,2160),pixels=new Uint32Array(im.data.buffer);
  for(let j=0;j<2160;j++){
    const start=cellAt(-24.5,latAt(-120+(j+.5)/24));
    if(start>=0)for(let i=0;i<1121;i++)pixels[j*1121+i]=lut[cellIndex[start+i]]
  }
  c.putImageData(im,0,0)
}
function requestMap(background=false){
  dirty=dirty||background;
  if(!ready||drawId)return;
  drawId=requestAnimationFrame(()=>{drawId=0;paint()})
}
function resize(){
  const rect=$('map').getBoundingClientRect(),density=clamp(window.devicePixelRatio||1,1,3);
  if(bg&&W===rect.width&&H===rect.height&&dpr===density)return;
  W=rect.width;H=rect.height;dpr=density;
  contextView=null;
  for(let el of [$('ground'),$('labelInk')]){el.width=Math.round(W*dpr);el.height=Math.round(H*dpr)}
  bg=$('ground').getContext('2d');fg=$('labelInk').getContext('2d');
  if(regionalView()&&activeArea==='regional')fitRegions();else if(regions[activeArea])go(activeArea);else requestMap(true);
  legend();timeUI()
}
function go(k){
  if(!regions[k])return;
  activeArea=k;
  let [n,l,b,r,t]=regions[k];
  fitBounds(l,merc(t),r,merc(b),k==='gurani'?maxZoom:k==='apuseni'?3600:1500);
  $('jump').value=k;$('locText').textContent=W<600?({basin:'Basin',empire:'Empire',trans:'Transylvania',cluj:'Cluj',bohemia:'Czech lands',ukr:'Transcarpathia',bih:'Bosnia & Herz.',southeast:'Balkans',macedonia:'N. Macedonia',croatia:'Croatia',balkan:'Balkans'}[k]||n):n;
  localize($('locText'))
}
function fitBounds(l,u,r,b,limit=1500){
  const extra=regionalView()?Math.min(H*.4,W<=900?222:186):db.chapter?(H<570?Math.min(H*.37,180):174):H<510?106:144;
  z=clamp(Math.min((W-45)/Math.max(.22,r-l),(H-extra)/Math.max(.18,b-u)),4,limit);
  cx=(l+r)/2;cy=(u+b)/2+7/z;requestMap(true)
}
function free(){
  activeArea='free';$('locText').textContent='Go to region';localize($('locText'));$('jump').value='free'
}
function fit(){
  if(regionalView()){fitRegions();return}
  if(mode==='e'){go('europe');return}
  if(!$('limitedArea').hidden){go('bud');return}
  let l=180,r=-180,u=180,b=-180;
  for(const a of mapped){let p=a.p;l=Math.min(l,p.x);r=Math.max(r,p.x);u=Math.min(u,p.y);b=Math.max(b,p.y)}
  if(mapped.length){free();fitBounds(l-.18,u-.2,r+.18,b+.2);$('locText').textContent='All records';localize($('locText'))}
}
function zoom(f,x=W/2,y=H/2,direct=false){
  const prev=z,next=clamp(z*f,Math.max(3,Math.min(W/103,H/90)),maxZoom);
  if(next===prev)return;
  if(!dirty&&!sliding)beginMotion(direct);
  z=next;cx+=(x-W/2)*(1/prev-1/z);cy+=(y-H/2)*(1/prev-1/z);
  if(activeArea!=='free')free();
  if(!motion)requestMap(true)
}
const intersects=t=>t.a<mapArea.r&&t.c>mapArea.l&&t.b<mapArea.b&&t.d>mapArea.t;
// Stroke the two line sets once on their own transparent surface. A wider
// modern stroke erases only nearby historical segments, never the base map.
function makeBorders(layer,ctx,visible,zoomLevel,choice,date,weight=1,shore=null,blocks=modernPaths,history=cPaths){
  if(layer.width!==ctx.canvas.width)layer.width=ctx.canvas.width;
  if(layer.height!==ctx.canvas.height)layer.height=ctx.canvas.height;
  const c=layer.getContext('2d');
  c.resetTransform();c.clearRect(0,0,layer.width,layer.height);
  if(choice==='off')return;
  c.setTransform(ctx.getTransform());c.lineJoin='round';c.lineCap='round';
  const tolerance=displayTolerance(zoomLevel,ctx);
  const tiers=[shore||coastPaths(visible,tolerance).ink,new Path2D(),new Path2D(),new Path2D()];
  for(const f of blocks)if(visible(f))appendBoundary(tiers[f.rank],f,tolerance);
  function line(p,ink,width,dash=[]){
    c.strokeStyle=ink;c.lineWidth=width/zoomLevel;c.setLineDash(dash.map(d=>d/zoomLevel));c.stroke(p)
  }
  if(choice==='both'){
    const old=new Path2D();
    for(const f of history)if(date>=f.lo&&date<=f.hi&&visible(f))appendBoundary(old,f,tolerance);
    const dash=[6*weight,4*weight];
    line(old,'#fff9e2e8',3.3*weight,dash);
    line(old,oakInk,1.9*weight,dash);
    c.globalCompositeOperation='destination-out';
    for(const p of tiers)line(p,'#000',Math.max(5.5*weight,.045*zoomLevel));
    c.globalCompositeOperation='source-over'
  }
  const width=weight*clamp(1.42+.2*Math.log2(zoomLevel/85),1.25,2.2);
  for(const i of [0,3,2,1]){
    const w=width*[.66,1,.76,.53][i];
    line(tiers[i],'#fffdf3d9',w+1.4*weight);
    line(tiers[i],modernInk,w)
  }
}
function overlayBorders(ctx,layer){
  ctx.save();ctx.resetTransform();ctx.drawImage(layer,0,0);ctx.restore()
}
// The clipped diagonal lines distinguish local context from an
// independently enumerated area, at any pixel density or export scale.
function hatchGap(c,f){
  c.save();
  c.clip(f.p,'evenodd');
  c.strokeStyle='#49341d55';c.lineWidth=1/z;c.beginPath();
  const h=f.d-f.b,step=9/z;
  for(let x=f.a-h;x<=f.c;x+=step){c.moveTo(x,f.d);c.lineTo(x+h,f.b)}
  c.stroke();c.restore()
}
function fillAreas(c){
  areaHits=[];
  if(mode==='c'&&(mapStyle==='area'||$('local').checked)){
    for(const a of areaPaintOrder){
      for(const f of a.outline.paths){
        if(!intersects(f))continue;
        areaHits.push({f,a});
        if(mapStyle==='pie')continue;
        c.fillStyle=key?color(key,a.r[1]):mixColor(a.r);
        if(key)c.globalAlpha=groupOpacity(a);
        c.fill(f.p,'evenodd');
        if(a.context)hatchGap(c,f);
        if(!key){c.strokeStyle=c.fillStyle;c.lineWidth=.56/z;c.stroke(f.p)}
      }
    }
    c.globalAlpha=1
  }
}
function areaKey(){
  const shown=source=>mode==='c'&&(
    areaHits.some(({a})=>a.outline.source===source||a.outline.base?.source===source)||
    selectedBoundary()?.source===source);
  const credit=[shown('Atlas Fontium')?'Atlas Fontium · IHPAN / PW · CC BY 4.0':'',
    shown('ONS')?'ONS · Contains OS data © Crown copyright and database right 2026':'',
    shown('CSO')?'Ireland · CSO / Tailte Éireann · CC BY 4.0':'',
    shown('INSTAT')?'Albania · INSTAT via ASIG / My Geocode, CC BY 4.0':'',
    shown('GISCO')?'© EuroGeographics for the administrative boundaries':'',
    shown('CIESIN')?'Belarus · CIESIN via geoBoundaries, CC BY 3.0':'',
    shown('geoBoundaries')?'geoBoundaries · © OpenStreetMap contributors, Wikimedia Commons, UNHCR/OCHA':'',
    shown('VZD')?'Latvia · VZD via geoBoundaries, CC BY 4.0':''].filter(Boolean).join(' · ');
  $('lauCredit').hidden=!credit;
  const creditLabel=uiText(credit);
  if($('lauCredit').textContent!==creditLabel)$('lauCredit').textContent=creditLabel;
  // The key describes only the boundaries actually visible in this viewport.
  const refs=new Set();
  for(const {a} of areaHits)if(borrowed(a))refs.add(a.outline.year);
  const current=refs.delete(null);
  const years=Array.from(refs).sort().join(', ');
  const gaps=mapStyle==='area'&&areaHits.some(({a})=>a.context);
  const next=[years?years+' outlines':'',current?'Modern cadastre':'',gaps?'Stripes · historic area mix':''].filter(Boolean).join(' · ');
  if(reusedKey!==next){reusedKey=next;borderKey()}
}
function selectedBoundary(){
  if(!selected)return null;
  if(regionalView())return selected.outline;
  if(mapStyle==='area')return selectedTile?.outline||(historicTiles&&comparison?.outline);
  const r=choose(selected,year);
  return r?localTile(selected,r)?.outline:null
}
function markBoundaries(c){
  if(!areaHits.length||!$('local').checked)return;
  c.save();
  c.strokeStyle=z>90?'#604669ae':'#60466986';
  c.lineWidth=clamp(.62+z/570,.72,1.3)/z;
  c.lineCap='round';c.setLineDash([.34/z,2.95/z]);
  for(const {f} of areaHits)if(!deferShape(f))c.stroke(f.p);
  c.restore()
}
function ground(c=bg,px=0,py=0){
  const w=z*dpr;
  c.setTransform(w,0,0,w,dpr*(W/2-cx*z)+px,dpr*(H/2-cy*z)+py);
  const l=mapArea.l,t=mapArea.t;
  c.fillStyle='#cee1e2';c.fillRect(l-1,t-1,mapArea.r-l+2,mapArea.b-t+2);
  c.lineJoin=c.lineCap='round';
  const coast=coastPaths(intersects,displayTolerance(z,c));
  c.fillStyle='#f6f3e7';c.fill(coast.mask,'evenodd');
  c.save();c.clip(coast.mask,'evenodd');
  if(mode==='e'){
    c.globalAlpha=.94;c.imageSmoothingEnabled=z<36;
    c.drawImage(gridCanvas,-24.5000622,-120,1121*.0833333,90);c.globalAlpha=1
  }
  if($('relief').checked&&relief.naturalWidth){
    c.globalCompositeOperation='multiply';c.imageSmoothingEnabled=true;c.imageSmoothingQuality='medium';
    c.globalAlpha=mode==='e'?.44:.64;
    c.drawImage(relief,-28,-120,97,90);
  }
  c.restore();
  fillAreas(c);
  function stroke(a,col,width,dash=[]){
    c.lineWidth=width/z;c.strokeStyle=col;c.setLineDash(dash.map(k=>k/z));c.stroke(a);if(dash.length)c.setLineDash([])
  }
  if(regionalView())drawRegionGaps(c);else drawUnreported(c);
  markBoundaries(c);
  if($('rivers').checked){
    for(const h of hydroPaths)if(intersects(h)){
      if(h.rank>(z<13?5:z<27?8:z<50?10:20))continue;
      if(h.lake){
        c.fillStyle='#a9d2dc';c.fill(h.p);stroke(h.p,'#78abba',.5)
      }else{
        let ww=clamp(1.7-h.rank*.11,.45,1.65)*clamp(Math.pow(z/76,.38),.53,2.4);
        stroke(h.p,h.rank<6?'#5eaac5de':'#7ebacdc9',ww)
      }
    }
  }
  makeBorders(borderCanvas,c,intersects,z,borderMode,borderYear,1,coast.ink);
  if(mode==='c'&&selected){
    for(const f of selectedBoundary()?.paths||[])if(intersects(f)&&!deferShape(f)){
      stroke(f.p,'#fffdf4',4.4);stroke(f.p,'#123e3d',2.1)
    }
  }
}
// Keep area proportional even for the smallest village and the largest district.
// Selection and hit tolerance are independent of the radius of the data disk.
const sectorOrders=new WeakMap(),diskOutlineRadius=1.8;
function diskParts(a){
  if(a.sectors)return a.sectors;
  const r=a.r;
  if(r[4].length===2||a.p[5].length<2)return r[4];
  if(!sectorOrders.has(r))sectorOrders.set(r,stackParts(placeOrder(a.p),pairs(r[4])).flat());
  return sectorOrders.get(r)
}
function drawDisk(c,record,x,y,r,highlight='',plate=false,dist=record[4]){
  const m=record[1],single=highlight||(dist.length===2?color(dist[0],m):null);
  if(single){
    c.fillStyle=single;c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fill()
  }else{
    const total=responseTotal(dist);
    let start=-Math.PI/2;
    for(let i=0;i<dist.length;i+=2){
      const end=start+Math.PI*2*dist[i+1]/total;
      if(end>start){
        c.fillStyle=color(dist[i],m);c.beginPath();c.moveTo(x,y);c.arc(x,y,r,start,end);c.closePath();c.fill()
      }
      start=end
    }
  }
  if(r>=diskOutlineRadius){
    const pen=plate?(r>20?1.5:.68):(r>6?.78:.4);
    c.beginPath();c.arc(x,y,r-pen/2,0,Math.PI*2);
    c.strokeStyle=plate?'#4b3929b8':r>6?'#40372c96':'#483f3266';
    c.lineWidth=pen;c.stroke()
  }
  if(!plate&&r>=3.3){
    c.beginPath();c.arc(x,y,r+.38,0,Math.PI*2);
    c.strokeStyle='#fffef6dc';c.lineWidth=.76;c.stroke()
  }
}
function groupOpacity(a){return a.value ? .21+.79*Math.sqrt(a.value) : .09}
// A location cue outside the data disk. Leave its area and hit testing alone.
function countryLocator(a){
  return a.p.layout==='countries'&&a.radius>0&&a.radius<diskOutlineRadius
}
function drawMarker(c,a){
  if(mapStyle==='area'||a.area)return;
  const {x,y,radius:r}=a;
  if(reportedPercent(a.r[2])){
    // One response rate per ring. Other answers may overlap this one.
    const share=key?a.value:a.r[4][1]/100,start=-Math.PI/2;
    c.save();
    c.beginPath();c.arc(x,y,r,0,Math.PI*2);
    c.fillStyle='#fffcf6';c.fill();c.strokeStyle='#40585999';c.lineWidth=1;c.stroke();
    c.beginPath();c.arc(x,y,r*.64,0,Math.PI*2);
    c.lineWidth=r*.48;c.strokeStyle='#e2e4df';c.stroke();
    c.beginPath();c.arc(x,y,r*.64,start,start+share*Math.PI*2);
    c.strokeStyle=color(key||a.lead,a.r[1]);c.stroke();
    c.restore();return
  }
  if(key)c.globalAlpha=groupOpacity(a);
  if(countryLocator(a)){
    c.save();
    c.beginPath();c.moveTo(x,y-4);c.lineTo(x+4,y);c.lineTo(x,y+4);c.lineTo(x-4,y);c.closePath();
    c.lineJoin='round';
    c.strokeStyle='#fffdf4';c.lineWidth=3.2;c.stroke();
    c.strokeStyle='#185153';c.lineWidth=1.4;c.stroke();
    c.restore()
  }
  drawDisk(c,a.r,x,y,r,key?color(key,a.r[1]):'',false,key?a.r[4]:diskParts(a));
  if(isDistrict(a.r)&&r>1.3){
    c.setLineDash([2.5,2.5]);c.beginPath();c.arc(x,y,r+1.6,0,Math.PI*2);c.lineWidth=.9;c.strokeStyle='#425655';c.stroke();c.setLineDash([])
  }
  c.globalAlpha=1
}
function markerLayout(extraX=0,extraY=0,origin=null){
  const unit=circleUnit(),cell=clamp(4.4*Number($('size').value)/100,3.2,8);
  const occupied=new Set();
  const ox=origin?(cx-origin.x)*z:0,oy=origin?(cy-origin.y)*z:0;
  let choices=[],selectedMark;
  for(const a of mapped){
    const location=labelPoint(a);
    let x=(location.x-cx)*z+W/2,y=(location.y-cy)*z+H/2;
    const area=mapStyle==='area';
    const radius=area?0:surveyView()?clamp(z*.62,7,14):populationRadius(a.r[3],unit),pad=radius+8;
    if(x< -pad-extraX||y< -pad-extraY||x>W+pad+extraX||y>H+pad+extraY)continue;
    const special=a.p===mapSelection();
    // Keep distinct country records, including nearby schools and
    // Gaeltacht districts, even when they fall in one screen cell.
    if(!area&&!key&&!countryView()&&z<300){
      const id=Math.floor((y+oy)/cell)*1e6+Math.floor((x+ox)/cell);
      if(occupied.has(id)&&!special)continue;
      occupied.add(id)
    }
    const item={...a,x,y,radius,area,location};
    if(special)selectedMark=item;
    else choices.push(item)
  }
  if(key)choices.sort((a,b)=>b.value-a.value||b.r[3]-a.r[3]);
  if(selectedMark)choices.unshift(selectedMark);
  return choices
}
function inLabel(v,x,y,pad=0){
  return x>=v.l-pad&&x<=v.x+pad&&y>=v.y-pad&&y<=v.b+pad
}
function drawNames(){
  if(!$('labels').checked||!W)return;
  let guard=[],boxes=[],c=fg,seen=new Set(),mobile=W<650,rows=[];
  const blocked=(l,u,w,h)=>l<4||l+w>W-4||u<5||u+h>H-5||boxes.some(([x,y,a,b])=>l<x+a&&l+w>x&&u<y+b&&u+h>y);
  function put(x,y,text,font,clr,space,halo,target=null){
    if(!text||seen.has(text))return false;
    c.font=font;c.textAlign='center';c.textBaseline='middle';
    const m=c.measureText(text),h=+font.match(/(\d+)px/)[1];
    const w=font.startsWith('italic ')?Math.max(m.width,2*m.actualBoundingBoxLeft,2*m.actualBoundingBoxRight):m.width;
    let l=x-w/2,u=y-h/2;
    if(blocked(l-space,u-space*.43,w+2*space,h+.86*space))return false;
    if(target&&target.p!==mapSelection()&&guard.some(other=>{
      if(other===target||other.radius<target.radius&&other.p!==mapSelection())return false;
      const dx=other.x-clamp(other.x,l-1,l+w+1),dy=other.y-clamp(other.y,u-1,u+h+1);
      return dx*dx+dy*dy<(other.radius+1)**2
    }))return false;
    if(target){
      const box={l:l-3,x:l+w+3,y:u-4,b:u+h+4,item:target};
      // Labels receive clicks first. Leave district centers and the full
      // survey rings clear, including when a nearby name is selected.
      if(target.p.layout==='countries'&&hit.some(a=>a!==target&&inLabel(box,a.x,a.y,2)))return false;
      if(target.p.layout==='surveys'&&hit.some(a=>a!==target&&inLabel(box,a.x,a.y,a.radius)))return false;
      labelHits.push(box)
    }
    boxes.push([l-3,u-3,w+6,h+6]);
    seen.add(text);
    c.lineWidth=halo;c.lineJoin='round';c.strokeStyle='#fffdf2f5';
    c.strokeText(text,x,y);c.fillStyle=clr;c.fillText(text,x,y);return true
  }
  const frame=$('map').getBoundingClientRect();
  for(const element of [$('mode'),$('display'),document.querySelector('.mapactions'),$('tools'),$('legend'),$('carto'),$('lauCredit'),$('limitedArea')]){
    if(element.hidden)continue;
    const box=element.getBoundingClientRect();
    boxes.push([box.left-frame.left-3,box.top-frame.top-3,box.width+6,box.height+6])
  }
  boxes.push([0,H-30,125,30]);
  if(!regionalView())nameBoundaries(put);
  if(mode==='c'){
    guard=hit.filter(a=>a.radius>=Math.max(9,Math.min(16,z*.06))||a.p===mapSelection());
    let max=Math.floor(W*H/(z>230?6400:13800)),count=0;
    for(let a of hit){
      const chosen=a.p===mapSelection();
      if(!chosen&&count>=max)break;
      if(key&&!a.value&&!chosen)continue;
      const label=regionalView()?{text:tr(regionLabel(a.p))}:placeLabel(areaPlace(a));
      const n=label.text,pop=a.r[3],dist=!!a.parts?areaLevel(a.p[6])>0:isDistrict(a.r);
      if(!chosen&&guard.some(o=>o!==a&&o.radius>=a.radius&&(o.x-a.x)**2+(o.y-a.y)**2<(o.radius+1)**2))continue;
      if(!chosen&&!surveyView()&&(pop<Math.max(0,12000*(61/z)**2-700)||dist&&(pop<125000||/Land|Umgebung/.test(n+a.p[1]))&&z<120||n.length>32&&z<200))continue;
      const major=chosen||pop>100000||pop>50000&&!dist;
      let size=(major?15:pop>20000?13:12)+(chosen?1:0)-(mobile?1:0);
      if(z>200)size+=1;
      const offset=a.radius+size*.6+(chosen?7:2);
      const font=labelFont(label,`${major?700:620} ${size}px "Source Sans",sans-serif`);
      let go=(x,y)=>put(x,y,n,font,chosen?'#102f33':'#22312e',chosen?0:z>200?6:11,major?4.5:3.3,a);
      if((a.area&&(regionalView()||a.location!==a.p)&&go(a.x,a.y))||go(a.x,a.y+offset)||go(a.x,a.y-offset))count++;
      else if(major&&(a.radius>10||chosen&&a.p.layout==='countries')){
        const off=a.radius+6+c.measureText(n).width/2;
        if(go(a.x+off,a.y)||go(a.x-off,a.y))count++;
      }
    }
  }
  // At village scale names still identify contributors. Their entire polygon
  // has one hit target. No circle or label changes its underlying tally.
  if(mode==='c'&&mapStyle==='area'&&z>=1800){
    const visible=new Set(areaHits.filter(h=>!h.a.context).map(h=>h.a));
    for(const a of visible)for(const {p} of a.parts||[]){
      if(p===a.p||p===a.outline.labelPlace)continue;
      const [x,y]=screen(p.x,p.y),label=placeLabel(p);
      put(x,y,label.text,labelFont(label,'550 12px "Source Sans",sans-serif'),'#3d4c48',7,3,a)
    }
  }
  if(countryView())return;
  if(regionalView()){
    // Unreported regions remain selectable. A quieter label distinguishes
    // them from the regions whose counts are represented by a fill.
    for(const p of currentRegions()){
      if(tileByPlace.has(p))continue;
      const [x,y]=screen(p.x,p.y);
      put(x,y,tr(regionLabel(p)),'italic 600 13px "Source Sans",sans-serif','#626b68',5,3,
        {p,outline:p.outline,empty:true})
    }
    if(z<160)return
  }
  for(const p of db.cities){
    if(!p[4]&&p[3]<(z<17?1100000:z<40?430000:z<90?190000:z<170?80000:15000))continue;
    if(!intersects({a:p.x,b:p.y,c:p.x,d:p.y}))continue;
    let [x,y]=screen(p.x,p.y);
    if(mode==='c'&&hit.some(a=>Math.abs(x-a.x)<35&&Math.abs(y-a.y)<25))continue;
    const label=nameLanguage!=='en'&&p.labelPlace?placeLabel(p.labelPlace,p[0]):{text:p[0]};
    const font=labelFont(label,`${p[4]?640:560} ${p[4]?14:12}px "Source Sans",sans-serif`);
    if(put(x,y+12,label.text,font,'#445954',14,3.4)){
      c.beginPath();c.arc(x,y,p[4]?2.85:2,0,7);c.fillStyle='#536768';c.fill();c.strokeStyle='#fff8e9';c.lineWidth=1;c.stroke()
    }
  }
}
// Keep short drags entirely on the detail layer. The overview covers
// longer gestures until release, when the detail layer is recentered.
// Stationary maps and image exports always use the requested pixel density.
let panCanvas=document.createElement('canvas');
panCanvas.setAttribute('aria-hidden','true');
panCanvas.style.cssText='pointer-events:none;display:none;transform-origin:0 0';
$('labelInk').before(panCanvas);
let panLayer=null,sliding=false,panTimer=0,detailTimer=0;
function viewport(mx=0,my=0){
  return {l:cx-(W/2+mx)/z,r:cx+(W/2+mx)/z,b:cy+(H/2+my)/z,t:cy-(H/2+my)/z}
}
function scene(c,px,py,mx,my,origin){
  mapArea=viewport(mx,my);
  ground(c,px,py);
  if(timeTween?.pies&&c===bg&&c.canvas===$('ground'))timeTween.base=timeCopy(c.canvas);
  const marks=mode==='c'?markerLayout(mx,my,origin):[];
  c.setTransform(dpr,0,0,dpr,px,py);
  if(mapStyle==='pie')for(let i=marks.length-1;i>=0;i--)drawMarker(c,marks[i]);
  if(borderMode!=='off')overlayBorders(c,borderCanvas);
  refreshGeometry();
  return marks
}
function bufferScale(){
  return Math.min(dpr,Math.sqrt(1600000/(W*H)),2660/Math.max(W,H))
}
// Reuse native pixels on a return to the exact same map. The paint order
// identifies the census layout, including its date, table and measure.
// Labels are always drawn separately in the current language.
const recentFrames=[];
function frameSettings(){
  return [areaPaintOrder,cx,cy,z,W,H,dpr,selected,selectedBoundary()?.paths,
    borderMode,borderYear,$('rivers').checked,$('local').checked,$('size').value,
    $('relief').checked&&relief.naturalWidth,[...excludedColors].join('/')]
}
function setPanCanvas(canvas){
  if(panCanvas===canvas)return;
  panCanvas.style.display='none';
  panCanvas.replaceWith(canvas);
  panCanvas=canvas
}
function restorePan(){
  const settings=frameSettings();
  const i=recentFrames.findIndex(frame=>settings.every((value,j)=>frame.settings[j]===value));
  if(i<0)return false;
  const [frame]=recentFrames.splice(i,1);
  recentFrames.push(frame);
  setPanCanvas(frame.canvas);
  panLayer=frame.layer;
  return true
}
function preparePan(){
  clearTimeout(panTimer);
  const ratio=bufferScale(),width=Math.ceil(W*ratio),height=Math.ceil(H*ratio);
  // Spend up to 2.4 megapixels per layer, reserving native detail first.
  const margin=Math.min(.25,(Math.sqrt(2400000/(width*height))-1)/2);
  const px=Math.ceil(width*margin),py=Math.ceil(height*margin);
  const density=dpr,frame=mapArea,regions=areaHits,borders=borderCanvas;
  const origin=panLayer?.origin??{x:cx,y:cy};
  const cacheable=!panLayer&&density===ratio&&!regionalView();
  // Never resize a saved canvas. Each layer is capped by bufferScale.
  if(recentFrames.some(frame=>frame.canvas===panCanvas)){
    const spare=recentFrames.length>=3?recentFrames.shift().canvas:null;
    setPanCanvas(spare||panCanvas.cloneNode(false))
  }
  try{
    dpr=ratio;
    if(ratio<density)borderCanvas=previewBorders;
    panCanvas.width=width+2*px;panCanvas.height=height+2*py;
    panCanvas.style.width=panCanvas.width/ratio+'px';
    panCanvas.style.height=panCanvas.height/ratio+'px';
    const c=panCanvas.getContext('2d',{alpha:false});
    const marks=scene(c,px,py,(px+1)/ratio,(py+1)/ratio,origin);
    panLayer={...viewNow(),px,py,origin,ratio,marks,areas:areaHits,
      labelX:panLayer?.labelX??cx,labelY:panLayer?.labelY??cy};
    if(cacheable)recentFrames.push({settings:frameSettings(),canvas:panCanvas,layer:panLayer})
  }finally{
    dpr=density;mapArea=frame;areaHits=regions;borderCanvas=borders
  }
}
function warmPan(){
  clearTimeout(panTimer);
  // On large or high-DPI screens, prioritize the native view and defer
  // drawing the extra margin until the user finishes zooming or scrubbing.
  panTimer=setTimeout(()=>{
    if(!motion&&!sliding&&!dirty&&mode==='c'&&!playTimer&&!panLayer&&!restorePan())preparePan()
  },235)
}
function showPan(){
  let v=panLayer;
  const outside=!containsView(v,viewNow(),v.px/v.ratio,v.py/v.ratio);
  if(outside&&!sliding){preparePan();v=panLayer}
  const dx=(v.x-cx)*z,dy=(v.y-cy)*z;
  const x0=Math.round(v.px-dx*v.ratio),y0=Math.round(v.py-dy*v.ratio);
  if(sliding){
    if(panCanvas.style.display!=='block')panCanvas.style.display='block';
    if(outside){
      bg.canvas.style.visibility='hidden';
      showContext(viewNow())
    }
    panCanvas.style.transform='translate3d('+(dx-v.px/v.ratio)+'px,'+(dy-v.py/v.ratio)+'px,0)';
    const x=(v.labelX-cx)*z,y=(v.labelY-cy)*z;
    fg.canvas.style.transform='translate3d('+x+'px,'+y+'px,0)';
    return
  }
  panCanvas.style.display='none';contextCanvas.style.display='none';
  bg.canvas.style.visibility='';
  const w=bg.canvas.width,h=bg.canvas.height;
  bg.resetTransform();
  bg.drawImage(panCanvas,x0,y0,w*v.ratio/dpr,h*v.ratio/dpr,0,0,w,h);
  areaHits=v.areas.filter(({f})=>intersects(f));
  hit=[];
  for(const a of v.marks){
    const x=(a.location.x-cx)*z+W/2,y=(a.location.y-cy)*z+H/2,pad=a.radius+8;
    if(x< -pad||y< -pad||x>W+pad||y>H+pad)continue;
    a.x=x;a.y=y;hit.push(a)
  }
  clearTimeout(detailTimer);
  if(v.ratio<dpr){
    // After a drag, restore native density without delaying selection or
    // blocking the start of the next gesture. The geographic index is live.
    detailTimer=setTimeout(()=>{
      if(!motion&&!dirty&&!sliding&&panLayer===v&&!playTimer)scene(bg,0,0,0,0,v.origin)
    },220)
  }
  v.labelX=cx;v.labelY=cy
}
function refreshLegend(){
  clearTimeout(legendTimer);
  if(mode==='c')legendTimer=setTimeout(legend,125)
}
function finishSlide(){
  if(!sliding)return;
  sliding=false;
  requestMap();refreshLegend()
}
function paint(){
  if(loadingSeries)return;
  const tween=bg.canvas===$('ground')?startTimeMotion():null;
  mapArea=viewport();
  if(dirty){
    endMotion();clearTimeout(contextTimer);
    bg.canvas.style.visibility='';contextCanvas.style.display='none';
    sliding=false;panLayer=null;clearTimeout(panTimer);clearTimeout(detailTimer);
    panCanvas.style.display='none';
    // Pie transitions need a fresh layer without the disks underneath.
    if(mode==='c'&&bg.canvas===$('ground')&&!tween?.pies){
      if(!restorePan()&&!tween){
        if(!settling&&bufferScale()===dpr)preparePan();
        else warmPan()
      }
    }
    settling=false;dirty=false;refreshLegend()
  }
  if(panLayer){
    showPan();
    if(sliding)return
  }else hit=scene(bg,0,0,0,0,null);
  if(bg.canvas===$('ground')){
    if(viewSignature()!==coverageKey)timeUI();
    if(!tween)scheduleContext()
  }
  areaKey();
  const c=fg;c.canvas.style.transform='';c.setTransform(dpr,0,0,dpr,0,0);c.clearRect(0,0,W,H);
  labelHits=[];
  $('noData').hidden=mode!=='c'||timelineIndex>=0;
  const a=mode==='c'?mapSelection():pin?[null,null,null,...pin]:null;
  if(a&&mapStyle!=='area'){
    let [x,y]=screen(a[3],merc(a[4])),h=hit[0]?.p===a?hit[0]:null;
    let r=h?Math.max(h.radius+4,6):7;
    c.beginPath();c.arc(x,y,r,0,7);c.strokeStyle='#fffdf4';c.lineWidth=5;c.stroke();c.strokeStyle='#143b3c';c.lineWidth=2.3;c.stroke();
    if(!h){c.fillStyle='#fffdf4';c.fill();c.fillStyle='#173e42';c.beginPath();c.arc(x,y,2,0,7);c.fill()}
  }
  drawNames();
  if(tween)presentTimeMotion(tween);
  const km=111.31949*Math.cos(latAt(cy)*Math.PI/180)/z;
  let s=[.1,.2,.5,1,2,5,10,20,25,50,100,200,300,500,1000,2000].filter(v=>v/km<Math.min(W*.25,106)).at(-1)||.1;
  $('scale').textContent=s>=1?s+' km':s*1000+' m';$('scale').style.width=s/km+'px';
  $('plus').disabled=z>=maxZoom-.01;
  $('minus').disabled=z<=(Math.max(3,Math.min(W/103,H/90))+.01)
}
// Build bins only when someone points at a dense map. Each new view
// supplies new hit lists. Retain paint order and the exact geometry test.
const pointerBins=new WeakMap();
function nearbyHits(items,x,y,areas){
  if(items.length<500)return items;
  const size=48,cols=Math.ceil(W/size),rows=Math.ceil(H/size);
  const col=u=>clamp(Math.floor(u/size),0,cols-1),row=v=>clamp(Math.floor(v/size),0,rows-1);
  let bins=pointerBins.get(items);
  if(!bins){
    bins=[];
    for(const item of items){
      let l,t,r,b;
      if(areas){
        const {f}=item;
        [l,t]=screen(f.a,f.b);[r,b]=screen(f.c,f.d)
      }else{
        const pad=Math.max(7,item.radius);
        l=item.x-pad;t=item.y-pad;r=item.x+pad;b=item.y+pad
      }
      const left=col(l),right=col(r),bottom=row(b);
      for(let j=row(t);j<=bottom;j++)for(let i=left;i<=right;i++)(bins[j*cols+i]??=[]).push(item)
    }
    pointerBins.set(items,bins)
  }
  return bins[row(y)*cols+col(x)]||[]
}
function at(x,y){
  if(!historicTiles)for(const v of labelHits)if(inLabel(v,x,y))return v.item;
  const regionalPoints=countryView();
  let best=null,dd=regionalPoints?Infinity:49;
  if(mapStyle==='pie')for(const a of nearbyHits(hit,x,y,false)){
    let d=(a.x-x)**2+(a.y-y)**2;
    // Resolve overlapping country markers by the nearest center. Small
    // circles keep the same seven-pixel click target as settlement pies.
    if(regionalPoints){
      if(d>Math.max(49,a.radius*a.radius))continue
    }else if(d<=a.radius*a.radius)return a;
    if(d<dd){best=a;dd=d}
  }
  if(mapStyle==='area'&&areaHits.length){
    const lon=cx+(x-W/2)/z,my=cy+(y-H/2)/z;
    const candidates=nearbyHits(areaHits,x,y,true);
    for(let i=candidates.length-1;i>=0;i--){
      const {f,a}=candidates[i];
      if(lon>=f.a&&lon<=f.c&&my>=f.b&&my<=f.d&&queryPath.isPointInPath(f.p,lon,my,'evenodd'))return a
    }
  }
  if(regionalView()&&!best){
    const p=regionAt(cx+(x-W/2)/z,cy+(y-H/2)/z);
    if(p)return {p,outline:p.outline,empty:true}
  }
  if(historicTiles&&!best)return unreportedAt(cx+(x-W/2)/z,cy+(y-H/2)/z);
  return best
}
function tooltip(x,y){
  let h=$('hint'),item=mode==='c'?at(x,y):null;
  let lon=cx+(x-W/2)/z,lat=latAt(cy+(y-H/2)/z),lst=mode==='e'?gridInfo(lon,lat):[];
  if(!item&&!lst.length){h.hidden=true;$('symbols').style.cursor='grab';return}
  if(item?.empty&&regionalView())h.innerHTML=`<strong translate="no">${esc(formatPlace(item.p))}</strong><small>No return · ${periodTitle()}</small><small>Select to see available years</small>`;
  else if(item?.empty)h.innerHTML=`<strong translate="no">${esc(areaName(item))}</strong><small>${coverageExplanation(item.outline.fixedID)||`No comparable return · ${periodTitle()}`}</small><small>Select to see available years</small>`;
  else{
  const subtitleFor=a=>reportedPercent(a.r[2])?surveySample(a.r):a.context?'Historic area mix · '+formatShare(100*a.landShare)+' land coverage':areaSubtitle(a)+' · '+fmt(a.r[3])+' '+(registerScope(a.p)?.unit||'people');
  const [title,subtitle,data,total,kind]=item?[areaName(item),subtitleFor(item),pairs(item.r[4]),item.r[3],item.r[1]]:[coords(lon,lat),'HEG · Regional estimate',lst,1000,'E'];
  let arr=key&&data.some(([k])=>k===key)?[data.find(([k])=>k===key),...data.filter(([k])=>k!==key)]:data;
  h.innerHTML=`<strong translate="no">${esc(title)}</strong><small>${item?item.r[0]:year} · ${esc(subtitle)}</small><small>${esc(item?question(item.r):'Map evidence')}</small>${item?.context?'<small class="caution">No separate local return. Select to open Historic Tiles.</small>':''}${item&&!item.context&&mapStyle==='area'&&borrowed(item)?`<small class="outlineCue">${esc(geometryNote(item.outline,item.r))}</small>`:''}${item&&!item.context&&cautions(item.p,item.r)?'<small class=caution>Coverage caveat · select for details</small>':''}${!item||!reportedPercent(item.r[2])&&!multiple(kind,item.r[2])?bar(data,item?.r[2],kind):''}${arr.slice(0,4).map(([k,v])=>`<div class="key">${dot(k,kind)}${esc(groupLabel(k,kind))} <b style="padding-left:12px">${groupPct(v,item?groupTotal(item.r):total,item?.r[2])}</b></div>`).join('')}`;
  }
  localize(h);
  h.hidden=false;h.style.left=clamp(x+18+h.offsetWidth<W?x+18:x-18-h.offsetWidth,4,W-4-h.offsetWidth)+'px';
  h.style.top=clamp(y-25,5,H-h.offsetHeight-6)+'px';$('symbols').style.cursor='pointer'
}
function events(){
 const canvas=$('symbols'),pointers=new Map();
 let drag=null;
 const pt=e=>{let b=$('map').getBoundingClientRect();return [e.clientX-b.left,e.clientY-b.top]};
 canvas.onwheel=e=>{e.preventDefault();$('hint').hidden=true;zoom(Math.exp(clamp(-e.deltaY*(e.deltaMode?.06:.0022),-.65,.65)),...pt(e))};
 canvas.onpointerdown=e=>{
  if(e.button!==0)return;
  closePops();hideSearch();$('hint').hidden=true;
  canvas.setPointerCapture(e.pointerId);
  let p=pt(e);pointers.set(e.pointerId,p);
  drag={start:p,prev:p,pan:pointers.size>1}
 };
 canvas.onpointermove=e=>{
   let p=pt(e);
   if(!drag||!pointers.has(e.pointerId)){if(!motion&&e.pointerType!=='touch')tooltip(...p);return}
   const [x,y]=p,old=pointers.get(e.pointerId);
   if(pointers.size===2){
     const other=Array.from(pointers.entries()).find(([id])=>id!==e.pointerId)[1];
     let ratio=Math.hypot(x-other[0],y-other[1])/Math.max(1,Math.hypot(old[0]-other[0],old[1]-other[1]));
     if(sliding){sliding=false;fg.canvas.style.transform=''}
     zoom(ratio,other[0],other[1],true);drag.pan=true
   }else if(drag.pan||Math.hypot(x-drag.start[0],y-drag.start[1])>3){
     let prev=drag.pan?old:drag.start;drag.pan=true;
     if((motion||!panLayer)&&!dirty)beginMotion(true);
     cx=clamp(cx+(prev[0]-x)/z,-24,65);cy=clamp(cy+(prev[1]-y)/z,-113,-34);
     if(activeArea!=='free')free();
     if(motion){pointers.set(e.pointerId,p);return}
     if(panLayer&&!dirty){
       if(!sliding){clearTimeout(legendTimer);clearTimeout(contextTimer);clearTimeout(detailTimer)}
       sliding=true;requestMap()
     }else requestMap(true)
   }
   pointers.set(e.pointerId,p)
 };
 canvas.onpointerup=e=>{
   if(!drag)return;
   let [x,y]=pt(e);
   if(!drag.pan){
    if(motion){
      endMotion();dirty=true;settling=true;paint()
    }
    stop();
    if(mode==='c'){
      let a=at(x,y);
      if(a)select(a.p,false,mapStyle==='area'?a:null);
    }else{
      pin=[cx+(x-W/2)/z,latAt(cy+(y-H/2)/z),''];showMore=false;reveal()
    }
   }
   pointers.delete(e.pointerId);if(!pointers.size){drag=null;if(motion)settleMotion();else finishSlide()}
 };
 canvas.onlostpointercapture=canvas.onpointercancel=e=>{
   if(pointers.delete(e.pointerId)&&!pointers.size){drag=null;if(motion)settleMotion();else finishSlide()}
 };
 canvas.onpointerleave=()=>{$('hint').hidden=true};
 canvas.ondblclick=e=>{if(mode==='c'&&!at(...pt(e)))zoom(1.8,...pt(e))};
 canvas.onkeydown=e=>{
   if(e.key==='Home')fit();
   else if(['+','='].includes(e.key))zoom(1.45);
   else if(e.key==='-')zoom(1/1.45);
   else if(e.key.startsWith('Arrow')){
     cx+=(e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0)*90/z;
     cy+=(e.key==='ArrowDown'?1:e.key==='ArrowUp'?-1:0)*90/z;
     free();requestMap(!!motion||!panLayer);refreshLegend()
   }else return;e.preventDefault()
 }
}
