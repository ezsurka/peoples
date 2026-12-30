"""Walk all five timelines via the real range input in an offline Chromium tab."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as pw:
    b=pw.chromium.launch()
    p=b.new_page(viewport={'width':1280,'height':800})
    errors=[]
    p.on('pageerror',lambda err:errors.append(str(err)))
    p.context.set_offline(True)
    p.goto(Path(sys.argv[1] if len(sys.argv)>1 else '../index.html').resolve().as_uri())
    p.wait_for_selector('#loading',state='hidden')
    # Zoom out to include the full collection before checking every date.
    p.select_option('#jump','europe')
    p.click('#period');p.click('#five');p.click('#period')
    p.wait_for_function('!drawId&&!dirty&&steps.length===31')
    for mode in ('windows','decades','twenty','exact','estimates'):
        if mode=='decades':
            p.click('#period');p.click('#ten');p.click('#period')
        if mode=='twenty':
            p.click('#period');p.click('#twenty');p.click('#period')
        if mode=='exact':
            p.click('#period');p.click('#single');p.click('#period')
        if mode=='estimates':p.click('#est')
        ticks=p.evaluate("mode==='c'?steps.map(t=>grouped?rangeLabel(t):String(t)):Array.from({length:135},(_,i)=>String(1886+i))")
        assert len(ticks)=={'windows':31,'decades':16,'twenty':9,'exact':80,'estimates':135}[mode]
        p.press('#year','Home')
        for j,t in enumerate(ticks):
            if j:p.press('#year','ArrowRight')
            assert not errors,(t,errors)
            assert p.inner_text('#yearLabel')==t,(t,p.inner_text('#yearLabel'))
            assert p.evaluate("mode==='c'?all.length>0:cellIndex.some(v=>v>0)")
            assert p.evaluate("""()=>{
                const y=mode==='c'?shownYears().at(-1):year,old=y<=2019;
                return borderYear===y&&borderMode===(old?'both':'modern')&&
                    $('carto').querySelector('.modernLine')?.textContent==='Modern'&&
                    (old?$('carto').querySelector('.oakLine')?.textContent===String(y):!$('carto').querySelector('.oakLine'))
            }"""),t
            if mode=='estimates':
                assert p.evaluate("""()=>{const v=cellHistory(pin[0],pin[1]).find(x=>x[0]<=year&&x[1]>=year);
                    return v&&JSON.stringify(v[2])===JSON.stringify(gridInfo(pin[0],pin[1]))}""")
            else:
                assert p.evaluate("""width=>{let expected=new Map(),skip=new Set(db.detailDistricts);
                    const start=Math.floor(year/width)*width;
                    if(grouped!==(width!==1)||grouped&&firstYear(year)!==start)return false;
                    const end=start+width;
                    // Independent national edition checks for the automatic
                    // pie map. Historical localities survive under different IDs.
                    const editions=new Map(),overlap=new Set();
                    for(let y=start;y<end;y++)for(const p of byYear[y]||[]){
                        const r=p[5].find(r=>r[0]===y),s=r[2];
                        if(/^(xYU|xSK|xGB|xMK|xBG|xHR)/.test(s))continue;
                        const family=s==='tksi'?'SI':/^[+wx]?(FI|BY|SI|LT|RS|GR|CY|AL)[0-9]/.exec(s)?.[1];
                        if(!family)continue;
                        if(s[0]==='x')overlap.add(family);
                        if(family!=='AL'||!s.startsWith('wAL2011'))editions.set(family,y)
                    }
                    for(let y=start;y<end;y++)for(let q of byYear[y]||[]){
                        if(skip.has(q[6])&&y===1910)continue;
                        if(q[6].startsWith('TOTU')&&!(q[6].startsWith('TOTUAL23_')&&y===2023)||q[6].startsWith('ELR')&&y!==1951)continue;
                        if(q.swiss&&[...swissYears].some(t=>t>y&&t<start+width))continue;
                        if(q.western&&[...westernYears.get(q.western)].some(t=>t>y&&t<start+width))continue;
                        const row=q[5].find(r=>r[0]===y),s=row[2];
                        if(/^(xYU|xSK|xGB|xMK|xBG|xHR)/.test(s)||s==='tksi'&&y===1991)continue;
                        const family=s==='tksi'?'SI':/^[+wx]?(FI|BY|SI|LT|RS|GR|CY|AL)[0-9]/.exec(s)?.[1];
                        if(overlap.has(family)&&editions.get(family)>y)continue;
                        expected.set(q[6],row);
                    }
                    if(expected.size!==all.length||new Set(all.map(a=>a.p[6])).size!==all.length)return false;
                    return all.every(a=>a.r===expected.get(a.p[6])&&!!question(a.r)&&!!noteBySrc(a.r[2])&&
                        source(a.r)[1].startsWith('https://')&&!source(a.r)[0].includes('undefined'))
                }""",{'windows':5,'decades':10,'twenty':20,'exact':1}[mode]),t
        print('Checked',len(ticks),mode,flush=True)
    assert not errors,errors
    b.close()

