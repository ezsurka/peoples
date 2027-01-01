"""Verify stable statistical footprints and the independent source map."""
from pathlib import Path
import csv
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target = sys.argv[1] if len(sys.argv)>1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    for width,height in [(1400,920),(390,844)]:
        mobile = width<500
        p = atlas_page(pw, url, viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors = []
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+'#ohaba-lunga-1910-historic',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        ev = p.evaluate

        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding')
        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()
        def bar(t):
            click('#plot [aria-label^="'+str(t)+' "]')
        def feature(k):
            p.select_option('#jump',k)
            sync()
        def totals(ref,vals,ids):
            data=ev("""()=>[comparison.id,selectedTile.r[3],new Map(pairs(selectedTile.r[4])).get('ro'),
              selectedTile.parts.map(a=>a.p[6]).sort(),selectedTile.outline.base===fixedOutlines.get(comparison.id),
              selectedTile.parts.every(a=>tileByPlace.get(a.p)===selectedTile),
              new Set(selectedTile.parts.map(a=>a.outline)).size]""")
            assert data==[ref,*vals,sorted(ids),True,True,len(ids)],data
            assert f'{len(ids)} local tiles · 1910 GISta' in p.inner_text('#detail')
            assert ev("hit.every(a=>a.area)&&!document.querySelector('.donut')")
        sync()
        ref='URO21_157969'
        ids=['M4601016','M4601017','M4608009','M4608020']
        totals(ref,[3167,2971],ids)
        assert ev('visibleTile.r[3]===3167')
        assert ev("fullHistory(comparison.profile).slice(0,5).map(r=>r[3]).join(',')==='2492,2714,2822,3167,2855'")
        bar(1920)
        assert ev('selectedTile.r[3]===2855&&comparison.id==="URO21_157969"')
        bar(1910)
        totals(ref,[3167,2971],ids)
        click('#members summary')
        assert all(x in p.inner_text('#members') for x in ('Dubești','Ierșnic','Ohaba Română','Ohaba Lungă','80.51%'))
        click('#pies')
        assert ev('!comparison&&choose(selected,year)[3]===609')
        click('#historic')
        totals(ref,[3167,2971],ids)
        if not mobile:
            # Select another village by its real map label, then a later year
            # with a single commune return for which that village has no row.
            click('#areas')
            xy=ev("""()=>{const v=labelHits.find(h=>h.item.p[6]==='M4608009');
              const b=$('symbols').getBoundingClientRect();
              return [b.left+(v.l+v.x)/2,b.top+(v.y+v.b)/2]}""")
            p.mouse.click(*xy)
            sync()
            assert ev("selected[6]==='M4608009'")
            click('#historic')
            totals(ref,[3167,2971],ids)
            bar(2021)
            assert ev('selectedTile.r[3]===904&&comparison.id==="URO21_157969"')
            bar(1910)
            totals(ref,[3167,2971],ids)
        feature('dumbrava-1920')
        assert ev('selectedTile.r[3]===4005&&selectedTile.parts.length===3')
        bar(1910)
        totals('URO21_156767',[4413,2393],['M4604020','M4604008','M4601024'])
        assert ev("""visibleTile.r[3]===4413&&selectedTile.r[4][3]===1934&&
            new Set(selectedTile.parts.map(a=>mixColor(a.r))).size===3&&
            document.querySelector('#plot [data-partial][aria-label^=\"1880 \"]')!==null""")
        bar(1880)
        assert ev("selectedTile.partial===3&&selectedTile.parts.length===2&&selectedTile.r[3]===1995")
        bar(1920)
        assert ev("selectedTile.r[3]===4005&&selectedTile.r[4][1]===2282")
        if not mobile:
            click('#download')
            with p.expect_download() as downloaded:
                click('#saveHistory')
            with open(downloaded.value.path(),encoding='utf-8-sig') as file:
                rows=list(csv.DictReader(file))
            assert all(r['comparison_id']=='URO21_156767' for r in rows)
            a=[r for r in rows if r['year']=='1910']
            assert len(a)==6 and sum(int(r['count']) for r in a)==4413
            assert all(r['entry_count']=='3' and len(r['overlap_percent'].split())==3 for r in a)
        feature('mako-2001')
        for view in ('#areas','#pies'):
            click(view)
            assert '25,802' in p.inner_text('#detail')
            for control in ('#number','#percent'):
                click(control)
                assert ev("""()=>{
                  const profile=areaProfile(selectedTile),hist=fullHistory(profile);
                  const last=[...$('plot').children].slice(-3);
                  return last.every((el,i)=>{
                    const r=hist.at(i-3),total=responseTotal(r[4]);
                    const h=chartType==='people'?r[3]/Math.max(...hist.map(r=>r[3])):1;
                    const count=new Map(pairs(r[4])).get('hu');
                    const colorBar=el.querySelector('[data-group="hu"]');
                    return colorBar&&el.children.length===r[4].length/2&&
                      Math.abs(parseFloat(colorBar.style.height)-100*h*count/total)<.001&&
                      Math.abs([...el.children].reduce((s,n)=>s+parseFloat(n.style.height),0)-100*h)<.001
                  })
                }""")
        if not mobile:
            p.hover('#plot [aria-label^="2001"] [data-group=hu]')
            assert all(x in p.inner_text('#chartNote') for x in ('24,384','94.5%','of responses'))
        if not mobile:
            checks=ev("""()=>{
  const counts={},issues=[],owners=new Map();
  let excluded=0,duplicates=0,mixed=0,miss=0,places=0,partials=0,series=0,dates=0,different=0;
  for (const id of historicMembers.keys()){
   if(!historicContributors.has(id))continue;
   const ch=tileHistory(id,null,true),rows=[...ch.profile.areas.values()],years=new Set(rows.map(a=>a.r[0]));
   if(years.size<2)miss++;
   if(id==='UPL21_1006181361204'){
      // Koziarnia alone cannot stand for Krzeszów in 1900. Whole Polish
      // editions include the namesake municipality in later years.
      if(years.has(1900)||!years.has(1921)||!years.has(2021))issues.push([id,'wrong years',[...years]])
   }
   if(!rows.length){
      const expected=id==='UCZ21_545422'?[1910,.18046891]:null;
      const parts=[];
      for(const p of historicContributors.get(id))for(const r of p[5]){
        if(historicID(resolvedID(p,r,boundaryFor(p,r),true),r)===id)parts.push({p,r})
      }
      const share=landShare(id,parts);
      if(!expected||!parts.length||parts.some(a=>a.r[0]!==expected[0])||
         Math.abs(share-expected[1])>1e-6||meetsLandMinimum(share))issues.push([id,'no records',share]);
      excluded++;
      continue
   }
   const group=id[0]==='U'?id.slice(1,3):id[0];
   counts[group]=(counts[group]||0)+1;
   if(rows.some(a=>a.origins)&&rows.some(a=>!a.origins||a.outline.partition&&[...a.origins.values()].some(k=>a.outline.partition.units.includes(k))))different++;
   for (const a of rows){
      const ids=new Set(),orig=a.parts||[a],q=areaQuestion(a.r);
      let pop=0;
      for(const row of orig){
       if(row.r[0]!==a.r[0]||areaQuestion(row.r)!==q)mixed++;
       if(ids.has(row.p))duplicates++;
       ids.add(row.p);
       pop+=row.r[3];places++;
       const prev=owners.get(row.r);
       if(prev)issues.push([id,prev,row.p[6],row.r[0]]);
       owners.set(row.r,id)
      }
      if(pop!==a.r[3])issues.push([id,'sum']);
      if(a.partial)partials++;
      dates++;
   }
   series++;
  }
  return {counts,excluded,series,dates,places,partials,different,miss,duplicates,mixed,problems:issues.length,issues:issues.slice(0,8)}
 }""")
            assert checks['excluded']==1,checks
            assert checks['series']+checks['excluded']==ev('[...historicMembers.keys()].filter(k=>historicContributors.has(k)).length') and checks['different']>5000,checks
            assert not any(checks[x] for x in ('duplicates','mixed','problems')),checks
            print('Disjoint, single-question histories',checks['series'],checks['dates'],checks['places'],flush=True)
        assert not errors,errors
        print(width,'Ohaba Lungă, Dumbrava, component totals, census bars and Makó verified',flush=True)
        p.context.close()
