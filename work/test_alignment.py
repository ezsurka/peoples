"""Exercise chart ordering and the same dated geometry via all three map controls."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for w,h in [(1460,950),(390,844)]:
        mobile=w<500
        p=browser.new_page(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#carasova-2011-historic',timeout=120000)
        p.wait_for_function("()=>$('loading').hidden||!$('loading').querySelector('.spinner')",timeout=120000)
        assert p.is_hidden('#loading'),(p.inner_text('#loading'),errors)
        p.context.set_offline(True)
        ev=p.evaluate
        # Exercise the optional survey layer explicitly.
        ev("$('finer').click()")

        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding',timeout=30000)
            assert not errors,errors

        def click(s):
            (p.tap if mobile else p.click)(s,timeout=10000)
            sync()

        def bar(t):
            click(f'#plot [aria-label^="{t} "]')

        def bars():
            # Read the actual bottom-up order and fractions from the chart.
            return ev("""()=>{
              const p=comparison.profile,rows=fullHistory(p),out={};
              for(const b of $('plot').children){
                const r=rows[b.dataset.index],parts=[...b.children].reverse();
                const order=parts.map(e=>e.dataset.group),a=pairs(r[4]),values=new Map(a);
                const height=parts.reduce((s,e)=>s+parseFloat(e.style.height),0);
                if(parts.length!==a.length||parts.some(e=>Math.abs(parseFloat(e.style.height)/height-
                  values.get(e.dataset.group)/responseTotal(r[4]))>1e-5))throw Error('Shares '+r[0]);
                const named=keys=>keys.filter(k=>k!=='ot'&&values.has(k)).join();
                if(named(order)!==named(placeOrder(p)))throw Error('Order '+r[0]);
                out[r[0]]=order
              }
              return out
            }""")

        sync()
        assert ev("[comparison.id,selectedTile.r[3]]")==['URO21_51804',3110]
        order=bars()
        for t in (1900,1920,1930,1941):
            assert order[str(t)][0]=='ot',order
        assert order['1992'][:4]==['sr','hr','ot','ro'] and order['1992'].index('rm')>2,order
        for t in (1880,1890,1977,2002,2011):
            assert order[str(t)][0]!='ot',order
        click('#percent')
        assert bars()==order
        bar(1992)
        assert ev("""selectedTile.r[3]===3550&&new Map(pairs(selectedTile.r[4])).get('ot')===1937&&
          new Map(pairs(selectedTile.r[4])).get('hr')===1141&&grouped&&windowSize===10""")
        click('#number')
        assert bars()==order
        # A small shift, two plausible matches, or a changing nonresponse
        # category must not move Other. Look through consecutive high years.
        assert ev("""()=>{
          const seq=rows=>historyStacks(['hr','ro','rm','ud','ot'],rows.map(a=>Object.entries(a)))
            .map(a=>a.map(([k])=>k).join('/')).join(' ');
          return seq([{hr:90,ro:10},{hr:83,ro:10,ot:7}]).endsWith('hr/ro/ot')&&
            seq([{hr:40,ro:40,rm:20},{hr:10,ro:10,rm:50,ot:30}]).endsWith('hr/ro/rm/ot')&&
            seq([{ud:70,ro:30},{ro:30,ot:70}]).endsWith('ro/ot')&&
            seq([{hr:70,ro:30},{ro:30,ot:70},{ro:29,ot:71}])==='hr/ro ot/ro ot/ro'
        }""")
        print(w,'Carașova count, shares, named order and ambiguous shifts passed',flush=True)
        click('#areas')
        p.select_option('#jump','recas-1930')
        sync()
        assert ev("selectedTile.r[3]===4210&&comparison.id==='M4708026'")
        # These labels occupy the same interval between German and
        # Hungarian. Their recorded categories, counts and colors survive.
        bands={1880:('sc',1364),1890:('sr',1316),1900:('ot',1163),
               1910:('so',970),1920:('ot',923),1930:('sr',690),1941:('ot',793)}
        order=bars()
        for control in ('#percent','#number'):
            click(control)
            assert bars()==order
            for t,(key,n) in bands.items():
                keys=order[str(t)]
                assert keys.index('de')<keys.index(key)<keys.index('hu'),(t,keys)
                assert ev("""([t,k,n])=>{
                  const r=fullHistory(comparison.profile).find(r=>r[0]===t);
                  const b=document.querySelector(`#plot [aria-label^="${t} "] [data-group="${k}"]`);
                  const swatch=document.createElement('span');
                  swatch.style.background=color(k);
                  return b.style.background===swatch.style.background&&new Map(pairs(r[4])).get(k)===n
                }""",[t,key,n])
        assert order['1930'].index('ot')>order['1930'].index('hu')
        for t,text in [(1900,'Other'),(1910,'Šokac'),(1920,'Other'),(1930,'Serbian')]:
            bar(t)
            assert text in p.inner_text('#detail .shares'),(t,text)
        click('#other')
        assert ev("selectedTile.r[1]==='L'&&new Map(pairs(selectedTile.r[4])).get('sr')===683")
        for t,k in [(1900,'ot'),(1910,'so'),(1920,'ot'),(1930,'sr')]:
            keys=bars()[str(t)]
            assert keys.index('de')<keys.index(k)<keys.index('hu'),(t,keys)
        click('#other')
        click('#historic')
        print(w,'Recaș Slavic segments, Other and both questions passed',flush=True)
        p.fill('#query','Gyertyánliget')
        click('#result0')
        assert ev("selected[6]==='M3909002'&&comparison&&historicTiles")
        for control in ('#number','#percent'):
            click(control)
            for t,group in ((1880,'rt'),(1890,'rt'),(1900,'rua'),(1910,'rt'),(2001,'rua')):
                keys=ev("""t=>[...document.querySelector(`#plot [aria-label^="${t} "]`).children]
                    .map(b=>b.dataset.group)""",t)
                assert keys.index('hu')>keys.index(group),(t,keys)
        bar(1900)
        p.select_option('#nameLanguage','hu')
        sync()
        assert p.inner_text('#detail h2')=='Gyertyánliget'
        assert ev('areaName(selectedTile)')=='Gyertyánliget'
        assert 'Ruszin / ukrán' in p.inner_text('#detail .shares')
        assert ev('selectedTile.r[0]')==1900
        p.select_option('#nameLanguage','en')
        sync()
        assert p.inner_text('#detail h2')=='Kobyletsko-Polianska'
        assert ev("Object.fromEntries(pairs(selectedTile.r[4]))")=={
            'hu':825,'rua':694,'de':215,'ot':22,'ro':16,'sk':6
        }
        p.select_option('#jump','salonta-1880')
        sync()
        for t in [1880,1900,1910,1920,1941,1948,1977]:
            if t!=1880:bar(t)
            stats=ev("""()=>{
              const g=selectedBoundary(),inside=f=>queryPath.isPointInPath(f.p,21.48987,merc(46.81372),'evenodd');
              window.expected=g.paths;
              return [comparison.id,selectedTile.r[0],g.fineTiles?.join(),g.paths.some(inside),g.trimmed,
                mapped.filter(a=>a.outline.paths.some(inside)).length]
            }""")
            assert stats[:5]==['URO21_26975',t,'M3712009',False,True],stats
            assert stats[5]<=1,stats
            click('#areas')
            assert ev("selectedBoundary().paths===expected&&comparison.id==='M3712009'")
            click('#pies')
            assert ev("selectedBoundary().paths===expected&&selectedBoundary()===tileByID.get('M3712009').outline")
            click('#historic')
            assert ev("selectedBoundary().paths===expected")
        print(w,'Salonta ends at the modern border throughout its history',flush=True)
        if not mobile:
            click('#pies')
            ev("""()=>{const p=byID.get('H6909013');selected=p;comparison=null;
              changeYear(1900,false,true);select(p,true)}""")
            sync()
            assert ev("""()=>{window.expected=selectedBoundary();
              return expected?.unit==='C00H6909013'&&tileByID.get('H6909013')?.p===selected}""")
            click('#areas')
            assert ev("comparison.id==='C00H6909013'&&selectedBoundary()===expected")
            click('#pies')
            assert ev("selectedBoundary()===expected")
            print('Prhovo stays on its own return despite a competing label',flush=True)
        assert not errors,errors
        p.close()
    browser.close()
