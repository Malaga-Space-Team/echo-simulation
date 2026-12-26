// ESCARGO in mm. Both the flight icon and the 3D inspector use these boxes.
let workshop=false;
function carrierBoxes(box,simple,wide){
 const steel=['#6984a2','#9cb5cb','#e2f0fa'],navy=['#162b41','#254362','#426387'],
 amber=['#884414','#d7842c','#ffd073'],black=['#0a1421','#172537','#394f62'],
 pcb=['#075d59','#158d79','#53d9be'],grey=['#566781','#92a9be','#cbdeea'];
 const W=wide?250:220,D=wide?250:180;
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
  // Illustrative 6 mm tray on the lower cross rails.
  box(0,0,-252,W,D,6,steel);
  if(simple)box(0,0,-199,110,110,100,pcb);
}
function payload(c,x,y,s,yaw,roll,pitch){
 const scale=s*.047,heading=yaw+24,tilt=26+pitch;
 const a=heading*rad,b=tilt*rad,r=roll*rad;
 const ca=Math.cos(a),sa=Math.sin(a),cb=Math.cos(b),sb=Math.sin(b),cr=Math.cos(r),sr=Math.sin(r)
 const faces=[];
 const project=(u,v,z)=>{
  [v,z]=[v*cr-z*sr,v*sr+z*cr];
  let d=v*ca+u*sa;
  return [x+scale*(u*ca-v*sa),y+scale*(d*sb-z*cb),d*cb+z*sb]
 };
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
 carrierBoxes(box,true,workshop);
 faces.sort((u,v)=>u[0]-v[0]);
 for(const f of faces)path(c,f[1],null,.6,f[2]);
}
