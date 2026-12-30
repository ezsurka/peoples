// The guide uses the same controls as the map. A choice made while the
// data download is running takes effect once those controls are ready.
const guidePreference='peoples.showGuide';
function guideOnStartup(){
  try{return localStorage.getItem(guidePreference)!=='off'}catch{return true}
}
function showGuide(){
  const tool=(id,symbol,title,description)=>`<button data-tool="${id}">
    ${icon(symbol)}<span><strong>${title}</strong>${description}</span></button>`;
  const view=(id,title,description)=>`<button data-tool="${id}">
    ${guideSample(id)}<span><strong>${title}</strong>${description}</span>${icon('right')}</button>`;
  const home=document.body.hasAttribute('data-home');
  const chapter=db?.chapter;
  const mapDrawn=$('loading').hidden;
  modal('How to use the atlas',`<div id="atlasGuide">
    <div class="guideBody">
      <section>
        <h3 class="eyebrow">Explore a place</h3>
        ${tool('query','search',regionalView()?'Search regions':chapter?esc($('query').placeholder):'Search places',
          regionalView()?'Compare census totals for entire regions.':chapter?'Select a place':'Select a place on the map or search by a current or historical name to see its census records.')}
        ${tool('period','play','Timeline',mode==='e'?'Estimates through time':'Choose a year or a range. Press play to see the map change.')}
        ${tool('legToggle','legend','Legend','Highlight a group or adjust the color blend on area maps.')}
        ${tool('layers','layers','Map layers','Change the census measure, borders or place labels.')}
        <div class="guideLinks">
          <button data-tool="sources">${icon('book')}Sources and methods</button>
          <button data-tool="download">${icon('download')}Export map or data</button>
        </div>
      </section>
      <section>
        <h3 class="eyebrow">Map views</h3>
        ${view('pies','Pie charts','Circle size shows population. Slices show each group’s share.')}
        ${view('areas','Tiles','Colors show the mix of ethnic or language groups in each census area.')}
        ${view('historic','Historic Tiles','Combine smaller tiles to follow a larger area through time.')}
        ${chapter?'':view('regional','Regional history','Compare census totals for entire regions.')+
          view('est','Regional estimates','Explore annual estimates on a grid from 1886 to 2020.')}
      </section>
    </div>
    <div class="guideFooter">
      <label class="nameControl">${icon('languages')}<span></span>${icon('arrow')}
        <select id="guideLanguage" aria-label="Language"></select>
      </label>
      ${home?'<label class="guideAuto"><input type="checkbox" id="guideAuto" checked>Show on startup</label>':''}
      ${mapDrawn?'':'<small id="guideProgress" hidden role="status">Loading the atlas</small><button id="loadMap">Load map '+icon('right')+'</button>'}
      <button id="openMap"${mapDrawn?'':' hidden'}>Open map ${icon('right')}</button>
    </div>
  </div>`,866);
  $('modalTitle').prepend(document.querySelector('.brand .mark').cloneNode(true));
  syncNameControl($('guideLanguage'));
  $('guideLanguage').onchange=e=>{
    setNameLanguage(e.target.value);
    syncNameControl(e.target);
    document.querySelector('.guideBody').scrollTop=0
  };
  if(home){
    $('guideAuto').checked=guideOnStartup();
    $('guideAuto').onchange=e=>{
      try{localStorage.setItem(guidePreference,e.target.checked?'on':'off')}catch{}
    }
  }
  if($('loadMap'))$('loadMap').onclick=()=>startAtlas();
  $('openMap').onclick=()=>$('dialog').close();
  for(const button of $('atlasGuide').querySelectorAll('[data-tool]')){
    button.onclick=async event=>{
      event.stopPropagation();
      if(button.dataset.tool==='sources'){sources();return}
      $('dialog').close();
      if(!$('loading').hidden){
        const hash=location.hash;
        await startAtlas(button.dataset.tool);
        if(!$('loading').hidden||$('dialog').open||hash!==location.hash)return
      }
      const control=$(button.dataset.tool);
      if(control.parentElement===$('display')&&mode==='e')$('cens').click();
      if(control.disabled){$('year').focus();return}
      control.focus({preventScroll:true});
      if(control!==$('query'))control.click()
    }
  }
}

// Schematic examples, deliberately without place names or census figures.
function guideSample(id){
  const river='<path d="M-1 35C15 38 14 26 26 29S45 21 51 24Q63 30 73 18" fill="none" stroke="#88bbc7" stroke-width="2"/>';
  const pieces='M0 20 12 21 19 14 16 0M12 21 16 32 7 48M34 0 38 15 26 29 16 32M26 29 35 41 33 48M38 15 53 17 61 0M53 17 48 30 35 41M48 30 61 35 72 26M61 35 59 48';
  const base='<rect width="72" height="48" fill="#efe9d7"/>';
  let drawing;
  if(id==='pies'){
    drawing=base+`<path d="${pieces}" stroke="#c6c3b6" fill="none"/>`+river+
      '<circle cx="24" cy="21" r="15" fill="#e05a35"/><path d="M24 21V6A15 15 0 0 1 36 30Z" fill="#efbe3c"/>'+
      '<path d="M24 21 36 30A15 15 0 0 1 22 35.87Z" fill="#337bad"/>'+
      '<circle cx="54" cy="31" r="10" fill="#efbe3c"/><path d="M54 31V21A10 10 0 0 1 64 31Z" fill="#479264"/>'
  }else if(id==='est'){
    drawing='<rect width="72" height="48" fill="#e4bd49"/><path fill="#749a72" d="M0 0h36v12H24v12H12v12H0z"/>'+
      '<path fill="#df7850" d="M72 12H60v12H36v12H24v12H72z"/><path fill="none" stroke="#fff9" d="M12 0v48M24 0v48M36 0v48M48 0v48M60 0v48M0 12h72M0 24h72M0 36h72"/>'+river
  }else{
    drawing='<rect width="72" height="48" fill="#eeb84a"/>';
    if(id==='regional'){
      drawing+='<path d="M0 0H44L40 10 45 16 37 25 21 23 14 30 0 25Z" fill="#d87948"/>'+
        '<path d="M37 25 44 31 43 40 56 48H0V25L14 30 21 23Z" fill="#749975"/>'
    }else{
      drawing+='<path d="M0 0H34L38 15 26 29 16 32 7 48H0Z" fill="#dc7048"/>'+
        '<path d="M61 0 53 17 48 30 35 41 33 48H72V0Z" fill="#81a06d"/>';
      if(id==='areas')drawing+='<path fill="#5591a4" d="M0 0H16L19 14 12 21 0 20ZM48 30 61 35 72 26 72 48H59L61 35Z"/>'+
        '<path fill="#bf9548" d="M34 0H61L53 17 38 15ZM26 29 35 41 33 48H7L16 32Z"/>';
      drawing+=`<path d="${pieces}" fill="none" stroke="#fffdf8" ${id==='historic'?'stroke-dasharray="2 2"':''}/>`;
      if(id==='historic')drawing+='<path d="M34 0 38 15 26 29 16 32 7 48M61 0 53 17 48 30 35 41 33 48" stroke="#455d58" stroke-width="2" fill="none"/>'
    }
    drawing+=river
  }
  return `<svg class="guideSample" viewBox="0 0 72 48" aria-hidden="true">${drawing}</svg>`
}
