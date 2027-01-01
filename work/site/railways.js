// The cutoff is independent of census priority and national borders.
// A more detailed survey can retire an earlier drawing of a built track.
const railwayCutoff=()=>$('railways').checked?periodEnd():null;
function railwayKey(){
  $('railYear').textContent='≤ '+periodEnd();
  $('railNote').hidden=!(railwayCutoff()>1921)
}

// Batch separate lines with the same dates and nearby origins. Bounds cover
// their entire length so a line entering the viewport is never clipped out.
let railwayBlocks=[];
function indexRailways(rows){
  const blocks=new Map();
  for(const row of rows){
    const [since,,until]=row;
    const id=since+'/'+until+'/'+Math.floor(row[3]/10000)+'/'+Math.floor(row[4]/10000);
    let block=blocks.get(id);
    if(!block){
      block={since,until:until||Infinity,p:new Path2D(),a:Infinity,b:Infinity,c:-Infinity,d:-Infinity};
      blocks.set(id,block)
    }
    let x=0,y=0;
    for(let i=3;i<row.length;i+=2){
      x+=row[i];y+=row[i+1];
      const u=x/1e4,v=y/1e4;
      if(i===3)block.p.moveTo(u,v);else block.p.lineTo(u,v);
      block.a=Math.min(block.a,u);block.b=Math.min(block.b,v);
      block.c=Math.max(block.c,u);block.d=Math.max(block.d,v)
    }
  }
  railwayBlocks=[...blocks.values()].sort((a,b)=>a.since-b.since)
}

const railwayShown=(block,cutoff)=>block.since<=cutoff&&cutoff<block.until;
function railwayPath(visible,cutoff){
  const track=new Path2D();
  for(const block of railwayBlocks){
    if(block.since>cutoff)break;
    if(railwayShown(block,cutoff)&&visible(block))track.addPath(block.p)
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
  // Keep the tie width at .95 pixels. Centre the first tie half a pitch in
  // so many short source features cannot bunch ties together at junctions.
  if(zoomLevel>=115){
    const pitch=31.25,tie=.95;
    c.lineCap='butt';
    c.setLineDash([tie/zoomLevel,(pitch-tie)/zoomLevel]);
    c.lineDashOffset=-(pitch-tie)/2/zoomLevel;
    c.lineWidth=4.2*scale/zoomLevel;c.stroke(track)
  }
  c.restore()
}
