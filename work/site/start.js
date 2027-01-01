function toggleWide(){
 document.body.classList.toggle('wide');
 $('expand').title=document.body.classList.contains('wide')?'Show details':'Expand map';$('expand').setAttribute('aria-label',$('expand').title);localize($('expand'))
}
function attach(){
 events();searchEvents();
 $('layers').onclick=()=>popup('settings','layers');
 $('legToggle').onclick=()=>{
   popup('keyPopup','legToggle');
   if(!$('keyPopup').hidden){
     legendMode(filteredBlend());
     $('blendKeys').scrollTop=0
   }
 };
 $('highlightMode').onclick=()=>legendMode(false);
 $('blendMode').onclick=()=>legendMode(true);
 $('blendSearch').oninput=searchBlend;
 $('blendKeys').onchange=e=>changeBlend(e.target.value,e.target.checked);
 $('resetBlend').onclick=()=>{ $('blendSearch').value='';changeBlend() };
 $('cens').onclick=()=>{if(db.chapter)location.href=$('cens').dataset.href};
 $('period').onclick=()=>popup('periodPopup','period');
 for(const b of $('periodPopup').querySelectorAll('[data-years]'))b.onclick=()=>{
   const next=Number(b.dataset.years);
   if(next!==windowSize)offsetYear=0;
   if(!grouped)preferredYear=year;
   windowSize=next;grouped=true;stop();updateRecords()
 };
 $('single').onclick=()=>{
   const t=selected?(selectedTile?.r||choose(selected,year))?.[0]:null;
   const dates=visibleYears.filter(k=>firstYear(k)===firstYear(year));
   grouped=false;
   changeYear(dates.includes(t)?t:dates.at(-1)??year)
 };
 $('align').onclick=()=>{
   const start=firstYear(year),dates=visibleYears.filter(t=>firstYear(t)===start);
   offsetYear=0;grouped=true;if(!dates.length){changeYear(year);return}
   const aligned=nearest(start,dates.map(firstYear).sort((a,b)=>a-b));
   changeYear(dates.filter(t=>firstYear(t)===aligned).at(-1))
 };
 $('earlier').onclick=()=>shiftWindow(-1);$('later').onclick=()=>shiftWindow(1);
 $('greek').onchange=e=>{greekView=e.target.value;stop();comparison=null;updateRecords()};
 $('austria').onchange=e=>{austrianView=e.target.value;stop();updateRecords()};
 $('reference').onchange=e=>{
   stop();
   if(selectedTile?.parts&&!selected?.[5].length)selected=selectedTile.parts[0].p;
   officialFirst=e.target.value==='official';updateRecords()
 };
 $('regionLayout').onchange=e=>openRegions(e.target.value);
 for(const button of $('regionOptions').querySelectorAll('[data-layout]'))button.onclick=()=>{
   if(button.dataset.layout==='countries'&&countryView())return;
   if(regionLayout!==button.dataset.layout)openRegions(button.dataset.layout)
 };
 for(const button of $('countryBasis').querySelectorAll('[data-evidence]'))button.onclick=()=>{
   const layout=button.dataset.evidence;
   if(layout===regionLayout)return;
   const code=countryPools[layout].has(selected?.region)?selected.region:null;
   openRegions(layout,code)
 };
 $('basis').onchange=e=>setBasis(e.target.value);
 $('jump').onchange=e=>jump(e.target.value);
 $('plus').onclick=()=>zoom(1.6);$('minus').onclick=()=>zoom(1/1.6);
 $('fit').onclick=fit;$('showArea').onclick=$('limitedArea').onclick=fit;$('expand').onclick=toggleWide;
 $('data').onclick=()=>sources();$('archive').onclick=()=>archive();$('download').onclick=exportsMenu;
 $('carto').onclick=()=>sources('map');
 $('guide').onclick=showGuide;
 $('prev').onclick=()=>advance(-1);$('next').onclick=()=>advance(1);$('play').onclick=autoplay;
 // Let the range thumb and its date preview follow the pointer. Draw a
 // census when the user pauses or releases, skipping dates passed in a
 // single sweep. Keyboard and other non-pointer changes stay immediate.
 let scrubPointer=null,scrubTimer=0;
 function commitScrub(){
   if(!scrubTimer)return;
   clearTimeout(scrubTimer);scrubTimer=0;
   const t=steps[+$('year').value];
   if(t!=null)changeYear(t)
 }
 $('year').onpointerdown=e=>{
   stop();scrubPointer=e.pointerId;$('peek').hidden=true
 };
 $('year').oninput=e=>{
   const t=steps[+e.target.value];
   if(t==null)return;
   if(scrubPointer===null){changeYear(t);return}
   clearTimeout(scrubTimer);
   scrubTimer=setTimeout(commitScrub,80);
   previewYear(+e.target.value)
 };
 $('year').onchange=commitScrub;
 for(const event of ['pointerup','pointercancel'])document.addEventListener(event,e=>{
   if(e.pointerId===scrubPointer){scrubPointer=null;commitScrub();$('peek').hidden=true}
 });
 $('track').onclick=e=>{
   if(steps.length===1&&timelineIndex<0)changeYear(steps[0]);
   else if(steps.length&&e.target===$('track')&&mode==='c'&&grouped){
     const first=e.clientX<$('track').getBoundingClientRect().left+$('track').clientWidth/2;
     changeYear(first?steps[0]:steps.at(-1))
   }
 };
 $('year').onkeydown=e=>{
   if(['ArrowRight','ArrowUp','ArrowLeft','ArrowDown'].includes(e.key)){
     e.preventDefault();advance(['ArrowRight','ArrowUp'].includes(e.key)?1:-1)
   }
 };
 function previewYear(j){
   const max=steps.length-1,win=mode==='c'&&grouped,width=$('track').clientWidth;
   if(max<=0)return;
   $('peek').textContent=win?rangeLabel(steps[j]):steps[j];
   $('peek').style.left=win?clamp((j+.5)/steps.length*width,34,width-34)+'px':j/max*100+'%';
   $('peek').hidden=false
 }
 $('year').onpointermove=e=>{
   if(e.pointerType==='touch'||e.buttons>0)return;
   const box=$('track').getBoundingClientRect(),frac=clamp((e.clientX-box.left)/box.width,0,1);
   const max=steps.length-1;
   previewYear(mode==='c'&&grouped?Math.min(max,Math.floor(steps.length*frac)):Math.round(max*frac))
 };
 $('year').onpointerleave=()=>$('peek').hidden=true;
 document.addEventListener('keydown',e=>{if(e.key==='Escape')closePops()});let last=0;
 $('time').addEventListener('wheel',e=>{
   if($('periodPopup').contains(e.target))return;
   e.preventDefault();if(performance.now()-last<128)return;last=performance.now();advance(Math.sign(Math.abs(e.deltaY)>Math.abs(e.deltaX)?e.deltaY:e.deltaX))
 },{passive:false});
 $('clearKey').onclick=()=>filterKey('');
 $('borders').onchange=()=>{borderKey();requestMap(true)};
 $('size').oninput=()=>{populationKey();requestMap(!!panLayer)};
 $('joinTiles').onchange=()=>{
   stop();closePops();$('hint').hidden=true;
   if(key){key='';updateRecords();return}
   planSections();styleControls();legend();detail();requestMap(true)
 };
 for(const button of $('display').querySelectorAll('[data-view]'))button.onclick=()=>{
   if(button.dataset.view!=='regional'&&requireSettlements(()=>button.click(),button.dataset.view))return;
   if(['area','historic'].includes(button.dataset.view)&&requireTileGeometry(()=>button.click(),button.dataset.view))return;
   if(button.dataset.view==='regional'){
     if(!regionalView())openRegions();
     return
   }
   if(regionalView()){
     leaveRegions(button.dataset.view);stop();closePops();hideSearch();updateRecords();return
   }
   if(button.dataset.view==='pie'&&mapStyle==='area'&&!historicTiles&&selectedTile?.parts&&
      selectedTile.parts.every(a=>a.p!==selected)&&!selected[6].startsWith('TOTU')){
     const member=selectedTile.parts.find(a=>choose(a.p,year,grouped,'pie'));
     if(member)selected=member.p
   }else if(button.dataset.view!==requestedStyle&&db.chapter&&selectedTile?.parts&&
      (selectedTile.parts.every(a=>a.p!==selected)||!choose(selected,year))){
     selected=selectedTile.parts[0].p
   }else if(button.dataset.view!==requestedStyle&&selectedTile?.parts&&!choose(selected,year)&&
      !choose(selected,year,grouped,button.dataset.view)){
     selected=selectedTile.parts[0].p
   }
   requestedStyle=button.dataset.view;
   // The timeline can advance from a commune to a year with only a
   // county total. Keep the same visible record on a change of view.
   if(selectedTile&&!selectedTile.parts&&selected&&!choose(selected,year)&&choose(selectedTile.p,year)){
     selected=selectedTile.p
   }
   if(selected?.[6].startsWith('TOTU')&&!choose(selected,year)){
     const id=selected[6].slice(3);
     const originals=[...(families.get(id)||[]),...(db.municipalGroups[id]||[]).flatMap(k=>families.get(k)||[])];
     const countySeat=id.startsWith('UAL23_')&&originals.find(q=>q!==selected&&selected[0]===q[0]+' County'&&choose(q,year));
     selected=countySeat||originals.find(q=>q!==selected&&choose(q,year))||originals.find(q=>q!==selected)||null
   }
   if(db.chapter||key||shownYears().some(t=>[1907,1920,1926,1928].includes(t)||municipalDates.has(t))){key='';updateRecords()}
   else{updateStyle();timeUI();legend();detail();requestMap(true)}
 };
 $('finer').onchange=()=>{
   historicBorders=$('finer').value;
   updateStyle();timeUI();detail();requestMap(true)
 };
 $('nameLanguage').onchange=e=>setNameLanguage(e.target.value);
 for(let id of ['rivers','local','labels'])$(id).onchange=()=>requestMap(true);
 $('railways').onchange=()=>{railwayKey();requestMap(true)};
 document.addEventListener('click',e=>{
   let b=e.target.closest('[data-key]');
   if(b)filterKey(b.dataset.key);
   if(e.target.closest('[data-close]')||!e.target.closest('#settings,#keyPopup,#layers,#legToggle,#period,#periodPopup,#contact,#contactPanel'))closePops();
   if(!e.target.closest('#searchBox'))hideSearch()
 });
 new ResizeObserver(resize).observe($('map'));
 document.fonts.ready.then(()=>{legend();timeUI();requestMap(true)})
}
async function loadBundle(){
 const bundle=$('bundle');
 bundle.remove();
 if(!bundle.dataset.manifest){
   const raw=atob(bundle.textContent.trim());
   let bytes=new Uint8Array(raw.length);
   for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
   return new Blob([bytes]).stream()
 }
 const assets=JSON.parse(bundle.dataset.manifest),total=Number(bundle.dataset.bytes);
 const parts=new Array(assets.length);
 let next=0,done=0;
 function progress(text){
   $('loading').firstElementChild.lastChild.nodeValue=text;
   if($('guideProgress'))$('guideProgress').textContent=text
 }
 progress(tr('Loading the atlas')+'…');
 async function worker(){
   while(next<assets.length){
     const i=next++;
     for(let attempt=0;attempt<3;attempt++){
       try{
         const response=await fetch(assets[i],{cache:attempt?'reload':'default'});
         if(!response.ok)throw Error('HTTP '+response.status);
         const bytes=await response.arrayBuffer();
         if(!bytes.byteLength)throw Error('Empty response');
         parts[i]=bytes;done+=bytes.byteLength;
         progress(done>=total?tr('Drawing the map…'):tr('Loading the atlas')+' · '+Math.floor(100*done/total)+'%');
         break
       }catch(e){
         if(attempt===2)throw Error('The atlas could not load. Check your connection and reload the page.');
         await new Promise(resolve=>setTimeout(resolve,(attempt+1)*500))
       }
     }
   }
 }
 await Promise.all(Array.from({length:5},worker));
 if(done!==total)throw Error('Incomplete map download. Please reload the page.');
 return new Blob(parts).stream()
}
async function embeddedData(){
 const flat=await new Response((await loadBundle()).pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
 const v=new DataView(flat),n=v.getUint32(0,true),b=v.getUint32(4,true),m=v.getUint32(8,true);
 const obj=JSON.parse(new TextDecoder().decode(new Uint8Array(flat,12,n)));
 obj.modern=new Uint8Array(flat,12+n+b,m);
 return obj
}
async function boot(tool){
 if(!('DecompressionStream' in window))throw Error('Open the atlas in a recent version of Chrome, Firefox, Edge or Safari.');
 const italicLabels=document.fonts.load('italic 600 14px "Source Sans"','AŐ');
 const hash=location.hash.slice(1);
 const overview=assetIndex&&(tool==='regional'||regionalLink(hash));
 const obj=await (assetIndex?readSections(overview?'base':'local'):embeddedData());
 loadData(obj);await initRegions();
 // Bare and guide opens start on Tiles. Preserve the requested view for
 // explicit map links, including existing pie-chart URLs without a suffix.
 const linked=featured[hash.replace(/-(areas|historic)$/,'')]||/^(table|local)-/.test(hash);
 if(db.census){
   if(tool==='pies')requestedStyle='pie';
   if(tool==='historic')requestedStyle='historic';
   if(assetIndex)await prepareSurveys(hash.endsWith('-historic')||tool==='historic'?'historic':requestedStyle)
 }
 ready=true;attach();resize();
 if(!db.census){
   if(hash)openFeatured(hash);
   if(!selected)openRegions()
 }else if(regionalLink(hash)||linked){
   openFeatured(hash);
   if(!all.length&&!loadingTiles&&!loadingSeries)updateRecords()
 }else updateRecords();
 await finishSeries();
 if(assetFailure)throw assetFailure;
 loadProgress(tr('Drawing the map…'));
 await Promise.all([italicLabels,document.fonts.ready]);legend();timeUI();dirty=true;paint();
 if(loadingTiles)await loadingTiles;
 await finishGeometry();
 if(assetFailure)throw assetFailure;
 initialPaint=true;
 $('loading').hidden=true
}
let atlasLoaded,initialPaint=false;
function startAtlas(tool){
 if(!atlasLoaded){
   if($('loadMap'))$('loadMap').remove();
   if($('guideProgress'))$('guideProgress').hidden=false;
   atlasLoaded=boot(tool).then(()=>{
     $('guideProgress')?.remove();
     if($('openMap'))$('openMap').hidden=false
   }).catch(atlasError)
 }
 return atlasLoaded
}
// Public guide and mail links do not start a map download. Closing the
// dialog, choosing a shortcut or navigating to a map link starts it once.
if(assetIndex){
 $('dialog').addEventListener('close',()=>{if(!$('dialog').open)startAtlas()});
 window.addEventListener('hashchange',()=>{if(!$('dialog').open)startAtlas()})
}
if(document.body.hasAttribute('data-home')&&!location.hash&&!$('dialog').open&&guideOnStartup())showGuide();
if(savedLanguage()!=='en')setNameLanguage(savedLanguage());
if(!assetIndex||!$('dialog').open)startAtlas();
