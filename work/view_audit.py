"""Compare census data, regular tiles and immutable tile identities in a browser."""
import csv,json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b=pw.chromium.launch()
    p=b.new_page(viewport={'width':1450,'height':940})
    errors=[]
    p.on('pageerror',lambda e: errors.append(str(e)))
    p.context.set_offline(True)
    p.goto(Path(sys.argv[1]).resolve().as_uri(),timeout=90000)
    p.wait_for_selector('#loading',state='hidden',timeout=90000)
    stats=p.evaluate("""()=>{
      initFixed();planTiling();basis='auto';grouped=false;
      const list=[],bySource={},windows=[],seen=new Map(),sw=Array.from(swissYears);
      let baseDates=0,groups=new Set(),territories=new Set();
      const jumps=[],labels=new Map(),unstable=[];
      for(const t of years){
        const counts={year:t,places:byYear[t].length,L:0,U:0,N:0,X:0};
        const metadata=(r)=>{
          const id=r[2]+'|'+t;
          const [name,url]=source(r);
          if(!bySource[id])bySource[id]={year:t,series:r[2],caption:name,source_url:url,
            unit:noteBySrc(r[2]),observations:0,pie:0,area:0,historic:0};
          return bySource[id]
        };
        for(const p of byYear[t])for(const r of p[5])if(r[0]===t){counts[r[1]]++;metadata(r).observations++}
        for(const style of ['pie','area','historic']){
          requestedStyle=style;historicTiles=style==='historic';mapStyle=style==='pie'?'pie':'area';
          const rows=[];
          for(const p of byYear[t]){
            const r=choose(p,t,false);
            if(r)rows.push({p,r,outline:boundaryFor(p,r)})
          }
          let items=style==='pie'?rows:areaPlan(rows,historicTiles);
          if(historicTiles)items=poolHistoric(items);
          counts[style]=items.length;
          const entries=new Set(),ids=new Set();
          for(const a of items){
            const unit=style==='pie'?a.p[6]:geometryID(a);
            if(ids.has(unit))throw Error('Repeated area '+unit+' in '+t);ids.add(unit);
            if(historicTiles){
              if(a.outline!==historicOutline(unit,t)||(a.outline.base||a.outline)!==fixedOutlines.get(unit))
                throw Error('Wrong edition '+unit);
              const name=areaName(a);
              if(labels.has(unit)&&labels.get(unit)!==name)unstable.push([unit,labels.get(unit),name,t]);
              labels.set(unit,name)
            }
            if(style==='area'&&a.outline.unit)territories.add(a.outline.co);
            const parts=a.parts||[a],questionKey=areaQuestion(a.r);
            let residents=0;
            for(const q of parts){
              if(q.r[0]!==t||areaQuestion(q.r)!==questionKey||entries.has(q.p))throw Error('Repeated or mixed observation '+q.p[6]);
              residents+=q.r[3];entries.add(q.p);metadata(q.r)[style]++
            }
            if(a.r[3]!==residents)throw Error('Count mismatch '+unit);
            if(historicTiles){
              const prior=seen.get(unit),name=a.p[0];
              if(prior&&prior[0]+12>=t&&Math.min(prior[1],residents)>0&&Math.max(prior[1],residents)>5000&&
                 Math.max(prior[1],residents)>4*Math.min(prior[1],residents)){
                  jumps.push([unit,name,...prior,t,residents,parts.length,a.r[2]])
              }
              seen.set(unit,[t,residents,parts.length,a.r[2]])
            }
          }
          counts[style+'Entries']=entries.size
        }
        // Keep the earlier, historical-only reference setting separately measurable.
        requestedStyle='area';historicTiles=false;officialFirst=false;
        const old=byYear[t].map(p=>{const r=choose(p,t,false);return r?{p,r,outline:boundaryFor(p,r)}:null}).filter(Boolean);
        if(areaPlan(old,false).length)baseDates++;
        officialFirst=true;
        list.push(counts)
      }
      requestedStyle='historic';historicTiles=true;mapStyle='area';
      const chartFlags=new Map();
      for(const row of jumps){
        const id=row[0];
        if(!chartFlags.has(id)){
          const {profile}=tileHistory(id,null,true);
          const flags=new Map();
          for(const [r,a] of profile.areas){
            if(!flags.has(r[0]))flags.set(r[0],a.fragment?'fragment':a.partial?'partial':a.scopeNote?'boundary change':'review')
          }
          chartFlags.set(id,flags)
        }
        const flags=chartFlags.get(id);
        row.push(flags.get(row[2])||'unlinked',flags.get(row[6])||'unlinked')
      }
      const filled=seen.size;
      requestedStyle='pie';historicTiles=false;mapStyle='pie';
      for(const width of [5,10]){
        grouped=true;windowSize=width;
        for(const start of new Set(years.map(firstYear))){
          const dates=years.filter(y=>firstYear(y)===start);
          const sites=new Set(dates.flatMap(y=>byYear[y]));
          const active=[...sites].filter(q=>choose(q,start,true));
          windows.push({width,start,dates,count:active.length})
        }
      }
      return {unstable,list,filled,sources:Object.values(bySource),windows,baseDates,jumps,territories:[...territories]}
    }""")
    assert not errors,errors
    assert not stats["unstable"],stats["unstable"][:10]
    b.close()
out=Path(sys.argv[2])
out.mkdir(parents=True,exist_ok=True)
(out/'coverage.json').write_text(json.dumps(stats,ensure_ascii=False,indent=1))
for k in ('list','sources'):
    with open(out/('coverage-'+k+'.csv'),'w',encoding='utf-8-sig',newline='')as f:
        writer=csv.DictWriter(f,fieldnames=stats[k][0].keys());writer.writeheader()
        writer.writerows(stats[k])
print('All dates',len(stats['list']),'legacy reference dates',stats['baseDates'],len(stats['territories']),stats['territories'])
for key in ('pie','area','historic'):
    print(key,sum(int(r[key]>0)for r in stats['list']),sum(r[key]for r in stats['list']),sum(r[key+'Entries']for r in stats['list']))
with open(out/'coverage-flags.csv','w',encoding='utf-8-sig',newline='')as f:
    writer=csv.writer(f)
    writer.writerow(['area_id','area_name','from_year','from_population','from_rows','from_source','to_year','to_population','to_rows','to_source','from_coverage','to_coverage'])
    writer.writerows(stats['jumps'])
print('Historic units reporting',stats['filled'])
print('Jumps',len(stats['jumps']))
for item in sorted(stats['jumps'],key=lambda j:-max(j[3],j[7]))[:12]:print(*item)
