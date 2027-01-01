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
      const gaps=[],jumps=[],labels=new Map(),unstable=[],unlinked=[];
      const below='below '+minimumLandShare*100+'%';
      for(const t of years){
        year=t;
        const locals=new Map();
        const counts={year:t,places:byYear[t].length,L:0,U:0,N:0,X:0};
        const metadata=(r)=>{
          const heading=communeUnits.has(r);
          const series=r[2]+(heading?'-commune':'');
          const id=series+'|'+t;
          const [name,url]=source(r);
          if(!bySource[id])bySource[id]={year:t,series,caption:name,source_url:url,
            unit:heading?'Municipality':noteBySrc(r[2]),observations:0,pie:0,area:0,historic:0,
            local_link:0,historic_link:0,alternate_grid:0,point_only:0};
          return bySource[id]
        };
        for(const rows of Object.values(db.communeReturns||{}))for(const r of Object.values(rows)){
          if(r[0]!==t)continue;
          const m=metadata(r);
          m.observations++;m.historic_link++;
          if(!communeUnits.has(r)||r[3]!==responseTotal(r[4]))throw Error('Invalid commune total '+r)
        }
        // Check every question and every source row, including comparison
        // inventories omitted from the Automatic view. A link does not imply
        // that a historic area clears the reporting-land threshold.
        for(const p of byYear[t])for(const r of p[5])if(r[0]===t){
          const m=metadata(r),g=boundaryFor(p,r),id=localGridID(p,r,g,false),ref=fixedSource(p,r,g);
          counts[r[1]]++;m.observations++;
          if(id)m.local_link++;
          if(ref)m.historic_link++;
          if(!id&&!ref){
            if(!resolutionVisible(r,'area')||!resolutionVisible(r,'historic'))m.alternate_grid++;
            else{
              m.point_only++;
              unlinked.push([t,r[2],p[6],p[0],r[3],r[5]])
            }
          }
        }
        for(const style of ['pie','area','historic']){
          requestedStyle=style;historicTiles=style==='historic';mapStyle=style==='pie'?'pie':'area';
          const rows=[];
          for(const p of byYear[t]){
            const r=choose(p,t,false);
            if(r)rows.push({p,r,outline:boundaryFor(p,r)})
          }
          let items=style==='pie'?rows:areaPlan(rows,historicTiles);
          const rejected=new Map();
          if(historicTiles)items=poolHistoric(items,rejected);
          counts[style]=items.length;
          const entries=new Set(),ids=new Set();
          for(const a of items){
            const unit=style==='pie'?a.p[6]:geometryID(a);
            if(ids.has(unit))throw Error('Repeated area '+unit+' in '+t);ids.add(unit);
            if(historicTiles){
              if(!meetsLandMinimum(a.landShare)&&
                 !(a.namesakeCoverage&&a.landShare>0&&reportingNamesake(unit,a.parts||[a])))
                throw Error('Insufficient coverage '+unit+' '+t);
              const reference=fixedOutlines.get(unit);
              if((a.outline.base||a.outline)!==reference||a.outline!==historicOutline(unit,t,a)||
                 a.edition!=null&&a.edition!==t)
                throw Error('Wrong edition '+unit);
              if(a.roster&&(communeUnits.get(a.r)!==unit||a.parts||a.landShare!==1))
                throw Error('Invalid published total '+unit+' '+t);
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
              const prior=seen.get(unit),name=(a.outline.labelPlace||a.p)[0];
              if(prior&&prior[0]+12>=t&&Math.min(prior[1],residents)>0&&Math.max(prior[1],residents)>5000&&
                 Math.max(prior[1],residents)>4*Math.min(prior[1],residents)){
                  jumps.push([unit,name,...prior,t,residents,parts.length,a.r[2]])
              }
              seen.set(unit,[t,residents,parts.length,a.r[2]])
            }
          }
          counts[style+'Entries']=entries.size;
          if(style==='area')for(const a of items)locals.set(geometryID(a),a);
          if(historicTiles){
            tileByID=new Map(items.map(a=>[geometryID(a),a]));
            const counted=new Map();
            for(const a of items)for(const part of a.roster||a.parts||[a]){
              if(counted.has(part.r)||part.r[0]!==a.r[0]||areaQuestion(part.r)!==areaQuestion(a.r))
                throw Error('Repeated or mixed member '+part.p[6]);
              counted.set(part.r,geometryID(a))
            }
            const inventories=new Map();
            for(const [ref,g] of fixedOutlines){
              const cells=g.editions?.get(t)?.tiles;
              if(!cells)continue;
              const id=commonID(ref);
              if(!inventories.has(id))inventories.set(id,[]);
              inventories.get(id).push(...cells)
            }
            for(const [id,g] of fixedOutlines){
              if(commonID(id)!==id)continue;
              const ids=inventories.get(id);
              // Derive expected owners from the actual boundary inventory,
              // independently of the lookup used to assemble the totals.
              const excluded=rejected.get(id),area=tileByID.get(id);
              for(const cell of ids||[]){
                const local=locals.get(cell);
                if(!local)continue;
                for(const part of local.parts||[local]){
                  const country=censusTerritory(part.r);
                  if(country&&country!==g.co)continue;
                  const owner=counted.get(part.r);
                  const link=verifiedMember(part.p,part.r);
                  const expected=link?commonID(fixedID(link)):id;
                  if(owner&&owner!==expected)throw Error('Wrong historic area for '+cell+' in '+t+': '+owner+' instead of '+expected);
                  // Historic mode may use a complete published total in
                  // place of an overlapping set of individual village rows.
                  if(owner||rejected.has(expected)||!resolutionVisible(part.r))continue;
                  const target=tileByID.get(expected);
                  if(target&&areaQuestion(target.r)!==areaQuestion(part.r))continue;
                  if(target&&!target.origins&&target.r[2]!==part.r[2])continue;
                  throw Error('Missing local return '+part.p[6]+' in '+expected+' in '+t)
                }
              }
              if(excluded||area?.namesakeCoverage){
                const share=excluded?excluded.share:area.landShare;
                const parts=excluded?excluded.parts:area.parts||[area];
                if(excluded&&(meetsLandMinimum(share)||share>0&&reportingNamesake(id,parts)||area))
                  throw Error('Invalid exclusion '+id);
                const cells=[...new Set(parts.flatMap(({p,r})=>reportingCells(p,r)))];
                gaps.push([t,id,historicLabel(g)[0],excluded?below:'namesake',ids?.length??'',cells.length,
                  cells.map(k=>anchorFor(k)?.[0]||locals.get(k)?.p[0]||k).join(' / '),
                  cells.join(' '),'','','',[...new Set(parts.map(a=>source(a.r)[1]))].join(' '),
                  (100*share).toFixed(6),'','']);
                continue
              }
              if(!ids||tileByID.has(id))continue;
              const found=ids.map(k=>locals.get(k)).filter(Boolean);
              if(!found.length)continue;
              const local=found.flatMap(a=>a.parts||[a]);
              const owners=[...new Set(local.map(q=>counted.get(q.r)).filter(Boolean))];
              const uncounted=local.filter(q=>!counted.has(q.r));
              const share=landShare(id,local);
              const state=local.some(q=>censusTerritory(q.r)&&censusTerritory(q.r)!==g.co)?
                'across border':uncounted.length?'unassigned':'review';
              gaps.push([t,id,historicLabel(g)[0],state,ids.length,found.length,
                found.map(a=>areaName(a)).join(' / '),found.map(geometryID).join(' '),
                owners.map(k=>areaName(tileByID.get(k))).join(' / '),owners.join(' '),
                '',[...new Set(local.map(a=>source(a.r)[1]))].join(' '),(100*share).toFixed(6),
                '',uncounted.map(q=>q.p[6]).join(' ')])
            }
          }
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
      for(const width of [5,10,20]){
        grouped=true;windowSize=width;
        for(const start of new Set(years.map(firstYear))){
          const dates=years.filter(y=>firstYear(y)===start);
          const sites=new Set(dates.flatMap(y=>byYear[y]));
          const active=[...sites].filter(q=>choose(q,start,true));
          windows.push({width,start,dates,count:active.length})
        }
      }
      return {gaps,unstable,unlinked,list,filled,sources:Object.values(bySource),windows,baseDates,jumps,territories:[...territories]}
    }""")
    assert not errors,errors
    assert not stats["unstable"],stats["unstable"][:10]
    assert not stats["unlinked"],stats["unlinked"][:10]
    assert all(r["area"] and r["historic"] for r in stats["list"])
    b.close()
out=Path(sys.argv[2])
out.mkdir(parents=True,exist_ok=True)
(out/'coverage.json').write_text(json.dumps(stats,ensure_ascii=False,indent=1))
for k in ('list','sources'):
    with open(out/('coverage-'+k+'.csv'),'w',encoding='utf-8-sig',newline='')as f:
        writer=csv.DictWriter(f,fieldnames=stats[k][0].keys(),lineterminator='\n');writer.writeheader()
        writer.writerows(stats[k])
print('All dates',len(stats['list']),'legacy reference dates',stats['baseDates'],len(stats['territories']),stats['territories'])
for key in ('pie','area','historic'):
    print(key,sum(int(r[key]>0)for r in stats['list']),sum(r[key]for r in stats['list']),sum(r[key+'Entries']for r in stats['list']))
with open(out/'coverage-flags.csv','w',encoding='utf-8-sig',newline='')as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow(['area_id','area_name','from_year','from_population','from_rows','from_source','to_year','to_population','to_rows','to_source','from_coverage','to_coverage'])
    writer.writerows(stats['jumps'])
with open(out/'linked-returns.csv','w',encoding='utf-8-sig',newline='')as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow(['year','area_id','area_name','status','local_tiles','local_tiles_reporting',
                     'local_names','local_ids','counted_in','counted_in_ids','linked_population_non_additive','sources','historic_coverage_percent',
                     'excluded_coverage_percent','local_only_ids'])
    writer.writerows(stats['gaps'])
from collections import Counter
print('Historic coverage review',len(stats['gaps']),Counter(r[3] for r in stats['gaps']))
print('Historic units reporting',stats['filled'])
print('Jumps',len(stats['jumps']))
print('Unlinked',len(stats['unlinked']),Counter(r[1] for r in stats['unlinked']))
for item in sorted(stats['jumps'],key=lambda j:-max(j[3],j[7]))[:12]:print(*item)
