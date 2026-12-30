// Separate reporting levels use the same maps, inspector and timeline. A
// district is never layered on top of the commune returns of the same year.
const editions={districts:'Poland-1921-1931',trentino:'Trentino-2001-2021'};
function atlasPage(chapter,hash='',ext='html'){
  const file=editions[chapter]||'Peoples-of-Europe';
  const base=location.protocol==='file:'?file+'.'+ext:chapter?'./'+file.toLowerCase()+'.'+ext:'./';
  return base+(hash?'#'+hash:'')
}
function mapLink(hash){
  const k=hash.replace(/-(areas|historic)$/,'');
  const chapter=chapterMaps[k]?.[1]||'';
  return chapter===(db?.chapter||'')?'#'+hash:atlasPage(chapter,hash)
}
function chapterChoices(){
  const ch=db.chapter;
  const list=Object.entries(chapterMaps).filter(([,v])=>v[1]!==ch&&v[2]===chapterDefaults[v[1]]);
  return '<optgroup label="Other maps">'+(ch?'<option value="full-atlas">Main atlas</option>':'')+
    list.map(([k,[name]])=>`<option value="${k}">${name}</option>`).join('')+'</optgroup>'
}
function configureChapter(){
  const ch=db.chapter;
  if(!ch)return;
  const pl=ch==='districts';
  const id=pl?'districts-1931':'trentino-2021';
  year=chapterDefaults[ch];activeArea=ch;
  requestedStyle='area';
  for(const k in featured)delete featured[k];
  for(const [k,v] of Object.entries(chapterMaps))if(v[1]===ch)featured[k]=v;
  for(const k in regions)delete regions[k];
  Object.assign(regions,pl?{
    districts:['Galicia',18.8,47.5,26.8,50.9],krakow:['Kraków',19.54,49.76,20.31,50.35],
    lwow:['Lwów',22.37,48.91,25.89,50.51]
  }:{
    trentino:['Trentino',10.98,45.80,12.01,46.6],fassa:['Val di Fassa',11.52,46.26,11.91,46.55],
    fersina:['Valle dei Mòcheni',11.22,46.02,11.48,46.18],luserna:['Luserna',11.26,45.9,11.39,45.96]
  });
  const title=pl?'Galicia · 1921–1931':'Trentino · 2001–2021';
  document.querySelector('.brand h1').textContent=title;
  $('query').placeholder=pl?'Search a district or city':'Search a municipality';
  $('regional').hidden=true;$('archive').hidden=true;$('mode').hidden=false;
  $('cens').innerHTML=icon('left')+'Main atlas';
  $('cens').setAttribute('aria-label','Return to the main atlas');
  $('cens').title='Return to the main atlas';
  $('cens').dataset.href=atlasPage('',pl?'galicia-1900-areas':'tyrol-2024-areas');
  return featured[id][4]
}
function chapterNotes(){
  const pl=db.chapter==='districts';
  const counts=pl?'The map covers 88 districts in 1921 and 77 in 1931 with reporting points in the selected area. The source totals and CSV cover the entire census.':'Eleven municipalities in 2001 and 2011 and ten in 2021';
  const links=Object.entries(db.ext).map(([id,a])=>anchor(a[3],a[0]+' · '+id.slice(-4))).join(' · ');
  const tables=pl?`<h3>Two census questions</h3>
   <p>The 1921 table reports nationality. The 1931 table reports mother tongue. Jewish nationality, Yiddish and Hebrew are separate census categories. A change of question can change the proportions even when people stay in place.</p>
   <p>The 1921 district rows sum to 25,384,474. The transcription gives a later corrected total of 25,376,175. Corrections without a local breakdown have not been distributed. The 1931 rows total 31,915,779. The full table counts Warsaw once and pools Radom city and county.</p>
   <h3>How the boundaries line up</h3>
   <p>Tiles use the district reconstructions for ${anchor('https://data.atlasfontium.pl/layers/geonode:p_19210/metadata_detail','1921')} and ${anchor('https://data.atlasfontium.pl/layers/geonode:p_19320/metadata_detail','1932')}. A matching 1921 outline can also represent 1931. Circles sit inside their districts.</p>
   <p>Historic Tiles groups the displayed districts into 66 comparison areas using the 1932 edition. Districts that cross later boundaries are grouped together. Totals include whole returns for the selected districts.</p>
   <p>District reconstruction by the Tadeusz Manteuffel Institute of History, Polish Academy of Sciences and Warsaw University of Technology, via Atlas Fontium, ${anchor('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0')}. Outlines were reprojected, grouped and simplified for this map.</p>`:
   `<h3>One named group in each place</h3>
   <p>Table I.5 reports membership in the local Ladin, Mòcheno or Cimbrian language group. The ${anchor('https://www25.consiglio.provincia.tn.it/getFile?code=503300c00177e82168c9f48de672bb03&id=7929&type=allegato#page=37','2021 questionnaire')} was voluntary. Remaining residents include people who did not respond. It cannot be read as a count of Italian speakers. Provincial totals and the rest of the province are excluded.</p>
   <p>Tiles use ${anchor('https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units/local-administrative-units','Eurostat GISCO')} local units from 2011 and 2021. Historic Tiles pools Pozza and Vigo di Fassa in every earlier census for comparison with ${anchor('https://www.provincia.tn.it/News/Approfondimenti/I-ladini-di-Fassa','San Giovanni di Fassa after the 2018 merger')}. Other municipalities keep one 2021 footprint.</p>
   <p>Administrative boundaries © EuroGeographics for the administrative boundaries. For noncommercial use. ${anchor('https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units/local-administrative-units','Source and terms')}</p>`;
  modal('Sources and methods',`<p>${counts}.</p><div class="links">${links}</div>${tables}
   <p><a download href="${atlasPage(db.chapter,'','csv')}">Download the checked census rows (CSV)</a></p>
   <h3>Map credits</h3>${historicBorderCredits()}<p>Modern borders from the US Department of State. GeoNames and Natural Earth provide map context. ${anchor('https://peoples-of-europe.vercel.app/research-notes.md','Full credits and methods')}</p>`,undefined,'sources')
}
