// Adapted from the team's ECHO_3D.html, PC/104 concept Rev B.
// Only geometry is fetched. Keep the renderer independent of Studio's flight canvas.
const payloadView = {
  reset(){},
  refresh(run,index){
    this.run=run;
    this.index=index;
    this.read?.();
  },
  async open(run,index,mounted){
    this.mounted=mounted;
    this.switchView?.();
    this.refresh(run,index);
    if(this.started)return;
    this.started=true;
    try{
      initPayload(await api('pc104.json'));
    }catch(error){
      document.getElementById('boardTitle').textContent='Assembly unavailable';
      document.getElementById('partInfo').textContent=error.message;
      console.error(error);
    }
  }
};

function initPayload({D,glyph}){
const root=document.getElementById('payload');
const $=s=>document.getElementById(s), cvs=$('stack'),ctx=cvs.getContext('webgl2',{antialias:true,alpha:true,preserveDrawingBuffer:true});
const G=D.groups.map(()=>[]),rad=Math.PI/180;
function add(g,c,x,y,z,V,F,a){
 const u=Math.cos(a*rad),l=Math.sin(a*rad),co=D.col[c].match(/../g).map(t=>parseInt(t,16)/255),col=[...co,D.metallic[c]||0];
 const verts=V.map(([i,j,k])=>[x+u*i-l*j,y+l*i+u*j,z+k]);
 const t=G[g];for(const f of F)for(const h of f){const v=verts[h];t.push(v[0],v[1],v[2],...col)}
}
for(const [g,c,i,x,y,z] of D.inst)add(g,c,x,y,z,...D.lib[i],0);
for(const label of glyph)add(...label)
// Append both tray variants to the same depth buffer as the PC/104 meshes.
const carrier=G.length;
for(const wide of [false,true]){
  const mesh=[];
  carrierBoxes((x,y,z,w,d,h,colors)=>{
    const rgb=colors[1].slice(1).match(/../g).map(hex=>parseInt(hex,16)/255);
    const corners=Array.from({length:8},(_,i)=>[
      x+(i&1?w:-w)/2,y+(i&2?d:-d)/2,z+(i&4?h:-h)/2
    ]);
    for(const [a,b,c,d] of [[0,4,6,2],[1,3,7,5],[0,1,5,4],[2,6,7,3],[0,2,3,1],[4,5,7,6]])
      for(const i of [a,b,c,a,c,d])mesh.push(...corners[i],...rgb,.6);
  },false,wide);
  G.push(mesh);
}
for(let i=0;i<G.length;i++)G[i]=new Float32Array(G[i]);
let p,uni={},buffers=[],cpu;
if(ctx){
 let gl=ctx;
 p=gl.createProgram();
 function shader(k,code){let sh=gl.createShader(k);gl.shaderSource(sh,code);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));gl.attachShader(p,sh)}
 shader(gl.VERTEX_SHADER,`#version 300 es
 layout(location=0) in vec3 pos;
 layout(location=1) in vec4 color;
 uniform mat3 rotation;
 uniform vec2 scale;
 uniform vec2 shift;
 uniform float center;
 uniform float offset;
 out vec4 paint;
 out vec3 point;
 void main(){
  vec3 v=rotation*(pos+vec3(0.,0.,offset-center));
  gl_Position=vec4(v.xy*scale+shift,-v.z/1600.,1.);
  paint=color;point=v;
 }`);
 shader(gl.FRAGMENT_SHADER,`#version 300 es
 precision highp float;
 in vec4 paint;
 in vec3 point;
 uniform float dim;
 out vec4 outColor;
 void main(){
  vec3 N=normalize(cross(dFdx(point),dFdy(point)));
  vec3 L=normalize(vec3(-.64,.72,.72));
  vec3 R=normalize(vec3(.8,.3,.2));
  float m=paint.a;
  float lit=.60+.46*max(dot(N,L),0.)+.29*max(dot(N,R),0.)+.075*N.y;
  vec3 ref=reflect(vec3(0,0,-1),N);
  float bands=pow(max(0.,1.-abs(ref.y-.5)),6.)+0.6*pow(max(0.,1.-abs(ref.x+.48)),9.);
  float spec=pow(max(dot(ref,L),0.),22.);
  vec3 rgb=paint.rgb*(lit+(.34*bands-.08)*m)+vec3(.8,.9,1.)*((.10+.3*m)*spec+.12*bands*m+.036*pow(1.-N.z,4.));
  outColor=vec4(rgb*dim,1.);
 }`);
 gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));gl.useProgram(p);
 for(const n of ['rotation','scale','shift','center','offset','dim'])uni[n]=gl.getUniformLocation(p,n);
 for(const a of G){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,a,gl.STATIC_DRAW);buffers.push(b)}
 gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.clearColor(0,0,0,0)
}else{cpu=cvs.getContext('2d')}
let part=-1,housing=0,gap=0,az=30,el=33,zoom=1,spin=false;
const titles=['Power distribution','CM5 carrier','Navigation sensors','SDR receiver'];
const descriptions=['The spine board and STM32 dissipate 0.50 W. Converter losses add 2.41 W in flight.','The CM5 sits above the carrier. An illustrative M.2 2242 SSD occupies the front edge.','The GNSS receiver sits on the left. The IMU and magnetometer occupy separate areas on the right.','Custom B200-type receive board with an FPGA, RF section and two antenna inputs. No transmitter is shown.'];
const powers=['1.71 W','4.50 W','0.65 W','1.20 W'];
function mark(b,on){b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on))}
const labels=['Power','CM5','Sensors','SDR'];
const flight=[2.91,8.50,0.65,4.00];
for(const i of [-1,3,2,1,0]){
  const button=node('button',$('boardPicker'),i<0?'All':labels[i]);
  button.dataset.i=i;
}

// Map existing mission modules to board indices. Values follow the replay cursor.
const channels={0:['Power'],1:['Storage & E-link'],2:[],3:[]};
let mounted=false,focus=false,pose=null;
const live=new Map();
payloadView.read=()=>{
  live.clear();
  const {run,index}=payloadView;
  const panel=$('readings');
  panel.replaceChildren();
  if(!run){$('sampleLabel').textContent='Waiting for replay';return}
  const f=run.frames[index],csv=!!run.config.csv;
  $('follow').disabled=csv;
  if(csv)$('follow').checked=false;
  $('sampleLabel').textContent=(csv?'CSV + MODEL':'SIM')+' · SAMPLE '+clock(f[0]);
  function row(name,value){
    const line=node('div',panel);
    node('span',line,name);
    live.set(name,node('b',line,value));
  }
  if(part===-1||part===3){
    row('RF',f[7]);
    row('Received',f[8]);
    row('Power',f[7]==='received'?run.rows[f[8]-1][5].toFixed(2)+' dB':'—');
  }
  if(part===-1||part===2||mounted)row('Altitude',f[3].toFixed(3)+' km');
  if(part===2){
    row('East / North',f[1].toFixed(2)+' / '+f[2].toFixed(2)+' km');
    for(const [j,key] of ['Yaw','Roll','Pitch'].entries())
      row(key,csv?'Unavailable':f[j+4].toFixed(1)+'°');
  }
  if(part<=0){
    row('System budget',run.config.parameters.watts+' W');
    if(part<0)row('Energy · Wh',run.systems.Power['Energy budget · Wh'][index].toFixed(2));
  }
  if(part<0)row('E-link',run.systems['Storage & E-link']['E-link online'][index]?'Online':'Offline');
  for(const name of channels[part]||[]){
    for(const [key,values] of Object.entries(run.systems[name]||{}))
      row(key,Number(values[index].toFixed(4)));
  }
  if(part===1){
    const results=f[7]==='received'&&run.bytime[f[8]];
    run.config.methods.forEach((name,i)=>row(name,results?.[i]?.[1]??'—'));
  }
};
payloadView.tick=next=>{
  const moving=!pose||next.slice(4).some((v,i)=>v!==pose[i+4]);
  pose=next;
  function show(key,value){
    const target=live.get(key);
    if(target&&target.textContent!==value)target.textContent=value;
  }
  show('Altitude',pose[3].toFixed(3)+' km');
  show('East / North',pose[1].toFixed(2)+' / '+pose[2].toFixed(2)+' km');
  if(!payloadView.run.config.csv)
    ['Yaw','Roll','Pitch'].forEach((key,i)=>show(key,pose[i+4].toFixed(1)+'°'));
  if(mounted&&moving&&$('follow').checked)request();
};
function sync(){
  $('tray').textContent=(workshop?'250 × 250':'220 × 180')+' mm tray · illustrative';
  $('focusStack').textContent=focus?'Full gondola':'Focus ECHO';
  const all=part<0;
  root.querySelectorAll('[data-i]').forEach(b=>mark(b,+b.dataset.i===part));
  root.querySelectorAll('[data-v]').forEach(b=>mark(b,+b.dataset.v===housing));
  $('boardTitle').textContent=all?['PC/104 stack','Enclosure cutaway','Flight enclosure'][housing]:titles[part];
  $('partInfo').textContent=all?(housing?($('foam').checked?'120 × 120 × 110 mm with foam':'110 × 110 × 100 mm aluminium'):'90.17 × 95.89 mm boards · 20 mm pitch. Separation is for viewing only.'):descriptions[part]+' Base '+(13+20*part)+' mm above datum.';
  const sum=a=>a.reduce((s,v)=>s+parseFloat(v),0).toFixed(2)+' W';
  $('heat').textContent=all?sum(powers)+' / '+sum(flight):powers[part]+' / '+flight[part].toFixed(2)+' W';
  $('amount').textContent=gap+'%';
  $('explode').value=gap;
  payloadView.read();
  request();
}
function visible(i){
 if(i>=carrier)return mounted&&i===carrier+Number(workshop);
 if(i<4)return part<0||part===i;
 if(i===4)return part<0&&!gap;
 if(i===5||i===6)return $('bridge').checked&&(part<0||part===(i===5?1:3));
 if(i>=9&&!$('foam').checked)return false;
 return housing===2||housing===1&&(i===7||i===9)
}
function request(){if(!spin){spin=true;requestAnimationFrame(draw)}}
function draw(){
 spin=false;let r=Math.min(devicePixelRatio||1,ctx?2:1.2),w=cvs.clientWidth,h=cvs.clientHeight;
 let W=Math.round(w*r),H=Math.round(h*r);
 if(!W||!H)return;
 if(cvs.width!==W||cvs.height!==H){cvs.width=W;cvs.height=H}
 const follow=mounted&&pose&&$('follow').checked&&!$('follow').disabled;
 const heading=(az+(follow?pose[4]:0))*rad,elevation=(el+(follow?pose[6]:0))*rad;
 const sa=Math.sin(heading),ca=Math.cos(heading),se=Math.sin(elevation),ce=Math.cos(elevation);
 const rot=[ca,-se*sa,ce*sa,sa,se*ca,-ce*ca,0,ce,se],height=gap*.46;
 if(follow){
   const angle=pose[5]*rad,c=Math.cos(angle),s=Math.sin(angle);
   for(let j=0;j<3;j++){
     const y=rot[3+j],z=rot[6+j];
     rot[3+j]=y*c+z*s;rot[6+j]=z*c-y*s;
   }
 }
 let ctr=part<0?(housing?50:42+height*1.5):16+20*part;
 let dia=part<0?(housing?211:166+height*2.7*Math.abs(ce)):148;
 // The case datum sits on top of the tray, with clearance for foam.
 const base=mounted?(-249+($('foam').checked?5:0)):0;
 ctr+=base;
 if(mounted&&!focus){ctr=-100;dia=2290}
 if(mounted&&focus)dia=Math.max(330,dia);
 const sz=Math.max(40,Math.min(w*.96,h-64))*r/dia*zoom;
 const shift=-10*r/H;
 if(ctx){
 const gl=ctx;gl.viewport(0,0,W,H);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 gl.uniformMatrix3fv(uni.rotation,false,rot);gl.uniform2f(uni.scale,2*sz/W,2*sz/H);gl.uniform2f(uni.shift,0,shift);gl.uniform1f(uni.center,ctr);
 gl.enableVertexAttribArray(0);gl.enableVertexAttribArray(1);
 }else startCPU(W,H);
 for(let i=0;i<G.length;i++)if(visible(i)){
  const dz=i>=carrier?0:base+height*(i===5?1:i===6?3:i), dim=i>=carrier&&focus?.55:part<0&&i<3?.84+.0016*gap:1;
  if(ctx){const gl=ctx;gl.uniform1f(uni.offset,dz);gl.uniform1f(uni.dim,dim);gl.bindBuffer(gl.ARRAY_BUFFER,buffers[i]);gl.vertexAttribPointer(0,3,gl.FLOAT,false,28,0);gl.vertexAttribPointer(1,4,gl.FLOAT,false,28,12);gl.drawArrays(gl.TRIANGLES,0,G[i].length/7)}
  else paintCPU(G[i],rot,sz,dz-ctr,W,H,shift,dim)
 }
 if(!ctx)cpu.putImageData(frame,0,0)
}
let depth,frame;
function startCPU(w,h){if(!depth||frame.width!==w||frame.height!==h){depth=new Float32Array(w*h);frame=cpu.createImageData(w,h)}depth.fill(-1e6);frame.data.fill(0)}
function paintCPU(A,M,s,z0,W,H,sh,dim){
 const X=[0,0,0],Y=[0,0,0],Z=[0,0,0],D=frame.data;
 for(let f=0;f<A.length;f+=21){
  for(let j=0,k=f;j<3;j++,k+=7){
   const x=A[k],y=A[k+1],z=A[k+2]+z0;
   X[j]=(x*M[0]+y*M[3]+z*M[6])*s+W*.5;Y[j]=H*(1-sh)*.5-(x*M[1]+y*M[4]+z*M[7])*s;Z[j]=x*M[2]+y*M[5]+z*M[8]
  }
  let a=X[1]-X[0],b=X[2]-X[0],c=Y[1]-Y[0],d=Y[2]-Y[0],det=a*d-b*c;
  if(det>=-1e-4)continue;
  const x1=Math.max(0,Math.ceil(Math.min(...X))),x2=Math.min(W-1,Math.floor(Math.max(...X))),y1=Math.max(0,Math.ceil(Math.min(...Y))),y2=Math.min(H-1,Math.floor(Math.max(...Y)));
  if(x1>x2||y1>y2)continue;
  let k=(Z[1]-Z[0])*s,l=(Z[2]-Z[0])*s,nx=c*l-d*k,ny=a*l-b*k,nz=-det,m=1/Math.sqrt(nx*nx+ny*ny+nz*nz);
  let u=(.69+.45*Math.max(0,(-.5*nx+.61*ny+.61*nz)*m)+.17*Math.max(0,nx*m))*dim*255;
  for(let y=y1;y<=y2;y++)for(let x=x1;x<=x2;x++){
   let t=((x-X[0])*d-(y-Y[0])*b)/det,v=((y-Y[0])*a-(x-X[0])*c)/det;
   if(t<0||v<0||t+v>1)continue;
   let zi=Z[0]+(t*k+v*l)/s,id=y*W+x;if(zi<depth[id])continue;
   depth[id]=zi;let o=id*4;D[o]=A[f+3]*u;D[o+1]=A[f+4]*u;D[o+2]=A[f+5]*u;D[o+3]=255
  }
 }
}
function iso(){az=part<0?30:14;el=part<0?33:65;zoom=1;request()}
function select(i){if(mounted&&i>=0)focus=true;part=i;housing=gap=0;$('foam').checked=false;iso();sync()}
function shell(i){housing=i;part=-1;gap=0;if(!i)$('foam').checked=false;if(i===1)$('bridge').checked=true;iso();sync()}
for(const b of root.querySelectorAll('[data-i]'))b.onclick=()=>select(+b.dataset.i);
for(const b of root.querySelectorAll('[data-v]'))b.onclick=()=>shell(+b.dataset.v);
$('foam').onchange=()=>{if($('foam').checked&&!housing)shell(1);sync()};
$('bridge').onchange=()=>{if($('bridge').checked&&(part===0||part===2))select(-1);sync()};
$('explode').oninput=e=>{if(part!==-1||housing)iso();part=-1;housing=0;gap=+e.target.value;$('foam').checked=false;zoom=1;if(gap>0&&el>55)el=33;sync()};
$('iso').onclick=iso;$('top').onclick=()=>{az=0;el=90;zoom=1;request()};$('front').onclick=()=>{az=el=0;zoom=1;request()};
payloadView.reset=()=>{focus=false;$('bridge').checked=false;select(-1)};
function enlarge(f){zoom=Math.min(mounted?12:4,Math.max(.45,zoom*f));request()}
$('plus').onclick=()=>enlarge(1.25);$('minus').onclick=()=>enlarge(.8);
cvs.addEventListener('wheel',e=>{e.preventDefault();enlarge(Math.exp(-e.deltaY*.0011))},{passive:false});
let fingers=new Map(),dist=()=>{let [a,b]=[...fingers.values()];return Math.max(2,Math.hypot(a[0]-b[0],a[1]-b[1]))};
cvs.onpointerdown=e=>{cvs.setPointerCapture(e.pointerId);fingers.set(e.pointerId,[e.clientX,e.clientY])};
cvs.onpointermove=e=>{if(!fingers.has(e.pointerId))return;let p=fingers.get(e.pointerId),d=fingers.size>1?dist():0;fingers.set(e.pointerId,[e.clientX,e.clientY]);if(d){enlarge(dist()/d);return}az-=(e.clientX-p[0])*.48;el=Math.max(-90,Math.min(90,el+(e.clientY-p[1])*.42));request()};
cvs.onpointerup=cvs.onpointercancel=cvs.onlostpointercapture=e=>fingers.delete(e.pointerId);
cvs.ondblclick=iso;cvs.onkeydown=e=>{if(e.key.startsWith('Arrow')){e.preventDefault();az+=e.key==='ArrowRight'?-8:e.key==='ArrowLeft'?8:0;el=Math.max(-90,Math.min(90,el+(e.key==='ArrowUp'?8:e.key==='ArrowDown'?-8:0)));request()}};
$('form').onchange=()=>{workshop=!!$('form').selectedIndex;sync()};
$('focusStack').onclick=()=>{focus=!focus;zoom=1;sync()};
$('follow').onchange=request;
payloadView.switchView=()=>{
  mounted=payloadView.mounted;
  $('mount').hidden=!mounted;
  $('assemblyLabel').textContent=mounted?'ESCARGO / ECHO · REV B':'ECHO / CONCEPT REV B';
  focus=mounted&&part>=0;
  iso();sync();
};
new ResizeObserver(request).observe(cvs);
payloadView.switchView();
}
