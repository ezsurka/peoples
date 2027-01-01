// Tween a separate canvas. Hover, export and the detail panel always read
// the selected census, never intermediate or interpolated observations.
const timeInk=document.createElement('canvas');
timeInk.setAttribute('aria-hidden','true');
timeInk.style.cssText='display:none;pointer-events:none';
$('labelInk').after(timeInk);
const reducedMotion=matchMedia('(prefers-reduced-motion: reduce)');
let timeView=null,timeTween=null;
function stopTimeMotion(){
  if(!timeTween)return;
  cancelAnimationFrame(timeTween.frame);
  timeTween=null;
  timeInk.style.display='none';timeInk.style.opacity=''
}
function timeCopy(...layers){
  const copy=document.createElement('canvas');
  copy.width=timeInk.width;copy.height=timeInk.height;
  const c=copy.getContext('2d');
  for(const layer of layers)c.drawImage(layer,0,0,copy.width,copy.height);
  return copy
}
function startTimeMotion(){
  const view={cx,cy,z,W,H,year,survey:surveyView(),period:periodTitle(),rail:railwayCutoff(),basis,mode,mapStyle,key,selected};
  const prev=timeView;
  timeView=view;
  const same=prev&&cx===prev.cx&&cy===prev.cy&&z===prev.z&&W===prev.W&&H===prev.H;
  const change=same&&prev.mode===mode&&prev.mapStyle===mapStyle&&(prev.year!==year||prev.period!==view.period||basis!==prev.basis);
  if(!change||!dirty||motion||sliding||reducedMotion.matches||!$('loading').hidden){
    if(dirty||!same||sliding)stopTimeMotion();
    return null
  }
  const pies=!prev.survey&&!view.survey&&mode==='c'&&prev.mode==='c'&&mapStyle==='pie'&&prev.mapStyle==='pie'&&key===prev.key;
  const before=timeTween?.live||hit;
  const prior=timeTween&&!timeTween.pies?timeCopy(bg.canvas,fg.canvas):null;
  if(prior){
    const c=prior.getContext('2d');
    c.globalAlpha=Number(timeInk.style.opacity);c.drawImage(timeInk,0,0)
  }
  const previous=!pies&&timeTween?.live?timeCopy(timeInk):prior;
  stopTimeMotion();
  const scale=Math.min(dpr,1.5,Math.sqrt(2200000/(W*H)));
  timeInk.width=Math.round(W*scale);timeInk.height=Math.round(H*scale);
  const c=timeInk.getContext('2d');
  const state={pies,before,scale,c,oldSelection:prev.selected};
  if(pies)state.labels=timeCopy(fg.canvas);
  else{
    c.drawImage(previous||timeCopy(bg.canvas,fg.canvas),0,0,timeInk.width,timeInk.height);
    // On rewind the fading bitmap must not carry a later railway into an
    // earlier period. Reveal the new map immediately under those strokes.
    if(prev.rail>view.rail){
      const later=railwayPath(f=>f.built>view.rail&&intersects(f),prev.rail);
      c.save();
      c.scale(timeInk.width/W,timeInk.height/H);
      c.translate(W/2-cx*z,H/2-cy*z);c.scale(z,z);
      c.globalCompositeOperation='destination-out';c.lineCap=c.lineJoin='round';
      c.lineWidth=8/z;c.stroke(later);c.restore()
    }
  }
  return timeTween=state
}
function diskTween(a,b){
  const at=a||b,to=b||a;
  const old=diskParts(at),next=diskParts(to);
  const n=responseTotal(old),m=responseTotal(next);
  const start=new Map(pairs(old)),end=new Map(pairs(next));
  const order=placeOrder(to.p).filter(k=>start.has(k)||end.has(k));
  const sectors=[],delta=[];
  for(const k of order){
    const x=(start.get(k)||0)/n,y=(end.get(k)||0)/m;
    sectors.push(k,x);delta.push(x,y-x)
  }
  const lo=a?a.radius**2:0,hi=b?b.radius**2:0;
  return {at,to,lo,diff:hi-lo,delta,item:{...to,sectors}}
}
function updateDisk(d,t){
  const {at,to,item,delta}=d;
  item.radius=Math.sqrt(Math.max(0,d.lo+d.diff*t));
  item.x=at.x+(to.x-at.x)*t;item.y=at.y+(to.y-at.y)*t;
  item.value=at.value+(to.value-at.value)*t;
  for(let i=0;i<delta.length;i+=2)item.sectors[i+1]=delta[i]+t*delta[i+1]
}
function buildTimeDisks(state){
  const old=new Map(state.before.map(a=>[a.p[6],a]));
  const steps=[];
  let focus=null;
  function link(a,b){
    const d=diskTween(a,b);
    if(d.item.p===selected)focus=d;
    else steps.push(d)
  }
  for(const b of hit){link(old.get(b.p[6]),b);old.delete(b.p[6])}
  for(const a of old.values())link(a,null);
  if(focus)steps.unshift(focus);
  state.steps=steps;state.live=steps.map(d=>d.item);
  state.focus=focus;
  state.nextLabels=timeCopy(fg.canvas);
  // Remove the static selection rings. The ring follows the changing disk.
  for(const [marks,p,canvas] of [[state.before,state.oldSelection,state.labels],[hit,selected,state.nextLabels]]){
    const a=marks.find(v=>v.p===p);
    if(!a)continue;
    const c=canvas.getContext('2d');
    c.scale(state.scale,state.scale);c.globalCompositeOperation='destination-out';
    c.lineWidth=7;c.beginPath();c.arc(a.x,a.y,Math.max(a.radius+4,6),0,7);c.stroke()
  }
}
function drawTimeDisks(state,t){
  const {c,scale,steps,base,focus}=state;
  c.resetTransform();c.drawImage(base,0,0);
  c.setTransform(scale,0,0,scale,0,0);
  for(let j=steps.length-1;j>=0;j--){
    const d=steps[j];
    updateDisk(d,t);
    if(d.item.radius>.06||countryLocator(d.item))drawMarker(c,d.item)
  }
  if(focus){
    const a=focus.item;
    c.beginPath();c.arc(a.x,a.y,Math.max(a.radius+4,6),0,7);
    c.strokeStyle='#fffdf4';c.lineWidth=5;c.stroke();c.strokeStyle='#143b3c';c.lineWidth=2.3;c.stroke()
  }
  c.resetTransform();
  if(borderMode!=='off')c.drawImage(borderCanvas,0,0,timeInk.width,timeInk.height);
  c.globalAlpha=1-t;c.drawImage(state.labels,0,0);
  c.globalAlpha=t;c.drawImage(state.nextLabels,0,0);c.globalAlpha=1
}
function presentTimeMotion(state){
  if(state.pies)buildTimeDisks(state);
  timeInk.style.display='block';
  const start=performance.now(),duration=state.pies?480:340;
  function tick(now){
    if(timeTween!==state)return;
    const f=clamp((now-start)/duration,0,1);
    if(f>=1||motion||sliding||reducedMotion.matches){
      stopTimeMotion();warmPan();scheduleContext();return
    }
    const t=f*f*(3-2*f);
    if(state.pies)drawTimeDisks(state,t);
    else timeInk.style.opacity=String(1-t);
    state.frame=requestAnimationFrame(tick)
  }
  tick(start)
}
