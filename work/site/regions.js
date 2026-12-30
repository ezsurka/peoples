// Separate layouts keep nested and overlapping source geographies apart.
// A boundary belongs to its series, irrespective of the selected year.
const regionCatalog=[
  ['Historical Transylvania',24.52,46.32,'GISta',1910,'Fifteen eastern counties approximate the historic voivodeship.'],
  ['Transylvania and western Romania',23.86,46.57,'GISta',1910,'The former Hungarian lands inside Romania include Maramureș, Crișana and the Romanian Banat.'],
  ['Upper Hungary',19.37,48.85,'GISta',1910,'The fourteen counties in the archive’s definition, on the 1910 county map.'],
  ['Slovakia',19.52,48.76,'LSIB',2025,'The full territory of present-day Slovakia.'],
  ['Northeastern Hungary',23.22,48.03,'GISta',1910,'Ung, Bereg, Ugocsa and Máramaros on the 1910 county map.'],
  ['Transcarpathia',23.15,48.44,'GISta',1910,'The former Hungarian lands inside Ukraine approximate the Transcarpathian region.'],
  ['Vojvodina',19.86,45.53,'GISCO',2021,'Vojvodina uses the municipal boundaries of northern Serbia.'],
  ['Croatia-Slavonia',16.65,45.77,'GISta',1910,'The historical territory includes part of present-day Serbia.'],
  ['Croatia',16.55,45.56,'LSIB',2025,'The full territory of present-day Croatia.'],
  ['Burgenland',16.37,47.38,'GISCO',2010,'The three statistical regions of Burgenland, Austria.'],
  ['Prekmurje',16.22,46.70,'GISCO',2021,'Nineteen municipalities east of the Mura in Slovenia.'],
  ['Greater Budapest',19.09,47.49,'GISCO',2021,'The enlarged capital, including municipalities annexed in 1950.'],
  ['Hungary',19.47,47.14,'LSIB',2025,'Present-day Hungary, including Budapest. Parallel census questions remain separate.']
];
const regionLayouts={modern:[12,1,3,8,6,5,9,10],historical:[0,2,4,7,11]};
const regionPoints=[];
let regionLayout='modern',priorSettlement=null;
const regionalView=()=>mode==='c'&&requestedStyle==='regional';
const countryPoints=new Map(),surveyPoints=new Map();
const countryPools={countries:countryPoints,surveys:surveyPoints};
const countryView=()=>regionalView()&&Object.hasOwn(countryPools,regionLayout);
const surveyView=()=>regionalView()&&regionLayout==='surveys';
const countryPoint=p=>Object.hasOwn(countryPools,p?.layout);
function registerScope(p){
  if(p?.layout!=='countries')return;
  if(p.region==='YU-REF')return {title:'Refugee register',count:'Registered refugees',unit:'registered refugees'};
  if(p.region==='LU-DUD')return {title:'Wartime register',count:'Surviving cards',unit:'surviving cards'};
  if(p.region.endsWith('-UNI'))return {title:'Higher education',count:'Enrolled students',unit:'students'};
  if(p.region.endsWith('-EDU'))return {title:'School register',count:'Enrolled children',dates:'register dates'};
  if(p.region==='VA-SG')return {title:'Swiss Guard ceremony',count:'Recruits sworn in',dates:'ceremonies'}
}
const currentRegions=()=>countryView()?[...countryPools[regionLayout].values()]:regionLayouts[regionLayout].map(i=>regionPoints[i]);
const regionDates=points=>[...new Set(points.flatMap(p=>p[5].map(r=>r[0])))].sort((a,b)=>a-b);
const censusYears=()=>regionalView()?regionDates(currentRegions()):years;
const regionalLabel=()=>surveyView()?'Surveys & rates':countryView()?'Countries':regionLayout==='modern'?'Present territories':'Historical territories';
const regionURL=file=>file.startsWith('https://')?file:original+'ethnicMAP/tables/'+file;

// The 1921 provinces and the later territories are different partitions.
const kingdomProvinces=new Set(['RS','ME','BA','YU-DAL','HR','SI','YU-BBB']);
const yugoslavUnits=new Set(['BA','HR','ME','MK','RS','SI','XK']);
const kingdomUnits=new Set([...kingdomProvinces,...yugoslavUnits]);
const postwarAdriatic=new Set(['SI','HR','YU']);
// Shifted windows can span the 1910 Kotor or 1916 district reports
// and the kingdom. Check the districts against both enclosing levels.
const territorialReturns={
  YU:[...kingdomUnits,'ME-KOT','MK-KP','XK-PRI','RS-ENUM'],
  'ES-CAT':['ES-BCN'],'ES-PV':['ES-BIL'],
  // Populate from the country prefix. Shifted periods can include
  // both a 1930 census and earlier district or school registers.
  GB:[],DE:[],AL:[],BA:[],CZ:[],GR:[],MD:[],MK:[],RO:[],RS:[],XK:[],SE:[],VA:[]
};
// School registers and the 1933 citizen-only districts yield to a wider
// return unless their date is selected. Check each enclosing level.
const limitedReturns={
  // The 1996 register covers the smaller federation. It yields to any
  // overlapping census unless selected, leaving the other republics alone.
  YU:['YU-REF'],RS:['YU-REF'],'RS-ENUM':['YU-REF'],ME:['YU-REF'],XK:['YU-REF'],
  'AT-KTN':['AT-KTN-EDU'],
  'GB-WLS':['GB-CAE-EDU','GB-CGN-EDU'],
  'ES-CAT':['ES-BCN-EDU'],'ES-BCN':['ES-BCN-EDU'],
  'ES-PV':['ES-BIL-EDU','ES-SS-EDU'],'ES-BIL':['ES-BIL-EDU'],
  'SE-EDU':['SE-STO-EDU'],RU:['RU-MOS-EDU'],'RU-UNI':['RU-MOS-EDU']
};
// Earlier Hungarian and Austrian partitions have their own rules.
const wartimeReturns={SK:['SK-WAR','SK-S'],UA:['UA-ZAK']};
// In shifted windows a national survey can overlap departmental rates.
// Keep the two layouts' sets of parent and child markers independent.
// The national Sammarinese estimate and the school result can meet
// in shifted windows. Only one should appear, including in an export.
const percentageReturns={'SM-USE':['SM-PRI']};
const percentageEvidence=new Map(),percentageModels=new Map();
function hasYugoslavBreakdown(code,t){
  const units=t===1921?kingdomUnits:yugoslavUnits;
  if(code!=='YU'&&!units.has(code))return false;
  const alternate=code==='YU'?'RS':'YU';
  return countryPoints.get(alternate)[5].some(row=>row[0]===t)
}
// Each district lists its 1897 partition first, then the later censuses
// that could cover it. The Kazakh ASSR was part of the Russian SFSR.
// Białystok belonged to Grodno, and Lida to Vilna. The three Ober Ost
// groups were later enumerated by Poland. Kars oblast crossed the later
// Turkish, Armenian and Georgian borders. Its schools cannot be split.
const easternDistricts=new Map([
  ['RU-SPB',['RU','RU']],['KZ-AKM',['KZ','RU','KZ']],
  ['AM-ERI',['AM','AM']],['AZ-RUR',['AZ','AZ']],['GE-AKH',['GE','GE']],
  ['AZ-BAK',['AZ','AZ']],['EE-TAL',['EE','EE']],['LV-RIG',['LV','LV']],['GE-TIF',['GE','GE']],
  ['BY-GRO',['BY','PL']],['PL-BIA',['BY','PL']],['LT-VIL',['LT','PL']],
  ['AM-EDU',['AM','AM']],['TR-KAR-EDU',['TR-KAR','TR','AM','GE']]
]);
const districtParents=new Set([...easternDistricts.values()].flatMap(units=>units.slice(1)));
// Both 1910 Galicia groups overlap the 1921 Polish return. Keep the
// earlier districts together when a selected local year displaces it.
const polishDistricts={PL:['PL-GAL','UA-GAL','BY-GRO','PL-BIA','LT-VIL']};
let preferYugoslavTotal=false,preferAlsace=false;
// In the detailed view the parent reports only what remains. Replace its
// row in the displayed series so the chart and CSV use the same geography.
const censusParts=new Map();
const censusPart=(code,t)=>censusParts.get(code+'-'+t);
function setCountryDetail(code,date){
  preferAlsace=code==='FR-AL';
  for(const [parent,editions] of Object.entries(db.countryPartitions||{})){
    const series=db.countryReturns[parent][3].slice();
    for(const [members,rest] of editions){
      const i=series.findIndex(r=>r[0]===rest[0]&&r[1]===rest[1]);
      const full=series[i],whole=code===parent&&date===full[0];
      if(!whole)series[i]=rest;
      const group={parent,full,whole,first:members[0]};
      for(const unit of [parent,...members])censusParts.set(unit+'-'+full[0],group)
    }
    countryPoints.get(parent)[5]=series
  }
}
function useCountryYear(p,r,start,end){
  // The seven regions cross modern borders. The 1880 town sample and
  // present-territory counts cannot be added to the 1890 enumeration.
  // Croatia-Slavonia is outside it, but present Croatia includes Baranya.
  if(start<=1890&&end>=1890&&
     (censusPart(p.region,1890)?.parent==='HU'||p.region==='SK'||p.region==='RS-VOJ'||p.region==='HR')){
    const pinned=preferredYear>=start&&preferredYear<=end&&[1880,1900].includes(preferredYear);
    return r[0]===(pinned?preferredYear:1890)
  }
  // The full 1880 return and its components balance as a set. The 1890
  // returns cover less land, including only part of Kotor district.
  const group=censusPart(p.region,1880);
  if(group?.parent!=='AT'||group.full[0]<start||group.full[0]>end)return true;
  return r[0]===group.full[0]||r[0]===preferredYear
}
function useCountryReturn(p,r,start,end){
  const points=countryPools[p.layout];
  let include1921=true;
  const eligible=row=>row[0]>=start&&row[0]<=end&&matchMeasure(row)&&(include1921||row[0]!==1921);
  // Orava and Spiš cross the Polish census boundary. If a Polish
  // return qualifies, use it unless the reader has selected 1940.
  const polishOverlap=start<=1940&&end>=1940&&p.layout==='countries'&&basis!=='lang';
  const preferPoland=polishOverlap&&preferredYear!==1940&&points.get('PL')[5].some(eligible);
  const outranks=(code,preferTie,row=r)=>points.get(code)?.[5].some(other=>
    eligible(other)&&(dateRank(other[0])>dateRank(row[0])||preferTie&&other[0]===row[0]));
  function matchesTerritory(territories){
    // Decide once for the entire set. A newer territory may displace a
    // national total without displacing any of the other territories.
    for(const [country,units] of Object.entries(territories)){
      if(country!==p.region&&!units.includes(p.region))continue;
      // Check the national census date on both sides of the comparison.
      // A 1928 Greek return and the Dodecanese in 1947 can coexist.
      const included=(code,t)=>!(code==='GR-TH-EDU'&&t<1912||code==='GR-DOD'&&t<1947||
        code==='SK-WAR'&&preferPoland||code==='UA-ZAK'&&t<1945||
        code==='RS-VOJ'&&country==='RS'&&t<1918);
      // Italy has two national questions in 1988 and 1995. Keep the
      // selected survey on a tie so either source link opens its own ring.
      const preferParts=territories===percentageReturns?
        selected!==points.get(country):country!=='YU'||!preferYugoslavTotal;
      const replacesWhole=(code,row)=>territories===limitedReturns?
        points.get(code)[5].some(other=>other[0]===preferredYear&&eligible(other)):
        outranks(code,preferParts,row);
      const whole=points.get(country)?.[5].some(row=>eligible(row)&&included(p.region,row[0])&&
        !units.some(code=>included(code,row[0])&&replacesWhole(code,row)));
      if(!!whole!==(p.region===country))return false
    }
    return true
  }
  if(p.layout==='surveys'){
    // A broad estimate is a fallback for the whole series. It cannot
    // accompany a survey or even a local rate from the same territory.
    const country=p.region.split('-')[0];
    const models=percentageModels.get(country);
    if(models){
      // A city and its country can have estimates for the same date.
      // Prefer the national one, keeping explicit links to either scope.
      const pinned=models.filter(q=>q[5].some(row=>eligible(row)&&row[0]===preferredYear));
      const reports=percentageEvidence.get(country)||[];
      const choices=pinned.length?pinned:reports.some(q=>q[5].some(eligible))?[]:
        models.filter(q=>q[5].some(eligible));
      if(choices.length){
        if((!grouped||pinned.length)&&choices.includes(selected))return p===selected;
        return p===(choices.find(q=>q.region.endsWith('-NATIONAL-EST'))||choices[0])
      }
      if(models.includes(p))return false
    }
    return matchesTerritory(percentageReturns)
  }
  if(p.region==='SK-WAR'&&preferPoland||p.region==='PL'&&polishOverlap&&preferredYear===1940)return false;
  if(start<=1941&&end>=1940&&!matchesTerritory(wartimeReturns))return false;
  // The 1933 language districts belong to the 1925 census area. Across
  // the change of borders, Central Schleswig meets postwar Schleswig-
  // Holstein. Eight other districts and part of Lusatia meet Poland.
  if(start<=1933&&end>=1946&&basis!=='eth'){
    if(preferredYear===1933){
      if(p.region==='DE-SH'||p.region==='PL'&&r[0]===1946)return false
    }else if(p.region.startsWith('DE-')&&r[0]===1933){
      // A pinned 1931 Polish return still uses the prewar border.
      if(p.region==='DE-MSH'||preferPoland&&preferredYear!==1931)return false
    }
  }
  // Wartime Lithuania includes Vilnius (Poland in 1931) and parts of
  // the 1959 Byelorussian SSR. In shifted windows show one side only.
  if(start<=1942&&end>=1942){
    if(start<=1931&&basis==='auto'){
      if(p.region==='LT'&&r[0]===1942&&preferredYear===1931)return false;
      if(p.region==='PL'&&r[0]===1931&&preferredYear!==1931)return false
    }
    if(end>=1959&&p.region==='BY'&&r[0]===1959&&preferredYear===1942)return false
  }
  // The 1941 Estonian registration includes Petseri. Part of that
  // district was in the Russian SFSR by the time of the 1959 census.
  if(p.region==='RU'&&r[0]===1959&&start<=1941&&preferredYear===1941)return false;
  if(start<=1921&&end>=1921&&!matchesTerritory(polishDistricts))return false;
  const group=censusPart(p.region,r[0]);
  if(group?.whole&&p.region!==group.parent)return false;
  // Keep the 1897 partition intact unless the reader selects a district
  // year. Then omit the overlapping governorates (or the empire total).
  if(r[0]===1897&&group?.parent==='RU'&&preferredYear>=start&&preferredYear<=end){
    for(const [district,[part]] of easternDistricts){
      if(!group.whole&&p.region!==part)continue;
      if(countryPoints.get(district)[5].some(row=>row[0]===preferredYear&&eligible(row)))return false
    }
  }
  const units=easternDistricts.get(p.region);
  if(units){
    if(basis!=='eth'&&start<=1897&&end>=1897&&preferredYear!==r[0])return false;
    return !units.slice(1).some(code=>outranks(code,false))
  }
  if(r[0]>1916&&districtParents.has(p.region)){
    for(const [district,parents] of easternDistricts)
      if(parents.includes(p.region,1)&&outranks(district,false))return false
  }
  // The seven lands in 1890 and 1910 include Carinthia. Burgenland was outside them.
  if(p.region==='AT'&&(r[0]===1890||r[0]===1910))return !outranks('AT-KTN',false);
  // A retained Carinthian census still competes with the 1948–49 school register.
  if(p.region==='AT-KTN'&&outranks('AT',true))return false;
  // The empire includes both provinces. Alsace-Lorraine is a separate
  // choice for the same date, and can coexist with the Schleswig returns.
  if(start<=1900&&end>=1900&&basis!=='eth'&&['DE','DE-SH','DK-NS','FR-AL'].includes(p.region)){
    const provincial=preferredYear>=start&&preferredYear<=end&&[1890,1905,1910].includes(preferredYear);
    if(provincial)return r[0]===preferredYear||p.region==='FR-AL';
    return p.region===(preferAlsace?'FR-AL':'DE')
  }
  // The Italian provinces included Trieste and land that joined Yugoslavia
  // after the war. The prewar kingdom did not cover those provinces.
  if(p.region==='IT-VG'){
    if(outranks('IT-TRS',false))return false;
    // A window can reach 1948 while the reader is viewing the 1931 kingdom.
    // Check the selected return. The other side compares dates only.
    if(end>=1948)for(const code of postwarAdriatic)
      if(choose(points.get(code),start)?.[0]>=1948)return false
  }else if(p.region==='IT-TRS'||r[0]>=1948&&postwarAdriatic.has(p.region)){
    if(outranks('IT-VG',false))return false
  }
  // Select the 1921 partition together, including the optional split of
  // Serbia. Later censuses divide the kingdom's territory differently.
  if(start<=1921&&1921<=end&&basis!=='eth'&&(p.region==='YU'||territorialReturns.YU.includes(p.region))){
    // A hidden 1921 parent must not also hide the 1916 districts below it.
    include1921=!territorialReturns.YU.some(code=>outranks(code,false,[1921]));
    if(include1921!==(r[0]===1921))return false
  }
  if(!matchesTerritory(territorialReturns)||!matchesTerritory(limitedReturns))return false;
  // The Romanian 1920 return predates the Banat border exchange. Match
  // it against the kingdom or just the component that includes Banat.
  if(p.region==='RO-TM'&&r[0]===1920&&outranks('YU',false))return false;
  if((p.region==='YU'||p.region==='YU-BBB'||p.region==='RS'&&r[0]===1931)&&
     (r[0]===1921||r[0]===1931)&&outranks('RO-TM',false))return false;
  // The 1939 Ukrainian SSR includes the Moldavian ASSR east of the Dniester.
  if(p.region==='MD-MAS'&&outranks('UA',false))return false;
  return true
}

function regionalQuestion(index,t,kind){
  // Positive list only. The table for modern Croatia includes a composite
  // estimate in 1941. The 1946 Transcarpathia row cites a demographic study.
  if(t<1880||/estimat|enumeration/i.test(kind)||index===5&&t===1946)return;
  // Follow the explicit table notes where the transcription is ambiguous.
  if(index===3&&t===1941)return ['M','Nationality and language'];
  if(index===6&&t===1941)return ['L','Reported language'];
  if(index===10&&t===1948)return ['N','Nationality'];
  if(index===5&&t===1941||index===9&&t===1920)return ['L','Mother tongue'];
  if(index===9&&(t===1923||t===1934))return ['L','Language affiliation'];
  if(kind==='Nationality')return ['N',kind];
  if(kind==='Mother tongue')return ['L',kind];
  if(kind==='Everyday language')return ['U',kind]
}
async function initRegions(){
  if(db.chapter)return;
  for(const [layout,records,prefix] of [['countries',db.countryReturns,'country-'],
                                       ['surveys',db.countrySurveys,'survey-'],
                                       ['surveys',db.countryRates,'rate-']]){
    for(const [code,[name,x,y,series]] of Object.entries(records||{})){
      if(code.includes('-')){
        const country=code.split('-')[0];
        // The 1930 Bessarabian census west of the Dniester excludes the Moldavian ASSR.
        if(layout==='countries'){
          if(code.endsWith('-UNI')||country==='DE'&&series[0][0]===1933)
            (limitedReturns[country]??=[]).push(code)
          else if(code!=='MD-MAS'&&code!=='YU-REF')territorialReturns[country]?.push(code)
        }
        else if(!code.endsWith('-EST'))(percentageReturns[country]??=[]).push(code)
      }
      const p=[name,'',noteBySrc(series[0][2]),x,y,series,prefix+code,''];
      const idx=[norm(name),...series.map(r=>norm(db.ext[r[2]][1]))];
      countryPools[layout].set(code,Object.assign(p,{x,y:merc(y),layout,region:code,idx,nearby:[],
        pop:Math.max(...series.map(r=>r[3]))}))
      if(layout==='surveys'){
        const country=code.split('-')[0],pool=code.endsWith('-EST')?percentageModels:percentageEvidence;
        if(!pool.has(country))pool.set(country,[]);
        pool.get(country).push(p)
      }
    }
  }
  // Check row identity before enriching the abbreviated regional tables.
  for(const [i,k,t,n,groups] of /*REGIONAL_GROUPS*/null){
    const row=db.regions[i][3][k];
    if(row[0]!==t||row[2]!==n)throw Error('Regional table and group counts differ');
    row[3]=groups
  }
  const raw=atob(/*REGIONAL_BOUNDARIES*/null);
  const bytes=Uint8Array.from(raw,c=>c.charCodeAt(0));
  const shapes=await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
  for(const [i,[name,x,y,source,edition,note]] of regionCatalog.entries()){
    const id='region-'+i;
    const paths=shapes[i].map(rings=>{
      for(const ring of rings)for(let k=2;k<ring.length;k++)ring[k]+=ring[k-2];
      return polygon(rings,id)
    });
    const outline={unit:id,source,year:edition,paths,region:i,note};
    const series=[];
    for(const j of i===12?[12,13]:[i]){
      const [title,file,desc,rows]=db.regions[j],code='RG'+j;
      const who=j>=12?'KSH':j===11?'Károly Kocsis':'Kocsis et al.';
      db.ext[code]=[who,title,'Region',regionURL(file),'region',desc];
      for(const row of rows){
        const [t,kind,n,values]=row,q=regionalQuestion(j,t,kind);
        if(!q)continue;
        row[1]=q[1];
        const counts=pairs(values).sort((a,b)=>b[1]-a[1]).flat();
        series.push([t,q[0],code,n,counts,null,q[1]])
      }
    }
    series.sort((a,b)=>a[0]-b[0]||Number(b[1]==='N')-Number(a[1]==='N'));
    const layout=regionLayouts.modern.includes(i)?'modern':'historical';
    const p=[name,'',layout==='modern'?'Present territory':'Historical territory',x,y,series,id,''];
    const idx=[norm(name),...series.map(r=>norm(db.ext[r[2]][1]))];
    regionPoints.push(Object.assign(p,{x,y:merc(y),region:i,layout,outline,idx,pop:Math.max(...series.map(r=>r[3]))}))
  }
}
function regionAt(x,y,points=currentRegions()){
  if(countryView())return;
  return points.find(p=>p.outline.paths.some(f=>x>=f.a&&x<=f.c&&y>=f.b&&y<=f.d&&queryPath.isPointInPath(f.p,x,y,'evenodd')))
}
function regionFrame(candidates,date){
  // The same frame must survive a resize. Otherwise the three district
  // rings in Mayo shrink to a single spot when switching to portrait.
  if(surveyView()&&date!=null){
    const rings=candidates.filter(p=>choose(p,date));
    if(rings.some(p=>censusRate(p[5][0][2])))return rings
  }
  return candidates
}
function fitRegions(points=regionFrame(currentRegions(),year)){
  if(countryView()){
    const xs=points.map(p=>p.x),ys=points.map(p=>p.y);
    const departments=points.every(p=>censusRate(p[5][0][2]));
    const pad=departments?1:2;
    free();
    fitBounds(Math.min(...xs)-pad,Math.min(...ys)-pad,Math.max(...xs)+pad,Math.max(...ys)+pad,departments?120:42);
    if(points.length>1)activeArea='regional';
    return
  }
  const paths=points.flatMap(p=>p.outline.paths);
  free();
  fitBounds(Math.min(...paths.map(f=>f.a)),Math.min(...paths.map(f=>f.b)),
    Math.max(...paths.map(f=>f.c)),Math.max(...paths.map(f=>f.d)));
  if(points.length>1)activeArea='regional'
}
function openRegions(layout=regionLayout,index=null,date=null,measure='auto'){
  if(db.chapter)return;
  stop();closePops();hideSearch();
  if(!regionalView())priorSettlement=selected;
  const point=selected||{x:cx,y:cy};
  mode='c';requestedStyle='regional';regionLayout=layout;key='';basis=measure;
  preferYugoslavTotal=layout==='countries'&&index==='YU';
  comparison=null;coverageKey='';
  const candidates=currentRegions();
  const target=countryView()?countryPools[layout].get(index):regionPoints[index]||regionAt(point.x,point.y,candidates);
  const preferred=date??year;
  const nearestDate=nearest(preferred,regionDates(index==null?candidates:[target]));
  if(layout==='countries')setCountryDetail(index,nearestDate);
  // A table isolates one source. Clear it before choosing the initial
  // marker and measure in another layout.
  if(activeTable)leaveTable();
  const valid=p=>choose(p,nearestDate);
  selected=index!=null||target&&valid(target)?target:candidates.find(valid)||target||candidates[0];
  $('inspector').scrollTop=0;
  fitRegions(regionFrame(candidates,date==null?null:nearestDate));
  changeYear(nearestDate,false,!countryView()||index!=null)
}
function leaveRegions(style){
  if(requestedStyle!=='regional')return;
  requestedStyle=style;comparison=null;selected=priorSettlement;priorSettlement=null;
  key='';basis='auto';coverageKey='';
  if(activeArea==='regional')free();
  if(mode==='c'&&years.length)year=nearest(year,years);
  if(preferredYear!=null&&!years.includes(preferredYear))preferredYear=null
}
function syncRegion(){
  if(countryView()){
    visibleTile=selectedTile=comparison=null;
    return
  }
  visibleTile=selectedTile=selected?tileByPlace.get(selected)||null:null;
  comparison=selected?{id:selected[6],outline:selected.outline,profile:selected,selected}:null
}
function regionalCoverage(v){
  const dates=new Set();
  for(const p of currentRegions()){
    const visible=countryView()?p.x>=v.l&&p.x<=v.r&&p.y>=v.t&&p.y<=v.b:p.outline.paths.some(f=>touchesFrame(f,v));
    if(visible)for(const r of p[5])if(matchMeasure(r))dates.add(r[0])
  }
  visibleYears=[...dates].sort((a,b)=>a-b);
  if(!grouped)return visibleYears;
  return [...new Map(visibleYears.map(t=>[firstYear(t),t])).values()]
}
function regionalNotes(p,r){
  const [name,url]=source(r),index=Number(r[2].slice(2));
  if(countryView()){
    const [,,,,,note,location]=db.ext[r[2]];
    const group=censusPart(p.region,r[0]);
    const splitLabel=group?.parent==='RS'?
      (group.whole?'Show Kosovo and Macedonian districts':'Show the full Serbian province'):
      (group?.whole?'Show separate territories':'Show the full census total');
    const alternate=group?
      `<button class="link" id="censusDetail" data-target="country-${group.whole?group.first:group.parent}-${r[0]}-${r[1]}">${splitLabel} · ${r[0]} ${icon('right')}</button>`:
      r[0]===1900&&['DE','FR-AL'].includes(p.region)?
      `<button class="link" id="censusDetail" data-target="country-${p.region==='DE'?'FR-AL':'DE'}-1900-L">${p.region==='DE'?'Show Alsace-Lorraine':'Show the German Empire'} · 1900 ${icon('right')}</button>`:
      '';
    const kingdom=hasYugoslavBreakdown(p.region,r[0])?
      `<button class="link" id="yugoslavDetail" data-target="country-${p.region==='YU'?'RS':'YU'}-${r[0]}-${r[1]}">${p.region==='YU'?'Show seven territories':r[0]<1948?'Show the kingdom total':'Show the federal total'} · ${r[0]} ${icon('right')}</button>`:'';
    return `<div id="source"><div class="sourceLine">${icon('book')}${anchor(url,esc(name))}</div>
      <p class="small">${esc(location)}</p>${note?`<p class="small">${esc(note)}</p>`:''}${alternate}${kingdom}</div>`
  }
  const caveat=index===3&&r[0]===1941?' This total combines language and nationality from the Hungarian and Slovak censuses. It appears only when both questions are allowed.':
    index===10&&r[0]===1948?' The source’s notes say nationality although the row is italicized.':
    index===9&&r[0]===1934?' The Roma column used ethnic origin.':
    index===6?' The Croatian column includes Bunjevci and Šokci. The Muslim category includes Bosniaks and Gorani.':'';
  return `<div id="source"><div class="sourceLine">${icon('book')}${anchor(url,esc(name))}</div>
    <p class="small">${esc(p.outline.note+caveat)}</p>
    <button class="link" id="regionTable">Open source table ${icon('right')}</button></div>`
}
function drawRegionGaps(c){
  if(countryView()||!$('local').checked)return;
  c.save();
  c.strokeStyle='#71695da0';c.lineWidth=1/z;c.setLineDash([2/z,3/z]);
  for(const p of currentRegions()){
    if(tileByPlace.has(p))continue;
    for(const f of p.outline.paths)if(intersects(f))c.stroke(f.p)
  }
  c.restore()
}
function regionLabel(p){
  if(registerScope(p))return p[0];
  if(countryPoint(p)){
    const r=choose(p,year);
    return r?db.ext[r[2]][1].split(' · ')[0]:p[0]
  }
  if(p.region===1)return z<34?'Transylvania & west':'Transylvania & western Romania';
  if(z<40&&p.region===0)return 'Transylvania';
  if(z<40&&p.region===4)return 'NE Hungary';
  return p[0]
}
