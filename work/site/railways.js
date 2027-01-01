// Railways accumulate by date built. Census priority and border dates do
// not shorten a window, and a later closure never erases a built track.
const railwayCutoff=()=>$('railways').checked?periodEnd():null;
function railwayKey(){
  $('railYear').textContent='≤ '+periodEnd();
  $('railNote').hidden=!(railwayCutoff()>1921)
}

// Batch separate lines with the same year and nearby origins. Bounds cover
// their entire length so a line entering the viewport is never clipped out.
let railwayBlocks=[];
function indexRailways(rows){
  const blocks=new Map();
  for(const row of rows){
    const built=row[0];
    const id=built+'/'+Math.floor(row[2]/10000)+'/'+Math.floor(row[3]/10000);
    let block=blocks.get(id);
    if(!block){
      block={built,p:new Path2D(),a:Infinity,b:Infinity,c:-Infinity,d:-Infinity};
      blocks.set(id,block)
    }
    let x=0,y=0;
    for(let i=2;i<row.length;i+=2){
      x+=row[i];y+=row[i+1];
      const u=x/1e4,v=y/1e4;
      if(i===2)block.p.moveTo(u,v);else block.p.lineTo(u,v);
      block.a=Math.min(block.a,u);block.b=Math.min(block.b,v);
      block.c=Math.max(block.c,u);block.d=Math.max(block.d,v)
    }
  }
  railwayBlocks=[...blocks.values()].sort((a,b)=>a.built-b.built)
}

function railwayPath(visible,cutoff){
  const track=new Path2D();
  for(const block of railwayBlocks){
    if(block.built>cutoff)break;
    if(visible(block))track.addPath(block.p)
  }
  return track
}
function drawRailways(c,visible,zoomLevel,cutoff){
  if(cutoff===null)return;
  const track=railwayPath(visible,cutoff);
  const scale=clamp(Math.sqrt(zoomLevel/240),.42,1.35);
  c.save();
  c.lineCap=c.lineJoin='round';c.setLineDash([]);
  if(zoomLevel>=50){
    c.strokeStyle='#fffcf1a8';c.lineWidth=(1.25+scale)/zoomLevel;c.stroke(track)
  }
  c.strokeStyle=zoomLevel<50?'#3436378f':'#343637dc';
  c.lineWidth=scale/zoomLevel;c.stroke(track);
  // Cross ties are spaced in screen pixels and appear only at local scales.
  if(zoomLevel>=115){
    c.lineCap='butt';
    c.setLineDash([.95/zoomLevel,5.3/zoomLevel]);
    c.lineWidth=4.2*scale/zoomLevel;c.stroke(track)
  }
  c.restore()
}
