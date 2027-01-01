function modal(title,html,width=730,tab=''){
  stop();closePops();hideSearch();$('hint').hidden=true;
  setDataTab(tab);
  $('modalHead').querySelector('h2').textContent=title;
  $('modalContent').innerHTML=html;$('dialog').style.width='min(94vw,'+(tab?1220:width)+'px)';
  localize($('dialog'));
  if(!$('dialog').open)$('dialog').showModal();
  if(tab&&(!$('dialog').contains(document.activeElement)||$('dataTabs').contains(document.activeElement)))$(tab).focus({preventScroll:true});
  $('dialog').scrollTop=0
}
const gistFiles={
 h80:['8_/8_MO_1865_1910_settlement.accdb','MO_1880_etnika_vallas_NEM ÖSSZEVONT'],
 h90:['8_/8_MO_1890%20telepules_horvat_nelkul_etnika_vallas.xls','1890 settlement workbook'],
 h00:['8_/8_MO_1865_1910_settlement.accdb','MO_NEP_1900 · population register and settlement identifiers'],
 h10:['8_/8_MO_1865_1910_settlement.accdb','MO_1910_TER_LAK_ETN_telepulesek'],
 hr:['13_HOR_1910_settlement.accdb','HOR_ETN_VALL_1910_POL_POLITIKAI_KOZSEGEK'],
 at:['15_/15_OMM-1910_3%20feladat.xlsx','1910 district workbook']
};
function recordNotes(p,r,outline=displayBoundary(p,r)){
 let [n,url]=source(r),s=r[2],m=r[1],diff=s==='vbh'&&r[0]===1992&&['Diosig','Mihai Bravu'].includes(p[0]);
 const extra=db.ext[s];
 const publication=communeUnits.has(r);
 const village=db.villageRefs.returns[p[6]+m],owner=db.villageRefs.owners[p[6]];
 const check=publication?null:r[0]===2002&&village?village:owner&&['h80','h90','h10'].includes(s)?owner.slice(2,4):null;
 let txt=publication?(s[0]==='v'?
 'The Összesen row for this municipality gives the full population. Varga labels mother tongue with a and nationality or origin with n. The 1850 table lists Székely and Saxon counts separately.':
 'The municipality heading on line '+r[5]+' of the Romanian census transcription gives the total. The following village rows are available separately in Tiles.'):
 sovietRegion(s)?esc(extra[5])+' '+esc(r[6])+' · '+anchor(extra[3],'Nationality table, row '+r[5])+' · '+
 anchor('https://github.com/ezsurka/peoplesofeurope/blob/main/work/research/geometry/soviet-sources.csv','Boundary sources and licences'):
 turkishProvince(s)?esc(extra[5])+' '+esc(r[6])+' · '+anchor(extra[3],'Language table, row '+r[5])+' · '+
 anchor('https://www.geoboundaries.org/api/current/gbOpen/TUR/ADM2/','2021 districts')+' · '+anchor('https://www.openstreetmap.org/copyright','© OpenStreetMap contributors, ODbL 1.0'):
 s==='wMD1930N'?esc(extra[5])+' '+esc(r[6])+' · '+anchor(extra[3],'Ethnodoc, workbook row '+r[5])+' · '+
 anchor('https://geo-spatial.org/vechi/download/romania-limitele-administrative-ale-jude-elor-interbelice-1930','1930 boundaries by Andrei Nacu')+' · '+anchor('https://creativecommons.org/licenses/by-sa/3.0/','CC BY-SA 3.0'):
 s==='wTR1927L'?esc(extra[5])+' '+esc(r[6])+' · '+anchor(extra[3],'Transcription, line '+r[5])+' · '+
 anchor('https://kentstratejileri.com/wp-content/uploads/2023/10/28-tesrinievvel-1927-umumi-nufus-tahriri.pdf#page='+(r[5]<176?155:521),'1927 census, Table IV')+' · '+anchor('https://www.geonames.org/','Seat coordinates © GeoNames'):
 czechDistrict(s)?esc(extra[5]+' '+r[6]+' · NAKI '+r[5])+'. '+anchor('https://www.arcgis.com/home/item.html?id=c2f19cd1146747a9a8daf5b900e7747b','Field definitions'):
 stateReturn(s)?esc(extra[5]+' '+r[6]):
 extra?.length>5?
 (esc(extra[5])+' '+(extra[4]==='western'?'The local census table lists this area on CSV row '+fmt(r[5])+'.':s.startsWith('tn2')?'The reference uses the municipal row for '+esc(r[6])+'.':s.startsWith('wCH')?'See the original language columns starting at row '+fmt(r[5])+' in the '+anchor('https://dam-api.bfs.admin.ch/hub/api/dam/assets/32067221/master','Swiss FSO CSV')+'. The boundary is keyed to the census year, municipality and canton.':s.startsWith('wAT01')?'See PDF page '+r[5]+'.':declaration(s)?'See page '+r[5]+' and the '+anchor(extra[6],r[0]<=1991?'ASTAT population table':'ISTAT population table')+'.':s.startsWith('wPL21')?'The return starts at row '+fmt(r[5])+' in the workbook.':extra[4]==='municipal'?'The original row is '+fmt(r[5])+'.':s==='wFI11rm'?'The record contains the municipality code in the original table.':s.startsWith('wGR')?'The first component is table row '+fmt(r[5])+'.':s==='wUA01'?'See line '+fmt(r[5])+' in the '+anchor('https://datatowel.in.ua/wp-content/pages/metro-ranges/lsetls.js','settlement file')+'.':'See line '+fmt(r[5])+' of the linked Population Statistics transcription. Suppressed cells are not reassigned to named groups.')):
 extra?(m==='U'?
 'The Austrian census grouped people by language in everyday use. Shares here use everyone enumerated. People outside the language categories remain separate.'+
 (extra[4]==='gal'||extra[4]==='buk'?' The 1900 municipality totals exclude separate estate rows. A missing language count stays unassigned.':' Foreigners form a separate category.')+
 (extra[4]==='cz'?' A 1910 municipality is placed using the cadastral concordance or a nearby matching town. The Czech column covers the historical Bohemian–Moravian–Slovak category.':' Place matching uses historical names and administrative geography. Judicial districts appear only when all component totals reconcile with the larger district.')+
 ' '+anchor('https://europeanpeoplesatlas.org/sources/austria-'+r[0]+'/','Original volumes')+' · scan image '+r[5]+'.':
 'Population Statistics is a secondary census transcription. See line '+fmt(r[5])+' of the linked HTML for the start of this return. The unit is a '+extra[2].toLowerCase()+'. Withheld categories remain in an undivided balance.'+
 (extra[4]==='yu'?' In the Yugoslav tables, Muslim can be a census nationality. The meaning and availability of identity categories changed over time. Some cities are sums of the urban parts listed in the same table.':'')+
 (s.startsWith('+XK')?' Participation was uneven. These are enumerated returns only.':'')+
 (s.startsWith('+MK')?' Coverage varies, particularly in 1991. Administrative records are kept separate in 2021.':'')):
 s.startsWith('ksh')?'KSH’s 2001 territorial volume republishes this '+(s==='ksh01'?'capital city':'county')+' return in table 1.1.9. '+
 (m==='L'?'Anyanyelv means mother tongue. ':'Nemzetiség is the census nationality question. ')+
 (r[0]===1970?'The published language counts exceed the population by 194 in Győr-Moson-Sopron and 921 in Zala. The regional Serbian column totals 7,989 and the national figure is 11,177. The atlas shows the remaining population after subtracting the six unaffected columns. This includes Croatian and Serbian speakers and people outside those categories. ':'Other is the population outside the groups itemized in the table. ')+
 (s==='ksh01'?'Greater Budapest under Regional History retains the separate Kocsis series. ':'The reference outline comes from Eurostat’s 2010 NUTS 3 layer. ')+anchor(countyTable('00'),'National totals'):
 s==='bk'?'Ella Kalmár’s study distinguishes Budapest from the municipalities added in 1950. These are counts by mother tongue. The separate column for people able to speak Hungarian is excluded. Table 5/a reports a different total for 1900 than the narrower series in Kocsis’s Table 1.':
 s==='bg'?'Károly Kocsis reports mother tongue on the enlarged city boundary. In 1950 the city absorbed its surrounding municipalities. Use Regional History → Greater Budapest for the enlarged area back to 1880.':
 s.startsWith('tk')?('The TK Institute for Minority Studies publishes this locality series. Row '+r[5]+' in its table gives the population and categories. '+({
  sk:'A marks mother tongue and N marks nationality. Czechoslovak is the interwar category. From 1970 the authors group Ruthenians with Ukrainians, and Czechs with Moravians and Silesians.',
  va:'The compiler combines several smaller South Slavic groups. The 1921 and 1931 language tables use collective categories. From 1971 the Ruthenian column includes Ukrainians.',
  uk:'A marks mother tongue and N marks nationality. The source combines Ruthenians with Ukrainians. The atlas excludes the compiler’s 1989 and 2001 nationality estimates and keeps the separate 2001 language return.',
  si:'The 1900 table includes Slovene speakers in Other. The 1921 and 1931 language columns group Serbs and Croats. The last detailed settlement year is 1991.'
 })[s.slice(2,4)]+' '+anchor(tk+study(s)[3],'Read the compiler’s notes')+' · '+anchor(tk+study(s)[2],'Study overview')):s==='at'?'The Austrian census asked about language in everyday use. Shares use the Austrian citizens reported in this district. Foreign nationals are outside this denominator. Some columns combine languages. The symbol sits inside the district and describes the whole unit.':
 interwarScans[s]?'The Royal Hungarian Central Statistical Office recorded the population present by mother tongue. Table '+r[8]+' supplies the eight language columns. The separate count of people who could speak Hungarian is excluded. '+
 (s==='h30'?'This edition combines Bunjevci, Šokci and related groups. ':'This edition records Ruthenian separately. ')+
 'The settlement name and reference boundary come from the '+anchor(gist,'1910 GISta register')+'. Boundaries may have changed. The linked scan shows the original return.':
 s==='h41'?'The Royal Hungarian Central Statistical Office published provisional city returns for 1941 in the 1942 yearbook. '+
 (m==='L'?'Table 12 counts mother tongue. The Yiddish or Hebrew column combines both languages. ':'Table 13 records nationality. Jewish is the category in this table. ')+
 'The combined group includes Bunjevci, Šokci, Dalmatians and Illyrians. Each group counts once. '+(r[6]==='Komárom'?'Komárom includes both banks of the Danube. ':'')+
 'The map uses the 1910 city outline.':
 s==='hr00'?'The Royal Hungarian Central Statistical Office counted the population present, including military personnel. It reported one combined Serbian and Croatian language column. Map names follow the reference gazetteer. The atlas combines earlier returns for Karlovac and Slatina on the corresponding 1910 outlines. '+anchor(census1900+'#page='+r[5],'KSH Library · volume I, PDF page '+r[5])+'.':
 s==='h00'?'The Royal Hungarian Central Statistical Office counted the population present, including military personnel. The eight mother-tongue columns exclude the separate count of people who could speak Hungarian. The atlas uses the printed figures when they differ from the GISta register. The scan was machine-read with arithmetic checks and manual review of exceptions. '+anchor(census1900+'#page='+r[5],'KSH Library · volume I, PDF page '+r[5])+'.':
 s[0]==='h'?'The Hungarian census recorded mother tongue. The 1880 and 1890 tables use GISta’s 1910 settlement IDs. Where municipalities merged, the combined count can differ from other local histories. The 1880 return keeps people unable to speak in a separate category. In 1910, subgroups of “other” are shown only when their sum reconciles.':
 s[0]==='v'?'The numbered locality in the county volume supplies this observation. The author marks mother tongue with a and nationality with n. The 1850 table identifies Székely and Saxon counts separately. Below the main columns, the remaining groups are subsets of the published other total. The atlas subtracts each published subgroup once. Suppressed and undetailed counts stay in the balance. The author reconstructed some small counts in 2002.':
 'The local table is a secondary transcription of census data. Dashes contribute no counts. Asterisks and ellipses indicate unavailable details. For exclusive responses the balance stays undivided. See the table for exact category wording.';
 modal(formatPlace(p)+' · '+r[0],`<h3>${question(r)}</h3><p>${publication?'Municipality':noteBySrc(s)} · ${fmt(r[3])} ${s==='at'?'Austrian citizens':'people'}</p><p>${anchor(url,esc(n))} ${icon('external')}</p>
 <p>${txt}</p>
 ${s==='h30'&&p[6]==='M2404000'?'<p>The Romanian count of six is confirmed by subtracting Csongrád from the two-city subtotal on printed page 161.</p>':''}
 ${s==='h20'&&p[6]==='M1403000'?'<p>On page 75 the county and the only surrounding district give the city counts by subtraction, including 17,463 Hungarian and 59 other speakers.</p>':''}
 ${s==='h20'&&p[6]==='M1107024'?'<p>The Novai district subtotal and the other 50 communes on pages 65–67 give 1,755 Hungarian speakers in Lenti.</p>':''}
 ${s==='h20'&&p[6]==='M3607003'?'<p>The subtotal on page 117 confirms 9 Slovak and 2 other speakers.</p>':''}
 ${s==='h30'&&p[6]==='M0802003'?'<p>The district total on pages 111–113 confirms 9 other speakers.</p>':''}
 ${check?`<p>${anchor(kia+'erd2002/'+check[0]+'etn02.pdf#page='+check[1],'Varga · '+county[check[0]]+' · p. '+check[1])} · ${r[0]===2002?'Village listed under its commune at the time. The population and disclosed counts agree with the 2002 table.':'Both village names, the 1910 total and the Romanian, Hungarian and German counts agree with GISta. The area history follows the village’s administrative link.'}</p>`:''}
 ${p[6]==='M3709006'?`<p>${anchor(kia+'erd2002/bhetn02.pdf#page=135','The Bihor tables')} list Sântandrei and Palota separately. In 1930 the Sântandrei historic area combines 4,262 residents of Sântandrei with 620 of Palota. ${anchor('https://www.ebihoreanul.ro/stiri/iosia-de-altadata-cum-a-ajuns-iosia-din-sat-mosie-si-colonie-a-oradiei-cartierul-in-plina-dezvoltare-de-azi-foto-164031.html','Ioșia’s history')} documents a boundary change but does not quantify its effect.</p>`:''}
 ${outline?`<p>${esc(geometryDetails(outline,r))}</p>`:''}
 ${cautions(p,r)?`<p class="caution">${esc(cautions(p,r))}</p>`:''}
 ${extra?.[4]==='yu'&&[1961,1971,1981].includes(r[0])?`<p>${anchor('https://publikacije.stat.gov.rs/G'+r[0]+'/Pdf/G'+r[0]+'4001.pdf','Federal census volume · '+r[0])}</p>`:''}
 ${gistFiles[s]?`<p style="overflow-wrap:anywhere">${anchor('https://www.gistory.hu/docs/'+gistFiles[s][0],'Download source file')} · ${esc(gistFiles[s][1])}</p>`:''}${r[6]?`<p>${esc(r[6])}</p>`:''}
 ${diff?`<p><b>Transcription difference.</b> ${anchor(db.poplinks.RO1992,'The second table')} places two people in the ${p[0]==='Diosig'?'German instead of the Roma':'Roma instead of the German'} column. This view follows Varga, page 74. Both tables agree on the total.</p>`:''}
 ${s.startsWith('RC')?'<p>This return uses 1992 commune boundaries. A commune can include several villages.</p>':''}
 <p>${coords(p.x,p[4])} · ${esc(p[6])}${p[7]?' · '+anchor('https://www.geonames.org/'+p[7]+'/','GeoNames '+p[7]):''}</p>
 <p>Settlement limits, names and the census question can change. Matching records by place does not establish a constant area or explain a change in composition.</p>
 <button class="switch" id="toSources">All sources and methods ${icon('right')}</button>`,580);
 $('toSources').onclick=()=>sources()
}
function railwayCredits(){
 return `<p><b>Railways</b> show approximate routes built by the end of the selected year or window. For example, 1910–1920 includes tracks documented by 1919. Closures do not remove tracks. Coverage varies and gaps can occur where surveys meet.</p>
 <p>From 1917 the historic Kingdom of Hungary and Croatia-Slavonia use Zsuzsa Frisnyák’s ${anchor(gist,'GISta Hungarorum')} railway map (OTKA K 111766, CC BY-NC). Her ${anchor('https://timelord.blog.hu/2018/01/17/elkeszult_magyarorszag_vasuttorteneti_alapterkepe','reconstruction from the 1917 timetable')} documents which lines existed then. Earlier years use the dated European map.</p>
 <p>Italy uses ${anchor('https://data.mendeley.com/datasets/rjwccjgy7z/1','Italian railway development, 1839–1913')} by Carlo Ciccarelli and Peter Groote (CC BY 4.0). Both national surveys replace the earlier linework within their historic borders. The atlas projects and simplifies the routes and adds later dated lines.</p>
 <p>${anchor('https://icr.ethz.ch/data/rshapes/','RShapes 1.0')} by Carl Müller-Crepon and Luc Girardin supplies European lines dated 1834–1921, digitized from maps by Bernard and Raymond Cima. The atlas simplifies and projects these lines under ${anchor('https://creativecommons.org/licenses/by-nc-sa/4.0/','CC BY-NC-SA 4.0')}. See Cederman, Girardin, Müller-Crepon and Pengl (2025), <i>Nationalism and the Transformation of the State</i>.</p>
 <p>Additional dated lines come from ${anchor('https://www.openhistoricalmap.org/copyright','OpenHistoricalMap contributors')} (public domain and CC0). Coverage is partial after 1921 and in England and Wales at earlier dates.</p>`
}
function historicBorderCredits(){
 const cc=anchor('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0');
 return `<p>${anchor('https://peoples-of-europe.vercel.app/historic-border-sources.csv','Border sources by country and year (CSV)')} lists the lines used and the alternatives they replaced. See the ${anchor('https://github.com/ezsurka/peoplesofeurope/blob/main/work/Historic-borders.md','source review')} for dates and limitations.</p>
  <p><b>European state borders.</b> ${anchor('https://github.com/acdh-oeaw/histogis-data/tree/60c7453a5ebbf276fe7af3f975f6db2b519c1f08','HistoGIS')} (Antonia Dückelmann and Peter Paul Marckhgott-Sanabria, Austrian Academy of Sciences, ${cc}) supplies the 1850, 1880 and 1881 maps and dated European borders in 1886–1917, with selected sections in 1918–1919. Both ${anchor('https://histogis.acdh.oeaw.ac.at/shapes/shape/detail/9949','earlier')} and ${anchor('https://histogis.acdh.oeaw.ac.at/shapes/shape/detail/9950','later')} Austria-Hungary outlines are used. Shared paths were extracted from the source polygons.</p>
  <p><b>Eastern Austria-Hungary.</b> The Galician stretch facing Russia (1880–1917) follows the 1910 districts of ${anchor('https://doi.org/10.7910/DVN/PXDP41','Ostafin et al.')} (2021, CC BY). The Hungarian stretch facing Romania (1888–1917) follows the 1910 counties of ${anchor(gist,'GISta Hungarorum · OTKA K 111766')} (CC BY-NC). The map uses the outer edges of these districts and counties where the dated state outlines agree across years. Local changes between surveys may be missing.</p>
  <p><b>Interwar borders.</b> Land outlines follow the districts of Poland in ${anchor('https://data.atlasfontium.pl/layers/geonode:p_19210/metadata_detail','1921')} and ${anchor('https://data.atlasfontium.pl/layers/geonode:p_19310/metadata_detail','1931')} (Atlas Fontium, Institute of History of the Polish Academy of Sciences and Warsaw University of Technology, ${cc}) and ${anchor('https://rohgis.ro/judete_plasi_1930/','Romania’s 1930 counties')} (Andrei Nacu and Cezar Buterez, RoHGIS, ${cc}). Reuse in 1921–1937 for Poland and 1929–1938 for Romania follows matching CShapes boundaries. Small changes between surveys may be absent.</p>
  <p><b>Divided Germany.</b> The 1945–1989 line follows the year-end district boundaries in ${anchor('https://gdz.bkg.bund.de/index.php/default/digitale-geodaten/verwaltungsgebiete/verwaltungsgebiete-historisch-vg-hist.html','VG-Hist')}. The first four years show occupation zones. The West Berlin outline from 1948 shows the administrative perimeter. Districts were combined and reprojected. © ${anchor('https://www.bkg.bund.de','BKG')} (2026) ${cc}, ${anchor('https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg-hist.pdf','Datenquellen')}.</p>
  <p><b>Other borders.</b> ${anchor(csurl,'CShapes 2.0')} by Schvitz et al. supplies the 1886–2019 year-end reference and remaining lines under ${anchor('https://creativecommons.org/licenses/by-nc-sa/4.0/','CC BY-NC-SA 4.0')}. Some wartime changes, including the 1941 frontier in Northern Transylvania, are absent. From 2020 onward the map shows modern borders only.</p>`
}
function sources(section='data'){
 withDataIndex('sources',info=>sourceNotes(info,section))
}
function sourceNotes(db,section){
 if(db.chapter)return chapterNotes();
 const {records:total,places:count,years}=db.dataIndex;
 const b=(id,n)=>`<button data-section="${id}" aria-pressed="${id===section}">${n}</button>`;
 let html=`<div class="sourceSections">${b('data','Census data')}${b('limits','Census years')}${b('map','Map credits')}</div>`;
 const distinct=[...new Map(Object.values(db.ext).map(v=>[v[3],v])).values()];
 const newLinks=classList=>distinct.filter(a=>classList.includes(a[4])).map(a=>anchor(a[3],a[3].split('/').pop().replace(/\.(htm|csv|zip)$/,'').replaceAll('-',' '))).join('');
 const pubLinks=Object.entries(db.poplinks).map(([k,url])=>anchor(url,continents[k.slice(0,2)]+' '+k.slice(2,6)+(k.endsWith('L')?' · language':k.startsWith('RC')||k==='RO2021'?' · communes':''))).join('');
 if(section==='data')html+=`
 <p>${fmt(total)} census records across ${fmt(count)} mapped places and reporting units. Select a symbol, then open its source notes to check the original table.</p>
 <p>The map starts in former Austria-Hungary, Romania, Moldova and the Balkans, including Slovenia, the Greek islands and East Thrace. A census that overlaps this region is included across its full reporting area. Unlocated or conflicting records stay in the sources. Alternate tables can overlap and should be read separately.</p>
 ${location.protocol==='file:'?'':'<p><a href="/dataset-audit.csv" download>Dataset selection (CSV)</a> · <a href="/source-rows.csv" download>Source index (CSV)</a> · <a href="/source-rows.zip" download>Source rows for tables with mapping gaps (ZIP)</a></p>'}
 <p>${anchor('https://github.com/ezsurka/peoplesofeurope/tree/main/work/research/rosters','Full census tables and checks')} include places outside the map and returns without a verified location.</p>
 <h3>Regional comparisons</h3><p>${anchor(atlasPage('districts','districts-1931-historic'),'Poland by district · 1921 and 1931')} and ${anchor(atlasPage('trentino','trentino-2021-historic'),'Trentino · 2001, 2011 and 2021')} have separate timelines. Both maps offer all three views.</p>
 <h3>Hungary and the Habsburg lands</h3>
 <p>${anchor(gist,'GISta Hungarorum · OTKA K 111766')} supplies the 1910 geography, the Hungarian settlement tables for 1880, 1890 and 1910, and the 1910 Croatian-Slavonian and Cisleithanian returns. Adapted under CC BY-NC. The project identifies the historical census publications and its administrative crosswalks.</p>
 <div class="links">${[['8_/','Hungary'],['13_HOR_1910_settlement.accdb','Croatia-Slavonia · Access'],['15_/15_OMM-1910_3%20feladat.xlsx','Austria · Excel'],['1_MO-HOR_Shp/','Settlement geography'],['3_OMM_Shp/','District geography']].map(([p,n])=>anchor('https://www.gistory.hu/docs/'+p,n)).join('')}</div>
 <p><b>Hungary · 1900.</b> The ${anchor(census1900,'Royal Hungarian Central Statistical Office, volume I')} lists the population present by mother tongue. The ${anchor(scan1900,'archived scan')} supplies the figures for 3,907 additional places. The atlas checks the eight language columns against population totals, retains the separate Budapest series and uses the GISta register to group settlements on 1910 outlines. Printed pages are listed with each record. Machine transcription and changes to municipal boundaries can introduce errors.</p>
 <p><b>Albania · 2011 and 2023.</b> The ${anchor('https://pop-stat.mashke.org/albania-ethnic-comm2011.htm','2011 ethnicity')} and ${anchor('https://pop-stat.mashke.org/albania-lang-comm2011.htm','mother tongue')} tables identify 373 local units. A marker uses a verified settlement location or a point inside the census boundary. The 12 published county totals support comparison with ${anchor('https://pop-stat.mashke.org/albania-ethnic2023.htm','2023 ethnicity')} and ${anchor('https://pop-stat.mashke.org/albania-lang2023sl.htm','language usually spoken at home')}. Historic Tiles uses the same county outline in both years. Some 2011 cells were withheld. Participation varied. See INSTAT’s ${anchor('https://www.instat.gov.al/media/3058/main_results__population_and_housing_census_2011.pdf#page=72','2011 results')} and ${anchor('https://instat.gov.al/media/13787/cens-2023.pdf#page=75','2023 results')}. Boundaries © INSTAT via ASIG and ${anchor('https://www.mygeocode.com/download/albania/statistics/','My Geocode')}, ${anchor('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0')}. Simplified for display and grouped by county.</p>
 <p><b>Bulgaria · 1956.</b> Both tile maps show the ${anchor('https://pop-stat.mashke.org/bulgaria-ethnic1956reg.htm','13 census districts')}. Each total agrees with ${anchor('https://www.nsi.bg/sites/default/files/files/publications/God1958.pdf#page=35','statistical yearbook table 5')}. The ${anchor('https://www.arcgis.com/home/item.html?id=10572629250b41ff91085f3fa2ce47ec','1951–1959 district layer')} approximates the boundaries. Pie charts show a separate selection of ${anchor('https://pop-stat.mashke.org/bulgaria-ethnic1956.htm','44 towns')}.</p>
 <p><b>Bulgaria · 2011 and 2021.</b> The ${anchor('https://pop-stat.mashke.org/bulgaria-ethnic-loc2011.htm','2011 census table')} provides 5,114 located settlements. Seven further returns for 95 people are included in the municipal totals in Historic Tiles. The ${anchor('https://pop-stat.mashke.org/bulgaria-ethnic2021.htm','2021 table')} covers all 265 municipalities. Historic Tiles groups these municipalities into 16 districts based on 1926. Sarnitsa and Velingrad stay together. The 1926 language table covers the districts. The 1956 city returns alone fall below the reporting minimum. See the ${anchor('https://www.nsi.bg/census2011/npdocs/census2011final.pdf','2011')} and ${anchor('https://www.nsi.bg/file/24017/Census2021_ethnos-1.pdf','2021 national results')} for the census questions.</p>
 <p><b>Croatia-Slavonia · 1900.</b> The ${anchor(census1900+'#page=258','1900 census, pp. 458–483')} lists 533 returns including the four independent cities. The CSV keeps each line. The map uses 1910 political communes as geographic references. It omits Pračno and keeps five returns with uncertain boundaries in Pie Charts alone.</p>
 <p><b>Hungary · 1920 and 1930.</b> The KSH Library’s census volumes for ${anchor(interwarScans.h20,'1920 (MSK 69)')} and ${anchor(interwarScans.h30,'1930 (MSK 83)')} supply 2,999 and 2,965 additional local returns. The sum of the eight mother-tongue columns agrees with each printed population. The atlas links these entries to 1910 GISta settlements. Coverage is partial. Unresolved returns are omitted. Select a settlement to open its source page.</p>
 <p><b>Hungary · 1941.</b> The ${anchor(scan1941,'1942 Hungarian Statistical Yearbook')} lists provisional mother tongue and nationality counts for 21 cities in tables 12 and 13. Both sets of columns add up to 2,537,287 people. The atlas retains 19 existing observations with matching population totals and adds the 23 missing ones. The city outlines date to 1910.</p>
 <p><b>Hungary · 1960 to 1990.</b> ${anchor(countyTable('00'),'KSH’s 2001 census, territorial volumes, table 1.1.9')} supplies the county and capital totals. The map uses ${anchor('https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units/territorial-units-statistics','Eurostat GISCO 2010 county outlines')} and Budapest’s municipality. Only mother tongue is available for 1970. Two inconsistent language columns are grouped into the remainder. For earlier national totals, including 1941 and 1949, open Regional History and choose Hungary.</p>
 <h3>Galicia and Bukovina · 1900, Austrian lands · 1910</h3>
 <p>The <em>Gemeindelexikon</em> and <em>Spezialortsrepertorium</em> report language of daily use. Adapted from ${anchor('https://europeanpeoplesatlas.org/sources/','Peoples of Europe (europeanpeoplesatlas.org)')} under ${anchor('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0')}. We matched and filtered local returns and kept foreigners separate. ${anchor('https://europeanpeoplesatlas.org/sources/austria-1900/','1900 scans')} · ${anchor('https://europeanpeoplesatlas.org/sources/austria-1910/','1910 scans')}.</p>
 <p>In Bohemia and Moravia, modern parcels (© ČÚZK) approximate 1910 municipal boundaries. The panel identifies this approximation even in 1910. In Galicia, mapped areas use the ${anchor('https://doi.org/10.7910/DVN/PXDP41','1910 cadastre, Ostafin et al.')} (2021, CC BY). The 1900 census is shown at its own date.</p>
 <details><summary>Open local transcription files</summary><div class="links">${anchor('https://files.europeanpeoplesatlas.org/datasets/bohemia-1910-part1of2.zip','bohemia 1910 part1of2')}${newLinks(['alps','gal','buk','cz','court'])}</div></details>
 <h3>Yugoslavia and the Balkans</h3>
 <p>${anchor('https://pop-stat.mashke.org/','Population Statistics')} compiled the 1921, 1948 and 1953 local administrative tables, settlement returns for 1961–1991 and later national censuses. A locality and the commune bearing its name can have different boundaries. Muslim is a historical nationality category in several of these tables. No religion table was converted to ethnicity.</p>
 <p>For comparison see the federal settlement volumes for ${[1961,1971,1981].map(y=>anchor('https://publikacije.stat.gov.rs/G'+y+'/Pdf/G'+y+'4001.pdf',String(y))).join(', ')}, ${anchor('https://popis.gov.ba/','Bosnia and Herzegovina’s census maps')}, ${anchor('https://www.nsi.bg/index.php/infostat/2025','Bulgaria’s 2021 municipal tables')}, ${anchor('https://makstat.stat.gov.mk/PXWeb/pxweb/en/MakStat/MakStat__Popisi__Popis2021__NaselenieVkupno__PodatociNaselenie/T1503P21.px/','North Macedonia’s 2021 settlement table')} and ${anchor('https://monstat.org/eng/novosti.php?id=4012','Montenegro’s 2023 census definitions')}. Greek dots represent selected municipalities, Bulgarian dots represent towns in 1926 and 1956, settlements in 2011 and municipalities in 2021.</p>
 <details><summary>Open Yugoslav returns</summary><div class="links">${newLinks(['yu'])}</div></details>
 <details><summary>Open additional national tables</summary><div class="links">${newLinks(['pop','gr'])}</div></details>
 <h3>Budapest and the 1950 boundary change</h3>
 <p>${anchor(kalmar+'#page=308','Ella Kalmár, A „statisztikai” Nagy-Budapest')} (2002), Tables 5 and 5/a. These distinguish Budapest and the surrounding municipalities. ${anchor(kocsis+'#page=20','Károly Kocsis, Földrajzi Értesítő 43')} (1994), Table 3, gives the enlarged area for 1880–1990. Regional History retains that entire series. From 1960 through 1990 the map uses KSH’s territorial volumes for Budapest and all 19 counties.</p>
 <h3>Two checks in Bihor</h3>
 <p>The ${anchor(kia+'erd2002/bhetn02.pdf#page=135','Sântandrei and Palota tables')} give 1,881 and 643 residents in 1910. The Sântandrei historic area includes both villages. Its name matches the local Sântandrei tile even though a larger part of that tile overlaps Oradea. In 2002, ${anchor(kia+'erd2002/bhetn02.pdf#page=25','Tămășeu')} still appears under Biharia. Its 1,020 residents bring the total for the four villages of today’s commune to 2,010.</p>
 <h3>Transylvania, 1850–2002</h3>
 <p>Árpád E. Varga, ${anchor(kia+'erd2002.htm','Erdély etnikai és felekezeti statisztikája')}. These county tables distinguish mother tongue (a) from nationality (n). The atlas uses numbered places, excludes subtotals and most component settlements, and preserves separate returns when both measures exist.</p>
 <details><summary>Open a county PDF</summary><div class="links">${Object.entries(county).map(([k,n])=>anchor(kia+'erd2002/'+k+'etn02.pdf',n)).join('')}</div></details>
 <h3>Four more settlement series, 1900–2021</h3>
 <p>The TK Institute for Minority Studies publishes the compilations of László Sebők and, for Slovakia, László Gyurgyík and László Sebők. Each mapped return links to the table row. Only selected years are available in each territory. The 1989 and 2001 Transcarpathian nationality reconstructions are excluded.</p>
 <div class="links">${Object.values(studies).map(([name,author,path])=>anchor(tk+path,name)).join('')}</div>
 <h3>Local and municipal returns, 1930–2022</h3><p>${anchor('https://pop-stat.mashke.org/','Population Statistics of Eastern Europe and former USSR')} provides transcriptions of census tables. These extend the series outside Transylvania and into recent censuses. Where the returns coincide, the Hungarian project and Varga take precedence.</p>
 <details><summary>Individual tables and census documentation</summary><div class="links">${pubLinks}</div>
 <p>Read the official methodology for ${anchor('https://www.recensamantromania.ro/rezultate-rpl-2021/rezultate-definitive-caracteristici-etno-culturale-demografice/','Romania')}, ${anchor('https://nepszamlalas2022.ksh.hu/media/HCSO_census_2022_english.pdf','Hungary')}, ${anchor('https://csu.gov.cz/explanatory-notes-the-census-2021-results','Czechia')}, ${anchor('https://www.scitanie.sk/storage/app/media/dokumenty/SODB_Narodna_analyticka_sprava.pdf','Slovakia')} and ${anchor('https://popis2022.stat.gov.rs/en-US/5-vestisaopstenja/news-events/20230428-konacnirezpopisa','Serbia')}.</p></details>
 <h3>Austria in 2001</h3>
 <p>Statistics Austria’s provincial reports record everyday language in all nine provinces. Burgenland and Carinthia show municipalities, Vienna shows city districts and the other provinces show political districts and statutory cities. A joint answer with German is counted with the other language.</p>
 <h3>Local tables and surveys</h3>
 <p>Poland’s 2021 census allows multiple answers and publishes categories with at least ten respondents in a municipality. The Ukrainian 2001 table groups mother tongues other than Ukrainian and Russian. South Tyrol’s language survey gives proportions of valid declarations. Its separate population totals come from ASTAT and ISTAT.</p>
 <details><summary>Open the additional tables</summary><div class="links">${Object.entries(db.ext).filter(([id,a])=>a.length>5).map(([id,a])=>anchor(a[3],esc([a[1],a[0],db.tableTitles[id]].filter(Boolean).join(' · ')))).join('')}</div></details>
 <h3>The printed maps and regional histories</h3><p>Károly Kocsis, András Bognár and Saša Kicošev, ${anchor(original+'indexMAPe.html','Series of Ethnic Maps of the Carpatho-Pannonian Area')}, 1997–2005. The 1992 Transylvania sheet inspired the population symbols. Regional History uses figures from eight supporting tables. ${anchor(original+'ethnicMAP/001_session_e.html','Read the Transylvania commentary')}.</p>
 <div class="links">${[['Cpage_ROM','1992 sheet'],['map_001_ROM','1495 reconstruction'],['map_002_ROM','1910 language map'],['map_003_ROM','1992 ethnic map']].map(([file,n])=>anchor(original+'ethnicMAP/images/'+file+'.jpg',n)).join('')}</div>`;
 if(section==='limits'){
  html+=`<h3>How to read the map</h3>
  <p>Five-, ten- and twenty-year windows start on the first date and end just before the second. For example, 1990–2000 includes the returns from 1990 through 1999. The default is ten years. Each place shows its latest matching return. Selecting a history bar keeps the window and prioritizes that census where available. Select the dates beside the play button to change the window size, shift it or choose a single year. The borders follow the focused census or the last census date in the window. Place histories and CSV files keep the original dates. Blank areas can reflect missing census records or missing geometry.</p>
  <p>At a given zoom and circle scale, twice the recorded population means twice the disk area. This applies to every place, including the selected place and districts with dashed rings. Zoom in to separate villages, or reduce Circle scale under Map layers to see around large cities. The legend shows examples at the current scale. Wider views hide some overlapping points and labels.</p>
  <p>Pie Charts divide each circle into group shares. Select a group to focus on its share. Select it again to restore the full composition.</p>
  <p><b>Tiles</b> keep published totals together. When a matching census map is available, the atlas uses its boundaries. For settlement returns, a survey must have data for at least 75% of its tiles in the reporting area to qualify. Among fallback surveys, the finest qualifying grid wins. Repeated questions and dates count once per tile. A sparse survey falls back to a coarser grid. Pie Charts show the individual returns.</p>
  <p>The automatic map joins older tiles when the census explicitly includes them in one return. For example, the ${anchor(kia+'erd2002/aretn02.pdf#page=2','Arad tables, pp. 2–3')} show four former settlements in Arad by 1977. A place with its own return keeps its own tile. In other gaps, diagonal stripes show the same year’s historic area mix for the same question. The atlas cuts out all independently drawn land first. Select stripes to inspect the historic result. They add no local population, point, chart entry or CSV row.</p>
  <p>Linked identifiers and nearby names take priority over coordinates. The atlas checks full names within 10 km, first exactly and then without accents. Remaining points join the polygon containing them. Each entry contributes once. The chart follows the selected tile’s geometry. A larger municipality with the same name has a separate series.</p>
  <p><b>Countries</b> in Regional History places a census or register total at one point per reporting territory. School registers count pupils only. The 1996 Yugoslav register counts refugees who registered in Serbia and Montenegro. Dudelange in 1941 covers surviving cards from a register under Nazi occupation. Vatican City counts Swiss Guard recruits by the language of their oath at a single ceremony. The separate <b>Surveys &amp; rates</b> map shows percentages. Yugoslavia in 2000 covers only internally displaced people in Serbia and Montenegro. Doncols and Sonlez compare the local bilingual Walloon group in two Luxembourg villages in 1880 and 1980. The earlier figure is a reconstruction. Prizren in 1887 compares two Orthodox house counts and excludes other communities. Finistère in 1890 covers interpreter requests among 300 people appearing in court. Porto in 1955 covers Portuguese as mother tongue at one school. Aabenraa in 1925 shows the percentage of families who spoke German. Bas-Rhin, Haut-Rhin and Moselle report the share who could speak French in 1931, 1936 and 1946. Denmark’s 1950 poll asked about answering a visitor in English. A 1971 survey in the Tønder area asked about daily use of German with close family. Select a ring to check the question and who participated. In 1962 five countries asked about foreign languages understood. The 1987 figures show self-reported ability to converse in English as a foreign language in ten countries. Belgium in 1970 asked about the head of household. Belgium, Ireland and Luxembourg in 1973 asked about household language. The Dutch reference point covers Franeker pupils in 1955, a national sample in 1962 and Friesland in 1967.</p>
  <p>Italy’s national percentages are separate from the counts for Trieste, Venezia Giulia and Zara, and South Tyrol. The earliest percentages cover one language group or the households recorded in a special inquiry. In 1988 and 1995 you can switch between two national questions for the same year.</p>
  <p>Most surveys ask about first language. The ethnic affiliation surveys cover different groups. Check the sample in each panel. In Kosovo in 2009 the percentages describe household members. In North Macedonia in 2011 and 2018 they describe household heads. Norway in 2021 covers home language use by fifth graders, Switzerland in 2024 covers weekly language use and Bosnia and Herzegovina in 2023 covers ethnic affiliation. Answers could overlap in Franeker, the 1962 survey, Switzerland, Andorra, the 2023 and 2024 urban Belarus surveys and Eurobarometer 2005 and 2012. Eurobarometer 2023 shows the first answer only.</p>
  <p><b>Regional History</b> also uses totals from 14 published series on 13 territories. Choose Present territories or Historical territories for two layouts with shared edges. A region keeps its outline through time. Historical Transylvania uses the 15 eastern counties as an approximation. The historical layout also includes Greater Budapest. Regions without a census return for the chosen date and question stay blank. Estimates, early enumerations and returns with an unclear basis remain in Regional tables.</p>
  <p><b>Historic Tiles</b> compare one reference area through time. When the scale changes, whole later units can represent an earlier district. This is how the atlas compares Serbia’s 1900 districts and parts of the 1897 census, including Warsaw. The earlier and later shapes must cover at least 80% of each other for new district links. Land coverage describes the fit. Population counts always come from the census.</p>
  <p>A published total for the same area, year and question takes priority over its village breakdown. Verified membership takes priority over geometry. <span>${esc(namesakeRule(db.dataIndex.namesakeKm))}</span> Remaining tiles follow the largest overlap. <span>${esc(historicCoverageRule())}</span> Unreported residents are never estimated.</p>
  <p>With automatic boundaries, Historic Tiles joins the polygons shown in Tiles for the same dates and filters. Striped areas supply land only. The figures keep their census dates. Oradea’s 1948 population appears on the same village grid as its neighbors in the 1940–1950 window. Independent datasets can meet at a frontier. Unreported areas remain blank. If the survey surrounds one reported town with a closed gap, the shared edges can supply an inferred boundary. A marker keeps a separate return accessible when it has no polygon of its own. Choose <b>Reference area</b> under <b>Map layers</b> to keep outlines fixed across years.</p>
  <p>Where no dated local tile matches, the atlas uses the original reporting unit or its administrative link. This is a geographic approximation. Whole counties cannot be broken down into municipalities without local data. Use Tiles to see their original totals.</p>
  <p>In Romania, the reference uses 2021 GISCO municipalities. ${anchor(kia+'erd2002/hretn02.pdf#page=61','Varga’s Harghita tables, p. 61')} place Delnița and Șoimeni with Păuleni-Ciuc. Detached parcels near Agăș cannot transfer their residents. The ${anchor(kia+'erd2002/hretn02.pdf#page=87','Tulgheș total on p. 87')} records 4,659 residents in 1966. At Oradea, the ${anchor(kia+'erd2002/bhetn02.pdf#page=2','Bihor tables, pp. 1–3')} document the incorporation of Episcopia Bihorului and Seleuș by 1956.</p>
  <p>A single census map can cross a present-day border. For example, the 1910 survey around Kazár continues across today’s Hungary–Slovakia border. When separate datasets meet on borrowed outlines, the atlas uses the modern boundary to separate them. Join tiles can color remaining gaps from neighbors on the same side. These colors add no population. Dashed historical borders are a visual guide.</p>
  <p>For example, Borod in 1900 has five village returns. Their total is 4,715. Gepiu and seven other villages form the larger Cefa comparison. In 1910 those eight tiles have 9,952 residents. The ${anchor(kia+'erd2002/bhetn02.pdf#page=49','Bihor tables')} also include 298 residents of Tiszaradványpuszta in their retrospective total. That land was part of the Geszt tile.</p>
  <p>Dotted lines mark all local tile boundaries. The panel identifies the reference year. Blank areas lack a usable mapped return. Striped bars indicate partial coverage or a change of reporting area. A source may cover a different territory. Totals combine one date and question at a time. Published percentages are weighted by population.</p>
  <p>In years with parallel questions, the default shows ethnicity or nationality first. Use Map layers to limit the view to language. The timeline follows the map. It skips dates with no visible locations or filled areas for the chosen measure. Panning keeps your current date until you step forward or back. The history chart spaces recorded censuses equally and shows partial returns with stripes. Named groups keep the same order across years and measures. Where the source uses Ruthenian / Ukrainian, that label stays beside the separate Ruthenian and Ukrainian categories in the stack. When Other rises by at least 10 percentage points and one group falls by a similar amount, the gray band can move beside that group. Its label and value stay unchanged. This visual alignment does not identify anyone’s ethnicity. Select a bar for its exact year. Use the small play button beside Through time to skip years with no return for that place. Underlined bars mark language questions. In multiple-response years, the colors in bars and disks divide the recorded answers. Disk area and count-bar height use population. The individual percentages in the table use residents and can sum to more than 100%. Shifting boundaries or categories can change the figures.</p>
  <p>Participation varied by area. See ${anchor('https://iwpr.net/global-voices/macedonia-albanian-census-fears','North Macedonia in 1991 and 1994')}, the ${anchor('https://www.stat.gov.rs/en-us/vesti/20240222-uporedni-pregled-br-stanovnika-i-domacinstava/?a=0&s=09','Serbian statistical office’s census notes')} and the table notes for northern Kosovo and Albania. The small totals in some places can reflect nonparticipation.</p>
  <p><b>Place names</b> come from the census tables, historical gazetteers and ${anchor('https://download.geonames.org/export/dump/alternatenames/','GeoNames alternate names')} (CC BY 4.0). <span>Choose the language of the atlas and its place names to the right of Subscribe.</span> <span>English keeps the local title. Other settings show the chosen language first when available, followed by the local name.</span> The remaining names follow the latest available nationality shares, largest first. Where only language data exist, the latest language shares determine the order. Ties follow alphabetical order by language. The order stays the same as you change years. Click the line beneath the title to expand the ellipsis into one name per language. The list below the chart includes historical forms and other spellings. A name alone tells us nothing about the identity of the residents.</p>
  <p>Geocoding uses GISta identifiers and GeoNames. Additional matches within 10 km require supporting place names or historical records. Of 3,948 mapped Transylvanian returns from 1920, 3,943 have a direct 1910 match. All 3,948 enter a geographic total. The 1910 census recorded mother tongue and the 1920 table reports nationality. For 27 villages Varga’s notes confirm that the population and sum of groups differ. The atlas retains both. The colored shares use the group sum. Where verified commune returns span multiple modern municipalities, the 1956 map combines their outlines. Ambiguous names, incomplete tables and inconsistent totals leave gaps. An apparent change at a place can also reflect a merger or a larger reporting area. Avoid summing the map to infer national totals.</p>
  <table><thead><tr><th>Year</th><th>Coverage</th><th>Places</th></tr></thead><tbody>${years.map(([y,n,ids])=>{const codes=new Set(ids.map(id=>db.ext[id]?.[1]||(id.startsWith('ksh')?'Hungary · counties':id[0]==='b'?'Budapest area':id.startsWith('tk')?study(id)[0]:id[0]==='v'?'Transylvania':id==='at'?'Austrian districts':['hr','hr00'].includes(id)?'Croatia-Slavonia':id[0]==='h'?'Historical Hungary':continents[id.slice(0,2)])));return `<tr><td><button class="link" data-goto="${y}">${y}</button></td><td>${[...codes].join(' · ')}</td><td>${fmt(n)}</td></tr>`}).join('')}</tbody></table>
  <p>The table counts each stored location once per census year. The 1910 inventory includes Austrian district and local alternatives. Use Map layers to switch between local coverage with district fallback and the original district view. Avoid adding both levels together. Coverage is partial in every region. The 1948 Romanian returns cover a small set of towns. Only Budapest and nearby places appear for 1949. The 1960 and 1990 layers cover Switzerland and Hungary. Hungarian counts from 1960 to 1990 cover counties and the capital. Elsewhere, blank entries include unavailable, suppressed and unmatched records. Romanian commune series use 1992 geography for 1930, 1956, 1966 and 1977, and contemporary municipalities in 2021.</p>`;
 }else if(section==='map'){
  html+=`<h3>Historical geography</h3>
  <p>Solid green-gray lines show modern borders at every date. Oak dashes show historical land borders on 31 December of the last census year in the window, or of the selected year. Modern lines take priority where the two paths coincide. Small differences can reflect survey and generalization methods, especially along rivers. The coastline is always modern.</p>
  ${railwayCredits()}
  ${historicBorderCredits()}
  <p>Historical county, district and settlement outlines use ${anchor(gist,'GISta Hungarorum · OTKA K 111766')}, CC BY-NC. A location can be assigned to a 1910 outline even when its name differs from that of the historical unit. Swiss municipality boundaries come from the federal G0 series for each census year. Galicia uses the 1910 cadastre by Ostafin et al. In Bohemia and Moravia, modern ČÚZK cadastral areas grouped by 1910 municipality supply approximate outlines. Dotted lines mark all local tile edges. The key and panel identify reuse across years. National borders remain independent. Later background divisions come from Natural Earth. The GISta maps have positional uncertainty of roughly 0.5–1 km.</p>
  <p><b>Western Balkans.</b> Both tile maps use municipal ethnicity and language tables for ${anchor('https://pop-stat.mashke.org/bosnia-ethnic2013.htm','Bosnia and Herzegovina (2013)')}, ${anchor('https://pop-stat.mashke.org/montenegro-ethnic2023.htm','Montenegro (2003, 2011, 2023)')} and ${anchor('https://pop-stat.mashke.org/kosovo-ethnic2024.htm','Kosovo (2011, 2024)')}. Pie Charts retain the settlement lists. Only enumerated residents enter the 2024 Kosovo totals. Historic Tiles combine five Sarajevo municipalities and reunite Petnjica and Gusinje with Berane and Plav respectively.</p>
  <p><b>Greece.</b> Use the layers menu for local returns or prefecture totals in ${anchor('https://pop-stat.mashke.org/greece-lang1907.htm','1907')}, ${anchor('https://pop-stat.mashke.org/greece-lang1920.htm','1920')} and ${anchor('https://pop-stat.mashke.org/greece-lang1928.htm','1928')}. Historic Tiles and the ${anchor('https://pop-stat.mashke.org/greece-lang1951mt.htm','1951 mother tongue census')} use groups of prefectures. The map uses 2010 NUTS 3 regions as approximations. The 1920 source covers five regional sections.</p>
  <p><b>Croatia.</b> The <a href="https://web.dzs.hr/eng/censuses/census2011/results/censustabsxls.htm" target="_blank" rel="noopener noreferrer">Croatian census series</a> includes 546 municipalities in 2001 and 556 in 2011 and 2021. The ten later divisions use a combined outline in 2001. In 2011 Pie Charts shows available villages. Both area views use the published municipal totals for ethnicity or mother tongue. The city of Zagreb includes its 17 wards once.</p>
  <p><b>City and municipal coverage.</b> The published totals for Belgrade and Niš cover multiple city districts. Both use a union of 2021 municipalities. Historic Tiles pools North Macedonia’s 2011 settlement outlines by municipality, combining Kičevo and the ten districts of Skopje. The 2021 figures use ${anchor('https://pop-stat.mashke.org/macedonia-ethnic-loc2021.htm','published municipal totals')}. The earlier committees and communes are assigned by their seats. Some historical areas have incomplete returns.</p>
  <p><b>Moldova.</b> Both tile views use 35 district and municipal returns in 2004, 2014 and 2024. The 2014 count for Chișinău covers only enumerated residents. See the ${anchor('https://statistica.gov.md/en/key-results-of-the-2014-population-and-housing-census-34_2854.html','census results')} for the difference between the enumerated population and estimates. Separate 2004 Transnistrian returns appear only in the two areas outside the district series. Pie Charts retain individual localities.</p>
  <p><b>Finland.</b> ${anchor('https://pxdata.stat.fi/PxWeb/pxweb/en/StatFin/StatFin__vaerak/11rm.px/','Statistics Finland · 11rm')} reports registered language on 31 December, 1990–2025. All 308 municipalities follow the 2026 classification. The atlas combines the 2021 GISCO polygons for two municipal mergers. Historic Tiles follows the eight earliest province groups across these censuses. Small language counts may be withheld.</p>
  <details><summary>Czech district censuses and boundaries · Charles University</summary>
  <p>${anchor('https://www.arcgis.com/home/item.html?id=0e43c6ff51f8493b9776a3f5b7a03b96','URRlab historical GIS')} supplies 1930, 1950, 1961, 1980 and 1991. Tiles use census districts. The 1961, 1980 and 1991 districts share a 1991 reference in Historic Tiles. The national perimeter is aligned to the atlas.</p>
  <p lang="cs">Tento výstup vznikl v rámci řešení projektu číslo DF12P01OVV033 Zpřístupnění historických prostorových a statistických dat v prostředí GIS řešeného v rámci programu Aplikovaného výzkumu a vývoje národní a kulturní identity (NAKI), jehož poskytovatel je Ministerstvo kultury České republiky.</p>
  <p lang="cs">JÍCHOVÁ, J., SOUKUP, M., NEMEŠKAL, J., OUŘEDNÍČEK, M., POSPÍŠILOVÁ, L., SVOBODA, P., ŠPAČKOVÁ, P. a kol. (2014): Geodatabáze historických statistických a prostorových dat Česka ze Sčítání lidu, domů a bytů 1921−2011. Urbánní a regionální laboratoř, Přírodovědecká fakulta Univerzity Karlovy v Praze, Praha.</p></details>
  <p><b>Soviet reporting areas.</b> The 1959–1989 reconstructions combine Natural Earth, US Department of State boundaries, the International Crisis Group’s former Nagorno-Karabakh districts and geoBoundaries. Contributors include © OpenStreetMap contributors (ODbL 1.0), CIESIN, OCHA ROCCA, Wikimedia, Lithuania’s Centre of Registers and the Estonian Land and Spatial Development Board. ${anchor('https://github.com/ezsurka/peoplesofeurope/blob/main/work/research/geometry/soviet-sources.csv','Sources and licences')}.</p>
  <p><b>Supplementary boundaries.</b> ${anchor('https://www.geoboundaries.org/','geoBoundaries · gbOpen')} supplies the 2021 Ukrainian councils and 2017 Kosovo municipalities (© OpenStreetMap contributors, CC BY-SA 2.0 in the catalogue), 2017 Montenegro municipalities (© OpenStreetMap contributors, ODbL 1.0), 2013 Bosnia and Herzegovina municipalities (Wikimedia Commons, public domain) and 2020 Moldova districts (UNHCR, OCHA FISS, CC BY 3.0 IGO). These are simplified reference outlines. ${anchor('https://www.openstreetmap.org/copyright','OpenStreetMap attribution and licence')}.</p>
  <p><b>Local boundaries.</b> Census-specific outlines take priority. For borrowed outlines the atlas favors finer coverage, with official local units preferred in a tie. ${anchor('https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units/local-administrative-units','Eurostat GISCO')} supplies 2011 and 2021 local units. Latvia uses the State Land Service’s 2021 towns and parishes via ${anchor('https://www.geoboundaries.org/api/current/gbOpen/LVA/ADM2/','geoBoundaries')} (CC BY 4.0). Geometry is reprojected and simplified. Use Map layers → Area boundaries → Historical reference to compare the older coverage.</p>
  <p>The Polish crosswalk uses GUS territorial codes. Romania uses SIRUTA identifiers from ${anchor('https://ispmn.gov.ro/maps_2022/index.html','ISPMN’s census map')}, reconciled by county, municipality and population. The 2011 Romanian census identifies the parent commune of its villages. The atlas checks their names and populations before carrying those links across dates. Elsewhere, exact names and accent variants near the unit take priority over coordinates. Coverage may be partial. A local unit can contain several villages. A filled polygon describes the mapped returns and may differ from the original census territory.</p>
  <p>South Tyrol uses the 2021 municipalities from ${anchor('https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units/local-administrative-units','Eurostat GISCO')}, linked by ISTAT code across all six language surveys. ${anchor('https://ec.europa.eu/eurostat/web/gisco/geodata/administrative-units','Noncommercial use')}. © EuroGeographics for the administrative boundaries.</p>
  <h3>Map extent</h3>
  <p>The focus area combines ${anchor('https://histogis.acdh.oeaw.ac.at/shapes/shape/detail/9950','HistoGIS, Austria-Hungary, 1909–1918')} (Austrian Academy of Sciences, CC BY 4.0) with modern outlines from ${anchor('https://www.naturalearthdata.com/','Natural Earth')}. When a dataset overlaps this area the map includes the whole edition, including reporting units beyond the focus area. Source notes describe gaps in the original records and boundaries.</p>
  <h3>Ground and gazetteer</h3>
  <p>Modern national borders come from ${anchor('https://catalog.data.gov/dataset/large-scale-international-boundaries','Large Scale International Boundaries 11.4')}, included in the U.S. Department of State’s ${anchor('https://data.geodata.state.gov/','World Polygons 11.4')} release of 24 February 2025. Zoom in to see every stored land-border vertex. The matching shoreline is simplified. Positional accuracy varies by region. Disputed lines and their relative weights follow the source’s conventions.</p>
  <p>${anchor('https://www.naturalearthdata.com/','Natural Earth')} <span>provides rivers, lakes, internal divisions and city labels at 1:10 million scale.</span> Its country polygons supply the Caspian shoreline and islands. <span>Place names and coordinates adapted from</span> ${anchor('https://www.geonames.org/about.html','GeoNames')}, CC BY 4.0. All maps use a spherical Mercator projection.</p>
  <p>Bulgarian settlement coordinates and codes · ${anchor('https://github.com/Kostadin/Places-in-Bulgaria','Places in Bulgaria')}.</p>
  <details><summary>Bulgarian gazetteer license</summary><p>/*BULGARIA_LICENSE*/</p></details>
 <h3>Reuse</h3><p>For noncommercial use. The adapted CShapes borders retain ${anchor('https://creativecommons.org/licenses/by-nc-sa/4.0/','CC BY-NC-SA 4.0')} conditions.</p>
  <details><summary>Fonts · SIL Open Font License</summary><p>${esc(db.licenses).replaceAll('\n','<br>')}</p></details>`;
 }
 modal('Sources & methods',html,undefined,'sources');
 $('modalContent').querySelectorAll('[data-section]').forEach(e=>e.onclick=()=>sources(e.dataset.section));
 $('modalContent').querySelectorAll('[data-goto]').forEach(e=>e.onclick=()=>openCensusYear(+e.dataset.goto))
}
async function openCensusYear(date){
 $('dialog').close();
 if(!ready)await startAtlas();
 if(assetFailure||requireSettlements(()=>openCensusYear(date),'pie'))return;
 leaveRegions('pie');mode='c';basis='auto';key='';selected=null;selectDate(date);fit()
}
function archive(index=0){
 if(requireRegions(()=>archive(index)))return;
 const [name,file,desc,series]=db.regions[index],url=regionURL(file);
 const categories=stackOrder(series.map(r=>[r[2],pairs(r[3])]));
 const measures=regionPoints[index===13?12:index][5].filter(r=>r[2]==='RG'+index);
 const onMap=([y,kind])=>measures.some(r=>r[0]===y&&r[6]===kind);
 let body=`<label class="eyebrow" for="series">Territory in the source</label><select id="series">${db.regions.map(([n,,,v],i)=>`<option value="${i}" ${i===index?'selected':''}>${esc(n)} · ${v[0][0]}–${v.at(-1)[0]}</option>`).join('')}</select>
 <p>${esc(desc)}</p><button id="showRegion" class="link">${icon('regions')} View census years on map ${icon('right')}</button>
 <p>The map omits early estimates and enumerations. Select a table row for its breakdown.</p>
 <div class="links">${categories.map(k=>`<span class="key">${dot(k)}${esc(k==='rt'?tr('Ruthenian / Ukrainian'):groupLabel(k,series[0][1]==='Mother tongue'?'L':''))}</span>`).join('')}</div>
 <div class="rTable">${series.map(([y,type,n,v],i)=>`<button data-ri="${i}" class="rrow"><b>${y}</b>${bar(stackParts(categories,pairs(v)))}<span>${fmt(n)}</span><small>${esc(type)}${onMap(series[i])?``:` · table only`}</small></button>`).join('')}</div>
 <p id="rnote"></p><p>${anchor(url,'Original table and notes')} · ${file.startsWith('https://www.ksh.hu/')?'Hungarian Central Statistical Office, 2011 census, volume 9.':file.startsWith('https://')?'Károly Kocsis, Földrajzi Értesítő (1994), Table 3.':'Kocsis and collaborators, Geographical Research Institute. Any remaining population is shown in gray.'}</p>`;
 modal('Regional tables',body,790);
 $('showRegion').onclick=()=>{
   const p=regionPoints[index===13?12:index];
   $('dialog').close();
   openRegions(p.layout,p.region,nearest(year,measures.map(r=>r[0])),index===13?'eth':index===12?'lang':'auto')
 };
 $('series').onchange=e=>archive(+e.target.value);
 for(let btn of $('modalContent').querySelectorAll('[data-ri]')){
   btn.onclick=()=>{
     const [t,m,n,v]=series[+btn.dataset.ri];
     let prior=$('rowStats'),current=prior?.previousElementSibling===btn;prior?.remove();
     if(!current){
       let rows=pairs(v).map(([k,value])=>`<div class="share"><span class="key">${dot(k)}${esc(k==='rt'?tr('Ruthenian / Ukrainian'):groupLabel(k,series[0][1]==='Mother tongue'?'L':''))}</span><span>${fmt(value)}</span><strong>${pct(value,n)}</strong></div>`).join('');
       btn.insertAdjacentHTML('afterend',`<div id="rowStats"><div class="shares">${rows}</div></div>`);
       localize($('rowStats'))
     }
   }
 }
}
function csv(rows,name){
 let str='\uFEFF'+rows.map(row=>row.map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n');
 download(new Blob([str],{type:'text/csv;charset=utf-8'}),name+'.csv')
}
function download(blob,name){
 const link=document.createElement('a');link.href=URL.createObjectURL(blob);link.download=name;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(link.href),4000)
}
function exportCSV(history,components=false){
 const survey=surveyView();
 const rows=survey?[['country','series','year','question','interviews','answer','share_percent','source','link','notes','source_type']]:
   [['place','other_name','atlas_id','longitude','latitude','year','unit','measure','population','category','count','share_percent','source','link','notes','outline_year','outline_source','outline_reused','outline_id','entry_count','entry_ids','comparison_id','source_tiles','overlap_percent','partial_tile_coverage','border_year','outline_tiles','fixed_area_id','boundary_edition','boundary_tiles','reference_year','reference_source','historic_coverage_percent']];
 const profile=areaProfile(selectedTile);
 function add(p,r,item=null,parent=null){
   const parts=item?.parts;
   const [n,url]=parts?['Combined census entries','']:source(r);
   if(survey){
     for(const [k,v] of pairs(r[4]))rows.push([p[0],p.region,r[0],question(r),r[3]??'',label(k,r[1]),v,n,url,db.ext[r[2]][5],db.ext[r[2]][2]]);
     return
   }
   const area=parent||item;
   const g=regionalView()?p.outline:mapStyle==='pie'?displayBoundary(p,r):area?.outline||displayBoundary(p,r);
   const title=item?.outline?.labelPlace||p;
   const [x,y]=p.swiss?db.swiss[r[7]]:[p[3],p[4]],name=countryView()?db.ext[r[2]][1]:p.swiss&&!historicTiles?r[6].split(' · ')[0]:title[0];
   const notes=czechDistrict(r[2])?[r[6],'NAKI '+r[5],db.ext[r[2]][5]].join(' · '):stateReturn(r[2])?[r[6],db.ext[r[2]][5]].join(' · '):communeUnits.has(r)?'Published municipality total. The village breakdown is excluded.':countryView()?db.ext[r[2]][5]:regionalView()?p.outline.note:area?.wider?'Village membership in the larger 1956 return.':
     area?.origins||area?.laterLinks?(parent?assignmentNote(p,parent):comparisonMethod(area)):
     parts?'Grouped by linked boundary, nearby name or coordinates. Coverage may be partial.'+(sharesOnly(r[2])?' Population-weighted shares.':''):[r[6],parent&&assignmentNote(p,parent),cautions(p,r),db.ext[r[2]]?.[5],db.ext[r[2]]?.[6]].filter(Boolean).join(' · ');
   const ids=parts?parts.map(a=>a.p[6]).join(' '):p[6];
   const origins=area?.origins?(parent?[area.origins.get(p)]:[...new Set(area.origins.values())]):[];
   const owner=regionalView()?p[6]:area?.comparisonID||(history&&historicTiles&&comparison?comparison.id:'');
   const percentages=origins.map(k=>tileOverlap(owner,k)??'');
   for(const [k,v] of pairs(r[4]))rows.push([name,name===title[0]?title[1]:title[0],p[6],x,y,r[0],countryView()?'Country or constituent':regionalView()?'Region':area&&!parent?(historicTiles?'Historic area':'Tile'):noteBySrc(r[2]),question(r),r[3],label(k,r[1]),sharesOnly(r[2])?'':v,(100*v/shareBase(r)).toFixed(4),n,url,[notes,(g?.joined||g?.pointOnly)&&geometryDetails(g,r),parts&&reportedTotals(r),area?.scopeNote,area?.namesakeCoverage&&namesakeNote].filter(Boolean).join(' '),g?.year,g?.source==='Galicia'?'Ostafin et al. · Galicia cadastre':g?.source,g&&!g.pointOnly?(g.year===r[0]?'no':'yes'):'',g&&!g.pointOnly?g.unit||g.shape||g.paths[0].match:'',parts?.length||1,ids,owner,origins.join(' '),percentages.join(' '),area?.partial||area?.fragment?'yes':'',g?.trimmed?modernBorderYear:'',g?.components?.join(' ')||'',g?.fixedID||'',area?.edition??(g?.joined?r[0]:''),(g?.joined||g?.localCells||g?.fineTiles)?.join(' ')||'',g?.base?.year??'',g?.base?.source??'',area?.landShare==null?'':(100*area.landShare).toFixed(4)])
 }
 if(components){
   for(const a of selectedTile.parts)add(a.p,a.r,null,selectedTile)
 }else if(history){
   for(const r of profile[5]){
     const item=profile.areas?.get(r);
     const active=item&&selectedTile&&selectedTile.r[0]===r[0]&&areaQuestion(selectedTile.r)===areaQuestion(r);
     add(profile,r,active?{...item,outline:selectedTile.outline,edition:selectedTile.edition}:item)
   }
 }else{
   const visible=new Set(areaHits.map(h=>h.a));
   for(const h of hit)if(h.outline?.pointOnly)visible.add(tileByID.get(geometryID(h)));
   for(const a of mapped)if(mapStyle==='area'?visible.has(a):a.p.x>=mapArea.l&&a.p.x<=mapArea.r&&a.p.y>=mapArea.t&&a.p.y<=mapArea.b)add(a.p,a.r,a)
 }
 if(survey)return csv(rows,(history?profile[0]:'Europe-'+periodTitle())+'-percentages');
 csv(rows,components?profile[0]+'-entries-'+selectedTile.r[0]:history?profile[0]+'-census-history':'Europe-census-'+periodTitle())
}
const railCredit='RShapes · Müller-Crepon & Girardin (adapted, CC BY-NC-SA 4.0) · OpenHistoricalMap contributors';
function surveyRailCredit(cutoff){
 return [cutoff>=1917?'GISta · Zs. Frisnyák (CC BY-NC)':'',cutoff>=1839?'Ciccarelli & Groote (CC BY 4.0)':''].filter(Boolean).join(' · ')
}
function exportImage(){
 const result=document.createElement('canvas'),factor=Math.max(2,Math.min(4,Math.floor(5600/W)));
 const c=result.getContext('2d'),lines=[];
 const legendFont='550 14px "Source Sans"';
 if(filteredBlend()){
   c.font=legendFont;
   let line='';
   for(const word of blendNote().split(' ')){
     const next=line?line+' '+word:word;
     if(c.measureText(next).width>W-32&&line){lines.push(line);line=word}
     else line=next
   }
   lines.push(line)
 }
 const cutoff=railwayCutoff(),short=W<710;
 const surveyRail=surveyRailCredit(cutoff);
 const foot=(short?182:150)+($('lauCredit').hidden?0:20)+lines.length*20+(surveyRail?19:0)+
   (short&&reusedKey?21:0)+(cutoff===null?0:short?40:21);
 const before=[dpr,bg,fg];dpr=factor;
 result.width=Math.round(W*dpr);result.height=Math.round((H+foot)*dpr);
 function blank(){let canvas=document.createElement('canvas');canvas.width=result.width;canvas.height=Math.round(H*dpr);return canvas.getContext('2d')}
 try{
   bg=blank();fg=blank();dirty=true;paint();
   c.drawImage(bg.canvas,0,0);c.drawImage(fg.canvas,0,0);
   bg.canvas.width=fg.canvas.width=0
 }finally{
   [dpr,bg,fg]=before;dirty=true;requestMap(true)
 }
 c.scale(factor,factor);c.translate(0,H);
 c.fillStyle='#fffcf4';c.fillRect(0,0,W,foot+1);c.fillStyle='#173e42';
 const title=tr('Peoples of Europe')+'   /   '+(regions[activeArea]?.[0]?tr(regions[activeArea][0])+'   /   ':'')+periodTitle();
 const highlight=joinedTiles()?sectionFocus:key;
 const style=joinedTiles()?'Tiles · '+tr('Join tiles'):key?'Share of '+groupLabel(key,topYear):regionalView()?'Regional History · '+regionalLabel():historicTiles?'Historic Tiles':mapStyle==='area'?'Tiles':'Pie Charts';
 const sub=uiText(style)+(grouped?'   ·   '+shownYears().join(', '):'');
 c.font='600 20px "Source Serif"';c.fillText(title+(short?'':'   /   '+sub),16,27,W-32);
 c.font=legendFont;
 if(short){c.fillText(sub,16,48,W-32);c.translate(0,19)}
 let x=16;
 for(let k of highlight?[highlight]:legendOrder){
   let n=groupLabel(k,topYear),w=c.measureText(n).width+29;if(x+w>W-7)break;
   const [ink,other]=legendSwatches(k);
   c.fillStyle=ink;
   if(other){
     const split=c.createLinearGradient(x,50,x+10,50);
     split.addColorStop(.5,ink);split.addColorStop(.5,other);c.fillStyle=split
   }
   c.beginPath();c.arc(x+5,50,5,0,7);c.fill();c.fillStyle='#264448';c.fillText(n,x+16,55);x+=w
 }
 for(const line of lines){c.translate(0,20);c.fillText(line,16,55,W-32)}
 x=16;
 function sample(text,ink,dash){
   text=uiText(text);
   c.beginPath();c.moveTo(x,81);c.lineTo(x+31,81);c.strokeStyle=ink;c.lineWidth=2;
   c.setLineDash(dash);c.stroke();c.setLineDash([]);
   c.fillStyle=ink;c.fillText(text,x+39,86);x+=c.measureText(text).width+62
 }
 if(borderMode!=='off')sample('Modern borders',modernInk,[]);
 if(borderMode==='both')sample('31 Dec '+borderYear,oakInk,[6,4]);
 if(reusedKey){
   if(short&&x>W-173){x=16;c.translate(0,21)}
   sample(reusedKey,referenceInk,[1,3])
 }
 c.fillStyle='#264448';
 if(!short&&mode==='c'&&!$('sizeRow').hidden){
   const unit=circleUnit();
   x=Math.max(x+10,320);
   c.fillText(tr('People'),x,86);x+=c.measureText(tr('People')).width+12;
   for(const n of populationSamples(unit)){
     const r=populationRadius(n,unit);
     c.beginPath();c.arc(x+r,81,r,0,2*Math.PI);
     c.fillStyle='#32636438';c.fill();c.strokeStyle='#326364';c.lineWidth=.85;c.stroke();
     c.fillStyle='#264448';c.fillText(fmt(n),x+2*r+7,86);x+=2*r+23+c.measureText(fmt(n)).width
   }
 }
 if(cutoff!==null){
   c.translate(0,21);
   const caption=tr('Railways')+' ≤ '+cutoff+(cutoff>1921?' · '+tr('Partial coverage after 1921.'):'');
   c.strokeStyle='#343637';c.lineWidth=1.2;
   c.beginPath();c.moveTo(16,81);c.lineTo(47,81);c.stroke();
   c.beginPath();c.moveTo(31.5,78.5);c.lineTo(31.5,83.5);c.stroke();
   c.fillText(caption+(short?'':'   /   '+railCredit),55,86,W-71);
   if(short){
     c.translate(0,19);c.font='12px "Source Sans"';
     c.fillText(railCredit,16,86,W-32)
   }
   if(surveyRail){
     c.translate(0,19);
     c.fillText(surveyRail,short?16:55,86,W-(short?32:71))
   }
 }
 const census=surveyView()?'Surveys and rates · questions and populations vary':countryView()?'Country returns · hollow diamonds locate very small circles':regionalView()?'Regional census tables · Kocsis et al. · KSH · GISta · Eurostat GISCO':db.chapter==='districts'?'Population Statistics · Atlas Fontium · Institute of History PAS and Warsaw University of Technology (CC BY 4.0, simplified and grouped)':db.chapter==='trentino'?'ISTAT / ISPAT · Eurostat GISCO © EuroGeographics for the administrative boundaries':'GISta · Á. E. Varga · TK · Population Statistics · E. Kalmár · K. Kocsis · europeanpeoplesatlas.org · GUS · Datatowel · ASTAT · ISTAT · Statistics Austria · Swiss FSO · ČÚZK · Ostafin et al.';
 const borders=borderMode==='both'?[
   borderYear<=1919?'HistoGIS · ÖAW (CC BY 4.0)':'',
   borderYear>=1880&&borderYear<=1917?'Ostafin et al. (CC BY)':'',
   borderYear>=1888&&borderYear<=1917?'GISta (CC BY-NC)':'',
   borderYear>=1921&&borderYear<=1937?'Atlas Fontium · IHPAN / PW (CC BY 4.0)':'',
   borderYear>=1929&&borderYear<=1938?'RoHGIS · A. Nacu / C. Buterez (CC BY 4.0)':'',
   borderYear>=1945&&borderYear<=1989?'VG-Hist adapted · © BKG (2026) CC BY 4.0':'',
   borderYear>=1886?'CShapes 2.0':''
 ].filter(Boolean).join(' · ')+' · ':'';
 c.font=(short?'12':'14')+'px "Source Sans"';
 c.fillText(uiText(census),16,112,W-32);
 c.fillText(borders+'U.S. Dept. of State LSIB & World Polygons 11.4 · GeoNames · Natural Earth'+(short?'':'   /   Noncommercial · see atlas for licenses and data notes'),16,134,W-32);
 if(short)c.fillText('Noncommercial · see atlas for licenses and data notes',16,152,W-32);
 if(!$('lauCredit').hidden)c.fillText($('lauCredit').textContent,16,short?171:154,W-32);
 result.toBlob(blob=>download(blob,'Peoples-of-Europe-'+periodTitle()+(mode==='c'&&mapStyle!=='pie'?'-'+mapStyle:'')+'.png'))
}
function exportsMenu(){
 if(assetFailure)return;
 if(loadingSeries){finishSeries().then(exportsMenu);return}
 if(geometryJob||missingPackets.size){finishGeometry().then(exportsMenu);return}
 const action=(id,k,title,text)=>`<button class="choose" id="${id}">${icon(k)}<span>${title}<small>${esc(text)}</small></span></button>`;
 const data=((selected&&areaProfile(selectedTile)[5].length?action('saveHistory','history',(surveyView()?'Percentage':regionalView()?'Region':selectedTile?'Area':'Place')+' history · CSV',formatPlace(areaProfile(selectedTile))+' · all years and measures'):'')+
     (selectedTile?.parts?action('saveEntries','table','Contributing entries · CSV',areaSubtitle(selectedTile)+' · '+selectedTile.r[0]+' · original counts and sources'):'')+
     action('saveView','table','Current area · CSV',periodTitle()+(surveyView()?' · reported percentages in view':mapStyle==='area'?' · visible areas with totals and contributing IDs':' · all mapped records in view, including small places')));
 modal('Export',action('saveMap','picture','Map image · PNG','High resolution with year, colors and credits')+(db.chapter?'':action('saveSheet','picture','Transylvania 1992 · PNG','Print map with ten city histories'))+data+'<p>For noncommercial use. Retain sources and attribution. See Sources for methods and licenses.</p>',480);
 for(let [id,fn] of Object.entries({saveMap:exportImage,saveSheet:exportSheet,saveHistory:()=>exportCSV(true),saveEntries:()=>exportCSV(false,true),saveView:()=>exportCSV(false)}))if($(id))$(id).onclick=()=>{$('dialog').close();fn()}
}
