// English messages are keys. Keep source labels, record identities and CSV
// fields independent of the text displayed in the atlas.
const catalogue=/*LANGUAGES*/null;
const namePreference='peoples.nameLanguage';
let nameLanguage='en',languageNames,numberFormat,percentFormat,precisePercentFormat;
let messages=new Map(),phrases;
const originalText=new WeakMap();

const regionCodes={
  Albania:'AL',Austria:'AT',Belarus:'BY','Bosnia and Herzegovina':'BA',Bulgaria:'BG',Croatia:'HR',
  Czechia:'CZ',Estonia:'EE',Europe:'150',Finland:'FI',France:'FR',Germany:'DE',Greece:'GR',Hungary:'HU',
  Ireland:'IE',Italy:'IT',Kosovo:'XK',Latvia:'LV',Lithuania:'LT',Moldova:'MD',Montenegro:'ME',
  'North Macedonia':'MK',Poland:'PL',Romania:'RO',Russia:'RU',Serbia:'RS',Slovakia:'SK',
  Slovenia:'SI',Switzerland:'CH',Ukraine:'UA'
};
const groupLanguages={
  Albanian:'sq',Arabic:'ar',Armenian:'hy',Aromanian:'rup',Azerbaijani:'az',Basque:'eu',Belarusian:'be',
  Bosnian:'bs',Bulgarian:'bg',Chinese:'zh',Croatian:'hr',Czech:'cs',Danish:'da',Dutch:'nl',English:'en',
  Estonian:'et',Finnish:'fi',French:'fr',Georgian:'ka',German:'de',Greek:'el',Hebrew:'he',Hungarian:'hu',
  Irish:'ga',Italian:'it',Japanese:'ja',Korean:'ko',Latvian:'lv',Lithuanian:'lt',Macedonian:'mk',
  Mongolian:'mn',Norwegian:'no',Persian:'fa',Polish:'pl',Portuguese:'pt',Romanian:'ro',Romani:'rom',
  Romansh:'rm',Russian:'ru',Serbian:'sr',Slovak:'sk',Slovene:'sl',Slovenian:'sl',Spanish:'es',
  Swedish:'sv',Tatar:'tt',Turkish:'tr',Ukrainian:'uk',Vietnamese:'vi',Welsh:'cy',Yiddish:'yi'
};
function tr(english){
  return messages.get(english)||english
}
function groupLabel(k,m){
  const name=label(k,m);
  if(nameLanguage==='en')return name;
  if(/^fi_[a-z]{2}$/.test(k))return languageNames.of(k.slice(3))||name;
  const translated=tr(name);
  return translated.charAt(0).toLocaleUpperCase(nameLanguage)+translated.slice(1)
}
function formatShare(value,precision=1){
  if(nameLanguage==='en')return value.toFixed(precision)+'%';
  return (precision===2?precisePercentFormat:percentFormat).format(value)+'%'
}

// A text node can contain multiple messages joined by a middle dot, a
// number, or an inline link. Prefer complete messages over shorter labels.
function uiText(value){
  if(nameLanguage==='en'||!value||!/[A-Za-z]/.test(value))return value;
  const source=value.trim();
  if(messages.has(source))return value.replace(source,()=>messages.get(source));
  if(source.includes(' · '))return value.split(' · ').map(uiText).join(' · ');
  if(source.length>240){
    const sentences=value.split(/(?<=[.!?]) (?=[A-Z])/);
    if(sentences.length>1)return sentences.map(uiText).join(' ')
  }
  // Don't mix translated fragments into an untranslated source paragraph.
  const rest=source.replace(phrases,'');
  if(rest===source||rest.match(/\p{L}{2,}/gu)?.length>3)return value;
  return value.replace(phrases,key=>messages.get(key))
}

// Translate text and accessible labels in place, retaining event handlers,
// original whitespace, dates, source links and option values. Keep the
// English original for controls that survive multiple language switches.
function localize(root,restore=false){
  if(!root||nameLanguage==='en'&&!restore)return;
  function apply(node){
    const value=node.nodeValue;
    const prior=originalText.get(node);
    const english=prior?.display===value?prior.english:value;
    const display=uiText(english);
    if(value!==display)node.nodeValue=display;
    if(display!==english)originalText.set(node,{english,display});
    else originalText.delete(node)
  }
  function visit(element){
    if(['SCRIPT','STYLE','SVG','BDI','CANVAS','PRE','CODE'].includes(element.tagName.toUpperCase())||
       element.getAttribute('translate')==='no')return;
    for(const attr of element.attributes){
      if(['aria-label','placeholder','title','label'].includes(attr.name)||
         element.name==='description'&&attr.name==='content')apply(attr)
    }
    if(element.id==='nameLanguage'||element.id==='guideLanguage')return;
    for(const child of element.childNodes){
      if(child.nodeType===Node.TEXT_NODE)apply(child);
      else if(child.nodeType===Node.ELEMENT_NODE)visit(child)
    }
  }
  visit(root)
}
function useLanguage(code){
  nameLanguage=code;
  const locale=code==='en'?'en-US':code;
  document.documentElement.lang=code;
  document.documentElement.dir=code==='yi'?'rtl':'ltr';
  numberFormat=new Intl.NumberFormat(locale);
  const decimal=digits=>new Intl.NumberFormat(locale,{minimumFractionDigits:digits,maximumFractionDigits:digits});
  percentFormat=decimal(1);precisePercentFormat=decimal(2);
  languageNames=new Intl.DisplayNames([locale,'en'],{type:'language',fallback:'none'});
  messages=new Map();
  if(code!=='en'){
    messages=new Map(Object.entries(catalogue.strings[code]));
    // Keep existing translations of view names and sentences using them.
    for(const [text,translation] of messages){
      const title=text.replaceAll('Pie charts','Pie Charts').replaceAll('Regional history','Regional History');
      if(title!==text&&!messages.has(title))messages.set(title,translation)
    }
    const countries=new Intl.DisplayNames([locale,'en'],{type:'region',fallback:'none'});
    for(const [name,id] of Object.entries(regionCodes)){
      if(!messages.has(name)&&countries.of(id))messages.set(name,countries.of(id))
    }
    for(const [name,id] of Object.entries(groupLanguages)){
      if(!messages.has(name)&&languageNames.of(id))messages.set(name,languageNames.of(id))
    }
    if(!messages.has('Ruthenian / Ukrainian'))messages.set('Ruthenian / Ukrainian',tr('Ruthenian')+' / '+tr('Ukrainian'));
    const quoted=[...messages.keys()].filter(key=>key.length<240&&!key.startsWith('%')).sort((a,b)=>b.length-a.length)
      .map(key=>key.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
    phrases=new RegExp('(?<![\\p{L}\\p{M}])(?:'+quoted.join('|')+')(?![\\p{L}\\p{M}])','gu')
  }
  localize(document.head,true);
  localize(document.body,true)
}
function savedLanguage(){
  try{
    const code=localStorage.getItem(namePreference);
    if(Object.hasOwn(catalogue.languages,code))return code
  }catch{}
  return 'en'
}
const languageJobs=new Map();
async function loadLanguage(code){
  if(code==='en'||catalogue.strings[code])return;
  if(!languageJobs.has(code)){
    const job=fetch('/assets/languages/'+catalogue.files[code]+'.bin').then(async response=>{
      if(!response.ok)throw Error('Language unavailable');
      const body=response.body.pipeThrough(new DecompressionStream('gzip'));
      const strings=await new Response(body).json();
      if(!strings.Tiles)throw Error('Incomplete translation');
      catalogue.strings[code]=strings
    }).finally(()=>languageJobs.delete(code));
    languageJobs.set(code,job)
  }
  await languageJobs.get(code)
}
useLanguage('en');
