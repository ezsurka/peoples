// Online editions keep a small index in the page. Hashes describe compressed
// bytes, so each data section can be cached and validated independently.
const assetIndex=$('bundle').hasAttribute('data-sections')?JSON.parse($('bundle').textContent):null;
const packetData=new Map(),packetJobs=new Map(),assetQueue=[];
let activeAssets=0,bytesLoaded=0,assetFailure=null;
function loadProgress(text){
  $('loading').firstElementChild.lastChild.nodeValue=text;
  if($('guideProgress'))$('guideProgress').textContent=text
}
function scheduleAsset(job){
  return new Promise((resolve,reject)=>{
    const start=()=>{
      activeAssets++;
      job().then(resolve,reject).finally(()=>{activeAssets--;assetQueue.shift()?.()})
    };
    if(activeAssets<6)start();else assetQueue.push(start)
  })
}
async function assetBlock(hash){
  if(assetFailure)throw assetFailure;
  const path='/assets/'+hash+'.bin',origin=assetIndex.origin;
  const length=assetIndex.sizes[hash];
  // The local copy covers the interval between two independent deployments.
  for(let n=0;n<3;n++){
    const remote=origin&&n===0;
    try{
      const response=await fetch((remote?origin:'')+path,{
        cache:n>(origin?1:0)?'reload':'default',credentials:'omit',
        signal:AbortSignal.timeout(remote?12000:60000)
      });
      if(!response.ok)throw Error('HTTP '+response.status);
      const data=await response.arrayBuffer();
      if(data.byteLength!==length)throw Error('Incomplete file '+path);
      if(crypto.subtle){
        const bytes=new Uint8Array(await crypto.subtle.digest('SHA-256',data));
        if(bytes.some((b,i)=>b!==parseInt(hash.slice(2*i,2*i+2),16)))throw Error('Wrong file '+path)
      }else if(remote)throw Error('Secure connection required');
      bytesLoaded+=length;
      if(!assetFailure&&!$('loading').hidden)loadProgress(tr('Loading the atlas')+' · '+(bytesLoaded/1e6).toFixed(1)+' MB');
      return data
    }catch(error){
      if(n===2)throw error;
      if(!remote)await new Promise(r=>setTimeout(r,350*(n+1)))
    }
  }
}
let decoderJob;
async function decodeFile(){
  const [script,wasm]=assetIndex.decoder;
  const [module,reply]=await Promise.all([import(script),fetch(wasm)]);
  if(!reply.ok)throw Error('Could not load the map decoder');
  const bytes=await new Response(reply.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  await module.default({module_or_path:bytes});
  return module.decompress
}
async function assetSection(files,raw=false){
  const [decode,blocks]=await Promise.all([
    decoderJob??=decodeFile().catch(error=>{decoderJob=null;throw error}),
    Promise.all(files.map(hash=>scheduleAsset(()=>assetBlock(hash))))
  ]);
  const input=blocks.length===1?blocks[0]:await new Blob(blocks).arrayBuffer();
  const bytes=decode(new Uint8Array(input));
  return raw?bytes.buffer:JSON.parse(new TextDecoder().decode(bytes))
}
const regionalLink=hash=>/^(?:countries|surveys|regions|country|survey|rate)-/.test(hash)||featured[hash]?.[1]==='regional';
const countryFields=new Set(['countryRates','countrySurveys','countryReturns','countryPartitions']);
const regionFields=new Set(['regions','regionGroups','regionShapes']);
const indexFields=new Set(['$shared','ext','dataIndex']);
const overviewFields=new Set([...indexFields,'$modern','admin','hydro','railways','historicLines',
  'extraLabels','cities','additions','mapMenu','mapAreas']);
const sectionJobs=new Map();
// Each section is fetched once, including if Coverage is opened during boot.
function readField(name,files){
  if(!sectionJobs.has(name)){
    const job=assetSection(files,name==='$modern').catch(error=>{sectionJobs.delete(name);throw error});
    sectionJobs.set(name,job)
  }
  return sectionJobs.get(name)
}
async function readSections(level){
  const result={};
  $('bundle')?.remove();
  const sections=Object.entries(assetIndex.fields).filter(([name])=>{
    if(level==='index')return indexFields.has(name)||countryFields.has(name);
    if(countryFields.has(name)||regionFields.has(name))return level==='regional'||level==='base';
    if(level==='regional')return false;
    return level==='local'||overviewFields.has(name)===(level==='base')
  });
  if(level==='base')sections.push(['$towns',assetIndex.towns]);
  await Promise.all(sections.map(async ([name,files])=>{
    const value=await readField(name,files);
    if(name==='$shared')Object.assign(result,value);
    else if(name==='$modern')result.modern=new Uint8Array(value);
    else if(name==='$towns')result.placeNames=value;
    else result[name]=value
  }));
  return result
}
async function readDataIndex(){
  if(db?.chapter||db?.countryReturns)return db;
  const fields=await readSections('index');
  if(!db)return fields;
  for(const name of countryFields)db[name]=fields[name];
  return db
}
// Decode pack_rings() once per packet. Polygon paths are still constructed
// lazily, including the intervening survey vertices used for hit testing.
function decodeRings(buffer){
  const bytes=new Uint8Array(buffer),view=new DataView(buffer),rows=[];
  let offset=0;
  function read(){
    let n=0,s=0,v;
    do{
      v=bytes[offset++];n|=(v&127)<<s;s+=7
    }while(v&128);
    return (n>>>1)^-(n&1)
  }
  while(offset<bytes.length){
    const count=read(),rings=[];
    for(let i=0;i<count;i++){
      const length=read(),line=new Array(Math.abs(length));
      if(length<0){
        for(let j=0;j<-length;j++,offset+=8)line[j]=view.getFloat64(offset,true)
      }else{
        for(let j=0;j<length;j++)line[j]=read()+(j<2?0:line[j-2])
      }
      rings.push(line)
    }
    rows.push(rings)
  }
  return rows
}
function getPacket(i){
  if(packetData.has(i))return;
  if(!packetJobs.has(i)){
    const job=assetSection(assetIndex.packets[i],true).then(raw=>packetData.set(i,decodeRings(raw)))
      .finally(()=>packetJobs.delete(i));
    packetJobs.set(i,job)
  }
  return packetJobs.get(i)
}
function atlasError(error){
  if(assetFailure)return;
  assetFailure=error;
  console.error(error);
  if($('dialog').open)$('dialog').close();
  $('loading').hidden=false;
  $('loading').firstElementChild.textContent=tr('The atlas could not load. Check your connection and reload the page.');
  const retry=document.createElement('button');
  retry.textContent=tr('Retry');retry.onclick=()=>location.reload();
  $('loading').firstElementChild.append(retry)
}

// Resolve an indexed polygon only when its layer, date and geographic
// area are needed. Both drawing and land accounting use the original rings.
function indexedPolygon(ref,id,scale=1){
  const [packet,item,x0,y0,x1,y1]=ref;
  let actual;
  function materialize(){
    if(!actual){
      const rows=packetData.get(packet);
      if(!rows)throw new NeededPacket(packet);
      const rings=rows[item];
      actual=polygon(scale===1?rings:rings.map(ring=>ring.map(v=>v/scale)),id)
    }
    return actual
  }
  return {id,match:/^\d{6}$/.test(id)?'A'+id:id,packet,
    a:x0/1e4,b:y0/1e4,c:x1/1e4,d:y1/1e4,
    get p(){return materialize().p},get rings(){return materialize().rings}}
}
class NeededPacket extends Error{
  constructor(packet){super('Missing atlas geography '+packet);this.packet=packet}
}
const missingPackets=new Set();
function deferShape(f){
  if(f.packet==null||packetData.has(f.packet))return false;
  missingPackets.add(f.packet);
  return true
}
let geometryJob=null,repeatPlan=false;
function refreshGeometry(){
  if(assetFailure||geometryJob||!missingPackets.size)return;
  const batch=[...missingPackets];
  missingPackets.clear();
  geometryJob=Promise.all(batch.map(getPacket)).then(()=>{
    geometryJob=null;
    recentFrames.length=0;contextView=null;
    recentCoverage.clear();coverageKey='';
    if(repeatPlan){
      repeatPlan=false;
      recentLayouts.clear();
      // Rebuild the selected area's history with the newly loaded edges.
      // Its label point may be a contributor to the neighbouring tile.
      comparison=historicTiles&&officialFirst&&comparison?.historic&&comparison.selected===selected
        ?tileHistory(comparison.id,null,true):null;
      planDisplay();planSections();detail();finishTerritoryFocus()
    }else if(joinedTiles()){planSections();detail()}
    requestMap(true);
    refreshGeometry()
  }).catch(error=>{geometryJob=null;atlasError(error)})
}
async function finishGeometry(){
  while(!assetFailure&&(geometryJob||missingPackets.size)){
    refreshGeometry();
    await geometryJob;
    if(assetFailure)break;
    dirty=true;paint()
  }
}
let loadingTiles=null;
function requireRegions(action){
  if(!assetIndex||regionPoints.length)return false;
  if(!loadingTiles){
    stop();
    $('loading').hidden=false;
    loadProgress(tr('Loading the atlas')+'…');
    loadingTiles=readSections('regional').then(async data=>{
      Object.assign(db,data);
      await initRegions();
      loadingTiles=null;
      action();paint();
      if(!assetFailure&&initialPaint)$('loading').hidden=true
    }).catch(atlasError)
  }
  return true
}
// Historic area calculations need the complete census distributions for
// their histories. Geography is still resolved per outline and viewport.
function requireTileGeometry(action,view='area'){
  if(!assetIndex||view!=='historic'||!pendingSeries.size)return false;
  return waitForSeries([...pendingSeries.keys()],action)
}

async function prepareSurveys(view){
  // Containment checks may involve earlier districts outside the viewport.
  planTiling(true);
  // Reporting mergers require a polygon union even for an off-screen seat.
  // Include its earlier editions too, since an export can span all years.
  for(const id of incorporations.keys())for(const r of byID.get(id)?.[5]||[]){
    const joined=incorporatedCells(id,r[0]);
    if(joined.length)for(const k of [id,...joined])for(const f of areaShape(k,r).paths)deferShape(f)
  }
  const ids=new Set(missingPackets);
  await Promise.all([view==='historic'?allSeries():null,...Array.from(ids,getPacket)]);
  missingPackets.clear();
  indexContributors()
}
async function addSettlements(view){
  Object.assign(db,await readSections('places'));
  indexSettlements();indexTablePeriods();
  await prepareSurveys(view);
  priorSettlement=byID.get('M5700001');
}
let addingSettlements=null;
function requireSettlements(action,view){
  if(!assetIndex||db?.census&&!addingSettlements)return false;
  if(!addingSettlements){
    stop();
    $('loading').hidden=false;
    loadProgress(tr('Loading the atlas')+'…');
    addingSettlements=addSettlements(view).then(async()=>{
      addingSettlements=null;
      action();
      if(loadingTiles)await loadingTiles;
      await finishSeries();
      paint();await finishGeometry();
      if(!assetFailure)$('loading').hidden=true
    }).catch(atlasError)
  }
  return true
}

// Index before the renderer sorts places by population. No synthetic counts
// are used while loading. An active census and the selected history must
// have all their distributions before calculation, ranking or export.
const pendingSeries=new Map();
let loadingSeries=null;
function indexSeries(){
  if(!assetIndex)return;
  for(const [id,[dates,files]] of assetIndex.series.entries())
    pendingSeries.set(id,{dates:new Set(dates),files,rows:[]});
  for(const p of places)for(const r of p[5])pendingSeries.get(r[4]).rows.push(r)
}
function fetchSeries(id){
  const entry=pendingSeries.get(id);
  if(!entry)return;
  if(!entry.job)entry.job=assetSection(entry.files).then(counts=>{
    if(counts.length!==entry.rows.length)throw Error('Missing census records');
    entry.rows.forEach((r,i)=>{r[4]=counts[i]});
    pendingSeries.delete(id)
  });
  return entry.job
}
function allSeries(){
  return Promise.all([...pendingSeries.keys()].map(fetchSeries))
}
function selectedSeries(p){
  const id=p?.[5]?.[0]?.[4];
  return typeof id==='number'?id:null
}
function requestedSeries(){
  const wanted=new Set();
  if(pendingSeries.size&&mode==='c'&&!regionalView()){
    const dates=shownYears();
    for(const [id,entry] of pendingSeries)if(dates.some(t=>entry.dates.has(t)))wanted.add(id);
    const id=selectedSeries(selected);
    if(id!==null)wanted.add(id)
  }
  return [...wanted]
}
async function finishSeries(){
  while(loadingSeries)await loadingSeries
}
function waitForSeries(ids,action){
  if(!ids.length)return false;
  if(!loadingSeries){
    $('loading').hidden=false;
    loadProgress(tr('Loading the atlas')+'…');
    loadingSeries=Promise.all(ids.map(fetchSeries)).then(()=>{
      loadingSeries=null;
      action();
      if(!loadingSeries&&!loadingTiles&&!addingSettlements&&ready){
        paint();
        if(!assetFailure&&initialPaint)$('loading').hidden=true
      }
    }).catch(error=>{loadingSeries=null;atlasError(error)})
  }
  return true
}
function needsSeries(){
  return waitForSeries(requestedSeries(),updateRecords)
}
function needPlaceHistory(p,action){
  const id=selectedSeries(p);
  return id!==null&&waitForSeries([id],action)
}
