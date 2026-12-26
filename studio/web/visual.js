const $=id=>document.getElementById(id),tau=2*Math.PI,rad=tau/360,
 mint='#55efd4',gold='#ffbc63',blue='#78b3ff',violet='#ca98ff',muted='#a3bdd9',
 colors=[blue,violet,'#ff859a','#f7cf71'],clamp=(v,l,h)=>Math.max(l,Math.min(v,h));
function surface(el){
 const w=el.clientWidth,h=el.clientHeight,d=Math.min(devicePixelRatio,2);
 if(el.width!==Math.round(w*d)||el.height!==Math.round(h*d)){el.width=Math.round(w*d);el.height=Math.round(h*d)}
 const c=el.getContext('2d');c.setTransform(d,0,0,d,0,0);c.clearRect(0,0,w,h);return [c,w,h]
}
function path(c,ps,color,width=1,fill=''){
 if(!ps.length)return;c.beginPath();c.moveTo(...ps[0]);for(let i=1;i<ps.length;i++)c.lineTo(...ps[i]);
 if(fill){c.closePath();c.fillStyle=fill;c.fill()}if(color){c.lineWidth=width;c.strokeStyle=color;c.stroke()}
}
function dot(c,x,y,r,color){c.beginPath();c.arc(x,y,r,0,tau);c.fillStyle=color;c.fill()}
function text(c,s,x,y,color=muted,size=11,align='left'){
 c.font='600 '+size+'px "Segoe UI"';c.textAlign=align;c.fillStyle=color;c.fillText(s,x,y)
}
function haze(c,x,y,r,color){
 const g=c.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,'#0c203000');dot(c,x,y,r,g)
}
function pin(c,x,y,color,s){
 haze(c,x,y,23,color+'66');dot(c,x,y,6,'#08101d');dot(c,x,y,4,color);
 c.strokeStyle=color;c.lineWidth=1;c.beginPath();c.arc(x,y,9,0,tau);c.stroke();
 if(s)text(c,s,x+12,y+5,color)
}
function spark(el,values,t,color,big=false){
 const [c,w,h]=surface(el);if(!w||!h)return;
 let low=Infinity,hi=-Infinity;for(let v of values)if(v!=null){low=Math.min(low,v);hi=Math.max(hi,v)}
 if(!isFinite(low)){text(c,'No samples',8,h/2);return}
 const xy=(i,v)=>[i*(w-(big?54:6))/Math.max(1,values.length-1)+(big?51:3),h-6-(v-low)/(hi-low||1)*(h-12)];
 const grad=c.createLinearGradient(0,0,0,h);grad.addColorStop(0,color+'40');grad.addColorStop(1,color+'00');
 for(let i=1;i<4;i++)path(c,[[0,h*i/4],[w,h*i/4]],'#20344d');
 let seg=[];function paint(){if(!seg.length)return;
 path(c,[...seg,[seg.at(-1)[0],h],[seg[0][0],h]],null,0,grad);path(c,seg,color,1.7);
 if(seg.length===1)dot(c,...seg[0],2,color);seg=[]}
 values.forEach((v,i)=>{if(v==null)paint();else seg.push(xy(i,v))});paint();
 const x=xy(t,low)[0];path(c,[[x,0],[x,h]],'#d9f9ff88');
 const k=Math.floor(t);if(values[k]!=null)dot(c,...xy(k,values[k]),3,'white');
 if(big){text(c,hi.toFixed(1),5,12);text(c,low.toFixed(1),5,h-3)}
}
function attitude(pose){
 const [c,w,h]=surface($('attitude'));if(!w)return;
 if(data.config.csv){text(c,'Attitude unavailable',w/2,h/2,muted,12,'center');return}
 const r=Math.min(w*.41,h*.43);c.save();c.translate(w/2,h/2);
 for(let i=0;i<60;i++){let a=tau*i/60;path(c,[[r*Math.cos(a),r*Math.sin(a)],[(r-(i%5?3:7))*Math.cos(a),(r-(i%5?3:7))*Math.sin(a)]],i%5?'#304968':'#7497ba')}
 let a=pose[4]*rad-Math.PI/2;dot(c,r*Math.cos(a),r*Math.sin(a),3,mint);
 payload(c,0,0,r/59,...pose.slice(4,7));c.restore()
}
function balloon(c,x,y,s,pose){
 c.save();c.translate(x,y);c.scale(s,s);
 const Y=-117;
 const p=data.config.parameters;
 if((data.config.track==='BX profile' && pose[0]>=data.config.descent)||(['Analytic','Dogleg'].includes(data.config.track)&&pose[0]>=1000*p.height/p.up+60*p.dwell)){
  for(let i=-3;i<=3;i++)path(c,[[i*17,-85],[0,-23],[Math.sign(i)*7,-5]],'#b6d6ee',.8);
  for(let i=-3;i<3;i++){
   let x=i*17,X=x+17,y=v=>-85-49*Math.sqrt(Math.max(0,1-(v/51)**2));
   c.beginPath();c.moveTo(x,-85);c.lineTo(x,y(x));c.quadraticCurveTo(x+8,y(x+8)-4,X,y(X));c.lineTo(X,-85);c.quadraticCurveTo(x+8,-93,x,-85);c.fillStyle=i%2?'#ff8b45':'#e6f4ff';c.fill()
  }
  payload(c,0,0,.32,...pose.slice(4,7));c.restore();return
 }
 haze(c,0,Y,90,'#719fff50');
 for(let a of [-1,1]){
  path(c,[[a*27,Y+30],[0,-46],[a*8,-5]],'#bacfe3',.9);
  path(c,[[a*9,-3],[0,-35]],'#94d4ec',.8)
 }
 const grad=c.createLinearGradient(-46,Y-20,46,Y+18);
 ['#81aad7','#f4faff','#fffbee','#b2c7df','#4b739e','#94c6ef'].forEach((col,i)=>grad.addColorStop([0,.17,.35,.66,.92,1][i],col));
 c.beginPath();c.moveTo(0,Y-43);c.bezierCurveTo(64,Y-43,62,Y+20,0,Y+63);c.bezierCurveTo(-62,Y+20,-64,Y-43,0,Y-43);
 c.fillStyle=grad;c.fill();c.strokeStyle='#c9e6ff';c.stroke();
 for(let i=-6;i<=6;i++){
  c.beginPath();c.moveTo(0,Y-43);c.bezierCurveTo(i*10,Y-39,i*10,Y+20,0,Y+63);
  c.strokeStyle=i%2?'#ffffff66':'#29487445';c.lineWidth=1;c.stroke()
 }
 path(c,[[0,Y+63],[0,-35]],'#d5e7f2',1.8);
 payload(c,0,0,.32,...pose.slice(4,7));c.restore()
}
let cache=document.createElement('canvas'),cached='',land=[],track=[],reference,project,center,scale;
function scenery(w,h,flat){
 const p=data.config.parameters,F=data.frames;
 const d=Math.min(devicePixelRatio,2);cache.width=w*d;cache.height=h*d;
 const c=cache.getContext('2d');c.scale(d,d);
 let left=Infinity,right=-Infinity,south=Infinity,north=-Infinity,top=0;
 for(let f of F){left=Math.min(left,f[1]);right=Math.max(right,f[1]);north=Math.max(north,f[2]);south=Math.min(south,f[2]);top=Math.max(top,f[3])}
 center=[(left+right)/2,(south+north)/2];
 const a=flat?0:az*rad,b=flat?Math.PI/2:el*rad;
 scale=zoom*(flat?Math.min(w/630,h/420):Math.min(w*.78/Math.max(95,right-left+(north-south)*.3),h*.6/Math.max(80,(north-south)*.6+top*1.7)));
 const cy=flat?h*.51:h*.67;
 project=(x,y,z=0)=>{x-=center[0];y-=center[1];return [w/2+scale*(x*Math.cos(a)-y*Math.sin(a)),cy-scale*((x*Math.sin(a)+y*Math.cos(a))*Math.sin(b)+z*Math.cos(b))]};
 const bg=c.createLinearGradient(0,0,0,h);
 bg.addColorStop(0,'#060c1c');bg.addColorStop(.46,'#102847');bg.addColorStop(1,'#081120');c.fillStyle=bg;c.fillRect(0,0,w,h);
 if(flat){
  for(const poly of land)path(c,poly.map(q=>project(...q)),'#367285',1.2,'#183b47');
  for(let i=58;i<80;i++){const y=project(0,(i-68)*111.5)[1];path(c,[[0,y],[w,y]],'#72b2cf35');text(c,i+'°N',12,y-6)}
  for(let i=-4;i<55;i+=2){let x=project((i-21)*111.5*Math.cos(68*rad),0)[0];path(c,[[x,0],[x,h]],'#72b2cf35');text(c,i+'°E',x+3,h-46)}
 }else{
  for(let i=0;i<250;i++)dot(c,(Math.sin(i*37)+1)*w/2,(i*.618%1)*h*.52,i%10?.6:1,'#c7e4ff80');
  haze(c,w*.43,h*.5,w*.55,'#135a8860');
  const shade=c.createLinearGradient(0,h*.4,0,h);shade.addColorStop(0,'#08152700');shade.addColorStop(1,'#07101f');c.fillStyle=shade;c.fillRect(0,0,w,h);
  c.save();c.globalAlpha=.58;
  for(let i=-600;i<=600;i+=15){
   const col=i%75?'#224462':'#366386';
   for(let swap=0;swap<2;swap++){
    let q=[-700,700].map(j=>project(center[0]+(swap?i:j),center[1]+(swap?j:i)));
    path(c,q,col,.8)
   }
  }c.restore();
  const sky=c.createLinearGradient(0,0,0,h);sky.addColorStop(0,'#0000');sky.addColorStop(.31,'#0000');sky.addColorStop(.65,'#000');sky.addColorStop(1,'#000');
  // Redraw the sky above the local grid using a faded mask.
  c.globalCompositeOperation='destination-in';c.fillStyle=sky;c.fillRect(0,0,w,h);c.globalCompositeOperation='destination-over';
  c.fillStyle=bg;c.fillRect(0,0,w,h);c.globalCompositeOperation='source-over';
  for(let i=0;i<185;i++)dot(c,(i*.754877%1)*w,(i*.618%1)*h*.43,i%9?.6:1,'#c7e4ff85');
  haze(c,w*.43,h*.34,w*.43,'#14619b45');
  const foot=F.map(f=>project(f[1],f[2]));path(c,foot,'#5686a6',1.3);
  for(let i=0;i<F.length;i+=Math.max(1,Math.floor(F.length/22)))path(c,[foot[i],project(...F[i].slice(1,4))],'#608eb85c')
 }
 track=F.map(f=>project(...f.slice(1,4)));
 c.setLineDash([5,6]);path(c,track,'#bbd7f0a0',2);c.setLineDash([]);
 for(let k of [0,F.length-1]){dot(c,...track[k],3,'#cae5ff');text(c,(data.config.csv||data.config.track==='Waypoints')?(k?'END':'START'):(k?'LANDING':'LAUNCH'),track[k][0],track[k][1]+20,muted,10,'center')}
 reference=project(p.east,p.north)
}
function render(pose,idx,now){
 const [c,w,h]=surface($('scene'));if(!w||!h)return;
 const flat=view===1,f=data.frames[idx];
 if(view===3){hardware(c,w,h);return}
 if(view===2){
  let size=(h-108)/3;
  series.forEach((values,j)=>{
   const y=70+j*size;text(c,['Altitude  /  km','RSSI  /  dB','Roll  /  °'][j],20,y+6);
   let chart=charts[j];chart.style.width=(w-48)+'px';chart.style.height=Math.round(size-22)+'px';
   spark(chart,values,pos,[mint,blue,gold][j],true);c.drawImage(chart,24,y+12,w-48,size-22)
  });return
 }
 let key=[w,h,view,zoom,az,el,devicePixelRatio].join('/');
 if(cached!==key){scenery(w,h,flat);cached=key}
 c.drawImage(cache,0,0,w,h);
 let xy=project(...pose.slice(1,4));
 let ps=track.slice(0,idx+1);ps.push(xy);c.lineJoin='round';c.shadowColor=mint;c.shadowBlur=10;path(c,ps,mint,2.4);c.shadowBlur=0;
 if(!data.config.csv){c.setLineDash([4,5]);path(c,[reference,xy],f[7]==='received'?gold:'#6b829866',1.4);c.setLineDash([]);
 pin(c,...reference,gold,'TX')};
 if(f[7]==='received'){
  const t=(now/1700)%1;if(!data.config.csv)dot(c,...reference.map((v,k)=>v+(xy[k]-v)*t),2.6,'#fff2c0');
  if(document.body.classList.contains('algorithmView'))(data.bytime[f[8]]||[]).forEach((r,j)=>{if(r[1]==='candidate'){
    let [x,y]=project(r[2],r[3]);pin(c,x,y,colors[j%4]);text(c,r[0],x-12,y-9-13*j,colors[j%4],11,'right')
  }})
 }
 if(flat||data.config.csv)pin(c,...xy,mint,'RX');
 else{
  let ground=project(pose[1],pose[2]);path(c,[xy,ground],'#69f4e3a8');dot(c,...ground,4,mint);
  balloon(c,...xy,clamp(Math.min(h/515,(xy[1]-59)/165),.23,1.18),pose)
 }
}
