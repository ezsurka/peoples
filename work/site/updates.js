const releases=/*RELEASES*/;
const runtimeSnapshot=/*ATLAS_RUNTIME*/null;
const contactEmail=/*CONTACT_EMAIL*/null;
const feedUrl=document.querySelector('link[type="application/atom+xml"]').href;
const atomLink=()=>`<a class="atomLink" target="_blank" rel="noopener noreferrer" href="${esc(feedUrl)}">${icon('feed')} Atom feed</a>`;

function positionContact(){
  const panel=$('contactPanel');
  if(panel.hidden)return;
  const button=$('contact').getBoundingClientRect();
  panel.style.left=clamp(button.left+(button.width-panel.offsetWidth)/2,10,innerWidth-panel.offsetWidth-10)+'px';
  panel.style.top=button.bottom+8+'px'
}
function contact(){
  popup('contactPanel','contact');
  if($('contactPanel').hidden)return;
  positionContact();
  $('contactEmail').focus({preventScroll:true})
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
  const days=Object.entries(runtimeSnapshot.daily_ms).reverse();
  const hours=ms=>(ms/3600000).toFixed(1)+'h';
  const total=hours(days.reduce((sum,[,ms])=>sum+ms,0));
  const through=new Date(runtimeSnapshot.through);
  modal('Update log',`<div class="row followRow">
    <button id="emailLog" class="subscribeAction">${icon('mail')} Get updates by email</button>
    <button class="releaseRunTime" translate="no" aria-expanded="false" aria-controls="runtimeBreakdown">Total run time: ${total} (Astra 6.3 Max) ${icon('arrow')}</button>
    ${atomLink()}
  </div><section id="runtimeBreakdown" hidden translate="no">
    <strong>Recorded through <time datetime="${runtimeSnapshot.through}">${releaseDate.format(through)} · ${releaseTime.format(through)} UTC</time></strong>
    <p>Elapsed time on atlas development tasks includes tool use. Parallel runs count separately. Unfinished runs count only through their last recorded activity.</p>
    <dl>${days.map(([day,ms])=>`<div><dt>${releaseDate.format(new Date(day))}</dt><dd>${hours(ms)}</dd></div>`).join('')}</dl>
    <small>Days follow Budapest time. Each figure is rounded independently.</small>
  </section><ol class="releases">${cards.join('')}</ol>`,undefined,'updates');
  $('emailLog').onclick=subscription;
  $('dialog').querySelector('.releaseRunTime').onclick=event=>{
    $('runtimeBreakdown').hidden=!$('runtimeBreakdown').hidden;
    event.currentTarget.setAttribute('aria-expanded',!$('runtimeBreakdown').hidden)
  };
  bindMapLinks($('modalContent'));
  const entry=$('dialog').querySelector('.linked');
  if(entry) $('dialog').scrollTop=entry.offsetTop-$('modalHead').offsetHeight-5
}
function bindMapLinks(root){
  for(const a of root.querySelectorAll('a[data-map]'))a.onclick=event=>{
    if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
    $('dialog').close();
    if(ready&&location.pathname===a.pathname&&location.hash===a.hash)openFeatured(a.dataset.map)
  };
}
function openFeatured(hash){
  if(['coverage','sources','subscribe','update-log'].includes(hash))return;
  if(regionalLink(hash)&&requireRegions(()=>openFeatured(location.hash.slice(1))))return;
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
  const k=hash.replace(/-(areas|historic)$/,'');
  const style=k===hash?'pie':hash.endsWith('-historic')?'historic':'area';
  const table=/^table-(\w+)(?:-([A-Z]{2}))?$/.exec(k);
  if(table&&db.additions?.[table[1]]){openTable(table[1],style,table[2]);return}
  const local=/^local-([A-Z]{2})-(\d{4})-(1|10|20)$/.exec(k);
  if(local){openLocalMap(local[1],+local[2],+local[3],style);return}
  if(Object.hasOwn(chapterMaps,k)&&chapterMaps[k][1]!==db.chapter){location.replace(mapLink(hash));return}
  if(Object.hasOwn(featured,k)){
    const interval=featured[k][5];
    if(interval)windowSize=interval;
    // A dated state link promises precisely that year's reporting states.
    // In particular, 1920 and 1939 each have one, while their decades have more.
    if(k.startsWith('austria-')&&featured[k][4].startsWith('DAT'))grouped=false;
    if(featured[k][1]==='regional'){jump(k);return}
    leaveRegions('pie');
    requestedStyle=style;jump(k)
  }
}
function openAtlasLink(){
  const hash=location.hash.slice(1);
  if(hash==='subscribe')return subscription();
  if(hash==='update-log')return updateLog();
  if(hash==='coverage')return openCoverage();
  if(hash==='sources')return sources();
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
$('contactEmail').href='mailto:'+contactEmail;
$('contactEmail').querySelector('span').textContent=contactEmail;
window.addEventListener('resize',positionContact);
$('contactPanel').addEventListener('focusout',event=>{
  if(event.relatedTarget&&event.relatedTarget!==$('contact')&&!$('contactPanel').contains(event.relatedTarget))closePops()
});
$('subscribe').onclick=subscription;
$('dismiss').onclick=()=>$('dialog').close();
$('dialog').onclick=e=>{
  if(e.target!==$('dialog'))return;
  const a=$('dialog').getBoundingClientRect();
  if(e.clientX<a.left||e.clientY<a.top||e.clientX>a.right||e.clientY>a.bottom)$('dialog').close()
};
window.addEventListener('hashchange',openAtlasLink);
openAtlasLink();
