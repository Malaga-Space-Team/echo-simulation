// Parametric mechanical illustrations, all lengths in mm. Positive Z upwards.
let workshop=false,hardwareMode=0;
function assembly(c,x,y,scale,heading,tilt,roll,detail=false,simple=false){
 const a=heading*rad,b=tilt*rad,r=roll*rad;
 const ca=Math.cos(a),sa=Math.sin(a),cb=Math.cos(b),sb=Math.sin(b),cr=Math.cos(r),sr=Math.sin(r)
 const faces=[];
 const project=(u,v,z)=>{
  [v,z]=[v*cr-z*sr,v*sr+z*cr];
  let d=v*ca+u*sa;
  return [x+scale*(u*ca-v*sa),y+scale*(d*sb-z*cb),d*cb+z*sb]
 };
 const steel=['#6984a2','#9cb5cb','#e2f0fa'],navy=['#162b41','#254362','#426387'],
 amber=['#884414','#d7842c','#ffd073'],black=['#0a1421','#172537','#394f62'],
 pcb=['#075d59','#158d79','#53d9be'],grey=['#566781','#92a9be','#cbdeea'];
 function box(X,Y,Z,U,V,H,colors,split=1){
  if(split>1){
   for(let i=0;i<split;i++){
    let f=(i+.5)/split-.5;
    if(U>=V&&U>=H)box(X+U*f,Y,Z,U/split+.2,V,H,colors);
    else if(V>=H)box(X,Y+V*f,Z,U,V/split+.2,H,colors);
    else box(X,Y,Z+H*f,U,V,H/split+.2,colors)
   }
   return
  }
  const p=Array.from({length:8},(_,i)=>project(X+(i&1?.5:-.5)*U,Y+(i&2?.5:-.5)*V,Z+(i&4?.5:-.5)*H))
  const axes=[[0,2,6,4],[1,3,7,5],[0,1,5,4],[2,3,7,6],[0,1,3,2],[4,5,7,6]]
  for(let k=0;k<3;k++){
   let ids=axes[k*2+(p[1<<k][2]>p[0][2]?1:0)],points=ids.map(i=>p[i]);
   faces.push([points.reduce((s,v)=>s+v[2],0)/4,points.map(q=>q.slice(0,2)),colors[k]])
  }
 }
 const W=workshop?250:220,D=workshop?250:180;
 if(!detail){
  let L=simple?1:14;
  for(let j of [-1,1]){
   for(let k of [-1,1]){
    box(0,j*322.5,k*277.5,2000,45,45,steel,L);
    box(j*932.5,0,k*277.5,45,600,45,steel,simple?1:5);
    box(j*932.5,k*322.5,22.5,45,45,645,steel,simple?1:6);
    if(!simple){
     box(j*932.5,k*322.5,349,38,38,18,amber);
     box(j*895,k*322.5,-239,35,42,35,grey);
     box(j*895,k*322.5,239,35,42,35,grey);
     box(j*932.5,k*322.5,-312,62,62,26,black);
    }
   }
   box(j*(W/2-20),0,-277.5,45,600,45,grey);
   box(j*480,0,-277.5,45,600,45,grey,simple?1:6);
   box(j*480,0,-307,58,65,14,amber);
   box(j*480,0,-485,17,17,350,grey,simple?1:5);
   box(j*480,0,-658,15,15,14,amber)
  }
  box(0,0,-180,W,D,150,amber);
  box(0,0,-103,W,D,5,steel);
  if(!simple)box(0,0,-185,W+3,D+3,14,navy)
 }else{
  box(0,0,-3,W,D,6,steel);
  for(let i of [-1,1])for(let j of [-1,1]){
   box(i*(W/2-5),j*(D/2-5),74,8,8,148,grey,5);
   box(i*(W/2-5),j*(D/2-5),205,6,6,5,navy)
  }
  box(0,-D/2+15,74,W-24,5,130,pcb);
  box(-38,-D/2+23,87,68,10,52,navy);
  box(43,-D/2+23,92,28,8,76,black);
  box(0,0,200,W,D,5,grey);
  box(-40,16,15,96,79,22,navy);
  box(-40,16,28,96,79,5,bluePanel);
  box(61,14,22,56,85,40,amber);
  for(let i of [-1,1]){
   box(-40+i*28,56,18,9,13,9,amber);
   box(i*28,-D/2+23,43,23,10,12,steel)
  }
 }
 faces.sort((u,v)=>u[0]-v[0]);
 for(let f of faces)path(c,f[1],simple?null:'#0b172b40',.6,f[2])
 if(!detail&&!simple){
  for(let i of [-1,1])for(let j of [-1,1]){
   let p=project(i*932.5,j*322.5,385);
   c.strokeStyle='#bed2df';c.lineWidth=Math.max(1,10*scale);c.beginPath();c.arc(p[0],p[1],31*scale,0,tau);c.stroke()
  }
 }
 return project
}
const bluePanel=['#223653','#465c74','#6993bc'];
function hardware(c,w,h){
 const detail=hardwareMode===1;
 haze(c,w*.48,h*.5,w*.53,'#28466599');
 const mag=zoom*Math.min(w/(detail?450:2490),h/(detail?590:2070))
 const pr=assembly(c,w/2,h*(detail?.62:.5),mag,az,el,0,detail);
 text(c,detail?'ECHO   /   Exploded layout':'ESCARGO   /   Experiment carrier',22,92,mint,15)
 text(c,detail?(workshop?'250 × 250 × 150 mm   ·   Workshop concept':'220 × 180 mm   ·   RD10 limit   /   150 mm height assumed'):'2,000 × 690 mm   ·   645 mm end posts   /   45 mm rails',22,113)
 const labels=detail?[[0,0,200,'Cover'],[-40,16,30,'LibreSDR'],[60,15,42,'DC/DC'],[0,-80,85,'Spine / CM5']]:
 [[0,0,-120,'ECHO'],[-480,0,-646,'VHF pair'],[932,322,315,'45 × 45']]
 labels.forEach(([a,b,z,s],i)=>{
  let [x,y]=pr(a,b,z);let dir=x>w/2?1:-1;
  let xx=clamp(x+dir*56,90,w-90),yy=clamp(y+(i%2?34:-32),135,h-65)
  path(c,[[x,y],[xx,yy]],'#9cc9df');dot(c,x,y,2.4,gold);
  c.fillStyle='#061321ed';c.fillRect(xx+(dir>0?0:-1)*(s.length*7+8),yy-10,s.length*7+8,20);text(c,s,xx+dir*4,yy+4,'#e1efff',11,dir>0?'left':'right')
 })
 text(c,'Illustrative placement · Not a fit check',18,h-46,muted,11)
}
function payload(c,x,y,s,yaw,roll,pitch){
 assembly(c,x,y,s*.047,yaw+24,26+pitch,roll,false,s<.6)
}
