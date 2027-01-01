// A fixed-scale printable plate. It deliberately omits settlements outside Varga's 16 volumes.
function transylvaniaSheet(){
  const paper=document.createElement('canvas'),pw=2880,ph=2000;
  const ratio=innerWidth<750?1.5:2;
  paper.width=ratio*pw;paper.height=ratio*ph;
  const c=paper.getContext('2d',{alpha:false});
  c.scale(ratio,ratio);
  const ink='#143c40',sub='#48615f',rust='#a14126',cream='#fffcf4',rule='#bbc2b8';
  const serif='"Source Serif",serif',sans='"Source Sans",sans-serif';
  const text=(x,y,n,sz=20,clr=ink,weight=500,font=sans,align='left',maxW=pw)=>{
    c.font=`${weight} ${sz}px ${font}`;c.fillStyle=clr;c.textAlign=align;c.textBaseline='alphabetic';
    c.fillText(typeof n==='string'?uiText(n):n,x,y,maxW)
  };
  const rect=(x,y,w,h,fill)=>{c.fillStyle=fill;c.fillRect(x,y,w,h)};
  const circle=(x,y,r,fill,line)=>{
    c.beginPath();c.arc(x,y,r,0,Math.PI*2);
    if(fill){c.fillStyle=fill;c.fill()}
    if(line){c.lineWidth=1.1;c.strokeStyle=line;c.stroke()}
  };
  const left=357,top=185,mw=pw-left*2,mh=1550;
  const zoomLevel=mh/(merc(44.39)-merc(48.34));
  const midX=23.34,midY=(merc(44.39)+merc(48.34))/2;
  const X=x=>left+mw/2+(x-midX)*zoomLevel,Y=y=>top+mh/2+(y-midY)*zoomLevel;
  const records=[];
  const measureRadius=n=>populationRadius(n,.135);
  for(let p of byYear[1992]){
    let r=p[5].find(r=>r[0]===1992&&r[1]==='N'&&r[2].startsWith('v'));
    if(r)records.push({p,r,x:X(p.x),y:Y(p.y),radius:measureRadius(r[3])})
  }
  records.sort((a,b)=>b.r[3]-a.r[3]);
  const groups=['ro','hu','de','rm','ua','sr','hr','sk','bg','cz','jw','ot'];
  rect(0,0,pw,ph,cream);rect(0,0,pw,10,ink);
  text(43,56,'P E O P L E S   O F   E U R O P E      /      C E N S U S   A T L A S',18,sub,650);
  text(40,138,'Transylvania in 1992',72,ink,610,serif);
  text(840,94,`Ethnicity or nationality in ${fmt(records.length)} mapped settlements`,34,ink,520,serif);
  text(840,137,'Historical Transylvania, Maramureș, Crișana and the Romanian Banat',25,sub,450);
  text(pw-40,94,'City histories',32,ink,565,serif,'right');
  text(pw-40,137,'1850–2021   /   Available census years',24,sub,500,sans,'right');
  rect(42,163,pw-84,2,ink);
  c.save();
  c.beginPath();c.rect(left,top,mw,mh);c.clip();
  rect(left,top,mw,mh,'#f2efe1');
  c.save();c.translate(X(0),Y(0));c.scale(zoomLevel,zoomLevel);
  const near=a=>X(a.c)>left&&X(a.a)<pw-left&&Y(a.d)>top&&Y(a.b)<top+mh;
  function stroke(a,clr,w,dash=[]){
    c.strokeStyle=clr;c.lineWidth=w/zoomLevel;c.setLineDash(dash.map(d=>d/zoomLevel));c.stroke(a.p)
  }
  for(let a of adminPaths)if(near(a))stroke(a,'#76654994',1.1,[4,3]);
  for(let a of hydroPaths)if(near(a)){
    if(a.lake){c.fillStyle='#9acddd';c.fill(a.p)}
    stroke(a,'#6eb6ce',a.lake?.95:Math.max(.8,2.4-.17*a.rank))
  }
  const rail=$('railways').checked;
  if(rail)drawRailways(c,near,zoomLevel,1992);
  const plateBorders=document.createElement('canvas');
  makeBorders(plateBorders,c,near,zoomLevel,'both',1992,1.6);
  c.restore();
  for(const a of records)drawDisk(c,a.r,a.x,a.y,a.radius,'',true);
  overlayBorders(c,plateBorders);plateBorders.width=0;
  const boxes=[];
  const block=(x,y,w,h)=>x-w/2<left+6||x+w/2>pw-left-6||y-h/2<top+6||y+h/2>top+mh-6||
    boxes.some(([a,b,r,s])=>Math.abs(x-a)<(r+w)/2+12&&Math.abs(y-b)<(h+s)/2+8);
  c.lineJoin='round';
  for(let a of records){
    if(a.r[3]<6000)break;
    const big=a.r[3]>=80000,font=big?28:a.r[3]>23000?22:17;
    const label=placeLabel(a.p),n=label.text,alias=big?(n===a.p[0]?a.p[1]:a.p[0]):'';
    const primaryFont=labelFont(label,`690 ${font}px ${sans}`),aliasFont=`550 20px ${sans}`;
    c.font=primaryFont;
    let w=c.measureText(n).width;
    if(alias){c.font=aliasFont;w=Math.max(w,c.measureText(alias).width)}
    let h=alias?font*1.86:font;
    for(let dir of [1,-1]){
      let x=a.x,y=a.y+dir*(a.radius+h/2+5);
      if(block(x,y,w,h))continue;
      if(records.slice(0,55).some(b=>b!==a&&b.radius>a.radius&&Math.abs(b.x-x)<w/2+b.radius&&Math.abs(b.y-y)<h/2+b.radius))continue;
      const name=(str,b,face)=>{
        c.font=face;c.lineWidth=big?6:4.7;c.textAlign='center';c.textBaseline='middle';
        c.strokeStyle='#fffdf1f5';c.strokeText(str,x,b);c.fillStyle='#193736';c.fillText(str,x,b)
      };
      name(n,y-(alias?10:0),primaryFont);if(alias)name(alias,y+15,aliasFont);
      boxes.push([x,y,w,h]);break
    }
  }
  // Scale at the middle parallel, with the printed projection recorded in the source line.
  const length=50*zoomLevel/(111.31949*Math.cos(latAt(midY)*Math.PI/180));
  rect(left+26,top+mh-76,length+38,54,'#fffcf4e3');
  rect(left+45,top+mh-37,length,3,ink);
  for(let k of [0,.5,1])rect(left+45+k*length,top+mh-46,2,11,ink);
  text(left+45+length/2,top+mh-50,'50 km',19,ink,620,sans,'center');
  c.restore();c.lineWidth=1.2;c.strokeStyle='#a5afa4';c.strokeRect(left,top,mw,mh);
  function city(id,x,y){
    const p=byID.get(id),series=p[5].filter((r,j,v)=>!j||v[j-1][0]!==r[0]),max=Math.max(...series.map(r=>r[3]));
    const order=placeOrder(p).filter(k=>groups.includes(k)&&k!=='ot').concat('ot');
    const barArea=267,step=barArea/series.length,base=y+247;
    text(x,y+35,formatPlace(p),30,ink,620,serif,'left',277);
    if(p[1])text(x,y+64,formatPlace(p)===p[0]?p[1]:p[0],21,sub,470);
    const total=series.find(r=>r[0]===1992)[3];
    text(x,y+100,'1992',20,rust,680);
    text(x+barArea,y+100,fmt(total)+' people',21,ink,600,sans,'right');
    for(let f of [0,.5,1])rect(x,base-f*124,barArea,1,rule);
    series.forEach(([t,m,s,n,v],i)=>{
      let xx=x+i*step,ty=base,bw=step-3;
      const values=new Map();
      for(const [k,num] of pairs(v)){
        const key=groups.includes(k)?k:'ot';
        values.set(key,(values.get(key)||0)+num)
      }
      for(let [k,num] of stackParts(order,values)){
        let h=124*num/max;ty-=h;
        rect(xx,ty,bw,h+.1,color(k))
      }
      if(t===1992){c.lineWidth=2;c.strokeStyle=ink;c.strokeRect(xx-1,ty-1,bw+2,base-ty+2)}
      if(m==='L')rect(xx,base+5,bw,4,ink)
    });
    text(x,base+34,series[0][0],18,sub);
    const middle=Math.floor(series.length/2);
    text(x+step*(middle+.5)-1,base+34,series[middle][0],18,sub,500,sans,'center');
    text(x+barArea,base+34,series.at(-1)[0],18,sub,500,sans,'right');
    rect(x,y+302,barArea,1,rule)
  }
  const west=['M4100001','M3700001','M4400001','M4700001','M4611021'];
  const east=['M4112000','M5700001','M5800001','M6007000','M5104000'];
  for(let i=0;i<5;i++){city(west[i],42,top+312*i);city(east[i],pw-310,top+312*i)}
  let x=43;
  for(let k of groups){
    let n=groupLabel(k);circle(x+10,1789,10,color(k),'#635f554a');
    text(x+32,1797,n,24,ink,560);
    x+=c.measureText(n).width+67
  }
  // Symbol areas use the same coefficient for all settlements on this plate.
  let right=pw-49;
  for(let n of [100000,10000,1000]){
    const radius=measureRadius(n);
    text(right,1798,fmt(n),21,sub,550,sans,'right');
    const tw=c.measureText(fmt(n)).width;
    circle(right-tw-radius-10,1789,radius,null,sub);
    right-=tw+radius*2+42
  }
  text(right+3,1798,'People',22,ink,620,sans,'right');
  rect(42,1846,pw-84,1,rule);
  text(43,1885,'Circle area is proportional to population. Solid lines show modern borders. Oak dashes show 1992 differences. Each city chart has its own scale. Underlines mark language and frames mark 1992.',24,ink,490,sans,'left',pw-90);
  text(43,1923,'Census questions and boundaries change. Some localities could not be matched. The atlas lists the source and page for each observation. Small categories in the city charts are grouped under Other.',22,sub,465,sans,'left',pw-90);
  text(43,rail?1955:1967,'Á. E. Varga · GISta Hungarorum (OTKA K 111766) · Population Statistics · CShapes 2.0 (1992) · U.S. Dept. of State LSIB & World Polygons 11.4 · GeoNames · Natural Earth   /   Mercator   /   Noncommercial use with attribution',21,sub,510,sans,'left',pw-90);
  if(rail)text(43,1983,'Railways ≤ 1992 · Partial coverage after 1921.   /   '+railCredit+' · '+surveyRailCredit(1992),21,sub,510,sans,'left',pw-90);
  return paper
}
function exportSheet(){
  transylvaniaSheet().toBlob(blob=>download(blob,'Transylvania-1992.png'))
}

