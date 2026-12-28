"""Verify stable chronology, decade navigation, record selection and file exports."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import sys,csv
with sync_playwright() as pw:
 b=pw.chromium.launch()
 path=Path(sys.argv[1] if len(sys.argv)>1 else '../index.html').resolve().as_uri()
 for w,h in [(1420,925),(390,844)]:
  p=b.new_page(viewport={'width':w,'height':h},has_touch=w<500,is_mobile=w<500)
  p.context.set_offline(True)
  errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  p.goto(path);p.wait_for_selector('#loading',state='hidden')
  ev=p.evaluate
  def click(q):
   (p.tap if w<500 else p.click)(q)
   p.wait_for_function('!drawId && !dirty')
  def check_plot():
   result=ev("""()=>{
     const profile=areaProfile(selectedTile), order=placeOrder(profile), bars=[...$('plot').children], history=fullHistory(profile);
     if(!bars.length||history.length!==bars.length)return false;
     const rankings=history.map(r=>r[4][0]);
     if(!rankings.includes('hu')||!rankings.includes('ro'))return false;
     const positions=new Set();
     for(const [j,b] of bars.entries()){
       const r=history[j],spans=[...b.children].reverse();
       const groups=spans.map(s=>s.dataset.group);
       if(groups.includes('hu')&&groups.includes('ro'))positions.add(groups.indexOf('hu')<groups.indexOf('ro'));
       if(multiple(r[1],r[2]))continue;
       if(spans.length!==r[4].length/2)return false;
       for(const [i,s] of spans.entries()){
         const k=s.dataset.group;
         if(i&&order.indexOf(k)<=order.indexOf(groups[i-1]))return false;
         if(!r[4].includes(k))return false;
         const n=new Map(pairs(r[4])).get(k);
         const scale=chartType==='people'?Math.max(...history.map(v=>v[3])):r[3];
         if(Math.abs(parseFloat(s.style.height)-100*n/scale)>.001)return false;
       }
     }
     if(positions.size!==1)return false;
     return [...positions][0]?'hu':'ro'
   }""")
   assert result in ['hu','ro'],result
   return result
  assert ev("grouped&&windowSize===10&&periodTitle()==='1910–1920'")
  order=check_plot()
  click('#percent');assert order==check_plot()
  if w>500:
   p.hover('#plot [aria-label^="1992"] [data-group=hu]')
   assert all(term in p.inner_text('#chartNote') for term in ('1992','Hungarian','74,871'))
   p.hover('#plot [aria-label^="1910"] [data-group=ro]')
   assert all(term in p.inner_text('#chartNote') for term in ('1910','Romanian','7,562'))
  click('#plot [aria-label^="1992"]');assert order==check_plot()
  assert ev("grouped&&windowSize===10&&preferredYear===1992&&periodTitle()==='1990–2000'")
  click('#other');assert order==check_plot()
  click('#number');assert order==check_plot()
  click('#period');click('#ten')
  assert ev("grouped&&windowSize===10&&periodTitle()==='1990–2000'&&$('ten').getAttribute('aria-pressed')==='true'")
  assert ev("[...$('periodPopup').querySelectorAll('.tabs button')].every(b=>b.scrollWidth<=b.clientWidth+1&&b.getBoundingClientRect().right<=innerWidth)")
  click('#later');assert ev("firstYear(year)===1991 && shownYears().every(y=>y>=1991&&y<2001)")
  click('#align');assert ev("offsetYear===0 && windowSize===10 && periodTitle()==='1990–2000'")
  click('#period');click('#next');assert ev("periodTitle()==='2000–2010'&&shownYears().includes(2001)")
  click('#prev');assert ev("periodTitle()==='1990–2000'")
  click('#period');click('#five');assert ev("windowSize===5&&grouped")
  click('#period');click('#plot [aria-label^="1910"]')
  assert ev("grouped&&windowSize===5&&periodTitle()==='1910–1915'")
  click('#period');click('#twenty')
  assert ev("grouped&&windowSize===20&&periodTitle()==='1900–1920'&&$('twenty').getAttribute('aria-pressed')==='true'")
  assert ev("()=>{const dates=[...$('datesList').children].map(b=>+b.dataset.exact);return dates.includes(1900)&&dates.includes(1910)&&!dates.includes(1920)}")
  click('#later');assert ev("firstYear(year)===1901&&shownYears().includes(1920)&&!shownYears().includes(1900)")
  click('#align');assert ev("offsetYear===0&&windowSize===20")
  click('#period');click('#plot [aria-label^="1900"]')
  assert ev("grouped&&windowSize===20&&preferredYear===1900&&periodTitle()==='1900–1920'&&choose(selected,year)[0]===1900")
  click('#plot [aria-label^="1910"]')
  assert ev("grouped&&windowSize===20&&preferredYear===1910&&choose(selected,year)[0]===1910")
  click('#period');click('#single');assert ev("!grouped&&$('single').getAttribute('aria-pressed')==='true'")
  click('#ten');click('#period')
  if w>500:
   def featured(name):
    p.select_option('#jump',name)
    p.wait_for_function('!drawId && !dirty')
   featured('tyrol-1971');click('#areas')
   assert ev("mapped.filter(a=>a.r[2]==='wIT1971').length===116&&selectedTile.p[6]==='IT3181913'&&selectedTile.r[3]===105757&&selectedTile.outline.year===2021&&!$('lauCredit').hidden")
   click('#plot [aria-label^="1981"]')
   assert ev("mapped.filter(a=>a.r[2]==='wIT1981').length===116&&selectedTile.r[3]===105180")
   click('#record')
   assert 'ASTAT population table' in p.inner_text('#modalContent')
   click('#dismiss');click('#pies')
   featured('tyrol-2024')
   assert ev("selected[6]==='IT3181913' && $('detail').innerText.includes('74.71%') && $('detail').innerText.includes('106,357')")
   assert ev("Array.from($('plot').children).slice(-3).every(b=>Array.from(b.children).map(n=>n.dataset.group).join(',')==='lad,it,de')")
   click('#percent')
   assert ev("Array.from($('plot').children).slice(-3).every(b=>Array.from(b.children).map(n=>n.dataset.group).join(',')==='lad,it,de')")
   assert abs(ev("parseFloat($('plot').lastElementChild.querySelector('[data-group=it]').style.height)")-74.71)<.001
   click('#record')
   assert 'ISTAT population table' in p.inner_text('#modalContent')
   click('#dismiss');click('#download')
   with p.expect_download() as downloaded:click('#saveHistory')
   with open(downloaded.value.path(),encoding='utf-8-sig')as f:
    rows=[r for r in csv.DictReader(f) if r['year']=='2024']
    assert len(rows)==3 and all(not r['count'] for r in rows) and abs(sum(float(r['share_percent']) for r in rows)-100)<.001
   featured('poland-1921')
   assert ev("selected[6]==='PL7531926' && $('detail').innerText.includes('936,713')")
   click('#number');click('#plot [aria-label^="2021"]');click('#other')
   assert ev("!document.querySelector('.donut') && $('detail').innerText.includes('Language used at home') && $('detail').innerText.includes('80,043')")
   click('#record');assert 'row' in p.inner_text('#modalContent')
   click('#dismiss');featured('baltic-2021')
   assert '437,817' in p.inner_text('#detail')
   featured('latvia-1935');click('#percent')
   click('#plot [aria-label^="1989"]')
   assert '47.3%' in p.inner_text('#detail')
   assert ev("""()=>[...$('plot').children].every(b=>{
      let a=[...b.children].map(c=>c.dataset.group);
      return !a.includes('ru')||!a.includes('lv')||a.indexOf('ru')<a.indexOf('lv')
   })""")
   featured('austria-2001')
   assert '11,334' in p.inner_text('#detail')
   assert ev("selected[0]==='Eisenstadt' && choose(selected,year)[1]==='U' && !isDistrict(choose(selected,year))")
   click('#record')
   assert 'table 5' in p.inner_text('#modalContent') and 'pdf#page=' in p.locator('#modalContent a').first.get_attribute('href')
   click('#dismiss');featured('carinthia-2001')
   assert '90,141' in p.inner_text('#detail')
   assert ev("selected[6]==='AT2774326' && all.filter(a=>a.r[2]?.startsWith('wAT01')).length===405 && all.filter(a=>a.r[2]?.startsWith('wAT01')&&isDistrict(a.r)).length===102")
   featured('ukraine-2001')
   assert ev("selected[6]==='UA703448' && $('detail').innerText.includes('2,566,953')")
   p.fill('#query','Київ');p.wait_for_selector('#result0')
   assert 'Kyiv' in p.inner_text('#result0')
   print('South Tyrol percentages, CSV, Polish multiple answers, Riga crossover, Tallinn and Kyiv OK',flush=True)
  assert not errors,errors
  print('Stable Cluj-Napoca order, decades, shift, reset, measure and year switching OK',w,flush=True)
  p.close()
 b.close()
