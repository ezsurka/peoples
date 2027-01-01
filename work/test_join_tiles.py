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
  for(const sides of [['ro','ro',gray,gray],['ro','ro','ro','hu'],['ro','ro','ro',null],[gray,gray,gray,gray]]){
    check(!around(sides).inferred.length,'must leave blank '+sides)
  }
  const g=joinSections([part('a',gray,0,0),part('b',gray,1,0),part('c',gray,2,1)],[]);
  check(g.sections.length===2&&g.sections[0].tiles.size===2,'gray edges, no corner join');
  const main=part('main','hu',0,0,1,2),island=part('island','hu',8,3);
  island.a=main.a;
  const graph=joinSections([main,island,part('lower','hu',1,0),part('upper','ro',1,1)],[]);
  check(graph.sections.length===3&&island.section!==main.section,'detached pieces');
  const ctx=document.createElement('canvas').getContext('2d');
  ctx.lineWidth=.01;
  check(!ctx.isPointInStroke(main.edge,1,.5)&&ctx.isPointInStroke(main.edge,1,1.5),'partly shared edge');
  const split=joinSections([part('n','ro',0,-1,.5),part('ne','ro',.5,-1,.5),part('w','ro',-1,0),
    part('s','ro',0,1),part('e','ro',1,0)],[part('gap',null,0,0)]);
  check(split.inferred.length===1&&split.inferred[0].edge===null,'split edge around gap');
  const hollow=part('outer','hu',0,0,3,3);
  hollow.f=polygon([hollow.f.rings[0],part('hole',null,1,1).f.rings[0]],'outer');
  check(joinSections([hollow],[part('gap',null,1,1)]).inferred.length===1,'hole winding');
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
    click('#joinTiles')
    assert ev("joinedTiles()&&requestedStyle==='area'&&sectionMap&&sectionMap.sections.length<mapped.length")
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
    click('#legToggle')
    click('#keys [data-key=noMajority]')
    assert ev("sectionFocus===noMajority")
    click('#keys [data-key=noMajority]')
    click('#joinTiles')
    assert ev("!sectionMap&&!joinedTiles()&&!sectionFocus&&JSON.stringify(selectedTile.r)===initialRecord")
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
    if page.is_visible('#periodPopup'):
        click('#period')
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
