function coords(x,y){return `${Math.abs(y).toFixed(3)}°${y<0?'S':'N'}  ${Math.abs(x).toFixed(3)}°${x<0?'W':'E'}`}
function bar(arr,src,m){return `<span class="line">${arr.map(([k,v])=>`<b style="background:${color(k,m)};flex:${v}" title="${esc(groupLabel(k))} · ${sharesOnly(src)?groupPct(v,0,src):fmt(v)}"></b>`).join('')}</span>`}
function measureActions(entries,other,history){
  const canExpand=entries.length>4;
  const more=canExpand?`<button class="more link" id="more" aria-expanded="${showMore}">${showMore?'Show fewer':nameLanguage==='en'?'Show all '+entries.length+' groups':`Show all groups (${entries.length})`} ${icon(showMore?'up':'arrow')}</button>`:'';
  if(!history)return more;
  const hasActions=history.some(r=>r[4].length>8)||new Set(history.map(r=>r[0])).size<history.length;
  if(!hasActions)return '';
  let change='';
  if(other){
    const full='View '+question(other).toLowerCase();
    const text=other[1]==='N'?'View ethnicity':other[1]==='X'?'View affiliations':full.length>19?'View language':full;
    const accessible=nameLanguage==='en'?full:tr(text)+' · '+tr(question(other));
    change=`<button id="other" class="link" aria-label="${esc(accessible)}" title="${esc(accessible)}">${esc(text)} ${icon('right')}</button>`
  }
  return `<div class="measureActions">${more}${change}</div>`
}
function distribution(entries,total,m,src,other=null,history=null,denominator=total){
  const share=sharesOnly(src),grid=m==='E',multi=multiple(m,src),rows=entries.slice(0,showMore?entries.length:4);
  const rowCount=history?.length?Math.min(4,Math.max(...history.map(r=>r[4].length/2))):0;
  const base=share?entries.reduce((a,d)=>a+d[1],0):denominator;
  let u=0,stops=entries.map(([k,v])=>{
    let a=u;u+=360*v/base;return `${color(k,m)} ${a}deg ${u}deg`
  });
  let ring=multi||mapStyle==='area'?'':`<div class="donut" style="background:conic-gradient(${stops.join(',')})" aria-hidden="true"></div>`;
  let num=grid?`<span>Strongest map evidence</span><strong style="font-size:23px">${esc(groupLabel(entries[0][0]))}</strong>`:`<span>${selectedTile?.parts?'Population in mapped entries':share?'Resident population':stateReturn(src)?db.ext[src][7]:m==='U'&&src==='at'?'Citizens enumerated':registerScope(selected)?.count||'Recorded population'}</span><strong>${fmt(total)}</strong>`;
  return `<div class="dist">${ring}<div class="num">${num}</div></div>
  ${mapStyle==='area'&&!multi?'<div class="mixLine">'+bar(entries,src,m)+'</div>':''}
  ${share?'<p class="small">'+(declaration(src)?'Shares use valid declarations. Population includes all residents.':'The source gives rounded shares and total population only.')+'</p>':''}
  ${multi?'<p class="small">People could give multiple answers. The percentages may exceed 100% in total.</p>':''}
  <div class="shares" ${rowCount?`style="--share-rows:${rowCount}"`:''}>${rows.map(([k,v])=>`<div class="share"><span class="key" translate="no">${dot(k,m)}${esc(groupLabel(k,m))}</span><span>${grid||share?'':fmt(v)}</span><strong>${groupPct(v,denominator,src)}</strong></div>`).join('')}</div>
  ${measureActions(entries,other,history)}`
}
// Rank named groups by peak share across measures, with unallocated categories at the top.
// The detail table retains each return’s source ranking.
const residualGroups=new Set(['ieu','nonch','na','ot','su','ou','nc','ud','unlang','noans','refuse','admin']);
// Related labels occupy neighboring positions even when a census switches
// between a combined category and several separate ones. This affects the
// chart only. Each published value retains its own segment and tooltip.
const slavicBands=[
  ['sc','sr','hr','so','bu','bss','bhr','kr','scr','hrs','ssr','sl','sme','mes','mefour','bs','bn','me','mk','bg','go','south','southall'],
  ['sk','cz','skcz','cm','mo','cms','si','cslo','csm','pl'],
  ['rt','rua','ua','ru','rl','by']
];
const slavicBand=new Map(slavicBands.flatMap(band=>band.map(k=>[k,band])));
function stackOrder(series){
  const peak=new Map(),rest=residualGroups;
  for(const [total,items] of series)for(const [k,n] of items){
    peak.set(k,Math.max(peak.get(k)||0,n/total))
  }
  const order=[...peak.keys()].sort((a,b)=>Number(rest.has(a))-Number(rest.has(b))||peak.get(b)-peak.get(a)||(a<b?-1:a>b?1:0))
  // Give the combined label and its constituent labels a common position
  // anchored to the earliest label in the series. Keep each count distinct.
  const related=[...peak.keys()].filter(k=>k==='rt'||k==='rua'||k==='ua');
  if(peak.has('rua')&&related.length>1){
    const [first,...later]=related;
    for(const k of later)order.splice(order.indexOf(k),1);
    order.splice(order.indexOf(first)+1,0,...later);
  }
  for(const band of slavicBands){
    const members=order.filter(k=>slavicBand.get(k)===band);
    if(members.length<2)continue;
    const [first,...rest]=members;
    for(const k of rest)order.splice(order.indexOf(k),1);
    order.splice(order.indexOf(first)+1,0,...rest)
  }
  // The stack is bottom-up. Keep both published categories distinct.
  if(peak.has('hu')&&peak.has('jw')){
    order.splice(order.indexOf('jw'),1);
    order.splice(order.indexOf('hu')+1,0,'jw')
  }
  return order
}
const stackOrders=new WeakMap();
function placeOrder(p){
  if(!stackOrders.has(p))stackOrders.set(p,stackOrder(p[5].map(r=>[shareBase(r),pairs(r[4])])));
  return stackOrders.get(p)
}
function stackParts(order,items){
  const values=new Map(items);
  return order.filter(k=>values.has(k)).map(k=>[k,values.get(k)])
}
// Compare fractions of the drawn bar, including in multiple-response years.
// Only an unambiguous offset at a run's edge can move Other. Look from
// both ends so a middle year can keep the same alignment. No reclassification.
function historyStacks(order,series){
  const shares=series.map(items=>{
    const total=items.reduce((sum,[,n])=>sum+n,0);
    return new Map(items.map(([k,n])=>[k,total?n/total:0]))
  });
  // Compare like positions when adjacent years use different labels.
  // Only the position of Other can change. Never split or relabel it.
  const bands=new Map();
  for(const k of order){
    if(residualGroups.has(k)||k==='ns'||k==='of')continue;
    const id=slavicBand.get(k)||k;
    if(!bands.has(id))bands.set(id,[]);
    bands.get(id).push(k)
  }
  const positions=[...bands.values()].map(keys=>({
    key:keys.at(-1),related:keys.length>1,
    values:shares.map(row=>keys.reduce((total,k)=>total+(row.get(k)||0),0))
  }));
  const close=(gain,loss,minimum)=>Math.min(gain,loss)>=minimum*Math.max(gain,loss)-1e-10;
  const targets=[];
  for(const [i,base] of shares.entries()){
    for(const dir of [1,-1]){
      for(let j=i+dir;shares[j];j+=dir){
        const row=shares[j],gain=(row.get('ot')||0)-(base.get('ot')||0);
        if(gain<.10-1e-10)break;
        const matches=positions.filter(({related,values})=>{
          const loss=values[i]-values[j];
          if(close(gain,loss,.8))return true;
          // Allow a slightly wider match only when both adjacent
          // censuses independently indicate the same Slavic band.
          const next=shares[j+dir];
          if(!related||!next||j!==i+dir||!close(gain,loss,.75))return false;
          const otherGain=row.get('ot')-(next.get('ot')||0);
          return otherGain>=.10-1e-10&&close(otherGain,values[j+dir]-values[j],.75)
        });
        if(matches.length!==1)break;
        const {key}=matches[0],distance=Math.abs(j-i);
        if(distance>1&&targets[j-dir]?.key!==key)break;
        if(!targets[j]||targets[j].distance>distance)targets[j]={key,distance}
      }
    }
  }
  return series.map((items,i)=>{
    const parts=stackParts(order,items);
    if(!targets[i])return parts;
    const {key}=targets[i],other=parts.findIndex(([k])=>k==='ot');
    const [band]=parts.splice(other,1);
    // Keep the Hungarian/Jewish pair together. Negligible remnants of a
    // formerly dominant group should not lift Other off the baseline.
    const rank=order.indexOf(key==='hu'&&order.includes('jw')?'jw':key);
    let at=0,below=0;
    while(at<parts.length&&order.indexOf(parts[at][0])<=rank){
      below+=shares[i].get(parts[at++][0])
    }
    parts.splice(below<.01?0:at,0,band);
    return parts
  })
}
function fullHistory(p){
  let out=[],used=new Set();
  for(let r of p[5]){
    if(used.has(r[0]))continue;
    let v=exact(p,r[0])||r;
    used.add(r[0]);out.push(v)
  }
  return out
}
function chartCoverage(area){
  return area?.scopeNote||(area?.fragment||area?.partial?'Partial coverage':'')
}
function histChart(p){
  let arr=fullHistory(p),order=placeOrder(p);
  const coverage=arr.map(r=>chartCoverage(p.areas?.get(r)));
  if(arr.length<2&&!coverage.some(Boolean))return '';
  const stacks=historyStacks(order,arr.map(r=>pairs(r[4])));
  let max=Math.max(...arr.map(x=>x[3])),prefer=chartType==='people',axis=[...new Set([0,Math.floor((arr.length-1)/2),arr.length-1])];
  let btn=`<div class="tabs">${arr.length>1?`<button id="playPlace" title="${playTimer?'Pause':'Play place history'}" aria-label="${playTimer?'Pause':'Play place history'}">${icon(playTimer?'pause':'play')}</button>`:''}<button id="number" aria-pressed="${prefer}" title="Population counts">Count</button><button id="percent" aria-pressed="${!prefer}" title="Population shares">%</button></div>`;
  let msg=arr.some(r=>r[1]==='L'||r[1]==='U')?'Underlined bars show language. ':'';
  const multi=arr.some(r=>multiple(r[1],r[2])),shares=arr.some(r=>sharesOnly(r[2]));
  if(prefer&&(multi||shares))msg+='Bar height shows population. ';
  if(multi)msg+='For multiple answers, colors show each group’s share of responses.';
  if(shares)msg+=arr.some(r=>declaration(r[2]))?'Colors show shares of valid declarations.':'The 1989 shares are rounded.';
  if(!multi&&!shares)msg+='Select a bar to change the census.';
  if(coverage.some(Boolean))msg=msg.trim()+' Striped bars mark incomplete coverage or different census boundaries.';
  return `<div class="rule"></div><div class="row"><h3>Through time</h3>${btn}</div>${arr.length?`<div id="plot" role="group" aria-label="Population at available censuses">${arr.map((r,j)=>{
    let [t,m,s,n,v]=r;
    const total=responseTotal(v),height=prefer?100*n/max:100;
    let text=t+' · '+question(r)+' · '+fmt(n)+(multiple(m,s)?' people · '+fmt(total)+' responses':'');
    if(coverage[j])text+=' · '+coverage[j];
    return `<button data-index="${j}" ${coverage[j]?'data-partial':''} class="${choose(p,year)===r?'this':''} ${m==='L'||m==='U'?'language':''}" aria-label="${esc(text)}" title="${esc(text)}">${stacks[j].reverse().map(([k,v])=>`<b data-group="${k}" style="height:${height*v/total}%;background:${color(k,m)}"></b>`).join('')}</button>`
  }).join('')}</div><div id="axis">${axis.map(j=>`<span>${arr[j][0]}</span>`).join('')}</div>`:''}
  <div id="chartNote">${esc(msg.split(/(?<=\.) /).map(tr).join(' '))}</div>`
}
function sourceLine(p,r){
 let [n,url]=source(r),desc=r[2][0]==='v'?r[6]+' · '+(r[1]==='L'?'a':'n')+' series':r[2][0]==='h'||r[2]==='at'?p[6].replace(/^A/,'')+' · '+(r[6]||p[1]||p[0]):r[6]||'Census table · '+tr(noteBySrc(r[2])).toLocaleLowerCase(nameLanguage);
 const diff=r[0]===1992&&r[2]==='vbh'&&['Diosig','Mihai Bravu'].includes(p[0]);
 return `<div id="source"><div class="sourceLine">${icon('book')}<button id="record">${esc(n)}</button>${anchor(url,icon('external')+'<span class="a11y">Open source</span>')}</div>
 <small>${esc(desc)} · <button class="link" id="notes">Notes</button></small>${diff?'<p class="info">Two entries differ between sources. See notes.</p>':''}</div>`
}
function head(title,n,names,sub){
 return `<div class="meta"><span class="eyebrow">${icon('pin')}${esc(title)}</span><div><button id="center" aria-label="Center selection" title="Center selection">${icon('focus')}</button><button id="unpick" aria-label="Clear selection" title="Clear selection">${icon('close')}</button></div></div>
 <h2 translate="no">${esc(n)}</h2>${names?.alternatives.length?'<button type="button" class="alt" id="placeAliases"></button>':''}<p class="minor">${esc(sub)}</p><div class="rule"></div>`
}
function gridPanel(){
  if(!pin)return `<h2>Regional estimates</h2><p class="info">Select any colored grid cell to see the mix of groups recorded on historical maps for ${year}.</p><div class="rule"></div><h3>Map evidence</h3><p class="info">An estimate can stay unchanged for many years. Zoom out for Europe or search for a place.</p>`;
  let [x,y,n]=pin,arr=gridInfo(x,y),past=cellHistory(x,y);
  let out=head('Regional estimate',n||'Selected area',null,coords(x,y)+' · 5′ grid cell');
  if(!arr.length)out+=`<h3>No estimate for ${year}</h3><p class="info">Pick a colored cell inside the study area.</p>`;
  else out+=`<div class="subrow"><h3>Map evidence</h3><span class="stamp">${year}</span></div>${distribution(arr,1000,'E')}<p class="info">Shares reflect the historical maps used in the model. A cell can cover several villages.</p>`;
  if(past.length>0){
    const order=stackOrder(past.map(t=>[1000,t[2]]));
    out+=`<div class="rule"></div><h3>Estimates through time</h3><div class="quick">${past.filter(t=>t[2].length).map(([a,b,v])=>`<button data-y="${a}" style="${a<=year&&b>=year?'color:var(--accent)':''}"><span>${a===b?a:a+'–'+b}</span><span style="width:55%">${bar(stackParts(order,v))}</span></button>`).join('')}</div>`
  }
  return out+`<div id="source"><div class="sourceLine">${icon('book')}${anchor(hgurl,'Historical Ethnic Geography')}</div><small>Baseline series · 1886–2020</small></div>`
}
function surveyDetail(p,names){
  if(!p)return '<h2>Surveys &amp; rates</h2><p class="info">Select a ring to see the question, reported percentages and source.</p>';
  const r=choose(p,year);
  const [publisher,,kind]=db.ext[(r||p[5][0])[2]];
  let out=head(kind,names.title,names,publisher);
  out+=`<div class="tabs surveyDates" role="group" aria-label="Year of record">${p[5].map(x=>
    `<button data-y="${x[0]}" aria-pressed="${r===x}">${x[0]}</button>`).join('')}</div>`;
  if(!r)return out+`<p class="info">No percentage for this area in ${periodTitle()}. Choose an available year above.</p>`;
  const rate=censusRate(r[2]);
  let note='Only positive shares appear here. Rounding and multiple answers can affect the total.';
  if(p.region==='IT-HOME')note='The four percentages appear as published. Unreported answers remain unassigned.';
  if(rate){
    const limit=p.region.endsWith('-EST')?'Rounding can affect the total.':'People may speak more than one language.';
    note=r[4].length>2?'The ring shows the largest estimated share. '+limit:
      'The ring highlights one percentage. Check the source note for who was counted.'
  }
  out+=`<div class="subrow"><h3>${question(r)}</h3><span class="stamp">${r[0]}</span></div>
    <p class="minor">${rate?esc(r[7]):esc(surveySample(r))+' · '+esc(r[7])+' · survey percentages'}</p>
    <div class="surveyShares">${pairs(r[4]).map(([k,v])=>`
      <div><span class="key" translate="no">${dot(k,r[1])}${esc(groupLabel(k,r[1]))}</span><strong>${groupPct(v,100,r[2])}</strong>
      <span class="surveyBar"><i style="width:${v}%;background:${color(k,r[1])}"></i></span></div>`).join('')}</div>
    <p class="info">${note}</p>`;
  // Switch questions or compare the city and national estimates one at a time.
  const model=p.region.endsWith('-EST'),pool=model?percentageModels:percentageEvidence;
  const other=pool.get(p.region.split('-')[0])?.find(q=>
    q!==p&&(model||q.x===p.x&&q.y===p.y)&&q[5].some(row=>row[0]===r[0]));
  if(other){
    const alternate=other[5].find(row=>row[0]===r[0]);
    out+=`<button class="link" id="alternateSurvey" data-target="${other[6]}-${r[0]}">${model?esc(other[0])+' · ':''}${esc(question(alternate))} · ${r[0]} ${icon('right')}</button>`
  }
  return out+regionalNotes(p,r)
}
// National sources and state maps are different observations. Link the two
// without attributing a state distribution to an individual municipality.
function austrianMapLink(t,count){
  const hash='austria-'+t+'-areas';
  return `<a class="link" data-map="${hash}" href="${esc(mapLink(hash))}">${t} · ${count} of 9 states ${icon('right')}</a>`
}
function stateCount(data,t){
  return Object.values(data.austriaStates||{}).filter(([,dates])=>dates.includes(t)).length
}
function relatedMaps(p,r){
  if(!r||activeTable||!db.dataIndex?.local||mode!=='c'||regionalView()&&!countryView())return '';
  const t=r[0],code=countryView()?p.region.split('-')[0]:mapTerritory(selectedTile||{p,r,outline:boundaryFor(p,r)});
  const tables=separateMaps(db.dataIndex,code,t,1,r[2]);
  let out='';
  if(countryView()&&(code!=='AT'||!stateCount(db,t))){
    const row=localPeriod(db.dataIndex,code,1,t);
    out=row?'<p class="small">Default map · '+t+' · '+esc(db.dataIndex.names[code])+'<br>'+
      coverageMaps('local-'+code+'-'+t+'-1',row.slice(2))+'</p>':
      '<p class="small">No default local map for '+esc(db.dataIndex.names[code])+' in '+t+'.</p>'
  }
  return out+(tables?'<div class="small">Separate census tables'+tables+'</div>':'')
}
function austrianCoverage(p,r){
  if(mode!=='c'||!db.austriaStates||activeTable)return '';
  if(regionalView()){
    if(!r||!['AT','AT-EST','AT-KTN','AT-BGL'].includes(p?.region))return '';
    const n=stateCount(db,r[0]);
    return n?`<p class="small">State maps · ${austrianMapLink(r[0],n)}</p>`:''
  }
  const start=grouped?firstYear(year):year,end=grouped?start+windowSize-1:start;
  if(end<1920||start>1991||basis==='eth'||r&&!stateReturn(r[2])||start<=1910&&preferredYear===1910)return '';
  const owner=selected?.[5]?.find(row=>db.austriaStates[row[2]]);
  if(!owner&&!selected?.[5]?.some(row=>stateReturn(row[2])))return '';
  const states=Object.values(db.austriaStates).map(([id])=>byID.get(id)).filter(q=>q&&choose(q,year));
  if(!states.length){
    if(start<=1949&&end>=1949)return '<p class="info">No Austrian state total here. The <a class="link" href="#country-AT-KTN-EDU-1949-L">1949 Carinthia register</a> covers pupils only.</p>';
    return ''
  }
  const state=owner&&states.find(q=>q[6]===db.austriaStates[owner[2]][0]);
  const button=state?`<button class="switch" data-state="${state[6]}">Show ${esc(state[0])} state total · ${choose(state,year)[0]} ${icon('right')}</button>`:'';
  const scope=r?'Figures cover whole states.':state?'This place has no separate return.':'No return for the selected area.';
  return `<p class="small">Austria · ${states.length} of 9 states with returns. ${scope}</p>${button}`
}
function detail(){
 if(loadingSeries)return;
 syncTile();
 let p=areaProfile(selectedTile),names,out='';
 if(mode==='e')out=gridPanel();
 else if(surveyView()){
   names=p?orderedNames(p):null;
   out=surveyDetail(p,names)+austrianCoverage(p,p&&choose(p,year))+relatedMaps(p,p&&choose(p,year))
 }
 else if(regionalView()&&!p){
   out=`<h2>Regional history</h2><p class="info">Select a region to explore its census history. A blank outline has no return for this date and measure.</p>`
 }
 else if(!p){
   out=`<div class="eyebrow">${icon('pie')} Census map</div><h2>${periodTitle()}</h2><p class="info">Select a place on the map or search for a historic name to see its population and census history.</p><div class="rule"></div><h3>${fmt(mapped.length)} mapped ${mapStyle==='area'?'areas':'places'}</h3><div class="quick">${mapped.slice(0,7).map(a=>`<button data-place="${esc(a.p[6])}"><span translate="no">${esc(areaName(a))}</span>${fmt(a.r[3])}</button>`).join('')}</div>
    <p class="info">${mapStyle==='area'?'Select a colored area to inspect its census entries.':'Circle area is proportional to the recorded population. Zoom in to separate nearby villages.'}</p>`;
 }else if(!p[5].length){
   names=orderedNames(p);
   out=head(historicTiles?'Historic area':'Tile',names.title,names,coords(p.x,p[4]))+`<p class="info">${coverageExplanation(comparison?.id)||'No matching tile in this time window. Switch to Pie charts to inspect individual returns.'}</p>`
   out+=austrianCoverage(p,null)
 }else{
   const r=mapStyle==='area'?selectedTile?.r:choose(p,year),other=p[5].find(x=>r&&x[0]===r[0]&&x[1]!==r[1]);
   const title=regionalView()?'Regional history':historicTiles?'Historic area':mapStyle==='area'?'Tile':r?noteBySrc(r[2]):'Selected place';
   names=orderedNames(p);
   const reg=r? db.ext[r[2]]?.[1]||(r[2][0]==='b'||r[2].startsWith('ksh')?'Hungary':r[2].startsWith('tk')?study(r[2])[0]:r[2][0]==='v'?county[r[2].slice(1)]+' County · Romania':['hr','hr00'].includes(r[2])?'Croatia-Slavonia':r[2]==='at'?p[2]+' · Cisleithania':r[2][0]==='h'?p[2]+' County · Hungary':continents[r[2].slice(0,2)]):(p[2]||'');
   if(regionalView()){
     const dates=regionDates([p]),scope=registerScope(p);
     const period=dates.length===1?String(dates[0]):dates[0]+'–'+dates.at(-1)+' · '+dates.length+' '+(scope?.dates||'census dates');
     const unit=countryView()?(r?db.ext[r[2]][1]:p[0]):names.title;
     out=head(scope?.title||(countryView()?'Country or constituent':title),unit,names,period)
   }else if(selectedTile?.parts){
     out=head(title,names.title,names,areaSubtitle(selectedTile)+' · '+coords(p.x,p[4]))
   }else out=head(title,names.title,names,reg+' · '+coords(p.x,p[4]));
   const coverage=austrianCoverage(p,r)+relatedMaps(p,r);
   out+=coverage;
   if(r){
    let [t,m,s,total,counts]=r;
    out+=`<div class="subrow"><h3>${question(r)}</h3><span class="stamp">${t}</span></div>${distribution(pairs(counts),total,m,s,other,p[5],groupTotal(r))}`;
    const outline=selectedTile?.outline||displayBoundary(p,r);
    if(mapStyle==='area'&&outline){
      const label=geometryNote(outline,r);
      if(regionalView())out+=`<p class="outlineText compare">${esc(regionalLabel())} · ${outline.year} ${outline.source}</p>`;
      else if(historicTiles)out+=`<p class="outlineText compare" title="${esc(geometryDetails(outline,r))}">${esc(comparisonLabel(selectedTile))}</p>`;
      else if(label)out+=`<p class="outlineText" title="${esc(geometryDetails(outline,r))}"><span class="outlineCue">${esc(label)}</span></p>`;
      else out+=`<p class="outlineText" title="${esc(geometryDetails(outline,r))}">${t} outline · ${esc(outline.source)}</p>`
    }
    if(outline?.joined)out+='<p class="small">'+esc(geometryDetails(outline,r))+'</p>';
    if(historicTiles&&selectedTile?.roster){
      out+='<p class="small">The published municipality total covers this area. Village subtotals are listed separately in Tiles.</p>'
    }else if(historicTiles&&selectedTile?.landShare!=null){
      const share=selectedTile.landShare;
      const coverage=nameLanguage==='en'?`Reporting tiles cover ${formatShare(100*share)} of the reference area. The minimum is ${minimumLandShare*100}%.`:
        `${tr('Coverage')} ${formatShare(100*share)} (${tr('minimum')} ${minimumLandShare*100}%).`;
      out+=`<p class="small">${esc(coverage)}${share<.9995?' Figures cover the reported population only.':''}</p>`
    }
    if(historicTiles&&outline?.fineTiles){
      const ids=outline.fineTiles;
      const names=ids.map(k=>db.refinements.cellNames?.[k]||anchorFor(k)?.[0]||swissGeometries.get(k)?.seat?.[0]||(k.startsWith('X')?'Unnamed tile '+k:k));
      out+=`<details class="edgeSource"><summary>How this outline was drawn</summary><p class="small">${esc(refinedDescription(outline,selectedTile.edition))}</p><p class="small" translate="no">${names.map(esc).join(' · ')}</p></details>`
    }
    if(mapStyle==='area'&&!historicTiles&&outline?.trimmed)out+=`<p class="small">Follows the modern national border.</p>`;
    if(historicTiles&&selectedTile?.comparisonID==='URO21_31379'){
      out+=`<p class="small">Before 1930, Peștiș included Șinteu. The earlier figures cover only the reporting villages. ${anchor(kia+'erd2002/bhetn02.pdf#page=143','Bihor, pp. 143–144')}</p>`
    }
    if(historicTiles&&selectedTile?.comparisonID==='URO21_26564'&&t>=1956){
      const note=t===1956?' The separate Podgoria return is excluded.':'';
      out+=`<p class="small">By 1956, Oradea included Episcopia Bihorului and Seleuș.${note} ${anchor(kia+'erd2002/bhetn02.pdf#page=2','Varga · Bihor, p. 2')}</p>`
    }
    if(mapStyle==='area'&&outline?.source==='geoBoundaries'&&selectedTile?.parts){
      out+='<p class="small">Only mapped entries contribute. Place coverage can change across censuses.</p>'
    }
    if(selectedTile?.outline.divided)out+='<p class="small">Only returns from this side of the modern border contribute.</p>';
    if(selectedTile?.scopeNote)out+='<p class="small">'+esc(selectedTile.scopeNote)+'</p>';
    else if(selectedTile?.fragment)out+='<p class="small">Partial coverage. This return covers only part of the area.</p>';
    else if(selectedTile?.partial)out+='<p class="small">The full historic outline is shown. Only some component tiles have separate returns for this date.</p>';
    if(mapStyle==='area'&&!selectedTile)out+='<p class="small">This record has no area fill. Switch to Pie charts for its location.</p>';
    let warning=cautions(selectedTile?.outline.labelPlace?selectedTile.p:p,r);
    if(selectedTile?.outline.common&&r[2].startsWith('xRS'))warning=db.additions[r[2]].note+' '+comparisonMethod(selectedTile);
    if(warning)out+=`<p class="caution">${esc(warning)}</p>`;
    else if(/sum of [0-9]+ city parts/.test(r[6]||''))out+=`<p class="small">${esc(r[6].split(' · ').at(-1).replace('sum of','Sum of'))}. The area covered can change between censuses.</p>`;
   }else{
    let best=nearest(year,p[5].map(x=>x[0]));
    if(!coverage)out+=`<h3>No matching record · ${periodTitle()}</h3><p class="info">${mapStyle==='area'?coverageExplanation(comparison?.id)||'This exact area has no matching return.':'This place has no record in the current map and measure.'} The chart below shows available returns.</p>`;
    out+=`<button class="switch" data-y="${best}">Show ${best} ${icon('right')}</button>`;
   }
   const same=mapStyle==='area'?[]:p.nearby.filter(a=>a!==p&&a.x===p.x&&a.y===p.y&&choose(a,year));
   if(same.length)out+=`<p class="small">Same mapped coordinates · ${same.map(a=>`<button class="link" translate="no" data-place="${esc(a[6])}">${esc(a[0])} (${fmt(choose(a,year)[3])})</button>`).join(' · ')}</p>`;
   out+=histChart(p)+communeDetails(p,r);
   if(r)out+=regionalView()?regionalNotes(p,r):selectedTile?.parts?areaNotes(selectedTile):sourceLine(selectedTile?.p||p,r);
   out+=nameIndex(names)
 }
 $('detail').innerHTML=out;
 localize($('detail'));
 bindNameLine(p,names);
 if($('regionTable'))$('regionTable').onclick=()=>archive(Number(selectedTile.r[2].slice(2)));
 for(const alternate of [$('censusDetail'),$('yugoslavDetail'),$('alternateSurvey')]){
   if(alternate)alternate.onclick=()=>openFeatured(alternate.dataset.target)
 }
 if($('unpick'))$('unpick').onclick=()=>{stop();if(mode==='c')selected=null;else pin=null;legend();detail();requestMap(true)};
 if($('center'))$('center').onclick=()=>{
   if(regionalView()){fitRegions([selected]);return}
   const outline=comparison?.outline;
   const point=outline?.labelPlace?labelPoint({p:selected,outline}):selected;
   cx=mode==='c'?point.x:pin[0];cy=mode==='c'?point.y:merc(pin[1]);
   z=Math.max(z,mode==='c'?250:68);free();requestMap(true)
 };
 if($('more'))$('more').onclick=()=>{showMore=!showMore;detail()};
 if($('number'))for(const id of ['number','percent'])$(id).onclick=()=>{chartType=id==='number'?'people':'share';detail()};
 const broader=$('detail').querySelector('[data-commune]');
 if(broader)broader.onclick=()=>{
   if(requireTileGeometry(()=>broader.click(),'historic'))return;
   requestedStyle='historic';basis='auto';selected=byID.get(broader.dataset.commune);comparison=null;selectDate(1956,true)
 };
 if($('playPlace'))$('playPlace').onclick=playPlace;
 if($('other'))$('other').onclick=()=>{let m=(selectedTile?.r||choose(p,year))[1];setBasis(m==='N'||m==='X'?'lang':'eth')};
 if($('notes'))$('notes').onclick=$('record').onclick=()=>recordNotes(selectedTile?.p||p,selectedTile?.r||choose(p,year),selectedTile?.outline);
 for(let b of $('detail').querySelectorAll('[data-y]'))b.onclick=()=>{basis='auto';if(mode==='c')selectDate(+b.dataset.y,true);else changeYear(+b.dataset.y)};
 const stateButton=$('detail').querySelector('[data-state]');
 if(stateButton)stateButton.onclick=()=>select(byID.get(stateButton.dataset.state),false);
 for(let b of $('detail').querySelectorAll('[data-place]'))b.onclick=()=>select(anchorFor(b.dataset.place),true);
 for(const b of $('detail').querySelectorAll('[data-village]'))b.onclick=()=>{
   const q=byID.get(b.dataset.village);
   requestedStyle='pie';selected=q;updateRecords();select(q,true)
 };
 for(const b of $('detail').querySelectorAll('[data-notes]'))b.onclick=()=>{
   const part=selectedTile.parts.find(a=>a.p[6]===b.dataset.notes);
   recordNotes(part.p,part.r,selectedTile.wider?part.outline:selectedTile.origins?comparisonOutline(selectedTile.origins.get(part.p)):selectedTile.outline)
 };
 if($('plot')){
   let arr=fullHistory(p),msg=$('chartNote').innerHTML;
   for(let b of $('plot').children){
     let r=arr[+b.dataset.index];
     const coverage=chartCoverage(p.areas?.get(r));
     const describe=(k,v)=>{
       const number=sharesOnly(r[2])?'':fmt(v)+' · ';
       const multipleNote=multiple(r[1],r[2])?' of residents · '+pct(v,responseTotal(r[4]))+' of responses':'';
       $('chartNote').innerHTML=`<strong>${r[0]} · ${fmt(r[3])}</strong> · ${question(r)}<br>${dot(k,r[1])} ${esc(groupLabel(k,r[1]))} · ${number}${groupPct(v,groupTotal(r),r[2])}${multipleNote}${coverage?'<br>'+esc(coverage):''}`
       localize($('chartNote'))
     };
     b.onmouseenter=b.onfocus=()=>describe(r[4][0],r[4][1]);
     const values=new Map(pairs(r[4]));
     for(const segment of b.children){
       const group=segment.dataset.group;
       segment.onmouseenter=()=>describe(group,values.get(group))
     }
     b.onmouseleave=b.onblur=()=>{$('chartNote').innerHTML=msg};
     b.onclick=()=>{if(!exact(p,r[0]))basis='auto';selectDate(r[0],true)};
   }
 }
}
function reveal(){
 $('hint').hidden=true;
 if(document.body.classList.contains('wide'))toggleWide();
 if(mode==='e')legend();detail();$('inspector').scrollTop=0;requestMap(true);
 if(innerWidth<=880)$('time').scrollIntoView({behavior:'smooth',block:'start'})
}
// The village used to label a reporting area may lack an individual return.
function opensCurrentCensus(p){
  return choose(p,year)||mapStyle==='area'&&(tileByID.has(p[6])||historicTiles&&tileByPlace.has(p))
}
function select(p,pan,tile=null){
 if(p&&needPlaceHistory(p,()=>select(p,pan,tile)))return;
 stop();showMore=false;hideSearch();closePops();
 if(tile?.context){
   requestedStyle='historic';selected=p;
   comparison=tileHistory(tile.comparisonID,null,true);
   changeYear(tile.r[0],false,true);
   reveal();return
 }
 if(regionalView()){
   if(pan){openRegions(p.layout,p.region,year);fitRegions([p])}
   else selected=p;
   reveal();return
 }
 if(mode==='e'||p.town){
   if(mode!=='e'){priorView={cx,cy,z,activeArea};mode='e';key='';year=clamp(year,1886,2020);updateRecords()}
   pin=[p.x,latAt(p.y),p[0]];
 }else{
   selected=p;comparison=tile?tileHistory(geometryID(tile),tile,historicTiles):null;
   if(pan&&!tile&&p[5].length&&!opensCurrentCensus(p)){
     if(activeTable)leaveTable();
     basis='auto';
     if(!choose(p,year)){year=nearest(year,p[5].map(r=>r[0]));preferredYear=grouped?year:null;showSource(p,year)}
     updateRecords()
   }
 }
 if(pan){
   cx=p.x;cy=p.y;z=mode==='e'?Math.max(z,70):Math.max(z,210);free()
 }
 reveal()
}
let results=[],pick=-1;
function hideSearch(){
 $('results').hidden=true;$('query').setAttribute('aria-expanded',false);$('query').removeAttribute('aria-activedescendant');pick=-1
}
function suggest(){
 let input=$('query'),q=norm(input.value),list=$('results');
 let pool=countryView()?currentRegions():regionalView()?regionPoints:q.length?[...places.filter(p=>!p[6].startsWith('TOTU')||p[5].some(r=>resolutionVisible(r))),...db.cities]:['M5700001','M3700001','M2700001','M1900001','A101023','M5800001'].map(id=>byID.get(id));
 let found=[];
 for(let p of pool){
   let score=0;
   if(!p)continue;
   if(!q)score=1;
   else for(let v of p.idx){
     if(v===q)score=Math.max(100,score);
     else if(v.startsWith(q))score=Math.max(70,score);
     else if(v.includes(q)&&q.length>=3)score=Math.max(10,score);
   }
   if(regionalView()&&q&&norm(formatPlace(p)).includes(q))score=Math.max(70,score);
   if(!score)continue;
   if(q)score+=Math.log10(1+p.pop)+(p.town?-11:choose(p,year)?4:0);
   found.push({p,score})
 }
 found.sort((a,b)=>b.score-a.score);
 let used=new Set();
 results=found.filter(({p})=>{
   const k=[p.x.toFixed(1),p.y.toFixed(1),p[0]].join('|');
   if(p.town&&used.has(k))return false;
   used.add(k);return true
 }).slice(0,countryView()?currentRegions().length:regionalView()?regionPoints.length:10).map(f=>f.p);
 pick=-1;
 list.innerHTML=(q?'':regionalView()?'<p class="eyebrow">Explore a region</p>':'<p class="eyebrow">Explore a place</p>')+(results.map((p,j)=>{
   const a=p.town?[]:p[5],n=p.town||mode==='e'?'Regional estimates':`${esc(p[2])}${isDistrict(a[0])?' · '+noteBySrc(a[0][2]):''} · ${a[0][0]}${a.at(-1)[0]!==a[0][0]?'–'+a.at(-1)[0]:''}${mode==='c'&&!opensCurrentCensus(p)?' · Opens '+nearest(year,a.map(x=>x[0])):''}`;
   const primary=p.town?p[0]:formatPlace(p);
   const other=p.town?'':primary!==p[0]?p[0]:p[1];
   return `<button type="button" role="option" id="result${j}" data-j="${j}">${icon(p.town?'grid':'pin')}<span><strong translate="no">${esc(primary)}${other?' · '+esc(other):''}</strong><small>${n}</small></span></button>`
 }).join('')||'<p>No matching places. Try a shorter name.</p>');
 localize(list);
 for(let b of list.querySelectorAll('button'))b.onclick=()=>takeResult(+b.dataset.j);
 list.hidden=false;input.setAttribute('aria-expanded',true)
}
function takeResult(j){if(results[j]){select(results[j],true);$('query').value='';$('query').blur()}}
function searchEvents(){
 let input=$('query');
 input.onfocus=input.oninput=suggest;
 input.onkeydown=e=>{
   if(e.key==='Escape'){hideSearch();input.blur()}
   if(e.key==='Enter'){takeResult(Math.max(0,pick));return}
   if(!results.length||!['ArrowDown','ArrowUp'].includes(e.key))return;
   e.preventDefault();
   pick=(pick+(e.key==='ArrowDown'?1:-1)+results.length)%results.length;
   for(let b of $('results').querySelectorAll('button')){
     b.classList.toggle('pick',+b.dataset.j===pick);b.setAttribute('aria-selected',+b.dataset.j===pick)
   }
   input.setAttribute('aria-activedescendant','result'+pick);$('result'+pick).scrollIntoView({block:'nearest'})
 };
 document.addEventListener('keydown',e=>{
   if($('dialog').open)return;
   if(e.key==='/'&&document.activeElement!==input&&e.target!==$('blendSearch')){e.preventDefault();input.focus()}
   if(e.key==='Escape'){closePops();hideSearch();if(document.body.classList.contains('wide'))toggleWide()}
 })
}

