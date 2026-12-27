const releases=/*RELEASES*/;
const feedUrl=document.querySelector('link[type="application/atom+xml"]').href;
const releaseDate=new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
const releaseTime=new Intl.DateTimeFormat('en-GB',{hour:'2-digit',minute:'2-digit',timeZone:'UTC'});
const atomLink=()=>`<a class="atomLink" target="_blank" rel="noopener noreferrer" href="${esc(feedUrl)}">${icon('feed')} Atom feed</a>`;

function subscription(){
  const url=new URL('https://feedrabbit.com/subscriptions/new');
  url.searchParams.set('url',feedUrl);
  modal('Email updates',`<section class="subscription">
    <p>Get a short email when we add census records, improve the map or correct an entry. Each email links to the change in the atlas.</p>
    <div class="signup">
      <h3>Subscribe with Feedrabbit</h3>
      <p>Sign up or sign in, then confirm your subscription to <b>Peoples of Europe</b>. Feedrabbit checks for updates periodically, so delivery can take a few hours.</p>
      <a class="subscribeAction" id="provider" href="${esc(url.href)}" target="_blank" rel="noopener noreferrer">Continue to Feedrabbit ${icon('external')}</a>
      <small>Feedrabbit manages your email address and unsubscribe settings. The atlas never receives your address.</small>
    </div>
    <div class="row"><button id="openLog" class="link">${icon('log')} View update log</button>${atomLink()}</div>
  </section>`,510);
  $('openLog').onclick=()=>updateLog();
  $('provider').focus({preventScroll:true})
}
function updateLog(id){
  const cards=releases.map(({at,title,note,map},i)=>{
    const dt=new Date(at),key=String(dt.getTime());
    const permalink=new URL('/?update='+key,feedUrl).href;
    const target=map?`<a class="releaseMap" href="#${esc(map)}" data-map="${esc(map)}">Open map ${icon('right')}</a>`:'';
    return `<li class="release${key===id?' linked':''}" data-release="${key}">
       <div class="releaseMeta">${i===0?'<span>Latest</span>':''}<a href="${esc(permalink)}" aria-label="Permanent link to ${esc(title)}"><time datetime="${at}">${releaseDate.format(dt)} · ${releaseTime.format(dt)} UTC</time>${icon('link')}</a></div>
       <h3>${esc(title)}</h3><p>${esc(note)}</p>${target}
    </li>`
  });
  modal('Update log',`<div class="row followRow"><button id="emailLog" class="subscribeAction">${icon('mail')} Get updates by email</button>${atomLink()}</div><ol class="releases">${cards.join('')}</ol>`,640);
  $('emailLog').onclick=subscription;
  for(const a of document.querySelectorAll('.releaseMap'))a.onclick=event=>{
    if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
    $('dialog').close();
    if(ready&&location.hash===a.hash)openFeatured(a.dataset.map)
  };
  const entry=$('dialog').querySelector('.linked');
  if(entry) $('dialog').scrollTop=entry.offsetTop-$('modalHead').offsetHeight-5
}
function openFeatured(hash){
  const k=hash.replace(/-areas$/,'');
  if(Object.hasOwn(featured,k)){
    const interval=featured[k][5];
    if(interval)windowSize=interval;
    requestedStyle=k===hash?'pie':'area';jump(k)
  }
}
function openAtlasLink(){
  const hash=location.hash.slice(1);
  if(hash==='subscribe')return subscription();
  if(hash==='update-log')return updateLog();
  if(!hash){
    const id=new URLSearchParams(location.search).get('update');
    if(id&&releases.some(item=>String(Date.parse(item.at))===id))return updateLog(id)
  }
  if(ready&&hash)openFeatured(hash)
}
// Readers following a notification can open the log before any map data arrive.
$('updates').onclick=()=>updateLog();
$('subscribe').onclick=subscription;
$('dismiss').onclick=()=>$('dialog').close();
window.addEventListener('hashchange',openAtlasLink);
openAtlasLink();
