"""Check reuse, picking and rapid timeline input without machine-dependent time limits."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    p=atlas_page(pw, url, viewport={'width':1440,'height':940})
    errors=[]
    p.on('pageerror',lambda e: errors.append(str(e)))
    if url.startswith('file:'):p.context.set_offline(True)
    else:p.add_init_script("localStorage.setItem('peoples.showGuide','off')")
    p.goto(url,timeout=150000)
    p.wait_for_selector('#loading',state='hidden',timeout=200000)
    if p.locator('#openMap').is_visible():p.click('#openMap')
    ev=p.evaluate
    def sync():
        wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding&&!timeTween')
        assert not errors,errors
    def click(name):
        p.click('#'+name)
        sync()
    sync()
    ev("""()=>{
        window.calls={};
        for(const name of ['planGaps','censusCoverage','ground','updateRecords']){
            const fn=window[name];
            calls[name]=0;
            window[name]=(...args)=>{calls[name]++;return fn(...args)}
        }
        window.snapshot=()=>{
            const bytes=bg.getImageData(0,0,bg.canvas.width,bg.canvas.height).data;
            let h=0;
            for(const b of bytes)h=(Math.imul(31,h)+b)|0;
            return [h,year,steps,visibleYears,hit.length,areaHits.length,selectedTile?.r[3]]
        };
        window.checkPicking=()=>{
            const indexed=nearbyHits;
            const sample=()=>Array.from({length:400},(_,i)=>{
                const a=at(W*(i*17%401)/401,H*(i*29%401)/401);
                return a?.p
            });
            const picked=sample();
            try{
                nearbyHits=items=>items;
                return sample().every((p,i)=>p===picked[i])&&picked.some(Boolean)
            }finally{nearbyHits=indexed}
        }
    }""")
    assert ev("year===1910&&checkPicking()&&timelineIndex>=0&&steps.length>5&&!$('next').disabled")
    click('areas')
    assert ev("checkPicking()&&areaHits.length>12000&&panCanvas.width*panCanvas.height<2.3*W*H")
    original=ev('snapshot()')
    click('historic')
    assert ev("historicTiles&&checkPicking()")
    counts=ev('calls')
    click('areas')
    assert ev('snapshot()')==original
    assert ev('calls')==counts,(counts,ev('calls'))
    click('next')
    assert ev('snapshot()')!=original
    counts=ev('calls')
    click('prev')
    assert ev('snapshot()')==original
    for k in ('ground','planGaps','censusCoverage'):
        assert ev('calls')[k]==counts[k],(counts,ev('calls'))
    print('Restored map pixels, dates and hit targets without recomputing the layout or drawing geography')

    click('plus')
    assert ev('checkPicking()&&coverageKey===viewSignature()')
    click('minus')
    assert ev('snapshot()')==original
    rect=p.locator('#symbols').bounding_box()
    x,y=rect['x']+rect['width']*.45,rect['y']+rect['height']*.48
    before=ev('[cx,z,calls.ground]')
    p.mouse.move(x,y)
    p.mouse.down()
    p.mouse.move(x+72,y,steps=9)
    p.mouse.up()
    sync()
    after=ev('[cx,z,calls.ground]')
    assert abs((before[0]-after[0])*after[1]-72)<1.1 and before[2]==after[2],(before,after)
    assert ev('checkPicking()&&coverageKey===viewSignature()')
    print('Zoom round trip and short drag preserved polygon picking and local dates')

    track=p.locator('#track').bounding_box()
    start,n=ev('[timelineIndex,steps.length]')
    end=start+5
    assert end<n
    def point(i):
        return track['x']+(i+.5)*track['width']/n,track['y']+16
    ev("window.eventsSeen=0;$('year').addEventListener('input',()=>eventsSeen++)")
    p.mouse.move(*point(start))
    count=ev('calls.updateRecords')
    p.mouse.down()
    p.mouse.move(*point(end),steps=12)
    p.mouse.up()
    sync()
    updates=ev('calls.updateRecords')-count
    events=ev('eventsSeen')
    assert ev('timelineIndex')==end and 0<updates<events,(end,ev('timelineIndex'),updates,events)
    print('Timeline drag',events,'inputs,',updates,'map refreshes, final window',p.inner_text('#yearLabel'))
    p.press('#year','ArrowLeft')
    sync()
    assert ev('timelineIndex')==end-1

    # Switch between two available tables in the same year, then go back.
    snapshots={}
    for table in ('xHR2021L','xBG2021L','xHR2021L'):
        click('layers')
        p.select_option('#censusTable',table)
        sync()
        assert ev('id=>activeTable===id&&all.length&&all.every(a=>a.r[2]===id)',table)
        assert ev('id=>tileByID.size>0&&[...tileByID.values()].every(a=>a.r[2]===id)',table)
        frame=ev('snapshot()')
        assert snapshots.setdefault(table,frame)==frame
    assert len({s[0] for s in snapshots.values()})==2
    assert ev('recentLayouts.size<=4&&recentFrames.length<=3&&recentCoverage.size<=12')
    print('Same-year census tables kept separate and caches bounded')
    p.context.close()
