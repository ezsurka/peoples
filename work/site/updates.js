const releases=/*RELEASES*/;
const contactEmail=/*CONTACT_EMAIL*/null;
const feedUrl=document.querySelector('link[type="application/atom+xml"]').href;
const atomLink=()=>`<a class="atomLink" target="_blank" rel="noopener noreferrer" href="${esc(feedUrl)}">${icon('feed')} Atom feed</a>`;

function dataMenu(){
  modal('Data',`<button id="sources" class="choose">${icon('book')} Sources</button>
    <button id="updates" class="choose">${icon('log')} Update log</button>`,420);
  $('sources').onclick=()=>sources();
  $('updates').onclick=()=>updateLog()
}
function contact(){
  modal('Contact',`<p><a id="contactEmail" href="mailto:${esc(contactEmail)}" translate="no" dir="ltr">${esc(contactEmail)}</a></p>`,420)
}
function subscription(){
  const url=new URL('https://feedrabbit.com/subscriptions/new');
  url.searchParams.set('url',feedUrl);
  modal('Email updates',`<section class="subscription">
    <p>Get one daily digest of new census records, map improvements and corrections. Each change links back to the atlas.</p>
    <div class="signup">
      <h3>Subscribe with Feedrabbit</h3>
      <p>Sign up or sign in, then confirm your subscription to <b>Peoples of Europe</b>. The digest closes at midnight in Budapest. Days without updates are skipped. Feedrabbit checks periodically, so delivery can take a few hours.</p>
      <a class="subscribeAction" id="provider" href="${esc(url.href)}" target="_blank" rel="noopener noreferrer">Continue to Feedrabbit ${icon('external')}</a>
      <small>Feedrabbit manages your email address and unsubscribe settings. The atlas never receives your address.</small>
    </div>
    <div class="row"><button id="openLog" class="link">${icon('log')} View update log</button>${atomLink()}</div>
  </section>`,510);
  $('openLog').onclick=()=>updateLog();
  $('provider').focus({preventScroll:true})
}
const digestDate=new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Budapest',year:'numeric',month:'2-digit',day:'2-digit'});
function updateLog(id,day){
  const locale=nameLanguage==='en'?'en-GB':nameLanguage;
  const releaseDate=new Intl.DateTimeFormat(locale,{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
  const releaseTime=new Intl.DateTimeFormat(locale,{hour:'2-digit',minute:'2-digit',timeZone:'UTC'});
  const cards=releases.map(({at,title,note,map},i)=>{
    const dt=new Date(at),key=String(dt.getTime());
    const permalink=new URL('/?update='+key,feedUrl).href;
    const target=map?`<a class="releaseMap" href="${esc(mapLink(map))}" data-map="${esc(map)}">Open map ${icon('right')}</a>`:'';
    return `<li class="release${key===id||day===digestDate.format(dt)?' linked':''}" data-release="${key}">
       <div class="releaseMeta">${i===0?'<span>Latest</span>':''}<a href="${esc(permalink)}" aria-label="Permanent link to ${esc(title)}"><time datetime="${at}">${releaseDate.format(dt)} · ${releaseTime.format(dt)} UTC</time>${icon('link')}</a></div>
       <h3>${esc(title)}</h3><p>${esc(note)}</p>${target}
    </li>`
  });
  modal('Update log',`<div class="row followRow">
    <button id="emailLog" class="subscribeAction">${icon('mail')} Get updates by email</button>
    <small class="releaseRunTime" translate="no">Total run time: 16.3h (Astra 6.3 Max)</small>
    ${atomLink()}
  </div><ol class="releases">${cards.join('')}</ol>`,640);
  $('emailLog').onclick=subscription;
  for(const a of document.querySelectorAll('.releaseMap'))a.onclick=event=>{
    if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
    $('dialog').close();
    if(ready&&location.pathname===a.pathname&&location.hash===a.hash)openFeatured(a.dataset.map)
  };
  const entry=$('dialog').querySelector('.linked');
  if(entry) $('dialog').scrollTop=entry.offsetTop-$('modalHead').offsetHeight-5
}
function openFeatured(hash){
  if(hash&&!regionalLink(hash)&&requireSettlements(()=>openFeatured(location.hash.slice(1))))return;
  if(/-(areas|historic)$/.test(hash)&&requireTileGeometry(()=>openFeatured(location.hash.slice(1)),
     hash.endsWith('-historic')?'historic':'area'))return;
  const windowLink=/^(countries|surveys)-(\d{4})$/.exec(hash);
  // Both layers use the same territory codes, including school markers.
  // Check the actual series so sharing a code never switches evidence.
  const entry=/^(country|survey|rate)-([A-Z]{2}(?:-[A-Z]+)*)-(\d{4})(?:-([NLU]))?$/.exec(hash);
  if(entry){
    const [,kind,code,date,measure]=entry,counts=kind==='country';
    const layout=counts?'countries':'surveys',point=countryPools[layout].get(code);
    if(point?.[6]===kind+'-'+code&&counts===!!measure&&
       point[5].some(r=>r[0]===+date&&(!counts||r[1]===measure))){
      grouped=false;preferredYear=null;
      openRegions(layout,code,+date,counts?(measure==='N'?'eth':'lang'):'auto');return
    }
  }
  if(windowLink){
    const layout=windowLink[1],first=Number(windowLink[2]);
    const dates=regionDates([...countryPools[layout].values()]).filter(t=>t>=first&&t<first+20);
    if(first>=1880&&first<=2020&&first%20===0&&dates.length){
      grouped=true;offsetYear=0;windowSize=20;preferredYear=null;
      openRegions(layout,null,dates.at(-1));return
    }
  }
  if(hash.startsWith('table-')&&db.additions?.[hash.slice(6)]){openTable(hash.slice(6));return}
  const k=hash.replace(/-(areas|historic)$/,'');
  if(Object.hasOwn(chapterMaps,k)&&chapterMaps[k][1]!==db.chapter){location.replace(mapLink(hash));return}
  if(Object.hasOwn(featured,k)){
    const interval=featured[k][5];
    if(interval)windowSize=interval;
    if(featured[k][1]==='regional'){jump(k);return}
    leaveRegions('pie');
    requestedStyle=k===hash?'pie':hash.endsWith('-historic')?'historic':'area';jump(k)
  }
}
function openAtlasLink(){
  const hash=location.hash.slice(1);
  if(hash==='subscribe')return subscription();
  if(hash==='update-log')return updateLog();
  if(!hash){
    const query=new URLSearchParams(location.search),id=query.get('update'),day=query.get('digest');
    if(day&&releases.some(item=>digestDate.format(new Date(item.at))===day))return updateLog(null,day);
    if(id&&releases.some(item=>String(Date.parse(item.at))===id))return updateLog(id)
  }
  if(hash&&$('atlasGuide'))$('dialog').close();
  if(ready&&hash)openFeatured(hash)
}
// Readers following a notification can open the log before any map data arrive.
$('contact').onclick=contact;
$('subscribe').onclick=subscription;
$('dismiss').onclick=()=>$('dialog').close();
$('dialog').onclick=e=>{
  if(e.target!==$('dialog'))return;
  const a=$('dialog').getBoundingClientRect();
  if(e.clientX<a.left||e.clientY<a.top||e.clientX>a.right||e.clientY>a.bottom)$('dialog').close()
};
window.addEventListener('hashchange',openAtlasLink);
openAtlasLink();
