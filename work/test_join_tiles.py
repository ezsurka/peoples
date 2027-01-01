"""Check the Tiles switch, perimeter rules and live group filtering, offline or served."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

# Deliberately small polygons exercise cases that change as new censuses arrive.
GEOMETRY = """() => {
  function check(condition,message){if(!condition)throw Error(message)}
  const joinSections=(reports,blanks)=>classifySections(sectionEdges(reports,blanks));
  function part(id,group,x,y,w=1,h=1){
    const f=polygon([[x,y,x+w,y,x+w,y+h,x,y+h,x,y].map(n=>n*1e4)],id);
    if(!group)return {id,f};
    const a={p:{x:x+w/2,y:y+h/2},outline:{unit:id,paths:[f]}};
    return {f,a,group,id}
  }
  const majority=(counts,n=100,src='example')=>tileMajority([1910,'L',src,n,counts]);
  check(majority(['ro',50,'hu',50])===noMajority,'tie');
  check(majority(['ro',47,'hu',25,'de',20])===noMajority,'plurality');
  check(majority(['ro',59,'hu',21])==='ro','majority');
  check(majority(['ro',59,'hu',53])===noMajority,'two majorities');
  check(majority(['ro',51,'hu',49],2000,'SVexample')==='ro','percentage denominator');
  check(majority([],0)===null,'no return');
  const gray=noMajority;
  function around(sides){
    const reports=[part('n',sides[0],0,-1),part('w',sides[1],-1,0),
                   part('s',sides[2],0,1),part('e',sides[3],1,0)];
    return joinSections(reports.filter(a=>a.group),[part('gap',null,0,0)])
  }
  const all=around(['ro','ro','ro','ro']);
  check(all.inferred.length===1&&all.sections.length===1&&all.inferred[0].edge===null,'fully enclosed');
  check(all.sections[0].tiles.size===4&&all.sections[0].filled.size===1,'no invented return');
  const one=around(['ro','ro','ro',gray]);
  check(one.sections.length===2&&one.inferred[0].section.tiles.size===3,'one gray allowed');
  const different=around(['ro','ro','ro','hu']);
  check(different.inferred[0].group==='ro'&&different.sections.length===2,'one different majority');
  for(const sides of [['ro','ro',gray,gray],['ro','ro','hu',gray],['ro','ro','hu','hu'],['ro','ro','ro',null],[gray,gray,gray,gray]]){
    check(!around(sides).inferred.length,'must leave blank '+sides)
  }
  // Only an international boundary can stand in for the missing east
  // side. The one dissenting local neighbor is still allowed.
  function borderGap(line,east){
    const gap=part('gap',null,0,0);
    gap.co='RO';
    const sides=[part('n','ro',0,-1),part('w','ro',-1,0),part('s','hu',0,1)];
    if(line)gap.borders=[{a:1,b:0,c:1,d:1,points:line.map(v=>v*coordinateScale),from:0,to:line.length-2}];
    if(east)sides.push({...part('e','hu',1,0),co:east});
    return joinSections(sides,[gap]).inferred[0]
  }
  const cut=[1,0,1,.6,1,1];
  check(borderGap(cut)?.group==='ro','split frontier closes an open side');
  check(borderGap(cut,'HU')?.neighbors.length===3,'exclude the opposite bank');
  check(borderGap(null,'HU')?.group==='ro','modern country assignments across a rounded cut');
  check(!borderGap(null,'RO'),'a local fourth neighbor still breaks the tie');
  check(!borderGap([1,0,1,.6])&&!borderGap([1,1,2,1]),'partial borders and corner touches stay open');
  // There is no blank cell ID here. Only the exposed edges of the two
  // surveys and the stored frontier delimit the strip.
  function strip(sides,extra=[],mixed=true){
    const reports=[part('n',sides[0],0,-1),part('w',sides[1],-1,0),
                   part('s',sides[2],0,1),...extra];
    for(const n of reports)n.co='RO';
    const other=part('e','de',1,0);
    other.co='HU';
    reports.push(other);
    const line={a:1,b:0,c:1,d:1,points:[1,0,1,.5,1,1].map(n=>n*coordinateScale),from:0,to:4};
    const raw={a:0,b:0,c:2,d:1,co:'HU'};
    return classifySections(sectionEdges(reports,[],mixed?[raw]:[],[line]))
  }
  const sliver=strip(['ro','ro','hu']);
  check(sliver.inferred.length===1&&sliver.inferred[0].strip&&sliver.inferred[0].group==='ro'&&
        sliver.inferred[0].neighbors.length===3&&sliver.inferred[0].section.tiles.size===2,'one dissent on this bank');
  const pen=document.createElement('canvas').getContext('2d');
  pen.lineWidth=.01;pen.lineCap=pen.lineJoin='round';
  const stroke=(x,y)=>sliver.inferred[0].section.paths.some(f=>pen.isPointInStroke(f.p,x,y));
  check(!stroke(.5,0)&&!stroke(0,.5)&&stroke(1,.5)&&stroke(.5,1),
        'no interior strokes on a filled strip, keep the two real majority boundaries');
  check(!strip(['ro','hu','de']).inferred.length,'mixed border without a clear winner');
  check(!strip(['ro','ro','ro'],[],false).inferred.length,'no seam created in a single survey');
  const withIsland=strip(['ro','ro','ro'],[part('island','hu',.4,.4,.2,.2)]);
  check(withIsland.inferred.length===1&&!queryPath.isPointInPath(withIsland.inferred[0].f.p,.5,.5,'evenodd'),
        'preserve an independently reported island in a gap');
  // Only the two ends of this corridor qualify initially. Five passes
  // are required, even when both ends are processed in the same round.
  const corridor=Array.from({length:9},(_,i)=>part('gap'+i,null,i,0));
  const wall=[part('west','ro',-1,0),part('east','ro',9,0)];
  for(let x=0;x<9;x++)wall.push(part('n'+x,'ro',x,-1),part('s'+x,'ro',x,1));
  const wave=sectionEdges(wall,corridor);
  const result=classifySections(wave);
  check(result.inferred.length===9&&result.sections.length===1&&result.sections[0].tiles.size===20,'repeat to stability');
  check(result.inferred.every(n=>n.group==='ro'&&!n.edge),'hide internal inferred edges');
  wall[0].group=wall[1].group='hu';
  check(!classifySections(wave).inferred.length,'clear stale colors when no seed remains');
  // A prior majority in the middle must count as a full vote on both sides.
  corridor[4].prior={r:[1900,'L','test',100,['ro',70,'hu',30]]};
  check(classifySections(wave).inferred.length===9&&corridor[4].fromHistory,'propagate a historic fill');
  corridor[4].prior=null;
  wall[0].group='ro';
  check(classifySections(wave).inferred.length===9,'one-sided propagation up to one exception');
  check(joinSections(wall.reverse(),corridor.reverse()).inferred.length===9,'independent of input order');
  const seed=part('prior',null,0,0);
  seed.prior={r:[1900,'L','test',100,['hu',70,'ro',30]]};
  window.testPrior=sectionEdges([part('n','ro',0,-1),part('w','ro',-1,0),
    part('s','ro',0,1),part('e','ro',1,0)],[seed]);
  check(classifySections(testPrior).inferred[0].group==='hu'&&seed.fromHistory,'previous census before neighbors');
  const tie=part('band',null,0,0);
  const border=part('border','hu',0,0,3,3);
  border.f=polygon([border.f.rings[0],part('hole',null,1,1).f.rings[0]],'border');
  tie.f=polygon([part('center',null,1,1).f.rings[0],part('core',null,1.25,1.25,.5,.5).f.rings[0]],'band');
  check(!joinSections([border,part('core','ro',1.25,1.25,.5,.5)],[tie]).inferred.length,'two neighbors tied');
  const g=joinSections([part('a',gray,0,0),part('b',gray,1,0),part('c',gray,2,1)],[]);
  check(g.sections.length===2&&g.sections[0].tiles.size===2,'gray edges, no corner join');
  const main=part('main','hu',0,0,1,2),island=part('island','hu',8,3);
  island.a=main.a;
  const graph=joinSections([main,island,part('lower','hu',1,0),part('upper','ro',1,1)],[]);
  check(graph.sections.length===3&&island.section!==main.section,'detached pieces');
  const ctx=document.createElement('canvas').getContext('2d');
  ctx.lineWidth=.01;
  check(!ctx.isPointInStroke(main.edge,1,.5)&&ctx.isPointInStroke(main.edge,1,1.5),'partly shared edge');
  // The only common side is a straight line with a fractional cut on one side.
  const first=part('first','hu',0,0),second=part('second','hu',1,0);
  first.f=polygon([[0,10,100,10,110,40,0,40,0,10]],'first');
  second.f=polygon([[100,10,200,10,200,40,110,40,103+1/3,20,100,10]],'second');
  const clipped=sectionEdges([first,second],[]);
  ctx.lineWidth=.00004;ctx.lineCap='round';
  const seam=n=>ctx.isPointInStroke(n.edge,105/1e4,25/1e4);
  check(classifySections(clipped).sections.length===1&&!seam(first)&&!seam(second),'fractional internal seam');
  second.group='ro';
  check(classifySections(clipped).sections.length===2&&seam(first)&&seam(second),'keep differing majority border');
  const islandEdge=part('tiny','ro',0,0,.0001,.0001);
  joinSections([islandEdge],[]);
  check(ctx.isPointInStroke(islandEdge.edge,.0001,.00005),'preserve small genuine island');
  const split=joinSections([part('n','ro',0,-1,.5),part('ne','ro',.5,-1,.5),part('w','ro',-1,0),
    part('s','ro',0,1),part('e','ro',1,0)],[part('gap',null,0,0)]);
  check(split.inferred.length===1&&split.inferred[0].edge===null,'split edge around gap');
  for(const [delta,expected] of [[.00006,1],[.0002,0]]){
    const clipped=joinSections([part('n','ro',0,-1-delta),part('w','ro',-1,0),
      part('s','ro',0,1),part('e','ro',1,0)],[part('gap',null,0,0)]);
    check(clipped.inferred.length===expected,'only allow rounding within the source grid')
  }
  const hollow=part('outer','hu',0,0,3,3);
  hollow.f=polygon([hollow.f.rings[0],part('hole',null,1,1).f.rings[0]],'outer');
  check(joinSections([hollow],[part('gap',null,1,1)]).inferred.length===1,'hole winding');
  check(!joinSections([hollow],[part('gap',null,1,1),part('duplicate',null,1,1)]).inferred.length,
    'competing surveys must not infer the same gap twice');
  // Keep the very same edges for the subsequent checkbox changes.
  const left=part('left','ro',0,0),right=part('right','hu',1,0);
  left.a.r=[1910,'L','test',100,['ro',100]];
  right.a.r=[1910,'L','test',100,['hu',55,'ro',29,'de',16]];
  window.testEdges=sectionEdges([left,right],[]);
  check(classifySections(testEdges).sections.length===2,'different majorities');
}"""


def check(pw, url):
    page = atlas_page(pw, url, viewport=dict(width=1480, height=920), reduced_motion='reduce')
    page.set_default_timeout(120000)
    if url.startswith('file:'):
        page.context.set_offline(True)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.add_init_script("localStorage.setItem('peoples.showGuide','off')")
    ev = page.evaluate

    def settle():
        wait_for_map(page, "initialPaint&&!dirty&&!drawId&&!motion&&!sliding&&!timeTween&&$('loading').hidden")
        assert not errors, errors

    def click(selector):
        page.click(selector)
        settle()

    def check_color():
        # A visible unlabelled pixel on the chosen tile must match its current majority.
        assert ev("""()=>{
          const c=bg.getImageData(0,0,bg.canvas.width,bg.canvas.height);
          const sample=document.createElement('canvas').getContext('2d');
          sample.fillStyle=color(tileSection(selectedTile).group,selectedTile.r[1]);
          sample.fillRect(0,0,1,1);
          const [red,green,blue]=sample.getImageData(0,0,1,1).data;
          for(const f of selectedTile.outline.paths){
            const [l,t]=screen(f.a,f.b),[r,b]=screen(f.c,f.d);
            for(let y=Math.max(0,Math.floor(t));y<Math.min(H,b);y++){
              for(let x=Math.max(0,Math.floor(l));x<Math.min(W,r);x++){
                const i=4*(Math.floor(y*dpr)*c.width+Math.floor(x*dpr));
                if(c.data[i]===red&&c.data[i+1]===green&&c.data[i+2]===blue&&
                   queryPath.isPointInPath(f.p,cx+(x-W/2)/z,cy+(y-H/2)/z,'evenodd'))return true
              }
            }
          }
          return false
        }""")

    page.goto(url)
    settle()
    assert page.locator('#display button').all_inner_texts() == ['Pie Charts','Tiles','Historic Tiles','Regional History']
    assert ev("requestedStyle==='area'&&!joinedTiles()&&!sectionMap&&$('areas').getAttribute('aria-pressed')==='true'")
    ev(GEOMETRY)
    ev("window.baseline=mapped.map(a=>[a.p[6],a.r[0],a.r[3]])")
    # Compare the census fill only. Labels, hover and the animated selection
    # are painted separately and can change between frames.
    ev("""()=>{
        window.tilePixels=()=>{
          const c=document.createElement('canvas').getContext('2d');
          c.canvas.width=W;c.canvas.height=H;
          c.setTransform(z,0,0,z,W/2-cx*z,H/2-cy*z);
          c.lineJoin=c.lineCap='round';
          const old=areaHits;
          try{fillAreas(c);return c.canvas.toDataURL()}finally{areaHits=old}
        };
        window.plainPixels=tilePixels()
    }""")
    click('#joinTiles')
    assert ev("joinedTiles()&&requestedStyle==='area'&&sectionMap&&sectionMap.sections.length<mapped.length")
    # These points in the Kazár screenshot used to fall outside every
    # displayed tile. A continuous 1910 survey supplies real owners.
    assert ev("""()=>{
        const samples=[
          [19.798831,-55.097327,'M1702037'],[20.007273,-55.096678,'M1702027'],
          [19.291688,-54.992132,'M1701003'],[20.085195,-55.140833,'M3105030'],
          [19.214416,-54.934340,'M1502029'],[19.517662,-55.001872,'M1701037'],
          [19.514416,-55.086937,'M1706003'],[19.581948,-55.207067,'M1706010'],
          [19.257273,-54.948626,'M1502023'],[19.576104,-55.180444,'M1704035'],
          [19.939091,-55.057067,'M3105053'],[19.427403,-55.001223,'M1701016']
        ];
        const section=sectionMap.byTile.get('M1702017').section;
        const c=document.createElement('canvas').getContext('2d');
        c.lineWidth=4.4/1540;c.lineCap=c.lineJoin='round';
        for(const [x,y,id] of samples){
          const inside=f=>f.a<=x&&f.c>=x&&f.b<=y&&f.d>=y&&c.isPointInPath(f.p,x,y,'evenodd');
          const hits=areaPaintOrder.filter(a=>a.outline.paths.some(inside));
          if(hits.length!==1||geometryID(hits[0])!==id||hits[0].outline.trimmed||
             hits[0].r[2]!=='h10'||sectionMap.inferred.some(n=>inside(n.f))||
             section.paths.some(f=>c.isPointInStroke(f.p,x,y)))throw Error('Survey gap or internal ink at '+id)
        }
        return true
    }""")
    assert ev("sectionMap.inferred.length>0&&plainPixels!==tilePixels()")
    click('#joinTiles')
    assert ev("!sectionMap&&!sectionGraph&&plainPixels===tilePixels()&&areaHits.every(h=>!h.a.inferred)")
    click('#joinTiles')
    assert ev("JSON.stringify(baseline)===JSON.stringify(mapped.map(a=>[a.p[6],a.r[0],a.r[3]]))")
    assert ev("sectionMap.sections.some(s=>s.group===noMajority&&s.tiles.size>1)&&$('keys').innerText.includes('No Majority')")
    print('Joined',ev("[year,mapped.length,sectionMap.sections.length,sectionMap.inferred.length]"),flush=True)
    ev("""()=>{window.initialSections=sectionMap;
        window.initialRecord=JSON.stringify(selectedTile.r);
        window.initialGroup=tileSection(selectedTile).group}""")
    assert ev("initialGroup==='hu'&&!!document.querySelector('#detail .sectionCaption')")
    check_color()
    click('#legToggle')
    assert page.inner_text('#blendMode') == 'Groups'
    click('#blendMode')
    assert page.locator('#blendOptions [value=noMajority]').count() == 0
    assert ev("document.querySelectorAll('#blendOptions input').length>sectionMap.groups.size-1")
    click('#blendOptions [value=hu]')
    assert ev("classifySections(testEdges).sections.length===1&&classifySections(testEdges).sections[0].group==='ro'")
    assert ev("classifySections(testPrior).inferred[0].group==='ro'&&testPrior.enclosed[0].fromHistory")
    check_color()
    assert ev("""()=>{
      const count=(values)=>tileMajority([1910,'L','test',100,values]);
      return count(['hu',60,'ro',20,'de',20])===noMajority&&
        count(['hu',60,'ro',21,'de',19])==='ro'&&count(['hu',100])===noMajority&&
        !sectionMap.groups.has('hu')&&tileSection(selectedTile).group!==initialGroup&&
        JSON.stringify(selectedTile.r)===initialRecord&&sectionMap.sections.length!==initialSections.sections.length
    }""")
    click('#blendOptions [value=de]')
    assert ev("""()=>{
      const r=[1910,'L','test',100,['hu',40,'de',20,'ro',22,'sk',18]];
      return tileMajority(r)==='ro'&&!sectionMap.groups.has('de')&&!sectionMap.groups.has('hu')
    }""")
    print('After excluding two groups',ev("[sectionMap.sections.length,sectionMap.inferred.length]"),flush=True)
    click('#resetBlend')
    assert ev("classifySections(testEdges).sections.length===2")
    check_color()
    assert ev('sectionMap.sections.length===initialSections.sections.length&&tileSection(selectedTile).group===initialGroup')
    # 1910 between Vésztő and Komádi. One outline has fractional clip vertices.
    click('#blendOptions [value=de]')
    assert ev("""sectionMap.inferred.some(n=>n.group==='hu'&&!n.a&&!n.edge&&
        n.f.a<21.38&&n.f.c>21.38&&queryPath.isPointInPath(n.f.p,21.38,merc(46.965),'evenodd'))""")
    # Between Egeralja and Csögle there is a survey polygon with no place
    # record. Check both the fill and the highlighted Oradea section.
    assert ev("""()=>{
        const section=sectionMap.byTile.get('M3700001').section;
        const gap=sectionMap.inferred.find(n=>n.id==='X75');
        return gap?.group==='hu'&&gap.section===section&&!gap.edge&&!gap.a&&
          queryPath.isPointInPath(gap.f.p,17.26,-53.732,'evenodd')&&
          sectionMap.byTile.get('M3700001').a.r[3]===64169
    }""")
    # Check the actual paths used to highlight a selection at the reported
    # dots and lines. The border by Voivozi should still be highlighted.
    assert ev("""()=>{
        const section=sectionMap.byTile.get('M3700001').section;
        const ctx=document.createElement('canvas').getContext('2d');
        ctx.lineWidth=4.4/1200;ctx.lineCap=ctx.lineJoin='round';
        const ink=(x,y)=>section.paths.some(f=>ctx.isPointInStroke(f.p,x/1e4,y/1e4));
        return ink(220882.5,-540359)&&!ink(194518.6022,-530836.528)&&
          !ink(207352.994,-527065.36)&&!ink(220727,-539763)&&!ink(220257.216,-539545)
    }""")
    click('#resetBlend')
    click('#legToggle')
    click('#keys [data-key=noMajority]')
    assert ev("sectionFocus===noMajority")
    click('#keys [data-key=noMajority]')
    click('#joinTiles')
    assert ev("!sectionMap&&!joinedTiles()&&!sectionFocus&&JSON.stringify(selectedTile.r)===initialRecord")
    assert ev("!sectionGraph&&areaHits.every(h=>!h.a.inferred)")
    ev("delete window.plainPixels;delete window.tilePixels")
    click('#joinTiles')
    for button in ['#pies','#historic','#regional']:
        click(button)
        assert not page.is_visible('#joinOption') and ev("!joinedTiles()&&!sectionMap")
        click('#areas')
        assert ev("joinedTiles()&&!!sectionMap")
    for width in [20,10]:
        if not page.is_visible('#periodPopup'):
            click('#period')
        click(f'#periodPopup [data-years="{width}"]')
        assert ev("grouped&&windowSize==="+str(width)+"&&!!sectionMap")
        assert ev("sectionMap.inferred.every(n=>!n.fromHistory||n.prior.r[0]<firstYear(year))")
    if page.is_visible('#periodPopup'):
        click('#period')
    # Actual 1920 gaps, including Gánt with four German and two Hungarian
    # neighbors, and Albac where the raw and displayed survey edges differ.
    ev("()=>{$('labels').checked=false;changeYear(1920)}")
    settle()
    assert ev("""sectionMap.inferred.some(n=>n.strip&&n.group==='hu'&&
        n.neighbors.some(m=>m.a?.p[0]==='Ipolytarnóc')&&n.neighbors.length>=3&&!n.a)""")
    assert ev("""()=>{
        const expected={M0204029:'hu',M0204024:'hu',UHU21_15750:'de',M6204007:'ro',
                        UHU21_33321:'hu',M2702014:'hu',M4813003:'sr',M4502009:'hu',M3712007:'ro'};
        return Object.entries(expected).every(([id,g])=>sectionMap.inferred.some(n=>
            n.id===id&&n.group===g&&!n.a&&n.fromHistory&&n.prior.r[0]===1910))
    }""")
    ev("""()=>{
        free();cx=22.751;cy=-52.621;z=790;requestMap(true);
        window.albacPixel=()=>{
          const [x,y]=screen(22.96906,-52.6366);
          return [...bg.getImageData(Math.floor(x*dpr),Math.floor(y*dpr),1,1).data]
        }
    }""")
    settle()
    assert ev("""()=>{
        const [x,y]=screen(22.96906,-52.6366);
        const c=document.createElement('canvas').getContext('2d');
        c.fillStyle=color('ro');c.fillRect(0,0,1,1);
        tooltip(x,y);
        return at(x,y)?.id==='M6204007'&&$('hint').innerText.includes('1910')&&
          $('hint').innerText.includes('No population was added')&&
          albacPixel().join()===c.getImageData(0,0,1,1).data.join()
    }""")
    ev("window.joinedPixel=albacPixel().join()")
    click('#joinTiles')
    assert ev("!sectionMap&&!at(...screen(22.96906,-52.6366))?.inferred&&joinedPixel!==albacPixel().join()")
    click('#joinTiles')
    assert ev("joinedPixel===albacPixel().join()")
    print('Earlier census, repeated votes, 1920 inferred colors, tooltip and plain Tiles passed',flush=True)
    for year, tile, group, prior in [(1930,'M0601026','hr',1910),(1941,'USK21_516279','hu',1930)]:
        ev('y=>changeYear(y)',year)
        settle()
        assert ev("""([tile,group,prior])=>{
            const node=sectionMap.inferred.find(n=>n.id===tile);
            return node?.frontier&&node.group===group&&node.prior?.r[0]===prior&&
              node.neighbors.length>=3&&node.neighbors.every(m=>!m.co||node.co===m.co)
        }""",[tile,group,prior]),tile
    # Beside Beba Veche the Serbian return across the frontier has no
    # vote. The two Romanian neighbors supply the color without counts.
    assert ev("""sectionMap.inferred.some(n=>n.id==='URO21_155724'&&n.frontier&&!n.fromHistory&&
        n.group==='ro'&&n.neighbors.length===2&&n.neighbors.every(m=>m.group==='ro')&&
        n.links.some(l=>l.across&&l.other.a?.p[0]==='Novi Kneževac'))""")
    print('Modern borders at Tótújfalu, Opatovská Nová Ves and Beba Veche passed',flush=True)
    page.set_viewport_size(dict(width=360,height=768))
    settle()
    assert page.is_visible('#joinOption')
    click('#joinOption')
    assert ev("requestedStyle==='area'&&!joinedTiles()")
    click('#joinOption')
    assert ev("joinedTiles()&&!!sectionMap")
    print('Geometry, groups, counts, switches, 10/20-year windows and mobile controls passed',flush=True)
    page.context.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        if len(sys.argv)>1 and sys.argv[1]=='--web':
            from test_delivery import serve
            with serve() as url:
                check(pw,url)
        else:
            check(pw,sys.argv[1] if len(sys.argv)>1 else Path('../index.html').resolve().as_uri())
