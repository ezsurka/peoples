'use strict';
const $=id=>document.getElementById(id);
const art={
 help:'<circle cx="12" cy="12" r="9.5"/><path d="M9 9a3 3 0 1 1 4.5 2.6C12.4 12.2 12 12.7 12 14m0 3h.01"/>',
 regions:'<path d="m3 5 7-2 6 3 5-1v13l-6 3-6-3-6 1zM10 3l2 7-3 8m3-8 9 3"/>',
 languages:'<path d="M3 5h12M9 3v2m3 0c-.5 5-4 9-9 12m2-9c1.7 3.2 4.2 5.3 7 6.7M12 21l4.8-12L22 21m-8.3-4h6.6"/>',
 contact:'<path d="M20 17h-9l-6 4v-4H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2zM7 9h10m-10 4h7"/>',
 mail:'<rect x="2.5" y="4.5" width="19" height="15" rx="2.5"/><path d="m3.3 6 8.7 6.5L20.7 6"/>',
 log:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h4"/>',
 feed:'<circle cx="5" cy="19" r="1.5" fill="currentColor"/><path d="M4 10a10 10 0 0 1 10 10M4 4a16 16 0 0 1 16 16"/>',
 link:'<path d="M10 13a4 4 0 0 0 6 0l4-4a4.2 4.2 0 0 0-6-6l-2 2M14 11a4 4 0 0 0-6 0l-4 4a4.2 4.2 0 0 0 6 6l2-2"/>',
 search:'<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
 close:'<path d="m6 6 12 12M6 18 18 6"/>',history:'<path d="M3 4v5h5M3 9a9.3 9.3 0 1 1 .8 8M12 7v5l3.5 2"/>',
 book:'<path d="M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1V20"/>',
 download:'<path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5"/>',external:'<path d="M9 5H4v15h15v-5M10 14 21 3m-9 0h9v9"/>',
 focus:'<circle cx="12" cy="12" r="7.5"/><path d="M12 2v5m0 10v5M2 12h5m10 0h5"/><circle cx="12" cy="12" r="1"/>',
 layers:'<path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
 legend:'<path d="M8 5h13M8 12h13M8 19h13M3 5h.2M3 12h.2M3 19h.2"/>',
 play:'<path d="M6 3.5 20 12 6 20.5Z"/>',pause:'<path d="M6 4h4v16H6zM15 4h4v16h-4z"/>',
 plus:'<path d="M4 12h16M12 4v16"/>',minus:'<path d="M4 12h16"/>',arrow:'<path d="m6 9 6 6 6-6"/>',
 left:'<path d="m14 5-7 7 7 7"/>',right:'<path d="m10 5 7 7-7 7"/>',up:'<path d="m6 15 6-6 6 6"/>',
 fit:'<path d="M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6"/><circle cx="12" cy="12" r="3"/>',
 expand:'<path d="M14 4h6v6m0-6-7 7m-3 9H4v-6m0 6 7-7"/>',
 pie:'<path d="M10 3a9 9 0 1 0 11 11H10ZM14 2v8h8a9 9 0 0 0-8-8Z"/>',
 area:'<path d="m3 5 6-2 6 3 6-2v15l-6 2-6-3-6 2zM9 3v15m6-12v15"/>',
 grid:'<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/>',
 pin:'<path d="M19.5 10c0 5-7.5 12-7.5 12S4.5 15 4.5 10a7.5 7.5 0 1 1 15 0Z"/><circle cx="12" cy="10" r="2.6"/>',
 table:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M3 15h18M11 4v16"/>',
 picture:'<rect x="3" y="3" width="18" height="18" rx="2"/><path d="m4 18 6-6 3 3 3-4 5 6"/><circle cx="8" cy="8" r="1.5"/>'};
function svg(k){return `<svg viewBox="0 0 24 24" aria-hidden="true">${art[k]}</svg>`}
function icon(k){return `<i data-i="${k}">${svg(k)}</i>`}
document.querySelectorAll('i[data-i]').forEach(e=>e.innerHTML=svg(e.dataset.i));
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=x=>numberFormat.format(x), pct=(n,total)=>n&&n/total<0.0005?'<'+formatShare(.1):formatShare(100*n/total);
const clamp=(v,l,h)=>Math.max(l,Math.min(v,h));
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ł/g,'l').replace(/đ/g,'d').replace(/ß/g,'ss').replace(/[^\p{L}\p{N}]/gu,'');
const measure={L:'Mother tongue',U:'Language of daily use',N:'Ethnicity / nationality',X:'Ethnic affiliations'};
const multiple=(m,s)=>m==='X'||db.ext[s]?.[4]==='manylang';
const declaration=s=>db.ext[s]?.[4]==='shares';
const sharesOnly=s=>declaration(s)||db.ext[s]?.[4]==='rounded';
// Varga explicitly footnotes a few 1920 returns with two different totals.
const groupTotal=r=>r[0]===1920&&r[2].startsWith('v')?responseTotal(r[4]):r[3];
const surveySource=s=>s?.startsWith('SV');
const censusRate=s=>s?.startsWith('CR')&&db.ext[s]?.[4]==='census-rate';
const reportedPercent=s=>surveySource(s)||censusRate(s);
const surveySample=r=>censusRate(r[2])?db.ext[r[2]][2]:r[3]==null?'Sample size unreported':fmt(r[3])+' '+r[8];
const shareBase=r=>reportedPercent(r[2])?100:sharesOnly(r[2])?10000:groupTotal(r);
function reportedTotals(r){
  const n=groupTotal(r);
  return n===r[3]?'':'Varga’s group counts sum to '+fmt(n)+'. Percentages use that sum. The population total is '+fmt(r[3])+'.'
}
// The area of a symbol and the height of a count bar use residents.
// Their colored parts divide the published responses or reported shares.
function responseTotal(values){
  let n=0;
  for(let i=1;i<values.length;i+=2)n+=values[i];
  return n
}
const groupPct=(v,n,s)=>reportedPercent(s)?fmt(v)+'%':sharesOnly(s)?formatShare(v/100,declaration(s)?2:1):pct(v,n);
const rankingWeight=(v,r)=>sharesOnly(r[2])?v/10000*r[3]:v;
const czechDistrict=s=>db?.ext?.[s]?.[4]==='czechDistrict';
const stateReturn=s=>db?.ext?.[s]?.[4]==='austrianState';
const question=r=>stateReturn(r[2])?db.ext[r[2]][6]:db.additions?.[r[2]]?.question??(r[2].startsWith('RG')||r[2].startsWith('CT')||reportedPercent(r[2])?r[6]:r[2].startsWith('wGB')?'Ethnic group':r[2].startsWith('wIE')?'Ethnic or cultural background':r[2].startsWith('tn2')?'Language group membership':r[2]==='dp1921'?'Reported nationality':r[2]==='wFI11rm'?'Registered language':r[2].startsWith('wGR')&&r[0]!==1951?'Reported language':r[2].startsWith('wCH')&&r[0]>=1990?'Main language':declaration(r[2])?'Language group declaration':r[2]==='wLV2011L'?'Language mostly spoken at home':r[2]==='wAL2023U'?'Language usually spoken at home':r[2]==='wPL21L'?'Language used at home':r[2].startsWith('+GR')?'Reported language':measure[r[1]]);
function cautions(p,r){
  if(historicTiles&&selectedTile&&db.common?.unmatched?.[selectedTile.comparisonID]&&nameLanguage==='en')
    return 'This district has no verified match on the later grid. Its return is shown separately.';
  if(db.additions?.[r[2]])return tableNote(r[2]);
  const [t,,s]=r,cn=s.replace(/^\+/,'').slice(0,2);
  if(stateReturn(s)||czechDistrict(s)||turkishProvince(s)||sovietRegion(s)||['wBG1956N','wTR1927L','wMD1930N'].includes(s))return db.ext[s][5];
  if(s==='+BG1956N')return 'Pie charts show 44 towns. Switch to Tiles or Historic Tiles for all 13 districts, including the rural population.';
  if(s==='wPMR04')return 'The 2004 Transnistrian census follows its own reporting districts and city councils. The modern outlines approximate their extent.';
  if(s==='wAT018'&&['AT01803','AT01804'].includes(p[6]))return 'Dornbirn and Feldkirch share the earlier Feldkirch district outline.';
  if(s.startsWith('wGB'))return t===2001?'White British is the 2001 response. Travellers, Arab and Roma had no separate category in this table.':
    'White British combines the English, Welsh, Scottish, Northern Irish or British response.'+(t===2021?' Roma has a separate category in 2021.':'');
  if(s.startsWith('wIE'))return 'Counts usual residents present in Ireland. These are broad census categories.';
  if(db.chapter==='districts')return '1921 records nationality. 1931 records mother tongue. The questions differ.';
  if(db.chapter==='trentino')return t===2021?
    'The 2021 questionnaire was voluntary. Remaining residents include people who did not respond.':
    'The table reports declarations for one local language group. Other identities are unspecified.';
  if(s==='hr00'||(t===1900&&historicTiles&&selectedTile?.parts?.some(a=>a.r[2]==='hr00'))){
    const grouped='Croatia-Slavonia reported Serbian and Croatian together in 1900. ';
    if(['C00H6805007','C00H6806008','C00H7207005'].includes(r[8]))return grouped+'The individual limits changed. Remaining returns in this part of the county share the corresponding unassigned 1910 communes as an approximate outline.';
    return grouped+(historicTiles?'The comparison assigns each whole return using the 1910 communes.':'The 1910 outlines approximate the area counted.')
  }
  if(t===1910&&p[6]==='M3705003'&&historicTiles&&selectedTile?.comparisonID==='RO56_M3705003'&&selectedTile.units===8)return 'Eight whole village tiles. Varga’s later commune total also includes 298 people in Tiszaradványpuszta, then part of the Geszt tile.';
  if(p[6]==='M3709006'&&[1920,1930,1941].includes(t))return 'The published counts fluctuate sharply. Ioșia became part of Oradea between the wars. The same village names can cover different territory.';
  if(t===1920&&reportedTotals(r))return reportedTotals(r);
  if(s==='wRO1956N')return 'Includes Hășdat and Peștișu Mare. The 1956 mother tongue return covers the town only.';
  if(s==='RC1956'&&widerNote(p,r))return widerNote(p,r);
  if(historicTiles&&t<1970&&['USK21_bratislava','USK21_kosice'].includes(selectedTile?.outline.fixedID))return 'The present city covers several former settlements. Only places with a return for this date and question contribute.';
  if(s==='h41')return 'Provisional city return. The 1910 outline approximates the city limits in 1941.';
  if(s.startsWith('ksh')&&t===1970)return 'KSH’s 1970 regional figures conflict. Other includes Croatian and Serbian speakers. See Notes for the checks.';
  if(s.startsWith('ksh')&&s!=='ksh01')return 'County total. Individual villages can have different proportions.';
  if(s.startsWith('wGR'))return t===1920?'Published regional subset. Language categories differ by prefecture.':'Prefecture totals grouped on a 2010 reference map. Local boundaries have changed.';
  if(s.startsWith('wAL2011'))return 'Published county total. Participation varied in 2011. The language question asked for mother tongue in 2011 and language usually spoken at home in 2023.';
  if(s.startsWith('wAL2023'))return 'County total. The census gives no local breakdown here. The language question changed from mother tongue to language usually spoken at home.';
  if(s==='wBG2011N')return 'The municipal total covers every settlement. The 2011 village map can omit places without a confirmed location.';
  if(s==='+BG2011N'&&p[6].startsWith('BGE'))return 'Location from the Bulgarian settlement register. Several villages can share a 2011 outline.';
  if(t===2011&&s.startsWith('wHR'))return 'Municipal total. Pie Charts show the available settlements separately.';
  if(s==='wFI11rm')return 'The municipal division of January 2026 applies throughout. Unpublished language counts stay in the balance.';
  if(s==='wXK2024N'||s==='wXK2024L')return 'Only enumerated residents are included. The separate estimate for missed residents in northern Kosovo is excluded.';
  if(s==='wXK2011N'||s==='wXK2011L')return 'Participation in the north was incomplete. No municipal total is inferred for missing areas.';
  if(s.startsWith('wME2023')&&p[0]==='Podgorica')return 'This 2017 footprint includes the 2023 returns for Tuzi and Zeta.';
  if(s.startsWith('wMD2014')&&r[6]?.includes('recenzată'))return 'Chișinău was undercounted in 2014. This figure includes only residents enumerated that year.';
  if(s==='wLT2021')return 'Sample survey estimates. Counts include confidentiality adjustments.';
  if(s==='wEE2021S')return 'Counts can reflect adjustments to protect confidentiality.';
  if(cn==='MK'&&(t===1948||t===1953))return 'The census counted larger local committees or communes. Their seats locate them on a later municipal map. Coverage can differ.';
  if(cn==='MK'&&t===1991)return 'The 1991 boycott left many Albanian residents uncounted. Compare the 1994 return where available.';
  if(cn==='MK'&&t===1994&&/Debar/i.test(r[6]||''))return 'Participation in the 1994 count was incomplete in Debar.';
  if(cn==='XK'&&t===2024)return 'The 2024 census only partly covered northern Kosovo. These counts exclude estimates for residents missed.';
  if(cn==='XK'&&t===2011)return 'Participation was uneven in 2011. Several northern municipalities were outside the enumeration.';
  if(cn==='AL'&&t===2011)return 'The source reports a boycott among Greek residents in 2011. Some communities may be undercounted.';
  if(cn==='RS'&&[1991,2011].includes(t)){
    const meta=norm([p[0],p[2],r[6],...p[5].filter(x=>x[0]===t).map(x=>x[6])].join(' '));
    if(/presevo|bujanovac|medveda/.test(meta)||p[3]>21.5&&p[3]<22.05&&p[4]>42.14&&p[4]<42.57)
     return 'Census participation was incomplete in parts of southern Serbia. A low count may reflect a boycott.';
  }
  return ''
}
const isDistrict=r=>r[2]==='at'||['court','atdistrict'].includes(db.ext[r[2]]?.[4]);
const labels={afr:'African',mhj:'Modern Hebrew / Jewish',k70:'Other incl. Croatian and Serbian',bss:'Bunjevci, Šokci & related groups',wr:'English, French, German & Russian',ts:'Tsakonian',sv:'Swedish',pt:'Portuguese',jp:'Japanese',jes:'Spanish / Judeo-Spanish',nl:'Dutch',cant:'Unable to determine',foreign:'Foreigners',unlang:'No language count',roar:'Romanian & Aromanian',um:'Undeclared Muslims',yud:'Yugoslav, undeclared',osl:'Other Slavic',onsl:'Other non-Slavic',eg:'Balkan Egyptian',sme:'Serbian–Montenegrin',mes:'Montenegrin–Serbian',mum:'Muslim–Montenegrin',mem:'Montenegrin–Muslim',mub:'Muslim–Bosniak',bum:'Bosniak–Muslim',onat:'Other nationalities',refuse:'Declined to answer',scr:'Serbo-Croatian',hrs:'Croato-Serbian',rlang:'Regional languages',native:'Reported as “mother tongue”',mefour:'Montenegrin / Serbian / Bosnian / Croatian',bok:'Boka dialect',olang:'Other languages',admin:'Administrative records',ash:'Ashkali',noans:'No response',heb:'Hebrew',combo:'Other / combined languages',rua:'Ruthenian / Ukrainian',cms:'Czech, Moravian & Silesian',stateless:'Stateless',cslo:'Czechoslovak',south:'Other South Slavic',southall:'South Slavic',hu:'Hungarian',ro:'Romanian',de:'German',sk:'Slovak',rt:'Ruthenian / Rusyn',hr:'Croatian',sr:'Serbian',bg:'Bulgarian',bu:'Bunjevac',rm:'Roma',cm:'Czech–Moravian',il:'Illyrian–Dalmatian',kr:'Krashovan',pl:'Polish',it:'Italian',so:'Šokac',sl:'Slovene',ot:'Other',of:'Other foreign',ns:'Unable to speak',csm:'Czech, Moravian & Slovak',sc:'Serbian & Croatian',itl:'Italian & Ladin',jw:'Jewish',ua:'Ukrainian',yi:'Yiddish',se:'Székely',sx:'Saxon',am:'Armenian',ar:'Aromanian',mr:'Macedo-Romanian',sw:'Swabian',rl:'Russian-Lipovan',tr:'Turkish',ta:'Tatar',gr:'Greek',cz:'Czech',cs:'Csángó',cn:'Chinese',ud:'Undeclared',na:'Unknown / unavailable',mk:'Macedonian',al:'Albanian',mo:'Moravian',si:'Silesian',ou:'Other / unknown',ru:'Russian',vi:'Vietnamese',fr:'French',en:'English',at:'Austrian',ko:'Korean',ie:'Irish',ir:'Iranian',ca:'Canadian',ab:'Arabic',es:'Spanish',yh:'Yiddish or Hebrew',ss:'Slovak sign language',du:'Other / dual',mn:'Mongolian',by:'Belarusian',md:'Moldovan',bs:'Bosniak',me:'Montenegrin',vl:'Vlach',ra:'Regional affiliation',fa:'Religious affiliation',nc:'Unclassified',mu:'Muslim',go:'Gorani',yu:'Yugoslav',bn:'Bosnian',bh:'Bosnian-Herzegovinian',or:'Orthodox',su:'Undetailed balance',rest:'Remaining population',skcz:'Slovak & Czech',ssr:'Serb, Croat & Slovene'};
Object.assign(labels,{iespeak:'Can speak Irish',ieno:'Cannot speak Irish',ieblank:'No Irish reported'});
Object.assign(labels,{jwsep:'Sephardic',jwash:'Ashkenazi',bewmin:'Children of Walloon miners'});
Object.assign(labels,{depupils:'German-speaking pupils',restpupils:'Remaining pupils'});
const colors={iespeak:'#31835e',ieno:'#657d9c',ieblank:'#969d9a',
 jwsep:'#157b78',jwash:'#d9963a',bewmin:'#147c8e',
 gbwb:'#d7a752',gbwi:'#408a6c',gbgt:'#ce713d',gbwo:'#5987bb',gbwc:'#b981a0',gbwa:'#7d73ac',gbws:'#847f49',gbmo:'#cc8e84',
 gbin:'#c6494b',gbpk:'#238987',gbbd:'#904799',gbas:'#ca8769',gbca:'#447c9c',gbaf:'#334d79',gbbo:'#66804a',gbar:'#995635',
 iewt:'#cc7438',ieas:'#b04a7a',iebl:'#394e82',ieot:'#977a55',ieu:'#a0aba8',local21:'#497a72',rl31:'#669688',heb:'#994cad',cimb:'#2a8b7b',moch:'#ca7830',fi:'#287bad',sv:'#efb840',sami:'#c15454',fiBalance:'#a1aaa5',slav51:'#9670ad',pomak:'#608cad',jwlang:'#5d408c',k70:'#a8aba5',bss:'#589993',et:'#45837b',lv:'#b65c39',lt:'#7e9f3c',lad:'#9b5793',nonet:'#b3a5bd',nonlt:'#a28da9',md:'#c9803a',gag:'#747bb8',foreign:'#aeb2aa',unlang:'#b7bcb8',al:'#c62828',mk:'#bf8435',mu:'#8365ad',me:'#a04963',yu:'#637897',scr:'#aa8062',admin:'#c5c7c3',refuse:'#b4b6b5',noans:'#babfbc',eg:'#a1763e',ash:'#cb846b',rua:'#7565ad',cms:'#458c9b',cslo:'#348e95',south:'#aa9b65',southall:'#7e9761',stateless:'#b3aead',hu:'#db5734',ro:'#edbf38',de:'#3479ad',sk:'#2b9d91',rt:'#7962aa',hr:'#d5809d',sr:'#4c9560',bg:'#9d8c49',rm:'#a16a38',pl:'#a53964',it:'#86ad51',sl:'#9b7234',ot:'#a6aaa2',of:'#727e82',ns:'#b6b9b1',csm:'#68a5ba',sc:'#ac776e',itl:'#85aa53',jw:'#59387b',ua:'#6959a1',yi:'#775196',se:'#df7c47',sx:'#3f95b7',cz:'#66aaba',cm:'#588993',ud:'#b0b4ab',na:'#bcbdb8',ou:'#868d89',du:'#8c928e',ru:'#9e627a',bs:'#9284bd',su:'#939f9e',rest:'#b5b7b0',fr:'#bb5264',roh:'#da993c',nonch:'#959497',en:'#c47960',es:'#e5b55c',tr:'#d9786f',gr:'#408d98',mo:'#4f9b72',by:'#a59157',ar:'#daa74d'};
// Match swatches across sources without changing the groups stored in a return.
Object.assign(colors,{
  vl:'#d7a829',md:'#e0a167',ar:'#c77940',mr:'#96512d',roar:'#c19e55',extra129:'#d4a84b',
  sx:'#69a9ca',sw:'#244e78',rl:'#763d5a',nl:'hsl(58 40% 49%)',fl:'hsl(350 40% 49%)',
  jwlang:'#7055a7',extra138:'#8a6bb8',extra69:'#37598f',
  kz:'#af4b64',fi_ky:'#4baf64',extra425:'#af4b75'
});
Object.assign(colors,{
  itDialect:'#cb7936',itMixed:'#3285a1',
  depupils:colors.de,restpupils:colors.rest,extra21:colors.ar,extra39:colors.jwlang,
  extra65:colors.rt,fi_kk:colors.kz,extra192:colors.kz,extra415:colors.extra425
});
const countrySwatches=new Map(Object.entries({
  'Italian with everyone':'it','Only or mostly Italian':'it',
  'Dialect with everyone':'itDialect','Only or mostly dialect':'itDialect',
  'Depends on the relative':'itMixed','Both Italian and dialect':'itMixed','Another language':'ot',
  'Romanian and Aromanian':'roar','Moldovan and Romanian':'extra129','"Macedo-Romanians"':'mr',
  'Dutch only':'nl',Flemish:'fl','Flemish only':'nl','German only':'de',Saxons:'sx',Swabians:'sw',
  'Russians-Lipovans':'rl',Rusyns:'rt','Ruthenian or Ukrainian':'rua',
  '"Jewish"':'jwlang','Jewish language (source category)':'extra138',
  '(Judeo-)Spanish':'extra69','Judeo-Spanish':'extra69',Hebrew:'heb',
  Ladin:'lad','Sámi':'sami',Romansh:'roh',Czechoslovak:'cslo','Slovene alone':'sl',
  Kazakh:'kz','Kazakh (1926)':'kz','Kirghiz-Kaisak':'kz',Kyrgyz:'fi_ky','Kara-Kirghiz':'fi_ky'
}));
const flemishGroup='ct466c656d697368';
const flemishMeasures=new Set();
const languageMeasure=m=>m==='L'||m==='U';
function color(k,m){
  if(k===noMajority)return '#959b9c';
  // This group ID is shared by Flemish language and ethnicity returns.
  if(k===flemishGroup&&languageMeasure(m))return colors.nl;
  if(!colors[k]){
    const alias=k.startsWith('ct')&&countrySwatches.get(labels[k]);
    if(alias)colors[k]=colors[alias];
    else{
      let t=0;
      for(const ch of k)t=(t*29+ch.charCodeAt(0))%360;
      colors[k]=`hsl(${t} 40% 49%)`
    }
  }
  return colors[k]
}
function legendSwatches(k){
  return k===flemishGroup&&flemishMeasures.size?[...flemishMeasures].map(m=>color(k,m)):[color(k)]
}
function label(k,m=''){
  if(k===noMajority)return 'No Majority';
  return k==='mu'&&m==='N'?'Muslim (nationality)':m==='L'&&k==='rm'?'Romani':m==='L'&&k==='ir'?'Persian':m==='L'&&k==='rt'?'Ruthenian':(labels[k]||k).replace(/["“”„«»]/g,'')
}
const swatch=ink=>`<span class="dot" style="--color:${ink}"></span>`;
const dot=(k,m)=>swatch(color(k,m));
function legendDot(k){
  const [ink,other]=legendSwatches(k);
  return swatch(other?`linear-gradient(90deg,${ink} 50%,${other} 50%)`:ink)
}
const pairs=v=>{let a=[];for(let i=0;i<v.length;i+=2)a.push([v[i],v[i+1]]);return a};
const noteBySrc=s=>s.startsWith('ksh')?(s==='ksh01'?'Capital city':'County'):db.ext[s]?.[2]||(s.startsWith('tksk')?'Locality / municipality':s==='bg'||s==='h41'?'City':s==='bk'?'Municipality':s==='at'?'District':s==='hr'||s==='hr00'?'Political commune':s==='RO2021'||s.startsWith('RC')?'Municipality / commune':/^(SK|CZ|HU)/.test(s)?'Municipality':'Settlement');
const continents={RO:'Romania',SK:'Slovakia',HU:'Hungary',HR:'Croatia',RS:'Serbia',BA:'Bosnia and Herzegovina',CZ:'Czechia',RC:'Romania'};
const county={ab:'Alba',ar:'Arad',bh:'Bihor',bn:'Bistrița-Năsăud',bv:'Brașov',cs:'Caraș-Severin',cj:'Cluj',cv:'Covasna',hr:'Harghita',hd:'Hunedoara',mm:'Maramureș',ms:'Mureș',sm:'Satu Mare',sj:'Sălaj',sb:'Sibiu',tm:'Timiș'};
const gist='https://www.gistory.hu/g/en/gistory/otka',kia='https://www.kia.hu/kiakonyvtar/konyvtar/erdely/',original='https://hungarian-geography.hu/konyvtar/kiadv/etnika/',csurl='https://icr.ethz.ch/data/cshapes/';
const tk='https://kisebbsegkutato.tk.elte.hu/';
const studies={
 sk:['Slovakia','Gyurgyík & Sebők','szlovakia-etnikai-felekezeti-adatai-1870-2021','uploads/files/olvasoszoba/szketnikaidb/2_Nepszamlalasok.pdf'],
 uk:['Transcarpathia','László Sebők','sebok-laszlo-karpatalja-statisztikaja-1870-2001','uploads/files/olvasoszoba/sebok_karpatalja/Ismertetok%2C_magyarazatok%2C_forrasok(1).pdf'],
 va:['Vojvodina','László Sebők','sebok-laszlo-vajdasag-1870-2011','uploads/files/Ismertetok%2C_magyarazatok%2C_forrasok(1).pdf'],
 si:['Prekmurje','László Sebők','muravidek-szlovenia-etnikai-es-felekezeti-statisztikaja','uploads/files/Ismertetok%2C_magyarazatok%2C_forrasok(3).pdf']
};
const study=s=>studies[s.slice(2,4)];
const kalmar='https://real-j.mtak.hu/12916/1/EPA02120_TBM_30.pdf',kocsis='https://hungarian-geography.hu/konyvtar/kiadv/FE1994/FE19943-4_299-324.pdf';
const census1900='https://www.kshkonyvtar.hu/file-download/L2hvbWUvc2lsaW5mby9hcHBsaWNhdGlvbi93b3JrZGlyL2NrZWRpdG9yQ3VzdG9tRmlsZXMvRsOpbnllcyBFbGVrIGRpZ2l0w6FsaXMgc3RhdGlzenRpa2FpIGvDtm55dnTDoXIvTWFneWFyIFN0YXRpc3p0aWthaSBLw7Z6bGVtw6lueWVrL01TS18wMDEucGRm';
const scan1900='https://web.archive.org/web/20241125182855id_/http://www.kshkonyvtar.hu/file-download/L2hvbWUvc2lsaW5mby9hcHBsaWNhdGlvbi93b3JrZGlyL2NrZWRpdG9yQ3VzdG9tRmlsZXMvRsOpbnllcyBFbGVrIGRpZ2l0w6FsaXMgc3RhdGlzenRpa2FpIGvDtm55dnTDoXIvTWFneWFyIFN0YXRpc3p0aWthaSBLw7Z6bGVtw6lueWVrL01TS18wMDEucGRm';
const scan1941='https://web.archive.org/web/20251221232520id_/http://www.kshkonyvtar.hu/file-download/L2hvbWUvc2lsaW5mby9hcHBsaWNhdGlvbi93b3JrZGlyL2NrZWRpdG9yQ3VzdG9tRmlsZXMvRsOpbnllcyBFbGVrIGRpZ2l0w6FsaXMgc3RhdGlzenRpa2FpIGvDtm55dnTDoXIvTWFneWFyIFN0YXRpc3p0aWthaSDDiXZrw7ZueXYg4oCTIMOaaiBmb2x5YW0vTVNFMl8xOTQyLnBkZg%3D%3D';
const interwarScans={
 h20:'https://web.archive.org/web/20241125192535id_/http://www.kshkonyvtar.hu/file-download/L2hvbWUvc2lsaW5mby9hcHBsaWNhdGlvbi93b3JrZGlyL2NrZWRpdG9yQ3VzdG9tRmlsZXMvRsOpbnllcyBFbGVrIGRpZ2l0w6FsaXMgc3RhdGlzenRpa2FpIGvDtm55dnTDoXIvTWFneWFyIFN0YXRpc3p0aWthaSBLw7Z6bGVtw6lueWVrL01TS18wNjkucGRm',
 h30:'https://web.archive.org/web/20250910004353id_/https://www.kshkonyvtar.hu/file-download/L2hvbWUvc2lsaW5mby9hcHBsaWNhdGlvbi93b3JrZGlyL2NrZWRpdG9yQ3VzdG9tRmlsZXMvRsOpbnllcyBFbGVrIGRpZ2l0w6FsaXMgc3RhdGlzenRpa2FpIGvDtm55dnTDoXIvTWFneWFyIFN0YXRpc3p0aWthaSBLw7Z6bGVtw6lueWVrL01TS18wODMucGRm',
};
const countyTable=code=>'https://nepszamlalas2001.hu/hun/kotetek/06/'+code+'/data/tabhun/1/prnt01_9_0.html';
const source=(r)=>{
 let [y,m,s]=r;
 if(db.ext[s]){const [who,area,unit,url,kind]=db.ext[s];return [who.split(' · ')[0]+' · '+area+' '+y,declaration(s)||s.startsWith('wAT01')?url+'#page='+r[5]:url]}
 if(s==='h41')return ['Hungarian Statistical Yearbook · 1942 · pp. '+r[7],scan1941+'#page='+r[5]];
 if(interwarScans[s])return ['Hungarian census · '+y+' · p. '+r[7],interwarScans[s]+'#page='+r[5]];
 if(s==='hr00')return ['Croatia-Slavonia · 1900 · p. '+r[7],scan1900+'#page='+r[5]];
 if(s==='h00')return ['Hungarian census · 1900 · p. '+r[7],scan1900+'#page='+r[5]];
 if(s.startsWith('ksh'))return ['KSH · '+y+' · Table 1.1.9',countyTable(s.slice(3))];
 if(s==='bk')return ['Ella Kalmár · p. '+(r[5]-2),kalmar+'#page='+r[5]];
 if(s==='bg')return ['Károly Kocsis · p. 318',kocsis+'#page=20'];
 if(s.startsWith('tk'))return [study(s)[1]+' · '+study(s)[0]+' · row '+r[5],db.tklinks[s]+'#record-'+r[5]];
 if(s[0]==='v')return ['Árpád E. Varga · '+county[s.slice(1)]+' · p. '+r[5],kia+'erd2002/'+s.slice(1)+'etn02.pdf#page='+r[5]];
 if(s==='at')return ['GISta Hungarorum · Cisleithania',gist];
 if(s==='hr')return ['GISta Hungarorum · Croatia-Slavonia',gist];
 if(s[0]==='h')return ['GISta Hungarorum · '+y,gist];
 return ['Population Statistics · '+continents[s.slice(0,2)]+' '+y,db.poplinks[s]];
};
const anchor=(url,n)=>`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${n}</a>`;
const merc=lat=>-180/Math.PI*Math.asinh(Math.tan(clamp(lat,-85,85)*Math.PI/180));
const latAt=y=>-180/Math.PI*Math.atan(Math.sinh(y*Math.PI/180));
const chapterDefaults={districts:1931,trentino:2021};
const chapterMaps={
 'districts-1931':['Poland · Districts, 1921–1931','districts',1931,'c','PD21_7312'],
 'districts-1921':['Poland · 1921 nationality','districts',1921,'c','PD21_7312'],
 'trentino-2021':['Trentino · 2001–2021','trentino',2021,'c','CT022250'],
 'trentino-2011':['Trentino · 2011','trentino',2011,'c','CT022145'],
 'trentino-2001':['Trentino · 2001','trentino',2001,'c','CT022145']
};
const featured={
 'england-2001':['England & Wales · 2001','england',2001,'c','PGB21_E02000001'],
 'england-2011':['England & Wales · 2011','england',2011,'c','PGB21_E02000001'],
 'england-2021':['England & Wales · 2021','england',2021,'c','PGB21_E02000001'],
 'london-2021':['London · 2021','london',2021,'c','PGB21_E02000883'],
 'cardiff-2011':['Cardiff · 2011','cardiff',2011,'c','PGB21_W02000367'],
 'ireland-2011':['Ireland · 2011','ireland',2011,'c','PIE22_2AE19629185813A3E055000000000001'],
 'ireland-2016':['Ireland · 2016','ireland',2016,'c','PIE22_2AE19629185813A3E055000000000001'],
 'ireland-2022':['Ireland · 2022','ireland',2022,'c','PIE22_2AE19629185813A3E055000000000001'],
 'dublin-2022':['Dublin · 2022','dublin',2022,'c','PIE22_2AE196291DF713A3E055000000000001'],
 'blarney-2022':['Blarney · 2022','cork',2022,'c','PIE22_2AE197891F5B13A3E055700000000001'],
 'albania-2011':['Albania · 2011','albania',2011,'c','AL3183875'],
 'albania-2023':['Albania · 2023','albania',2023,'c','TOTUAL23_11'],
 'himare-2011':['Himarë · 2011','ionian',2011,'c','AL11_362'],
 'osijek-1900':['Osijek · 1900','osijek',1900,'c','H7100001'],
 'levice-1900':['Levice · 1900','levice',1900,'c','M1307000'],
 'esztergom-1920':['Esztergom · 1920','esztergom',1920,'c','M1403000'],
 'campulung-1992':['Câmpulung · 1992','campulung',1992,'c','RO681850'],
 'ohaba-lunga-1910':['Ohaba Lungă · 1910','timis',1910,'c','M4601016'],
 'frauenkirchen-1910':['Frauenkirchen · 1910','frauenkirchen',1910,'c','M0502002'],
 'carasova-2011':['Carașova · 2011','carasova',2011,'c','M4611017'],
 'sinteu-1850':['Șinteu · 1850','sinteu',1850,'c','M4203008'],
 'sinteu-1900':['Șinteu · 1900','sinteu',1900,'c','M3711003'],
 'sinteu-1977':['Șinteu · 1977','sinteu',1977,'c','RO666909',null,'M3711003'],
 'sinteu-1910':['Șinteu · 1910','sinteu',1910,'c','M3711003'],
 'hunedoara-1956':['Hunedoara · 1956','hunedoara',1956,'c','M5514000'],
 'arad-1900':['Arad · 1900','arad',1900,'c','M4400001'],
 'turnu-1966':['Turnu · 1966','frontier',1966,'c','M4501007'],
 'arad-1977':['Arad · 1977','arad',1977,'c','M4400001'],
 'oradea-1948':['Oradea · 1948','oradea',1948,'c','M3700001'],
 'oradea-1977':['Oradea · 1977','oradea',1977,'c','M3700001'],
 'giris-1977':['Girișu de Criș · 1977','oradea',1977,'c','M3709021'],
 'giris-1910':['Girișu de Criș · 1910','oradea',1910,'c','M3709021'],
 'gepiu-1910':['Gepiu · 1910','gepiu',1910,'c','M3705006'],
 'gepiu-2021':['Gepiu · 2021','gepiu',2021,'c','M3705006'],
 'valea-ierii-1920':['Săvădisla & Valea Ierii · 1920','valea',1920,'c','M6201023'],
 'borod-1900':['Borod · 1900','borod',1900,'c','M3707035'],
 'borod-1941':['Borod · 1941','borod',1941,'c','M3707035'],
 'dobresti-1941':['Dobrești · 1941','dobresti',1941,'c','M3710003'],
 'dumbrava-1941':['Dumbrava · 1941','timis',1941,'c','M4604020'],
 'transylvania-1941':['Transylvania · 1941','trans',1941,'c','M5700001'],
 'borod-1956':['Borod · 1956','borod',1956,'c','M3707035'],
 'szentes-1910':['Szentes · 1910','szentes',1910,'c','M2404000'],
 'szentes-2011':['Szentes · 2011','szentes',2011,'c','M2404000'],
 'debrecen-1910':['Debrecen · 1910','debrecen',1910,'c','M3800001'],
 'salonta-1880':['Salonta · 1880','salonta',1880,'c','M3712009'],
 'salonta-1910':['Salonta · 1910','salonta',1910,'c','M3712009'],
 'santandrei-1910':['Sântandrei & Palota · 1910','santandrei',1910,'c','M3709006'],
 'santandrei-1966':['Sântandrei · 1966','santandrei',1966,'c','M3709006'],
 'recas-1930':['Recaș · 1930','recas',1930,'c','M4708026'],
 'palota-1930':['Palota · 1930','santandrei',1930,'c','M3709037'],
 'tamaseu-2002':['Tămășeu · 2002','tamaseu',2002,'c','M3714021'],
 'nusfalau-1920':['Nușfalău · 1920','nusfalau',1920,'c','M4203032'],
 'dumbrava-1920':['Dumbrava · 1920','timis',1920,'c','M4604020'],
 'mako-2001':['Makó · 2001','mako',2001,'c','M4505000'],
 'transylvania-1910':['Transylvania · 1910','trans',1910,'c','M5700001'],
 'transylvania-1920':['Transylvania · 1920','trans',1920,'c','M5700001'],
 'gurani-2011':['Gurani · 2011','gurani',2011,'c','M3717018'],
 'apuseni-1966':['Apuseni · 1966','apuseni',1966,'c','M6204004'],
 'basin-1910':['Carpathian Basin · 1910','basin',1910,'c','M2700001'],
 'transylvania-1992':['Transylvania · 1992','trans',1992,'c','M5700001'],
 'empire-1910':['Austria-Hungary · 1910','empire',1910,'c','A101023'],
 'budapest-1949':['Budapest · 1949','bud',1949,'c','M2700001'],
 'slovakia-1930':['Slovakia · 1930','slovak',1930,'c','M1900001'],
 'banska-bystrica-1980':['Banská Bystrica · 1980','bystrica',1980,'c','M2205000',10],
 'prekmurje-1941':['Prekmurje · 1941','prek',1941,'c','M0905068'],
 'transcarpathia-1941':['Transcarpathia · 1941','ukr',1941,'c','M2908000'],
 'vojvodina-1931':['Vojvodina · 1931','voiv',1931,'c','M2300002'],
 'vojvodina-1921':['Vojvodina · 1921','voiv',1921,'c','M2300002'],
 'belgrade-1880':['Belgrade · 1880','belgrade',1880,'c','RS792680'],
 'danube-1890':['Sava and Danube · 1890','belgrade',1890,'c','M4800001',10],
 'carpathians-1890':['Carpathians · 1890','carpathians',1890,'c','M5103003',10],
 'agas-1930':['Agăș · 1930','agas',1930,'c','RO686636',10],
 'tulghes-1966':['Tulgheș · 1966','tulghes',1966,'c','M5203005',10],
 'warsaw-1897':['Warszawa · 1897','warsaw',1897,'c','PL7531926',10],
 'yugoslavia-1961':['Yugoslavia · 1961','yugo',1961,'c','RS792680'],
 'balkans-1990':['Western Balkans · 1991','balkan',1991,'c','BA3191281'],
 'balkans-2010':['Balkans · 2011','southeast',2011,'c','BG727011'],
 'balkans-2020':['Balkans · 2024','balkan',2024,'c','XK786714'],
 'bohemia-1910':['Czech lands · 1910','bohemia',1910,'c','CZ3067696'],
 'hungary-1920':['Hungary · 1920','hungary',1920,'c','M4505000',10],
 'hungary-1930':['Hungary · 1930','hungary',1930,'c','M4505000',10],
 'hungary-1941':['Hungary · 1941','hungary',1941,'c','M2400002',5],
 'hungary-1960':['Hungary · 1960–1990','hungary',1960,'c','KHU332',10],
 'hungary-1900':['Hungary · 1900','hungary',1900,'c','M2400002',10],
 'galicia-1900':['Galicia · 1900','galicia',1900,'c','GALG702550'],
 'adriatic-1910':['Adriatic · 1910','adria',1910,'c','IT3165185'],
 'bulgaria-2011':['Bulgaria · 2011','bulgaria',2011,'c','BGE37376'],
 'bulgaria-2021':['Bulgaria · 2021','bulgaria',2021,'c','BG730286'],
 'senj-1921':['Senj · 1921','senj',1921,'c','HR3191055'],
 'slovenia-1910':['Slovenia · 1910','slovenia',1910,'c','SI3196359',10],
 'serbia-1910':['Serbia · 1910','serbia',1910,'c','xRS1910_5',10],
 'croatia-2001':['Croatia · 2001','croatia',2001,'c','H7200001'],
 'croatia-2011':['Croatia · 2011','croatia',2011,'c','H7200001'],
 'croatia-2021':['Croatia · 2021','croatia',2021,'c','H7200001'],
 'bosnia-2013':['Bosnia and Herzegovina · 2013','bih',2013,'c','BA3191281'],
 'bosnia-1991':['Bosnia and Herzegovina · 1991','bih',1991,'c','BA3191281'],
 'montenegro-2023':['Montenegro · 2023','montenegro',2023,'c','ME3193044'],
 'kosovo-2024':['Kosovo · 2024','kosovo',2024,'c','XK786714'],
 'moldova-2024':['Moldova · 2024','moldova',2024,'c','MD618426'],
 'finland-2025':['Finland · 2025','finland',2025,'c','FIKU091'],
 'greece-1951':['Greece · 1951','greece',1951,'c','ELR113'],
 'greece-1928':['Greece · 1928','greece',1928,'c','GR734077'],
 'poland-1921':['Poland · 1921','pol1921',1921,'c','PL7531926'],
 'romania-2021':['Romania · 2021','romania',2021,'c','RO683506'],
 'poland-2021':['Poland · 2021','poland',2021,'c','PL7531754'],
 'ukraine-2001':['Ukraine · 2001','ukraine',2001,'c','UA703448'],
 'austria-1934':['Austria · 1934 · five states','austria',1934,'c','DAT13'],
 'austria-1971':['Austria · 1971 · nine states','austria',1971,'c','DAT11'],
 'austria-2001':['Austria · 2001','austria',2001,'c','M0708000'],
 'carinthia-2001':['Carinthia · 2001','carinthia',2001,'c','AT2774326'],
 'switzerland-1880':['Switzerland · 1880','switzerland',1880,'c','CH3786'],
 'switzerland-2000':['Switzerland · 2000','switzerland',2000,'c','CH3786'],
 'tyrol-1971':['South Tyrol · 1971','tyrol',1971,'c','IT3181913'],
 'tyrol-2024':['South Tyrol · 2024','tyrol',2024,'c','IT3181913'],
 'baltic-2021':['Baltic states · 2021','baltic',2021,'c','EE588409'],
 'latvia-1935':['Latvia · 1935','latvia',1935,'c','LV456172'],
 'regions-1910':['Regional History · Present territories','regional',1910,'c',1],
 'regions-1910-historical':['Regional History · Historical territories','regional',1910,'c',0],
};
function jump(k){
 if(featured[k]?.[1]==='regional'&&requireRegions(()=>jump(k)))return;
 if(featured[k]&&featured[k][1]!=='regional'&&requireSettlements(()=>jump(k)))return;
 if(activeTable)openTable('');
 if(k==='full-atlas'){location.href=atlasPage('');return}
 if(Object.hasOwn(chapterMaps,k)&&chapterMaps[k][1]!==db.chapter){
   location.href=atlasPage(chapterMaps[k][1],k+'-historic');return
 }
 if(!Object.hasOwn(featured,k)){go(k);return}
 // Some featured historic areas have a different local tile at their seat.
 let [n,area,y,m,i,,historicPoint]=featured[k];
 if(requestedStyle==='historic'&&historicPoint&&byID.has(historicPoint))i=historicPoint;
 if(area==='regional'){openRegions(regionPoints[i].layout,i,y);return}
 leaveRegions('pie');
 closePops();hideSearch();stop();comparison=null;offsetYear=0;austrianView='local';greekView='auto';mode=m;key='';basis='auto';selected=byID.get(i);
 pin=[selected[3],selected[4],selected[0]];priorView=null;
 $('inspector').scrollTop=0;go(area);changeYear(y,false,true)
}
const regions={
 england:['England & Wales',-6.57,49.83,1.98,55.93],london:['London',-.345,51.408,.145,51.622],
 cardiff:['Cardiff',-3.344,51.407,-3.04,51.603],ireland:['Ireland',-10.74,51.33,-5.75,55.5],
 dublin:['Dublin',-6.462,53.263,-6.11,53.426],cork:['Cork',-8.732,51.807,-8.271,52.024],
 senj:['Senj',14.48,44.68,15.39,45.21],
 esztergom:['Esztergom',18.47,47.646,18.99,47.92],
 levice:['Levice',18.35,48.065,18.83,48.345],
 bystrica:['Banská Bystrica',18.91,48.60,19.41,48.87],
 campulung:['Câmpulung',24.81,45.125,25.28,45.398],
 osijek:['Osijek',18.31,45.345,19.01,45.751],
 hunedoara:['Hunedoara',22.64,45.606,23.13,45.89],
 belgrade:['Belgrade & the Danube',19.96,44.55,20.95,45.16],
 carpathians:['Carpathians near Brașov',25.17,45.18,26.29,45.87],
 agas:['Agăș & Păuleni-Ciuc',25.7,46.24,26.55,46.7],
 tulghes:['Tulgheș',25.38,46.72,26.15,47.16],
 warsaw:['Warszawa',20.17,51.83,21.89,52.74],
 frauenkirchen:['Frauenkirchen & Lake Neusiedl',16.65,47.68,17.19,48.00],
 carasova:['Carașova & Reșița',21.60,45.07,22.07,45.38],
 sinteu:['Șinteu & Aleșd',22.2,46.998,22.72,47.293],
 frontier:['Turnu & Battonya',20.23,46.025,21.52,46.53],
 arad:['Arad & Pecica',20.95,46.039,21.50,46.32],
 oradea:['Oradea & Girișu de Criș',21.55,46.866,22.17,47.26],
 gepiu:['Gepiu & Cefa',21.54,46.79,22.03,47.025],
 dobresti:['Dobrești',22.08,46.737,22.53,46.974],
 valea:['Valea Ierii & Săvădisla',22.96,46.438,23.652,46.828],
 borod:['Borod',22.42,46.90,22.80,47.109],
 szentes:['Szentes & Nagytőke',19.89,46.43,20.72,46.92],
 debrecen:['Debrecen',21.05,47.19,22.26,47.8],
 salonta:['Salonta',21.39,46.62,21.86,46.98],
 santandrei:['Sântandrei & Palota',21.63,46.94,22.09,47.19],
 recas:['Recaș',21.27,45.68,21.73,45.93],
 tamaseu:['Tămășeu & Biharia',21.70,47.105,22.14,47.35],
 nusfalau:['Nușfalău & Boghiș',22.48,47.08,22.94,47.32],
 timis:['Ohaba Lungă & Dumbrava',21.84,45.72,22.26,46.01],mako:['Makó',20.17,46.04,20.78,46.4],
 gurani:['Gurani',22.503,46.562,22.72,46.697],
 burgenland:['Burgenland',15.96,46.79,17.13,48.15],carinthia:['Carinthia',12.61,46.33,15.10,47.13],vienna:['Vienna',16.15,48.11,16.58,48.34],
 estonia:['Estonia',21.74,57.5,28.28,59.86],latvia:['Latvia',20.85,55.64,28.34,58.15],lithuania:['Lithuania',20.9,53.79,26.86,56.48],belarus:['Belarus',23.12,51.25,32.85,56.25],
 poland:['Poland',14.08,48.87,24.24,54.95],pol1921:['Interwar Poland',18.43,49.34,28.22,55.41],switzerland:['Switzerland',5.88,45.78,10.52,47.82],tyrol:['South Tyrol',10.34,46.19,12.58,47.13],italy:['Italy',6.58,36.57,18.65,47.13],
 ukraine:['Ukraine',22,44.22,40.31,52.46],moldova:['Moldova',26.52,45.42,30.23,48.57],baltic:['Baltic states',20.85,53.79,28.55,59.86],
 turkey:['Türkiye',25.6,35.6,45,42.4],
 finland:['Finland',19.06,59.68,31.62,70.15],
 greece:['Greece',19.3,34.83,27.3,41.91],yugo:['Yugoslavia',13.37,40.8,23.2,46.92],southeast:['Balkans',13.2,39.4,28.8,46.6],adria:['Adriatic',12.23,41.64,19.5,46.63],
 croatia:['Croatia',13.37,42.28,19.5,46.6],
 bih:['Bosnia and Herzegovina',15.63,42.45,19.63,45.36],serbia:['Serbia',18.87,42.18,23.04,46.2],montenegro:['Montenegro',18.43,41.80,20.36,43.65],slovenia:['Slovenia',13.32,45.39,16.62,46.92],bulgaria:['Bulgaria',22.16,41.16,28.74,44.31],macedonia:['North Macedonia',20.37,40.8,23.15,42.42],kosovo:['Kosovo',19.96,41.81,21.82,43.35],ionian:['Himarë and Vlorë',19.12,39.55,20.36,40.76],albania:['Albania',19.11,39.53,21.14,42.75],moravia:['Moravia',15.04,48.69,18.55,50.1],buk:['Bukovina',24.7,47.1,26.8,48.7],
 basin:['Carpathian Basin',15.8,44.55,26.8,49.6],empire:['Austria-Hungary',9.4,42,26.7,51.25],europe:['Europe',-12,35,43,65.8],
 apuseni:['Apuseni',22.842,46.366,23.086,46.560],trans:['Transylvania',20.15,44.4,26.7,48.15],szek:['Székely Land',24.3,45.55,26.5,47.26],partium:['Partium',21,46.6,23.5,48.1],banat:['Banat',19.85,44.62,22.64,46.5],
 hungary:['Hungary',16,45.6,23,48.6],bud:['Budapest',18.86,47.35,19.36,47.65],cluj:['Cluj & surroundings',23.15,46.5,24.07,47.05],austria:['Austria',9.42,46.28,17.2,49.14],
 slovak:['Slovakia',16.72,47.7,22.68,49.64],bohemia:['Czech lands',12,48.44,18.9,51.2],prek:['Prekmurje',15.84,46.43,16.65,46.9],voiv:['Vojvodina',18.77,44.7,21.6,46.25],galicia:['Galicia',18.8,47.85,26.65,50.7],ukr:['Transcarpathia',22,47.84,24.7,49.08],slavonia:['Croatia & Slavonia',13.35,44.2,19.9,46.6],balkan:['Western Balkans',13.4,39.57,23.2,46.84],romania:['Romania',20.16,43.58,29.81,48.25]};
let priorView=null,borderYear=1910,requestedStyle='area',mapStyle='area';
let db,places,byID,byYear,years,ranked,all=[],topYear,stat,ready=false,focus=null,selected=null,mode='c',year=1910,basis='auto',key='',pin=null,showMore=false,chartType='people',activeArea='basin',links=[];
let W=0,H=0,dpr=1,cx=20.8,cy=merc(47.28),z=78,viewWidth=12,mapArea,drawId=0,dirty=true,hit=[],labelHits=[],highlight=null,pxMap,bg,fg,playTimer=null,coarse=false;
let grouped=true,windowSize=10,offsetYear=0,preferredYear=null,steps=[],detailDistricts=new Set(),austrianView='local';
const firstYear=y=>Math.floor((y-offsetYear)/windowSize)*windowSize+offsetYear;
// The right label is the start of the next window, not a year in this one.
const lastYearOfWindow=start=>start+windowSize-1;
const rangeLabel=y=>firstYear(y)+'–'+(lastYearOfWindow(firstYear(y))+1);
const periodEnd=()=>mode==='c'&&grouped?lastYearOfWindow(firstYear(year)):year;
const periodTitle=()=>mode==='c'&&grouped?rangeLabel(year):String(year);
// A chart or named map can focus one census inside a window. Elsewhere
// in the window, retain the latest eligible return. Slider steps reset it.
const dateRank=t=>grouped&&t===preferredYear?Infinity:t;
const windowYears=y=>censusYears().filter(k=>firstYear(k)===firstYear(y));
const shownYears=()=>grouped?windowYears(year):[year];
const matchMeasure=r=>basis==='auto'||(basis==='lang'?r[1]==='L'||r[1]==='U':r[1]==='N'||r[1]==='X');
const exact=(p,y)=>p[5].find(r=>r[0]===y&&(activeTable?r[2]===activeTable:matchMeasure(r)));
const actualDistrict=(p,r)=>r[2]==='at'&&detailDistricts.has(p[6]);
const localReturn=r=>r[1]==='U'&&r[0]===1910&&r[2]!=='at';
// These complete national series change units between editions. Do not
// leave an abolished unit in a window beside the places that replaced it.
const swissYears=new Set(),westernYears=new Map();
// Municipal rows are included in prefecture returns. Never draw or
// aggregate both in one census. 1951 is published by prefecture only.
let greekView='auto';
const greekRegional=(style=requestedStyle)=>style==='historic'||(greekView==='auto'?style!=='pie':greekView==='regional');
// Matched settlement lists are incomplete for these censuses. The full
// municipal returns replace them in both area views, once per date.
const municipalYears=new Set(),municipalDates=new Set();
function useMunicipal(style=requestedStyle){
  return (style==='historic'||style==='area'&&officialFirst)
}
// A full national table can replace a country-wide settlement series.
// A local subtotal applies only to the same tile, year and question.
function municipalReturn(r){
  const level=db.ext[r[2]]?.[4];
  return level==='municipal'||level==='localTotal'
}
function resolutionVisible(r,style=requestedStyle){
  if(r[2]==='HR2011'||r[2]==='BA2013')return !useMunicipal(style);
  if(r[2].startsWith('wAL2011')||r[2]==='wMK2021D'||r[2]==='wBG2011N')return style==='historic';
  if(r[2].startsWith('+AL2011')||r[2]==='+MK2021N'||r[2]==='+BG2011N')return style!=='historic';
  if(municipalReturn(r))return useMunicipal(style);
  if(useMunicipal(style)&&(r[2][0]==='+'||r[2].startsWith('wMD'))&&municipalYears.has(r[2].slice(1,3)+r[0]))return false;
  if(r[2].startsWith('+GR'))return !greekRegional(style);
  if(r[2].startsWith('wGR')&&r[0]!==1951)return greekRegional(style);
  return true
}
function matchGreekSelection(dates){
  if(!selected||!dates.some(t=>[1907,1920,1928].includes(t)))return;
  const r=selected[5].find(r=>dates.includes(r[0])&&!resolutionVisible(r));
  if(!r)return;
  const pid=selected[6];
  if(greekRegional()){
    const region=db.greekParents[pid]?.[r[0]];
    selected=byID.get(region)||null
  }else{
    selected=places.find(p=>db.greekParents[p[6]]?.[r[0]]===pid)||null
  }
  comparison=null
}
const eligible=(p,r,style=requestedStyle)=>tableEligible(r,style)&&resolutionVisible(r,style)&&matchMeasure(r)&&!(austrianView==='district'?localReturn(r):actualDistrict(p,r));
function choose(p,y,asWindow=grouped,style=requestedStyle){
  let t=asWindow?firstYear(y):y,last=asWindow?lastYearOfWindow(t):t,found;
  for(let r of censusSeries(p,style==='historic')){
    if(r[0]<t)continue;
    if(r[0]>last)break;
    if(!eligible(p,r,style)||asWindow&&!useInventory(p,r,t,last,style))continue;
    if(asWindow&&p.layout==='countries'&&!useCountryYear(p,r,t,last))continue;
    if(!found||(asWindow?dateRank(found[0])<dateRank(r[0]):found[0]<r[0]))found=r;
  }
  if(found&&countryPoint(p)&&!useCountryReturn(p,found,t,last))return;
  // For a complete national series, an older municipality can already have
  // merged into a newer return in this window. Avoid displaying both outlines.
  if(found&&asWindow&&(p.swiss||p.western)){
    for(const yr of p.swiss?swissYears:westernYears.get(p.western))if(yr>=t&&yr<=last&&dateRank(yr)>dateRank(found[0]))return
  }
  return found
}
function showSource(p,t){
 const r=exact(p,t);
 if(p.layout==='countries'&&hasYugoslavBreakdown(p.region,t))preferYugoslavTotal=p.region==='YU';
 if(p.layout==='countries'&&t===1900&&['DE','FR-AL'].includes(p.region))preferAlsace=p.region==='FR-AL';
 if(r&&db.additions?.[r[2]]&&!tableEligible(r)){
   if(languageTables.has(r[2]))basis='lang';
   else {activeTable=r[2];grouped=false;requestedStyle='pie';coverageKey=''}
 }
 // A different question in the same year can use another resolution.
 // A chart click explicitly requests this geometry's own observation.
 const tile=p.areas?.get(r);
 if(tile&&basis==='auto'){
   const entry=tile.parts?.[0]||tile;
   const preferred=choose(entry.p,t,false);
   if(preferred&&areaQuestion(preferred)!==areaQuestion(r)){
     basis=r[1]==='L'||r[1]==='U'?'lang':'eth'
   }
 }
 // The 2023 county pie includes its earlier published total in the
 // history. A click on that bar must open the county comparison, since
 // the local 2011 layer has no county markers.
 if(r?.[2].startsWith('wAL2011')&&!resolutionVisible(r))requestedStyle='historic';
 if(r&&/^[+w]GR/.test(r[2])&&!resolutionVisible(r)&&requestedStyle!=='historic')greekView=r[2].startsWith('wGR')?'regional':'local';
 if(r&&actualDistrict(p,r))austrianView='district';
 if(r&&localReturn(r))austrianView='local'
}
function selectDate(t,keepWindow=false){
 stop();if(selected)showSource(areaProfile(selectedTile),t);
 if(!keepWindow)grouped=false;
 closePops();changeYear(t,false,keepWindow)
}
function shiftWindow(n){
 const start=firstYear(year)+n,dates=visibleYears.filter(y=>y>=start&&y<start+windowSize);
 if(!dates.length)return;
 grouped=true;offsetYear=start%windowSize;changeYear(dates.at(-1))
}
function dateOptions(){
 const list=visibleYears.filter(t=>firstYear(t)===firstYear(year)),lo=firstYear(year),inRange=x=>visibleYears.some(y=>y>=x&&y<x+windowSize);
 for(const b of $('periodPopup').querySelectorAll('[data-years]'))b.setAttribute('aria-pressed',grouped&&windowSize===Number(b.dataset.years));
 $('single').setAttribute('aria-pressed',!grouped);
 $('shiftControls').hidden=!grouped;
 $('rangeSpan').textContent=rangeLabel(year);
 $('earlier').disabled=!inRange(lo-1);$('later').disabled=!inRange(lo+1);
 $('align').hidden=!offsetYear;
 const range=nameLanguage==='en'?`Includes ${lo} through ${lastYearOfWindow(lo)}. `:`${lo}–${lastYearOfWindow(lo)}. `;
 const preferred=preferredYear==null?'':nameLanguage==='en'?'Showing '+preferredYear+' where available, then the latest matching return.':tr('Year selected')+' '+preferredYear+'.';
 $('windowNote').textContent=grouped?range+(preferred||tr('Each place shows its latest matching return.'))+' '+tr('Select a date below for a single year.'):'The timeline follows this view. Choose a window to combine dates.';
 $('datesList').innerHTML=list.map(t=>`<button data-exact="${t}"><b>${t}</b><span>${surveyView()?'View percentages':'View this census'}</span>${icon('right')}</button>`).join('');
 for(const b of $('datesList').children)b.onclick=()=>selectDate(+b.dataset.exact);
}
function indexSettlements(){
  places=db.census;
  indexSeries();
  byID=new Map();byYear={};stat={};
  for(let p of places){
    byID.set(p[6],p);
    p.x=p[3];p.y=merc(p[4]);p.pop=0;p.idx=[norm(p[0]),norm(p[1])];
    const seen=new Set();
    for(let r of p[5]){
      if(municipalReturn(r)){
        municipalDates.add(r[0]);
        if(db.ext[r[2]][4]==='municipal')municipalYears.add(r[2].slice(1,3)+r[0])
      }
      if(db.ext[r[2]]?.[4]==='western'){
        p.western=r[2].slice(1,3);
        if(!westernYears.has(p.western))westernYears.set(p.western,new Set());
        westernYears.get(p.western).add(r[0]);
        for(const v of r[6].split(' · ')){
          const id=norm(v);if(!p.idx.includes(id))p.idx.push(id)
        }
      }
      if(r[2].startsWith('wCH')){
        p.swiss=true;swissYears.add(r[0]);
        const n=norm(r[6].split(' · ')[0]);if(!p.idx.includes(n))p.idx.push(n)
      }
      if(r[2]==='h00'||r[2]==='hr00'||r[2]==='h41'||interwarScans[r[2]])for(const v of r[6].split(' · ')[0].split(' + ')){
        const n=norm(v);if(n&&!p.idx.includes(n))p.idx.push(n)
      }
      if(r[2]==='wUA01')p.idx.push(norm(r[6].split(' · ')[0].replace(/^\S+ /,'')));
      p.pop=Math.max(p.pop,r[3]);(stat[r[0]]??=new Set()).add(r[1]);
      if(!seen.has(r[0]))(byYear[r[0]]??=[]).push(p);
      seen.add(r[0]);
    }
  }
  for(const [id,n] of Object.entries({PL7531926:'Warsaw Warschau',UA703448:'Kiev Київ Kyiv',UA698740:'Odessa',IT3181913:'Bozen Bolzano',CZ3067696:'Praha Prag',RS792680:'Beograd',BG727011:'Sofija',XK786714:'Prishtina Prishtinë Priština',ME3193044:'Titograd',GALG702550:'Lemberg Lwow Lviv',A101023:'Vienna Wien',M5700001:'Cluj Kolozsvar Klausenburg',M5104000:'Brasov Kronstadt',M6007000:'Sibiu Hermannstadt',M1900001:'Pressburg',M4700001:'Temeswar Temeschwar',M3700001:'Grosswardein',A301072:'Prague Praha Prag',A401036:'Lemberg Lwow Lviv',M2800001:'Kaschau'})){
    const p=byID.get(id);if(p)p.idx.push(...n.split(' ').map(norm));
  }
  // Some gazetteer coordinates are rounded to the same point. Keep both records reachable.
  const collocated=new Map();
  for(let p of places){
    const code=p[3]+','+p[4];
    if(!collocated.has(code))collocated.set(code,[]);
    p.nearby=collocated.get(code);p.nearby.push(p)
  }
  places.sort((a,b)=>b.pop-a.pop);
  years=Object.keys(byYear).map(Number);
  detailDistricts=new Set(db.detailDistricts);
  initNames();buildSurveyPaths();indexDivisions();indexLocations();indexCommunes();indexComparisons();indexCoverage();
  indexCommuneReturns()
}
function loadData(raw){
  db=raw;Object.assign(labels,db.extraLabels||{});
  places=[];byID=new Map();byYear={};stat={};years=[];
  for(let c of db.cities){c.idx=[norm(c[0])];c.x=c[1];c.y=merc(c[2]);c.town=true;c.pop=c[3]}
  buildPaths();
  if(db.census){
    indexSettlements();
    selected=byID.get(configureChapter()||'M5700001');
    pin=[selected[3],selected[4],selected[0]]
  }else{
    requestedStyle='regional';initNames()
  }
  if(db.modernInfo.scoped&&!db.chapter){
    for(const [k,v] of Object.entries(featured)){
      if(v[1]!=='regional'&&!Object.hasOwn(chapterMaps,k)&&!db.mapMenu.includes(v[4]))delete featured[k]
    }
    const keep=new Set(Object.values(featured).map(v=>v[1]));
    for(const k of Object.keys(regions))if(!keep.has(k)&&!db.mapAreas.includes(k))delete regions[k];
    regions.europe=['Atlas extent',9.4,34.65,30.25,51.2];
    regions.continent=['Europe',-12,33.5,65,72]
  }
  $('jump').innerHTML=chapterChoices()+'<optgroup label="Featured maps">'+Object.entries(featured).map(([k,v])=>`<option value="${k}">${v[0]}</option>`).join('')+'</optgroup><optgroup label="Regions · keep year">'+Object.entries(regions).map(([k,v])=>`<option value="${k}">${v[0]}</option>`).join('')+'</optgroup><option value="free" disabled>Custom view</option>';
  // Register the remaining state dates as permalinks without crowding the menu.
  for(const [id,dates] of Object.values(db.austriaStates||{}))for(const t of dates){
    featured['austria-'+t]??=['Austria · '+t,'austria',t,'c',id]
  }
  localize($('jump'));localize(document.querySelector('header'));localize($('mode'));
  indexTables();
  loadBlend()
}
function updateRecords(){
  if(requestedStyle==='historic'&&requireTileGeometry(updateRecords,requestedStyle))return;
  if(needsSeries())return;
  if(activeTable&&(mode!=='c'||regionalView()||grouped||year!==db.additions[activeTable].year)){
    leaveTable()
  }
  all=[];ranked={};let types=new Set();
  flemishMeasures.clear();
  const regional=regionalView();
  if(mode==='c'){
    const dates=shownYears(),pool=regional?currentRegions():censusPool(dates);
    const existing=new Set(regional?pool.flatMap(p=>p[5].filter(r=>dates.includes(r[0])).map(r=>r[1])):
      dates.flatMap(y=>[...stat[y]]));
    if(historicTiles)for(const y of dates)for(const m of communeMeasures.get(y)||[])existing.add(m);
    const lg=existing.has('L')||existing.has('U'),eth=existing.has('N')||existing.has('X');
    if(basis==='lang'&&!lg||basis==='eth'&&!eth)basis='auto';
    $('basis').innerHTML='<option value="auto">All · ethnicity where available</option>'+(lg?'<option value="lang">Language</option>':'')+(eth?'<option value="eth">Ethnicity / nationality</option>':'');
    $('basis').value=basis;
    // Keep an active filter accessible on a date with only one measure.
    // Otherwise the local timeline could hide every date that lets it clear.
    $('basisRow').hidden=basis==='auto'&&!(lg&&eth);
    $('austriaRow').hidden=regional||!dates.includes(1910);$('austria').value=austrianView;
    if(requestedStyle==='historic'&&!officialFirst){
      officialFirst=true;$('reference').value='official'
    }
    $('greekRow').hidden=regional||requestedStyle==='historic'||!dates.some(t=>[1907,1920,1928].includes(t));
    $('greek').value=greekView;
    if(!regional)matchGreekSelection(dates);
    for(let p of pool){
      let r=choose(p,year);if(!r)continue;
      types.add(r[1]);
      let counts=r[4],lead=counts[0],value=0;
      for(let j=0;j<counts.length;j+=2){
        ranked[counts[j]]=(ranked[counts[j]]||0)+rankingWeight(counts[j+1],r);
        if(counts[j]===flemishGroup&&counts[j+1]>0)flemishMeasures.add(languageMeasure(r[1])?'L':'N');
        if(counts[j]===key)value=counts[j+1]/shareBase(r);
      }
      if(p.swiss){
        const [x,y]=db.swiss[r[7]];
        p[3]=p.x=x;p[4]=y;p.y=merc(y);p.censusName=r[6].split(' · ')[0]
      }
      all.push({p,r,lead,value,outline:boundaryFor(p,r)});
    }
    if(key&&!ranked[key]){key='';return updateRecords()}
    all.sort((a,b)=>b.r[3]-a.r[3]);
    links=Object.keys(ranked).sort((a,b)=>ranked[b]-ranked[a]);
    if(!regional&&year===1910)links=[...new Set(['hu','ro','de','sk','rt','hr','sr','pl','csm',...links])];
    topYear=types.has('N')||types.has('X')?'N':'L';
  }
  for(const id of ['sizeRow','localRow','referenceRow'])$(id).hidden=mode!=='c';
  borderYear=mode==='c'?(preferredYear??shownYears().at(-1)):year;
  updateStyle();
  borderKey();
  const limited=mode==='c'&&all.length>0&&all.length<=24&&all.every(a=>a.r[2][0]==='b');
  $('limitedArea').hidden=!limited;
  if(limited)$('limitedArea').textContent=all.length===1?'Budapest only':'Budapest area only';
  $('hint').hidden=true;showMore=false;
  localize($('limitedArea'));
  timeUI();legend();detail();requestMap(true);
}
function updateStyle(){
  historicTiles=mode==='c'&&requestedStyle==='historic';
  mapStyle=mode==='c'&&requestedStyle!=='pie'&&!countryView()?'area':'pie';
  if(historicTiles&&!officialFirst){
    officialFirst=true;$('reference').value='official';
    for(const a of all)a.outline=boundaryFor(a.p,a.r)
  }
  planDisplay();
  planSections();
  styleControls()
}
function styleControls(){
  $('display').hidden=mode!=='c';
  for(const button of $('display').querySelectorAll('[data-view]'))button.setAttribute('aria-pressed',button.dataset.view===requestedStyle);
  $('joinOption').hidden=mode!=='c'||requestedStyle!=='area';
  const regional=regionalView();
  $('referenceRow').hidden=!!db.chapter||mode!=='c'||historicTiles||regional;
  $('regionRow').hidden=$('regionOptions').hidden=!regional;
  $('regionLayout').value=regionLayout;
  if(!db.chapter)$('cens').lastChild.textContent=surveyView()?tr('Percentages'):tr('Censuses');
  $('periodPopup').querySelector('h3').textContent=surveyView()?tr('Dates with percentages'):tr('Census dates');
  $('countryNote').hidden=$('countryBasis').hidden=!countryView();
  if(countryView()){
    $('countryScope').textContent=surveyView()?
      'Each ring shows a rate, the leading survey answer or the largest estimated share. Select a ring to see its source and scope.':
      'Diamonds mark circles too small to see clearly. Select a symbol to see who was counted and where.';
    for(const button of $('countryBasis').querySelectorAll('[data-evidence]'))
      button.setAttribute('aria-pressed',button.dataset.evidence===regionLayout)
  }
  if(regional)$('regionCount').textContent=all.length+(nameLanguage==='en'?' of '+currentRegions().length+' mapped':' / '+currentRegions().length);
  for(const button of $('regionOptions').querySelectorAll('[data-layout]'))
    button.setAttribute('aria-pressed',button.dataset.layout===(countryView()?'countries':regionLayout));
  if(!db.chapter)$('query').placeholder=regional?'Search regions':'Search places';
  $('finerRow').hidden=!historicTiles||!db.refinements;
  $('areaExplain').hidden=mode!=='c';
  $('areaExplain').textContent=surveyView()?'Each ring shows a reported percentage. Select it to check the source and population covered.':countryView()?'Each circle shows one return for a country or constituent territory. Use the date bar to compare periods.':regional?'Each region uses a published census total. Alternate territories have separate boundaries and histories. Blank outlines have no return for this date and measure.':historicTiles?
    tr(historicBorders!=='fixed'&&db.refinements?'Historic Tiles join local boundaries.':'Historic Tiles keep one reference outline.')+' '+historicCoverageRule():
    !officialFirst?'Historical reference uses linked places, nearby names and then coordinates.':
    mapStyle==='pie'?'Pie Charts show individual returns with the same outlines as Tiles.':
    'The map uses the finest eligible grid with reports on at least 75% of its tiles. Older surveys win ties. Stripes show the historic area mix where a local return is missing.';
  if(joinedTiles())$('areaExplain').textContent=joinHelp;
  $('localRow').lastChild.textContent=tr(joinedTiles()?'Section boundaries':'Local boundaries');
  $('sizeRow').hidden=mode!=='c'||mapStyle==='area'||surveyView();
  $('noData').querySelector('span').textContent=surveyView()?'No published percentages in this view.':historicTiles?'No comparable returns here. Try Tiles for larger reporting units.':mapStyle==='area'?'No mapped areas in this view.':'No census records in this view.';
  $('showArea').hidden=mapped.length===0;
  tableControls();
  for(const id of ['query','regionCount','noData','settings'])localize($(id))
}
function borderKey(){
  railwayKey();
  const value=$('borders').value,old=value==='auto'&&cPaths.some(item=>item.lo<=borderYear&&item.hi>=borderYear);
  borderMode=value==='off'?'off':old?'both':'modern';
  const why=old?'Oak dashes show differing borders on 31 December '+borderYear+'. Shared sections appear in the modern color.':value==='auto'?'No historical border layer is available for '+borderYear+'. Only modern borders are shown.':'Only modern borders are shown.'
  $('borderExplain').textContent=borderMode==='off'?'National borders hidden.':old&&nameLanguage!=='en'?borderYear+' · '+tr('The dashed lines show the historical borders on 31 December. Shared sections use the modern color.'):why;
  $('carto').innerHTML=(borderMode==='off'?'Borders off':'<span class="modernLine">Modern</span>')+(old?'<span class="oakLine">'+borderYear+'</span>':'')+(mapStyle==='area'&&reusedKey?'<span class="outlineCue">'+reusedKey+'</span>':'')+'<span class="credits">Map credits</span>';
  $('carto').title=$('borderExplain').textContent+(mapStyle==='area'&&reusedKey?' Dots show local tile boundaries. '+reusedKey+'.':'')+' Open map credits';
  localize($('carto'));localize($('borderExplain'));
}
function changeYear(t,auto=false,focusCensus=false){
  if(!auto)stop();
  year=mode==='c'?nearest(t,censusYears()):clamp(Math.round(t),1886,2020);
  preferredYear=focusCensus&&grouped&&mode==='c'?year:null;
  updateRecords();
}
const nearest=(n,arr)=>arr.reduce((a,b)=>Math.abs(a-n)<=Math.abs(b-n)?a:b);
function setBasis(v){if(activeTable)leaveTable();basis=v;stop();updateRecords()}
function stop(){
  if(playTimer){clearInterval(playTimer);playTimer=null}
  if($('playPlace')){$('playPlace').innerHTML=icon('play');$('playPlace').setAttribute('aria-label','Play place history');$('playPlace').title='Play place history'}
  $('play').innerHTML=icon('play');$('play').title='Play timeline';$('play').setAttribute('aria-label','Play timeline');
  localize($('play'));localize($('playPlace'));
}
function advance(s,auto=false){
  if(loadingSeries)return;
  refreshCoverage();
  const j=adjacentStep(s),l=steps.length;
  if(j<0||j>=l){if(auto)stop();return}
  changeYear(steps[j],auto);
  if(auto&&j===l-1)stop()
}
function playPlace(){
 if(playTimer){stop();detail();return}
 if(!selected)return;
 const profile=areaProfile(selectedTile),seq=fullHistory(profile).map(r=>r[0]);
 if(seq.length<2)return;
 const curr=choose(profile,year)?.[0]??year;
 let index=seq.findIndex(t=>t>curr);
 changeYear(curr,false,true);
 if(index<0){basis='auto';showSource(profile,seq[0]);changeYear(seq[0],false,true);index=1}
 $('play').innerHTML=icon('pause');$('play').title='Pause';$('play').setAttribute('aria-label','Pause timeline');localize($('play'));
 playTimer=setInterval(()=>{
   const t=seq[index++];if(!exact(profile,t))basis='auto';showSource(profile,t);
   if(index===seq.length)stop();
   changeYear(t,true,true)
 },1700);
 detail()
}
function autoplay(){
  if(playTimer){stop();return}
  refreshCoverage();
  if(!steps.length)return;
  if(adjacentStep(1)<0)changeYear(steps[0]);
  if(steps.length===1)return;
  $('play').innerHTML=icon('pause');$('play').title='Pause';$('play').setAttribute('aria-label','Pause timeline');localize($('play'));
  playTimer=setInterval(()=>advance(1,true),1700)
}
function intervalTicks(width,current,pos){
  const n=steps.length,cell=width/n;
  const min=innerWidth<=680?32:37;
  const rows=cell>=min?1:2,stride=Math.max(1,Math.ceil(min/(rows*cell)));
  const taken=[[],[]],labels=new Map();
  // Keep the selected window readable first. Stagger dense rows without
  // changing segment widths, dates or the hit positions on the slider.
  function place(i){
    const x=(i+.5)*cell;
    const center=clamp(x,min/2-3,width-min/2+3);
    const row=rows===1?0:Math.floor(i/stride)%2;
    if(taken[row].some(at=>Math.abs(center-at)<min-1))return;
    taken[row].push(center);
    labels.set(i,`<b class="${row?'above':''}" style="margin-left:${center-x}px">${firstYear(steps[i])}</b>`)
  }
  if(current>=0)place(current);
  for(let i=0;i<n;i+=stride)if(i!==current)place(i);
  if(n&&!labels.has(n-1))place(n-1);
  return steps.map((t,i)=>`<span class="interval ${i===current?'current':i<pos?'done':''}" style="left:${100*(i+.5)/n}%" aria-label="${rangeLabel(t)}">${labels.get(i)||''}</span>`).join('')
}
function timeUI(){
  const win=grouped;
  refreshCoverage();
  const limit=steps.length-1,span=Math.max(1,limit);
  const j=steps.findIndex(t=>stepDate(t)===stepDate(year));
  const next=adjacentStep(1),prev=adjacentStep(-1);
  const pos=j>=0?j:next<0?Math.max(0,limit):Math.max(0,next-.5);
  timelineIndex=j;
  $('time').classList.toggle('windows',win);
  const dates=win?visibleYears.filter(t=>firstYear(t)===firstYear(year)):[];
  $('period').title='Single year, 5 years, 10 years or 20 years'+(win?' · '+dates.join(', '):'');
  $('dateSummary').textContent=win&&preferredYear!=null&&dates.length>1&&dates.includes(preferredYear)?preferredYear+' selected':dates.length>(innerWidth<=660?3:4)?dates.length+' dates in view':dates.join(' · ');
  $('track').title=surveyView()?'Dates with percentages in this map view':'Census dates with data in this map view';
  dateOptions();
  for(const [id,d]of [['prev','Previous'],['next','Next']]){let a=d+(win?' window':' year');$(id).title=a;$(id).setAttribute('aria-label',a)}

  $('prev').disabled=prev<0;$('next').disabled=next<0;
  $('play').disabled=(limit<0||limit===0&&j===0)&&!playTimer;
  $('year').disabled=limit<=0;
  $('track').classList.toggle('empty',limit<0);
  $('track').classList.toggle('once',limit===0);
  $('peek').hidden=true;
  $('yearLabel').textContent=periodTitle();$('timeKind').textContent=win?windowSize+'-year window':'Single year';
  $('year').max=Math.max(0,limit);$('year').value=Math.floor(pos);$('year').setAttribute('aria-valuetext',periodTitle());
  $('track').style.setProperty('--value',(limit===0?50:100*pos/span)+'%');
  const width=Math.max(1,$('track').clientWidth);
  $('track').style.setProperty('--count',Math.max(1,steps.length));
  const step=Math.max(1,Math.ceil(limit*37/width));
  let ticks=win?intervalTicks(width,j,pos):'';
  for(let i=0;!win&&i<=limit;i++){
    const t=stepDate(steps[i]);
    const active=i===j,on=i%step===0;
    const show=active||((on||i===0||i===limit)&&(j<0||Math.abs(i-j)>=step)&&(i===limit||i+step<=limit)&&(i===0||i>=step));
    ticks+=`<span class="${active?'current':i<pos?'done':''}" style="left:${limit===0?50:100*i/span}%">${show?t:''}</span>`;
  }
  $('ticks').innerHTML=ticks||'<small>No dates in this view</small>';
  $('year').setAttribute('aria-label','Dates with data in the map view');
  localize($('time'))
}
let legendTimer=null,legendOrder=[],editingBlend=false;
const canBlend=()=>mapStyle==='area';
const filteredBlend=()=>canBlend()&&!key&&excludedColors.size>0;
const blendNote=()=>tr('Excluded groups')+' · '+[...excludedColors].map(k=>groupLabel(k,topYear)).join(', ');
function legendMode(edit){
  editingBlend=edit;
  $('blendSearch').value='';
  if(edit&&key){key='';updateRecords()}
  else legend()
}
function searchBlend(){
  const query=norm($('blendSearch').value);
  const box=$('blendKeys');
  for(const row of box.querySelectorAll('label'))row.hidden=!norm(row.textContent).includes(query);
  $('blendEmpty').hidden=!!box.querySelector('label:not([hidden])')
}
function blendControls(list){
  if(!canBlend()||key)editingBlend=false;
  $('legendMode').hidden=!canBlend();
  $('highlightMode').setAttribute('aria-pressed',!editingBlend);
  $('blendMode').setAttribute('aria-pressed',editingBlend);
  $('blendTools').hidden=$('blendKeys').hidden=!editingBlend;
  $('keyInfo').hidden=$('allKeys').hidden=editingBlend;
  $('blendBadge').hidden=!filteredBlend();
  $('blendBadge').textContent='−'+excludedColors.size;
  $('legToggle').title=filteredBlend()?blendNote():tr('Legend');
  $('legToggle').setAttribute('aria-label',tr('Legend')+(filteredBlend()?' · '+blendNote():''));
  $('clearKey').textContent=tr('Show all groups');
  if(!editingBlend)return;
  $('blendInfo').textContent=tr(joinedTiles()?
    'Only checked groups count toward the majority. Joining and colors update together. Census counts stay the same.':
    'Uncheck groups to mix the remaining colors. Gray means none remain. Counts stay the same.');
  $('resetBlend').disabled=!excludedColors.size;
  // Keep the focused checkbox and scroll position when a repaint refreshes the legend.
  const box=$('blendKeys'),groups=[...new Set([...list,...excludedColors])];
  const order=[nameLanguage,topYear,[...flemishMeasures].join(''),...groups].join('|');
  if(box.dataset.order!==order){
    box.dataset.order=order;
    $('blendOptions').innerHTML=groups.map(k=>`<label>${legendDot(k)}${esc(groupLabel(k,topYear))}<input type="checkbox" value="${esc(k)}"></label>`).join('')
  }
  for(const input of box.querySelectorAll('input'))input.checked=!excludedColors.has(input.value);
  searchBlend()
}
function localOrder(){
  const priority={};
  if(mode==='c')for(const a of mapped){
    const point=labelPoint(a);
    if(Math.abs(point.x-cx)*z>W/2||Math.abs(point.y-cy)*z>H/2)continue;
    const c=a.r[4];
    for(let i=0;i<c.length;i+=2)priority[c[i]]=(priority[c[i]]||0)+rankingWeight(c[i+1],a.r);
  }
  return Object.keys(priority).sort((a,b)=>priority[b]-priority[a])
}
function legend(){
  const groups=Array.from(new Set([key,...localOrder(),...links])).filter(k=>k&&ranked[k]);
  // The checklist includes minorities too. No Majority is a result, never a response.
  blendControls(groups);
  const list=joinedTiles()?sectionGroups(groups):groups;
  if(sectionFocus&&!list.includes(sectionFocus)){sectionFocus='';dirty=true}
  const active=joinedTiles()?sectionFocus:key;
  legendOrder=filteredBlend()?list.filter(k=>!excludedColors.has(k)):list;
  const item=k=>`<button class="key ${k===active?'activeKey':''}" data-key="${k}">${legendDot(k)}${esc(groupLabel(k,topYear))}${k===active?' ×':''}</button>`;
  const keys=$('keys');
  keys.innerHTML='';
  for(let k of legendOrder.slice(0,8)){
    keys.insertAdjacentHTML('beforeend',item(k));
    if(keys.scrollWidth>keys.clientWidth+1){keys.lastElementChild.remove();break}
  }
  $('allKeys').innerHTML=list.map(item).join('');
  $('keyInfo').textContent=(
    (shownYears().length===1&&year===1910?'Mother tongue in Hungary and Croatia-Slavonia. The Austrian lands report language of daily use. ':topYear==='L'?(all.some(a=>a.r[1]==='U')?'The Austrian series reports everyday language. Other series use their census language question. ':'Reported language. '):all.some(a=>a.r[1]==='L')?'Ethnicity or nationality where available. Other places show language. ':'Ethnicity or nationality. ')+
    (key?'Darker colors show a larger share. ':mapStyle==='area'?'Colors combine counts assigned to each area. Dots show tile boundaries. Blank areas have no mapped total. ':'Slices show the share of each group. ')+
    (!$('sizeRow').hidden?'Circle area is proportional to population. ':'')+
    (all.some(a=>declaration(a.r[2]))?'South Tyrol shows shares of valid language group declarations. ':'')+
    (all.some(a=>multiple(a.r[1],a.r[2]))?(mapStyle==='area'?'Multiple responses blend by answer count.':'Multiple responses divide circles by answer count.'):''));
  if(surveyView())$('keyInfo').textContent='Each ring shows a reported percentage. Questions vary between language and ethnicity. Grey rings have no positive percentage for that answer.';
  else if(countryView())$('keyInfo').textContent='Circle area shows the count. Hollow diamonds locate small circles. Select a group to focus on its share.';
  else if(regionalView())$('keyInfo').textContent='Each color combines the group shares reported for that region. Select a group to focus on its share. Blank regions have no return for the chosen date.';
  if(joinedTiles())$('keyInfo').textContent=joinHelp;
  localize($('keyInfo'));
  populationKey();
  $('clearKey').disabled=!active
}
function filterKey(k){
  if(joinedTiles()){
    sectionFocus=sectionFocus===k?'':k;
    closePops();legend();requestMap(true);return
  }
  key=key===k?'':k;closePops();updateRecords()
}
function closePops(){
 if($('contactPanel').contains(document.activeElement))$('contact').focus({preventScroll:true});
 $('contactPanel').hidden=true;$('contact').setAttribute('aria-expanded',false);
 $('periodPopup').hidden=$('keyPopup').hidden=$('settings').hidden=true;$('period').setAttribute('aria-expanded',false);
 $('layers').setAttribute('aria-expanded',false);$('legToggle').setAttribute('aria-expanded',false)
}
function popup(id,btn){
  let opening=$(id).hidden;closePops();
  if(opening){$(id).hidden=false;$(btn).setAttribute('aria-expanded',true);$('hint').hidden=true}
}
