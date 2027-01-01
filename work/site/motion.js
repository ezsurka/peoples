// Move cached pixels throughout a gesture. A fixed input surface receives
// events even when the map and its label layer have moved or shrunk.
let motion=null,motionFrame=0,motionTimer=0;
let contextTimer=0,contextView=null;
const contextCanvas=document.createElement('canvas'),contextScreen=document.createElement('canvas');
contextScreen.setAttribute('aria-hidden','true');
contextScreen.style.cssText='display:none;pointer-events:none';
$('ground').before(contextScreen);
const viewNow=()=>({x:cx,y:cy,z});
const previewScale=()=>Math.min(1,830/Math.max(W,H));
const motionTransform=(view,start,mx=0,my=0)=>{
  const k=view.z/start.z;
  const x=(start.x-view.x)*view.z+(1-k)*W/2-k*mx;
  const y=(start.y-view.y)*view.z+(1-k)*H/2-k*my;
  return 'translate3d('+x+'px,'+y+'px,0) scale('+k+')'
};
function containsView(start,frame,mx=0,my=0){
  const k=start.z/frame.z;
  return (k-1)*W/2+Math.abs(frame.x-start.x)*start.z<=mx+.1&&
         (k-1)*H/2+Math.abs(frame.y-start.y)*start.z<=my+.1
}
// A wider, lower-resolution layer supplies the surroundings if zooming out
// or moving beyond the margin. It never supplies selections or exported data.
function makeContext(base,backdropOnly=false){
  const view={x:base.x,y:base.y,z:Math.max(base.z/8,Math.min(W/100,H/90))};
  const ratio=previewScale();
  const w=Math.ceil(W*ratio),h=Math.ceil(H*ratio);
  const old=[cx,cy,z,dpr,mapArea];
  try{
    cx=view.x;cy=view.y;z=view.z;dpr=ratio;
    if(contextCanvas.width!==w*3)contextCanvas.width=w*3;
    if(contextCanvas.height!==h*3)contextCanvas.height=h*3;
    const c=contextCanvas.getContext('2d',{alpha:false,willReadFrequently:true});
    c.resetTransform();
    mapArea=viewport(w/ratio,h/ratio);
    c.fillStyle=seaInk;c.fillRect(0,0,3*w,3*h);
    c.setTransform(z*ratio,0,0,z*ratio,w+ratio*(W/2-cx*z),h+ratio*(H/2-cy*z));
    const coast=coastPaths(intersects,displayTolerance(z,c));
    drawBasemap(c,coast);
    if(!backdropOnly)drawSurvey(c,coast.mask,previewBorders,c=>{
      if(mapStyle!=='area'){
        const marks=markerLayout(w/ratio,h/ratio);
        c.setTransform(ratio,0,0,ratio,w,h);
        for(let i=marks.length-1;i>=0;i--)drawMarker(c,marks[i]);
        return
      }
      if(joinedTiles())return drawSections(c,null,true);
      c.lineWidth=.55/z;
      for(const a of areaPaintOrder){
        for(const f of a.outline.paths)if(intersects(f)&&(f.packet==null||packetData.has(f.packet))){
          c.fillStyle=key?color(key,a.r[1]):mixColor(a.r);
          c.globalAlpha=key?groupOpacity(a):1;
          c.fill(f.p,'evenodd');
          if(!key){c.strokeStyle=c.fillStyle;c.stroke(f.p)}
        }
      }
    });
    contextView={...view,mx:w/ratio,my:h/ratio,ratio,backdropOnly,records:mapped,year,key,mode,mapStyle,joined:joinedTiles(),sectionFocus}
  }finally{[cx,cy,z,dpr,mapArea]=old}
}
function validContext(frame){
  const v=contextView;
  return v&&v.records===mapped&&v.year===year&&v.key===key&&v.mode===mode&&v.mapStyle===mapStyle&&
     v.joined===joinedTiles()&&v.sectionFocus===sectionFocus&&containsView(v,frame,v.mx,v.my)&&frame.z/v.z<=24
}
function scheduleContext(){
  clearTimeout(contextTimer);
  if(!validContext({...viewNow(),z:z/3})||contextView.backdropOnly){
    contextTimer=setTimeout(()=>{
      if(!dirty&&!motion&&!sliding&&!playTimer)makeContext(viewNow())
    },680)
  }
}
function showContext(frame){
  // A gesture can start before the overview timer has fired. Show land
  // behind the current detail instead of repainting every tile mid-drag.
  if(!validContext(frame))makeContext(frame,true);
  const v=contextView;
  showCrop(contextCanvas,frame,v,v.ratio,v.mx,v.my)
}
// Only composite the visible crop. Scaling a three-screen overview up
// to 24x can otherwise create an enormous transformed browser layer.
function showCrop(source,frame,v,ratio,mx=0,my=0){
  const k=v.z/frame.z,scale=previewScale();
  const x=(mx+W*(1-k)/2+(frame.x-v.x)*v.z)*ratio;
  const y=(my+H*(1-k)/2+(frame.y-v.y)*v.z)*ratio;
  const w=Math.ceil(W*scale),h=Math.ceil(H*scale);
  if(contextScreen.width!==w)contextScreen.width=w;
  if(contextScreen.height!==h)contextScreen.height=h;
  const c=contextScreen.getContext('2d',{alpha:false});
  c.drawImage(source,x,y,W*k*ratio,H*k*ratio,0,0,w,h);
  contextScreen.style.display='block'
}
function endMotion(){
  if(!motion)return;
  cancelAnimationFrame(motionFrame);motionFrame=0;
  clearTimeout(motionTimer);motion=null;
  for(const canvas of [bg.canvas,fg.canvas]){
    canvas.style.transform='';canvas.style.visibility='';canvas.style.opacity=''
  }
  contextScreen.style.display='none';panCanvas.style.display='none'
}
function settleMotion(){
  // One render for the settled zoom and its pan margin at native density.
  if(motion)requestMap(true)
}
function showMotion(t){
  motionFrame=0;
  if(!motion||dirty)return;
  const {start,frame,v}=motion;
  const dt=clamp(t-motion.last,8,66);
  motion.last=t;
  const alpha=motion.direct?1:1-Math.exp(-dt/38);
  // Interpolate the affine map itself, keeping the cursor's map position
  // invariant while the target scale changes between consecutive events.
  const next=frame.z+(z-frame.z)*alpha;
  frame.x=(frame.x*frame.z*(1-alpha)+cx*z*alpha)/next;
  frame.y=(frame.y*frame.z*(1-alpha)+cy*z*alpha)/next;
  frame.z=next;
  const enough=v?containsView(v,frame,v.px/v.ratio,v.py/v.ratio):containsView(start,frame);
  if(!enough)showContext(frame);
  else contextScreen.style.display='none';
  const ratio=frame.z/start.z;
  bg.canvas.style.visibility=v||ratio>=4?'hidden':'';
  if(ratio>=4){
    panCanvas.style.display='none';
    if(v)showCrop(panCanvas,frame,v,v.ratio,v.px/v.ratio,v.py/v.ratio);
    else showCrop(bg.canvas,frame,start,dpr)
  }else if(v){
    panCanvas.style.display='block';
    panCanvas.style.transform=motionTransform(frame,v,v.px/v.ratio,v.py/v.ratio)
  }else bg.canvas.style.transform=motionTransform(frame,start);
  fg.canvas.style.transform=ratio>=4?'':motionTransform(frame,start);
  fg.canvas.style.opacity=Math.max(0,Math.min(1,2.4-1.4*Math.abs(Math.log2(ratio))));
  if(Math.abs(z-frame.z)/z*Math.max(W,H)>.2)motionFrame=requestAnimationFrame(showMotion)
}
function beginMotion(direct=false){
  stopTimeMotion();
  if(!motion){
    const start=viewNow();
    motion={start,frame:{...start},last:performance.now(),v:panLayer};
    clearTimeout(panTimer);clearTimeout(detailTimer);clearTimeout(legendTimer);clearTimeout(contextTimer);
    $('hint').hidden=true
  }
  motion.direct=direct;
  clearTimeout(motionTimer);
  if(!motionFrame)motionFrame=requestAnimationFrame(showMotion);
  if(!direct)motionTimer=setTimeout(settleMotion,165)
}
