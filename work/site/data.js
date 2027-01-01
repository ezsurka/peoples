// The same tab strip stays in place while the dialog body changes.
function setDataTab(id){
  const tabs=$('dataTabs'),content=$('modalContent');
  tabs.hidden=!id;
  $('dialog').classList.toggle('dataDialog',!!id);
  if(!id){
    content.removeAttribute('role');
    content.removeAttribute('aria-labelledby');
    return
  }
  for(const button of tabs.children){
    button.setAttribute('aria-selected',button.id===id);
    button.tabIndex=button.id===id?0:-1
  }
  content.setAttribute('role','tabpanel');
  content.setAttribute('aria-labelledby',id)
}
$('sources').onclick=()=>sources();
$('updates').onclick=()=>updateLog();
$('coverageTab').onclick=()=>openCoverage();
$('dataTabs').onkeydown=event=>{
  const buttons=[...$('dataTabs').children],n=buttons.length;
  const step=document.dir==='rtl'?-1:1;
  let i=buttons.indexOf(event.target);
  if(event.key==='ArrowRight')i+=step;
  else if(event.key==='ArrowLeft')i-=step;
  else if(event.key==='Home')i=0;
  else if(event.key==='End')i=n-1;
  else return;
  event.preventDefault();
  const next=buttons[(i+n)%n];
  next.focus();next.click()
};

// Notification links and the coverage permalink can precede map startup.
// Only replace the pending panel if the reader is still on the same tab.
function withDataIndex(tab,render){
  if(db?.chapter||db?.countryReturns)return render(db);
  modal(tab==='sources'?'Sources & methods':'Coverage','<p id="indexPending" role="status">…</p>',undefined,tab);
  const placeholder=$('indexPending');
  queueMicrotask(async()=>{
    try{
      // Offline links share the map's embedded index. Wait for it to decode.
      if(!assetIndex)await startAtlas();
      const data=await readDataIndex();
      if(data&&placeholder.isConnected&&$('dialog').open)render(data)
    }catch(error){
      console.error(error);
      placeholder.innerHTML=`<button class="link">${tr('Retry')}</button>`;
      placeholder.firstElementChild.onclick=()=>$(tab).click()
    }
  })
}
function openCoverage(){
  withDataIndex('coverageTab',data=>{
    if(data.chapter){
      modal('Coverage',`<p><a href="${atlasPage('','coverage')}">Peoples of Europe · Coverage ${icon('right')}</a></p>`,undefined,'coverageTab');
      return
    }
    coveragePanel(data)
  })
}

// Count map records, not answers within a survey or census. The nationwide
// review qualifies specific series and years, never every marker in a country.
function coverageRecords(data){
  const {reviewed,added}=data.dataIndex,records=new Map(),additions=new Set(added);
  for(const [kind,prefix,source,label] of [
    ['returns','country',data.countryReturns,'Census'],
    ['rates','rate',data.countryRates,'Estimate'],
    ['surveys','survey',data.countrySurveys,'Survey']
  ]){
    for(const [marker,[,,,series]] of Object.entries(source)){
      for(const [year,measure,id,,,,question] of series){
        const hash=prefix+'-'+marker+'-'+year+(prefix==='country'?'-'+measure:'');
        const [publisher,unit,type,url,,note]=data.ext[id];
        records.set(hash,{code:marker.split('-')[0],year,hash,label,type,question,publisher,unit,url,note,
          reviewed:reviewed[kind][marker]?.includes(year),added:additions.has(hash)})
      }
    }
  }
  return [...records.values()].sort((a,b)=>a.year-b.year||a.hash.localeCompare(b.hash))
}
const localViews=['Pie Charts','Tiles','Historic Tiles'];
function localPeriod(index,code,width,start){
  return index?.local?.[code]?.find(([w,t])=>w===width&&t===start)
}
function coverageMaps(prefix,counts){
  return counts.map((n,i)=>{
    const label=esc(tr(localViews[i]));
    if(!n)return '<span>'+label+' —</span>';
    const hash=prefix+styleSuffix(['pie','area','historic'][i]);
    return '<a data-map="'+hash+'" href="'+esc(mapLink(hash))+'">'+label+' '+fmt(n)+'</a>'
  }).join(' · ')
}
function separateMaps(index,code,start,width,exclude){
  const tables=index.editions?.[code]?.filter(([t,id])=>t>=start&&t<start+width&&id!==exclude)||[];
  return tables.map(([t,id,name,question,...counts])=>
    '<p><b>'+t+' · '+esc(name)+' · '+esc(question)+'</b><br>'+
    coverageMaps('table-'+id+'-'+code,counts)+'</p>').join('')
}
function localBreakdown(index,code,start,width){
  const groupedRow=localPeriod(index,code,width,start);
  const links=([w,t,...counts])=>coverageMaps('local-'+code+'-'+t+'-'+w,counts);
  const rows=(index.local[code]||[]).filter(([w,t])=>w===1&&t>=start&&t<start+width);
  const maps=groupedRow?links(groupedRow):'No local units shown in this window.';
  const separate=separateMaps(index,code,start,width);
  return '<div class="coverageMaps"><strong>Default map · '+width+' years</strong><p>'+maps+'</p>'+
    (rows.length?'<details><summary>Individual census years ('+rows.length+')</summary>'+
      rows.map(row=>'<p><b>'+row[1]+'</b> · '+links(row)+'</p>').join('')+'</details>':'')+
    (separate?'<strong>Separate census tables</strong>'+separate:'')+
    '<div class="small">Counts are mapped units and may cover only part of a territory. Each separate table opens on its own.</div></div>'
}

function coveragePanel(data){
  const index=data.dataIndex,records=coverageRecords(data);
  const [first]=index.windows,last=index.windows.at(-1);
  let width=20,national=true,view=-1,code=index.national[0],date=1900;
  modal('Coverage',`<section id="coverageView">
    <div class="row coverageIntro">
      <div>
        <div class="eyebrow" id="coverageKicker"></div>
        <h3 id="coverageHeading"></h3>
      </div>
      <select id="coverageScope" aria-label="Coverage">
        <option value="national">Nationwide</option>
        <option value="all">All countries</option>
        <option value="pie">Pie Charts</option>
        <option value="area">Tiles</option>
        <option value="historic">Historic Tiles</option>
      </select>
    </div>
    <p id="coverageSummary"></p>
    <div class="row coverageTools">
      <div class="tabs" role="group" aria-label="Census dates">
        <button data-width="20">20 years</button><button data-width="10">10 years</button>
      </div>
      <strong id="coverageStats" aria-live="polite"></strong>
      <a id="coverageDownload" download>Latest data ${icon('download')}</a>
    </div>
    <div id="coverageScroll" role="region" aria-labelledby="coverageHeading" tabindex="0" dir="ltr"></div>
    <section id="coverageDetail" aria-live="polite" aria-atomic="true"></section>
  </section>`,undefined,'coverageTab');

  const scroll=$('coverageScroll'),detail=$('coverageDetail');
  const range=start=>start+'–'+(start===last?tr('today'):start+width-1);
  const count=(previous,current,total)=>(national?previous+' → ':'')+current+(nameLanguage==='en'?' of ':' / ')+total;
  function showCell(button,rows,move){
    const previous=scroll.querySelector('[aria-current]');
    if(previous){previous.removeAttribute('aria-current');previous.tabIndex=-1}
    button.tabIndex=0;
    button.setAttribute('aria-current','true');
    code=button.closest('tr').dataset.code;
    const start=+button.dataset.start;
    date=rows[0]?.year??start;
    const heading=`<h3>${esc(tr(index.names[code]))} · ${range(start)}</h3>`;
    const localNote=t=>{
      const row=localPeriod(index,code,1,t);
      if(!row)return '<div class="small">No default local map for '+t+'.</div>';
      if(!row[4])return '<div class="small">No Historic Tiles for '+t+'.</div>';
      return ''
    };
    const evidence=rows.map(r=>`<article>
      <a class="evidenceMap" href="${esc(mapLink(r.hash))}" data-map="${esc(r.hash)}">${r.year} · ${esc(tr(national?r.label:r.type))} · <span translate="no">${esc(r.question)}</span> ${icon('right')}</a>
      ${national&&r.added?'<strong class="newSource">Added</strong>':''}
      ${national?'':`<div class="small" translate="no">${esc(r.unit)}</div>`}
      ${localNote(r.year)}
      ${r.note?`<p translate="no">${esc(r.note)}</p>`:''}
      <div class="evidenceCitation" translate="no">${anchor(r.url,esc(r.publisher)+' '+icon('external'))}</div>
    </article>`).join('');
    const gap=nameLanguage!=='en'?tr('Gap')+' · '+tr(national?'Nationwide':'All countries'):
      national?'No qualifying nationwide breakdown for this period.':'No country records for this period.';
    let stateMaps='';
    if(code==='AT'&&data.austriaStates){
      const dates=[...new Set(Object.values(data.austriaStates).flatMap(([,dates])=>dates))];
      const links=dates.filter(t=>t>=start&&t<start+width).sort((a,b)=>a-b)
                       .map(t=>austrianMapLink(t,stateCount(data,t)));
      if(links.length)stateMaps='<p>State maps · '+links.join(' · ')+'</p>';
      else if(start===1940)stateMaps='<p>No state totals. The 1949 Carinthia register covers pupils only.</p>'
    }
    const regional='<strong>'+(national?'Nationwide sources':'Regional History')+'</strong>';
    detail.innerHTML=heading+localBreakdown(index,code,start,width)+stateMaps+regional+(evidence||`<p>${gap}</p>`);
    localize(detail);bindMapLinks(detail);
    if(move){
      const offset=detail.getBoundingClientRect().top-$('dialog').getBoundingClientRect().bottom;
      if(offset>-125)$('dialog').scrollTop+=offset+Math.min(190,$('dialog').clientHeight*.45)
    }
  }
  function draw(){
    const codes=national?index.national:Object.keys(index.names);
    if(!codes.includes(code))code=codes[0];
    const starts=[];
    for(let start=first;start<=last;start+=width)starts.push(start);
    const groups=new Map();
    for(const record of records){
      if(national&&!record.reviewed)continue;
      const key=record.code+'-'+(record.year-record.year%width);
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push(record)
    }
    let before=0,after=0;
    const header=starts.map(t=>`<th scope="col">${t}<span>–${t===last?tr('today'):t+width-1}</span></th>`).join('');
    const body=codes.map(c=>{
      let old=0,current=0;
      const cells=starts.map(t=>{
        const rows=groups.get(c+'-'+t)||[];
        const n=view<0?rows.length:localPeriod(index,c,width,t)?.[view+2]||0;
        const fresh=national&&n&&rows.every(r=>r.added);
        if(n)current++;
        if(n&&!fresh)old++;
        const status=!n?'Gap':view>=0?localViews[view]:fresh?'New':national?'Covered':'Recorded';
        const number=!n?'—':view>=0?fmt(n):nameLanguage==='en'?n+(n===1?' source':' sources'):tr('Sources')+' · '+n;
        const label=[tr(index.names[c]),range(t),tr(status),number].join(', ');
        return `<td><button tabindex="-1" class="${!n?'gap':fresh?'fresh':'filled'}" aria-label="${esc(label)}" data-start="${t}" aria-controls="coverageDetail">
          ${tr(status)}<span>${number}</span></button></td>`
      }).join('');
      before+=old;after+=current;
      return `<tr data-code="${c}"><th scope="row">${esc(tr(index.names[c]))}<span>${count(old,current,starts.length)}</span></th>${cells}</tr>`
    }).join('');
    const total=codes.length*starts.length;
    const reviewDate=new Intl.DateTimeFormat(nameLanguage==='en'?'en-GB':nameLanguage,{dateStyle:'long'}).format(new Date(2026,11,30));
    const countries=nameLanguage==='en'?codes.length+' countries':tr('Countries')+' · '+codes.length;
    $('coverageKicker').textContent=countries+' · '+(national?reviewDate:first+'–'+tr('today'));
    $('coverageHeading').textContent=national&&nameLanguage==='en'?'Where nationwide coverage grew':tr('Coverage by country');
    let summary;
    if(national){
      const message='{n} additions filled {gaps} gaps. New marks periods with their first nationwide breakdown.';
      summary=nameLanguage==='en'||messages.has(message)?
        tr(message).replace('{n}',index.added.length).replace('{gaps}',after-before):
        `${tr('Sources')} +${index.added.length} · ${tr('Coverage')} +${after-before}. `
    }else{
      summary=nameLanguage==='en'?'Recorded includes regional, historical and partial returns in the country series.':tr('Includes partial records.')
    }
    if(view<0&&nameLanguage==='en')summary+=' These sources open in Regional History. Select a map view above to check local coverage.';
    $('coverageSummary').textContent=summary+' '+tr('Select a cell to see the sources and open the map.');
    $('coverageStats').textContent=count(before,after,total)+' · '+formatShare(100*after/total);
    $('coverageDownload').hidden=location.protocol==='file:';
    $('coverageDownload').href=view>=0?'/map-coverage.csv':national?'/national-windows.csv':width===10?'/country-decades.csv':'/country-windows.csv';
    for(const button of $('coverageView').querySelectorAll('[data-width]'))button.setAttribute('aria-pressed',+button.dataset.width===width);
    scroll.innerHTML=`<table aria-labelledby="coverageHeading"><thead><tr><th scope="col">${tr('Country')}</th>${header}</tr></thead><tbody>${body}</tbody></table>`;
    function select(button,move){
      const key=button.closest('tr').dataset.code+'-'+button.dataset.start;
      showCell(button,groups.get(key)||[],move)
    }
    scroll.onclick=event=>{
      const button=event.target.closest('button');
      if(button)select(button,true)
    };
    scroll.onkeydown=event=>{
      const cell=event.target.closest('td');
      if(!cell)return;
      const row=cell.parentElement;
      const next={ArrowLeft:cell.previousElementSibling,ArrowRight:cell.nextElementSibling,
        ArrowUp:row.previousElementSibling?.cells[cell.cellIndex],
        ArrowDown:row.nextElementSibling?.cells[cell.cellIndex]}[event.key]?.querySelector('button');
      if(!next)return;
      event.preventDefault();
      next.focus();select(next,false)
    };
    const selected=scroll.querySelector(`[data-code="${code}"] [data-start="${date-date%width}"]`);
    select(selected,false);
    // Keep the selected cell visible inside both sticky headings on narrow screens.
    const row=selected.closest('tr');
    scroll.scrollTop=Math.max(0,row.offsetTop+row.offsetHeight-scroll.clientHeight);
    const cell=selected.parentElement;
    scroll.scrollLeft=Math.max(0,cell.offsetLeft+cell.offsetWidth-scroll.clientWidth)
  }
  $('coverageScope').onchange=event=>{
    national=event.target.value==='national';
    view=['pie','area','historic'].indexOf(event.target.value);
    draw()
  };
  for(const button of $('coverageView').querySelectorAll('[data-width]')){
    button.onclick=()=>{width=+button.dataset.width;draw()}
  }
  draw()
}
