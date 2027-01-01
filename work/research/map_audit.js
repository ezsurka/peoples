// Run in the loaded atlas. Count each displayed unit once, but retain each
// contributing return when reconciling published source inventories.
() => {
  const sources={},observed=new Set(),records=new Set(),local=[],tables=[],districtRows=[];
  function check(ok,why){
    if(!ok)throw Error([why,activeTable,year,requestedStyle,basis,windowSize].join(' '))
  }
  function keyOf(r){return r[2]+(communeUnits.has(r)?'-commune':'')+'|'+r[0]}
  function inventoryRow(r){
    const id=keyOf(r);
    const row=sources[id]??={observations:0,reachable:0};
    records.add(r);row.observations++
  }
  for(const p of places)for(const r of p[5])inventoryRow(r);
  for(const rows of Object.values(db.communeReturns||{}))for(const r of Object.values(rows))inventoryRow(r);
  // Audit the entire displayed period, independent of the planner. Years
  // and county volumes are not separate licences to change the grid.
  function checkGrid(a,id,country,grids,cells){
    const g=a.outline;
    if(g.pointOnly){
      check(!g.paths.length&&!g.source&&(!historicTiles||g.base===fixedOutlines.get(id))&&
        (a.grid?.name==='early'||historicTiles&&(a.drawnFrom?.length===0||
          !drawingVersion(g.base,a.r[0],a)?.cells.length)),
        'Invalid location marker '+id);
      return
    }
    check(g.paths.length>0&&g.source,'Missing tile geometry '+id);
    // Choosing an edition for a window must not move its return onto
    // another census year's grid. Historic comparisons have their own
    // fixed geography and are checked against the contributing cells.
    if(!historicTiles&&outlines.get(id)?.has(a.r[0])){
      check(g.year===a.r[0],'Wrong census outline '+id+' '+g.year+' for '+a.r[0])
    }
    const rows=a.roster?.length?a.roster:a.parts||[a];
    let contributors=rows;
    // At a junction one comparison can include returns from both
    // datasets. A statistical link alone supplies no second polygon.
    if(rows.length>1&&rows.some(q=>q.r[2]!==rows[0].r[2])){
      const primary=rows.filter(q=>q.r[2]===a.r[2]);
      const owners=g.localCells?rows.filter(q=>reportingCells(q.p,q.r).some(k=>g.localCells.includes(k))):[];
      contributors=owners.length?owners:primary.length?primary:rows
    }
    for(const {p,r} of contributors){
      const regional=country==='RO'&&(/^v[a-z]{2}$/.test(r[2])||
        /^(w?RO|RC)\d/.test(r[2])&&(historicTiles?inRegionalSurvey(id):
          tilePlans.get(r)?.region.startsWith('v')||!tilePlans.has(r)&&inRegionalSurvey(id)));
      const series=regional?'Transylvania':r[2].replace(/^tksk\d+$/,'tksk');
      const batch=[requestedStyle,country,series].join('|');
      // Dated unions at the former Galicia border contain cells from
      // each of two adjoining cadastral inventories. Check both by cell.
      const sources=g.source.includes(' + ')&&g.localCells?
        g.localCells.filter(k=>reportingCells(p,r).includes(k)).map(k=>comparisonOutline(k).source):[g.source];
      for(const source of sources){
        // The capital's 1900 district and its 1902 subdivision are the
        // same polygon in the reconstructed Serbian district inventory.
        const sharedCapital=r[2]==='xRS1910L'&&!historicTiles&&id==='DRS00_6'&&g.year===1900;
        const grid=source+' '+(sharedCapital?1902:g.year);
        const before=grids.get(batch);
        check(!before||before.grid===grid,'Mixed grids '+batch+' '+before?.grid+' '+before?.id+' / '+grid+' '+id);
        if(!before)grids.set(batch,{grid,id})
      }
    }
    for(const k of g.localCells||g.joined||[]){
      const key=[country,g.source,g.year,k].join('|');
      check(!cells.has(key),'Repeated survey parcel '+key+' '+cells.get(key)+' / '+id);
      cells.set(key,id)
    }
  }
  // Every audited period, filter and isolated table opens Tiles first.
  // Compare against that separate display, including clipped context, so
  // a second lookup on the same survey cannot pass by sharing a cell ID.
  let visible;
  const inputKey=a=>(a.context?'context/':'tile/')+geometryID(a);
  function samePaths(a,b){
    return a===b||a.length===b.length&&a.every((f,i)=>{
      const g=b[i];
      return f===g||f.rings.length===g.rings.length&&f.rings.every((r,j)=>
        r.length===g.rings[j].length&&r.every((v,k)=>v===g.rings[j][k]))
    })
  }
  function checkAssembly(a,id,used){
    const parts=a.drawnFrom;
    check(Array.isArray(parts)&&!!parts.length===!!a.outline.paths.length,'Unmatched historic outline '+id);
    for(const part of parts){
      const key=inputKey(part),shown=visible?.get(key);
      check(!used.has(key),'Reused Tiles polygon '+key+' in '+id);
      used.add(key);
      check(shown&&shown.r[0]===part.r[0]&&shown.r[2]===part.r[2]&&
        shown.outline.source===part.outline.source&&shown.outline.year===part.outline.year&&
        (!part.context||part.comparisonID===id&&String(shown.context)===String(part.context))&&
        samePaths(shown.outline.paths,part.outline.paths),'Different Tiles polygon '+key+' in '+id)
    }
    if(a.outline.fineTiles){
      const cells=parts.flatMap(q=>q.context||q.outline.localCells||q.outline.joined||[geometryID(q)]);
      check(cells.sort().join()===a.outline.fineTiles.slice().sort().join(),'Wrong contributing tiles '+id)
    }
  }
  function scan(field){
    if(requestedStyle==='area')visible=new Map([...mapped,...gapTiles].map(a=>[inputKey(a),a]));
    const used=new Set();
    const grids=new Map(),cells=new Map();
    const ids=new Set(),points=new Set(),addresses=new Set(),countries={};
    let population=0;
    for(const a of mapped){
      const id=mapStyle==='pie'?a.p[6]:geometryID(a);
      check(id&&!ids.has(id),'Duplicate or missing map unit '+id);ids.add(id);
      if(historicTiles&&!meetsLandMinimum(a.landShare)){
        check(a.namesakeCoverage&&a.landShare>0&&reportingNamesake(id,a.parts||[a]),
              'No overlapping namesake below land minimum '+id)
      }else check(!a.namesakeCoverage,'Unexpected namesake exception '+id);
      const country=mapTerritory(a);
      if(mapStyle==='area')checkGrid(a,id,country,grids,cells);
      if(historicTiles&&historicBorders==='auto')checkAssembly(a,id,used);
      countries[country]=(countries[country]||0)+1;
      let total=0;
      for(const q of a.parts||[a]){
        const {p,r}=q;
        check(!points.has(p),'Repeated point '+p[6]);points.add(p);
        if(activeTable){
          check(r[2]===activeTable&&!addresses.has(r[5]),'Mixed or repeated table record '+r[5]);
          addresses.add(r[5])
        }
        total+=r[3];
        if(field){
          const row=sources[keyOf(r)];
          check(row&&records.has(r),'Unregistered return '+keyOf(r));
          row[field]=(row[field]||0)+1;
          if(!observed.has(r)){observed.add(r);row.reachable++}
        }
      }
      check(a.r[3]===total,'Population mismatch '+id);
      population+=total
    }
    return {countries,units:ids.size,rows:points.size,population}
  }
  // The regional and republic totals are independent rows of each source.
  // Never sum nested autonomies twice, keep only the chosen census per republic.
  function checkRepublics(start,width,style,measure,countries){
    const dates=[1989,1979,1970,1959].filter(y=>y>=start&&y<start+width);
    if(!dates.length)return;
    const codes='RU UA BY KZ KG TJ TM UZ AZ GE AM LV LT MD EE'.split(' ');
    const rows=mapped.filter(a=>sovietRegion(a.r[2]));
    if(measure==='lang')return check(!rows.length,'Nationality on language map');
    for(const [i,co] of codes.entries()){
      const y=dates.find(t=>t<=1970||i<10);
      const group=rows.filter(a=>mapTerritory(a)===co);
      if(!y||co==='BY'&&db.additions.xBY1999N&&start+width>1999){
        check(!group.length,'Superseded or republic-only '+co);
        continue
      }
      const series='w'+co+y+'N',ids=new Set();
      const total=db.countryReturns[co][3].find(r=>r[0]===y&&r[1]==='N')[3];
      for(const a of group){
        const [q,...rest]=a.parts||[a],id=q.p[6];
        check(!rest.length&&q.r[2]===series&&q.r[0]===y&&!ids.has(q.r[5]),'Mixed regions '+series);
        check(id.startsWith('DSV'+co)&&(style==='pie'||geometryID(a)===id),'Wrong region '+id);
        ids.add(q.r[5])
      }
      check(group.reduce((sum,a)=>sum+a.r[3],0)===total,'Republic total '+series+' '+group.length);
      if(co==='UA')check(ids.size===26&&countries.UA===26,'Overlapping Ukrainian local inventories');
    }
  }
  function period(width,measure){
    grouped=width!==1;windowSize=grouped?width:10;offsetYear=0;preferredYear=null;
    const dates=new Map(years.map(t=>[grouped?firstYear(t):t,t]));
    for(const [start,t] of dates){
      const counts={};
      for(const [i,style] of ['pie','area','historic'].entries()){
        requestedStyle=style;historicTiles=style==='historic';basis=measure;
        changeYear(t);
        check(year===t&&!loadingTiles&&!loadingSeries,'Deferred date');
        if(basis!==measure)continue; // This date has no such filter.
        const stats=scan(grouped?null:measure+'_'+style);
        checkRepublics(start,width,style,measure,stats.countries);
        if(start<=1927&&1927<start+width&&measure!=='eth'){
          const pie=style==='pie',totals=new Map(),lines=new Set();
          const rows=mapped.filter(a=>mapTerritory(a)==='TR');
          check(rows.length===(pie?391:82),'Turkish coverage');
          for(const a of rows)for(const {p,r} of a.parts||[a]){
            check(r[0]===1927&&r[2]==='wTR1927L'&&!lines.has(r[5]),'Unexpected Turkish district');
            lines.add(r[5]);
            const id=db.official.links[p[6]][r[2]][0];
            check(pie||geometryID(a)===id&&a.outline.year===2010,'Wrong Turkish outline '+id);
            totals.set(id,(totals.get(id)||0)+r[3])
          }
          check(lines.size===391&&totals.size===82&&[...totals.values()].reduce((s,n)=>s+n,0)===13648270,
                'Incomplete Turkish roster');
          for(const [id,n] of Object.entries({DTR100:623186,DTR211:131446,DTR212:150840,DTR213:108989,DTR222:19489}))
            check(totals.get(id)===n,'East Thrace population '+id)
        }
        if(start<=1930&&1930<start+width&&measure!=='lang'){
          const rows=mapped.filter(a=>mapTerritory(a)==='MD');
          check(rows.length===9&&rows.reduce((n,a)=>n+a.r[3],0)===2864402,'Bessarabia roster');
          for(const a of rows){
            const [q,...rest]=a.parts||[a],id=q.p[6];
            check(!rest.length&&q.r[2]==='wMD1930N'&&q.r[0]===1930&&id==='D30MD'+q.r[5],
                  'Unexpected Bessarabian contributor');
            check(style==='pie'||geometryID(a)===id&&a.outline.year===1930,'Wrong county '+id)
          }
        }
        // The province inventories change between the censuses. A
        // missing province in a later edition cannot fall back to 1950.
        const trYear=[1965,1960,1955,1950,1945].find(y=>start<=y&&y<start+width);
        if(trYear&&measure!=='eth'){
          const rows=mapped.filter(a=>mapTerritory(a)==='TR');
          const [count,total]=({1945:[63,18790174],1950:[63,20947188],1955:[66,24064763],
                                1960:[67,27754820],1965:[67,31391421]})[trYear];
          check(rows.length===count&&rows.reduce((s,a)=>s+a.r[3],0)===total,'Turkish province total '+trYear);
          const provinces=new Set();
          for(const a of rows){
            const [q,...rest]=a.parts||[a],id=q.p[6];
            check(!rest.length&&q.r[2]==='wTR'+trYear+'L'&&q.r[0]===trYear,'Mixed provincial returns');
            check(id.startsWith('DTP')&&!provinces.has(q.r[5]),'Duplicate province '+id);
            check(style==='pie'||geometryID(a)===id&&a.outline.year===2021,'Wrong Turkish province '+id);
            provinces.add(q.r[5])
          }
        }
        if(start<=1956&&1956<start+width&&measure!=='lang'){
          // The 44 town rows are a subset of the 13 districts. Check
          // identities as well as totals in case a stale tile survives.
          const pie=style==='pie',src=pie?'+BG1956N':'wBG1956N';
          const rows=mapped.filter(a=>mapTerritory(a)==='BG');
          check(rows.length===(pie?44:13)&&rows.reduce((sum,a)=>sum+a.r[3],0)===(pie?1108186:7613709),
                'Wrong Bulgarian inventory or population');
          for(const a of rows){
            const [q,...rest]=a.parts||[a];
            check(!rest.length&&q.r[2]===src&&q.r[0]===1956,'Mixed Bulgarian censuses');
            const unit=db.official.links[q.p[6]][src][0];
            check(unit.startsWith('D56BG')&&(pie||geometryID(a)===unit&&a.outline.year===1956),
                  'Wrong Bulgarian district '+unit)
          }
        }
        if(measure==='auto'&&start>=1920&&start<2000&&stats.countries.CZ){
          // Count whole contributing rows in every actual display, including
          // windows where a second district edition could silently survive.
          const rows=mapped.filter(a=>mapTerritory(a)==='CZ').map(a=>{
            const [q,...rest]=a.parts||[a];
            check(!rest.length&&czechDistrict(q.r[2]),'Unexpected Czech district contributor');
            const {r,p}=q;
            return [r[0],r[5],r[3],p[6],style==='pie'?p[6]:geometryID(a),a.outline?.year]
          });
          districtRows.push([width,start,style,rows])
        }
        if(measure==='auto')for(const [co,n] of Object.entries(stats.countries)){
          (counts[co]??=[0,0,0])[i]=n
        }
      }
      for(const co of Object.keys(counts).sort())local.push([width,start,co,...counts[co]])
    }
  }
  function districts(){
    // The local and district grids overlap. The second grid exposes the
    // Austrian district returns hidden by finer 1910 observations.
    grouped=false;basis='auto';austrianView='district';
    for(const style of ['pie','area','historic']){
      requestedStyle=style;changeYear(1910);scan('district_'+style)
    }
    austrianView='local'
  }
  function isolated(id){
    openTable(id);
    const views=[];
    for(const style of ['pie','area','historic']){
      requestedStyle=style;updateRecords();
      check(activeTable===id&&requestedStyle===style,'Wrong isolated table');
      views.push(scan('table_'+style))
    }
    tables.push({id,year,views})
  }
  function routes(){
    const links=coverageRecords(db);
    const catalogue=new Map();
    for(const layer of [db.countryReturns,db.countrySurveys,db.countryRates]){
      for(const [,,,rows] of Object.values(layer))for(const r of rows){
        check(!catalogue.has(r[2]),'Duplicate country record '+r[2]);
        catalogue.set(r[2],r)
      }
    }
    check(links.length===catalogue.size,'Missing country links');
    for(const {hash,year:t} of links){
      openFeatured(hash);
      const id=hash.replace(/-\d{4}(?:-[LUN])?$/,'');
      const src=hash.replace(/-(\d{4})(?:-([LUN]))?$/,'$1$2')
         .replace('country-','CT').replace('survey-','SV').replace('rate-','CR');
      const item=mapped.find(a=>a.p[6]===id);
      check(item?.r[2]===src&&selected===item.p&&year===t&&$('detail').innerText.includes(String(t)),'Wrong link '+hash);
      const original=catalogue.get(src);
      check(original&&item.r[3]===original[3]&&JSON.stringify(item.r[4])===JSON.stringify(original[4]),'Wrong data '+hash);
      catalogue.delete(src)
    }
    return links.map(({hash,code,year,reviewed})=>[hash,code,year,!!reviewed])
  }
  function report(){
    for(const r of records)if(!observed.has(r)){
      check(r[2]==='tksi'&&r[0]===1991&&r[1]==='N'&&sources['xSI1991N|1991']?.auto_pie===192,
        'Inaccessible observation '+keyOf(r))
    }
    return {local,tables,sources,districtRows}
  }
  return {period,districts,isolated,routes,report}
}
