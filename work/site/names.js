// Labels are independent of the year or question currently on the map.
const groupForLanguage={be:'by',bs:'bn',cs:'cz',cy:'wa',el:'gr',ga:'ie',lld:'lad',rm:'roh',
  rom:'rm',rue:'rt',rup:'ar',sl:'sl',sq:'al',uk:'ua'};
const nameLabels=new Intl.DisplayNames(['en'],{type:'language',fallback:'none'});
const sortingLabel=k=>catalogue.languages[k]||(k&&nameLabels.of(k))||'Source name';
const languageLabel=k=>k?(messages.get(sortingLabel(k))||languageNames.of(k)||sortingLabel(k)):tr('Source name');
function placeInfo(p){
  const k=p[6],info=db.placeNames?.places;
  if(!info||!k)return;
  if(info[k])return info[k];
  // Some Ukrainian areas use the adjectival form of a two-word name.
  // Require a single linked place and an exact gazetteer spelling of the
  // corresponding noun, e.g. Kobyletsko-Polianska and Kobyletska Poliana.
  if(k.startsWith('UUA')){
    const members=families.get(k);
    if(members?.length!==1)return;
    const record=info[members[0][6]];
    const noun=p[0].replace(/o-([A-Za-z]+)ska$/,'a $1a');
    if(!record||noun===p[0])return;
    const [,local,main,extra]=record;
    if([local,...Object.values(main),...extra.map(row=>row[1])].some(n=>norm(n)===norm(noun))){
      return [record[0],'',main,extra,record[4]]
    }
    return
  }
  // A published municipality can have its own census row. Accept the
  // gazetteer of its named seat only when the names themselves agree.
  if(!k.startsWith('TOTU'))return;
  const unit=k.slice(3);
  const seat=families.get(unit)?.find(q=>q!==p&&norm(q[0])===norm(p[0])&&info[q[6]]);
  return seat&&info[seat[6]]
}
function localName(p,info){
  return p.censusName||info?.[1]||p[0]
}
function preferredName(local,info,language){
  if(!info||language==='en'||language===info[0])return local;
  return info[2][language]||info[3].find(([k,,old])=>k===language&&!old)?.[1]||
    info[3].find(([k])=>k===language)?.[1]||local
}
function presentCountry(p){
  if(p.swiss)return 'CH';
  const id=p[6],country=db.census?officialOutlines.get(fixedID(id))?.co:p.country;
  if(country)return country;
  for(const unit of familyOf.get(id)||[]){
    const co=officialOutlines.get(unit)?.co;
    if(co)return co
  }
  // Some gazetteer points have a country-prefixed ID but no outline.
  return /^([A-Z]{2})\d/.exec(id)?.[1]
}
// Only an actual alternate in the requested language can be an exonym.
// The modern country also covers places without a tagged local spelling.
function placeLabel(p,fallback){
  if(p.region!=null)return {text:tr(p[0]),italic:false};
  const info=placeInfo(p),local=localName(p,info);
  const text=preferredName(local,info,nameLanguage);
  if(text===local)return {text:nameLanguage===info?.[0]?local:fallback??local,italic:false};
  const languages=catalogue.mapLanguages[presentCountry(p)];
  return {text,italic:languages?!languages.includes(nameLanguage):!!info[0]}
}
const formatPlace=p=>placeLabel(p).text;
const labelFont=(label,font)=>label.italic?'italic '+font:font;
function nameRanking(p){
  // Use one complete breakdown, never piece together shares from different
  // dates. Prefer nationality/affiliation, falling back to language where
  // it is the only question. Skip entries explicitly excluded from the trend.
  function latest(profile){
    let nationality=null,spoken=null;
    for(const r of profile?.[5]||[]){
      if(profile.areas?.get(r)?.fragment)continue;
      if(r[1]==='N'||r[1]==='X'){
        if(!nationality||r[0]>nationality[0]||r[0]===nationality[0]&&r[1]==='N')nationality=r
      }else if(!spoken||r[0]>spoken[0])spoken=r
    }
    return {nationality,spoken}
  }
  const own=latest(p),seat=byID.get(p[6]);
  // The headword refers to the same named place even when an older
  // local polygon was retired before the latest nationality census.
  const newer=seat&&seat!==p?latest(seat):{};
  const recent=(a,b)=>a&&(!b||a[0]>=b[0])?a:b;
  return recent(own.nationality,newer.nationality)||recent(own.spoken,newer.spoken)
}
function orderedNames(p,language=nameLanguage){
  if(p.region!=null)return {title:formatPlace(p),rows:[],alternatives:[],preview:[]};
  const r=nameRanking(p);
  const info=placeInfo(p),local=localName(p,info);
  const [native,,primary,more,uid]=info||['','',{},[],null];
  const title=preferredName(local,info,language);
  const counts=new Map(r?pairs(r[4]):[]);
  // Same denominator within a return. A combined category gives no
  // evidence for apportioning its count to its component languages.
  const share=k=>counts.get(groupForLanguage[k]||k)||0;
  const rank=k=>language!=='en'&&k===language?0:k===native?1:2;
  const compare=([a],[b])=>rank(a)-rank(b)||share(b)-share(a)||
    sortingLabel(a).localeCompare(sortingLabel(b),'en');
  const main=[[native,local],...Object.entries(primary)];
  if(p[1]&&!info)for(const alt of p[1].split(' · '))main.push(['',alt]);
  const all=[...main,...more];
  if(!all.some(([,n])=>n===title))all.push([language,title]);
  // The title already represents one language. Pick one preferred form
  // per remaining language, retaining other spellings in the source index.
  const titleLanguage=title===local?native:language;
  const rows=all.sort(compare).filter(([lang,text],i,a)=>text&&a.findIndex(
    ([l,n])=>l===lang&&n===text)===i);
  const preferred=new Map();
  for(const [lang,text,old] of rows){
    if(lang&&lang===titleLanguage||text===title)continue;
    const key=lang||text;
    if(!preferred.has(key)||preferred.get(key).old&&!old)
      preferred.set(key,{lang,text,old})
  }
  // Several languages may share a spelling. Print it once, with all
  // corresponding languages available on hover and to screen readers.
  const distinct=new Map();
  for(const {lang,text} of preferred.values()){
    const item=distinct.get(text)||{text,languages:[]};
    item.languages.push(lang);
    distinct.set(text,item)
  }
  const alternatives=[...distinct.values()];
  return {title,alternatives,preview:alternatives.slice(0,3),rows,uid}
}
function nameText({text,languages}){
  const tags=languages.map(languageLabel).join(', ');
  return `<bdi title="${esc(tags)}" lang="${esc(languages[0]||'und')}">${esc(text)}<span class="a11y"> (${esc(tags)})</span></bdi>`
}
let openNamesFor=null;
const nameWidth=new ResizeObserver(([entry])=>{
  const line=entry?.target;
  if(line?.isConnected&&line.clientWidth!==line.measured)line.fit?.()
});
function bindNameLine(place,names){
  nameWidth.disconnect();
  const line=$('placeAliases');
  const id=place?.[6];
  if(id!==openNamesFor)openNamesFor=null;
  if(!line)return;
  const full=names.alternatives.map(nameText),short=names.preview.map(nameText);
  let expanded=openNamesFor!=null;
  line.fit=()=>{
    line.measured=line.clientWidth;
    line.setAttribute('aria-expanded',String(expanded));
    if(expanded)line.innerHTML=full.join(', ');
    else{
      let n=short.length;
      do{
        line.innerHTML=short.slice(0,n).join(', ')+(n<full.length?'<span class="ellipsis"> …</span>':'');
        n--
      }while(n>0&&line.scrollWidth>line.clientWidth)
    }
    const expandable=expanded||!!line.querySelector('.ellipsis')||line.scrollWidth>line.clientWidth;
    line.disabled=!expandable;
    if(expandable)line.title=tr(expanded?'Collapse place names':'Show all place names');
    else{line.removeAttribute('aria-expanded');line.removeAttribute('title')}
  };
  line.onclick=()=>{
    expanded=!expanded;
    openNamesFor=expanded?id:null;
    line.fit();
    if(expanded)line.scrollIntoView({block:'nearest',inline:'nearest'})
    else document.querySelector('#detail h2').scrollIntoView({block:'nearest'})
  };
  line.fit();
  nameWidth.observe(line)
}
function nameIndex({rows,uid}){
  if(rows.length<2)return '';
  const link=uid?anchor('https://www.geonames.org/'+uid+'/','GeoNames '+icon('external')):'';
  const forms=rows.map(([lang,text,old])=>`<bdi title="${esc(languageLabel(lang))}" lang="${esc(lang||'und')}">${esc(text)}</bdi>${old?' <small>historic</small>':''}`);
  return `<section class="names"><div class="rule"></div><div class="row"><h3>Recorded spellings</h3>${link}</div>
    <p>${forms.join(', ')}</p></section>`
}
function syncNameControl(select=$('nameLanguage')){
  select.replaceChildren();
  for(const [code,name] of Object.entries(catalogue.languages)){
    const option=new Option(code==='en'?'English':nameLanguage==='en'?name:languageLabel(code),code);
    select.add(option)
  }
  select.value=nameLanguage;
  select.parentElement.querySelector('span').textContent=nameLanguage.toUpperCase();
  select.parentElement.title=tr('Language')+' · '+select.selectedOptions[0].text
}
function initNames(){
  const data=db.placeNames;
  $('namePicker').hidden=false;
  syncNameControl();
  if(!data)return;
  // Context cities have no census ID. Use the same name and 3 km check
  // as the gazetteer, and require a unique GeoNames ID before using it.
  const cities=new Map();
  for(const city of db.cities){
    delete city.labelPlace;
    addCandidate(cities,city.idx[0],city)
  }
  for(const [k,[,local,main,extra,uid]] of Object.entries(data.places)){
    let p=byID.get(k);
    if(data.candidates){
      const [name,x,y,country]=data.candidates[k];
      p=Object.assign([name,'','',x,y,[],k],{country,idx:[norm(name)]})
    }
    if(!p)continue;
    if(uid)for(const city of cities.get(p.idx[0])||[]){
      if(Math.hypot((city[1]-p[3])*Math.cos(p[4]*Math.PI/180),city[2]-p[4])*111.2>catalogue.nameMatchKm)continue;
      if(city.labelPlace===undefined)city.labelPlace=p;
      else if(city.labelPlace&&placeInfo(city.labelPlace)[4]!==uid)city.labelPlace=null
    }
    for(const text of [local,...Object.values(main),...extra.map(a=>a[1])]){
      const v=norm(text);
      if(v&&!p.idx.includes(v))p.idx.push(v)
    }
  }
}
let languageRequest=0;
async function setNameLanguage(code){
  if(!Object.hasOwn(catalogue.languages,code))return;
  const request=++languageRequest;
  if(code!=='en'&&!catalogue.strings[code]){
    try{await loadLanguage(code)}
    catch(error){
      if(request===languageRequest){
        syncNameControl();
        if($('guideLanguage'))syncNameControl($('guideLanguage'));
        console.warn('Could not load '+code+'. Choose the language again to retry.',error)
      }
      return
    }
  }
  if(request!==languageRequest)return;
  useLanguage(code);
  if($('guideLanguage'))syncNameControl($('guideLanguage'));
  try{localStorage.setItem(namePreference,code)}catch{}
  syncNameControl();
  if(!ready)return;
  $('hint').hidden=true;
  styleControls();borderKey();timeUI();legend();detail();requestMap(true);
  if(!$('results').hidden)suggest()
}
