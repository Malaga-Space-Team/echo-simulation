let schema,cfg,data,tab='Flight',view=0,pos=0,az=-16,el=32,zoom=1,targetZoom=1,playing=false,series=[],metrics=[],busy=false;
const charts=Array.from({length:3},()=>{let c=document.createElement('canvas');c.style.position='absolute';c.style.visibility='hidden';c.style.pointerEvents='none';c.style.left='0';c.style.top='0';document.body.append(c);return c});
function node(tag,parent,s=''){const e=document.createElement(tag);e.textContent=s;parent.append(e);return e}
function options(id,values){for(let v of values)$(id).add(new Option(v,v))}
function notice(s){$('status').textContent=s}
async function api(url,body){
 const r=await fetch(url,body===undefined?{}:{method:'POST',body:JSON.stringify(body)});
 let v=await r.json();if(!r.ok)throw Error(v);return v
}
function edit(){
 const p=$('fields');p.replaceChildren();
 for(const [k,l,v,a,b] of schema.fields[tab]){
  const input=node('input',node('label',p,l));input.type='number';input.min=a;input.max=b;input.step='any';input.value=cfg.parameters[k];input.title=a+' … '+b;input.disabled=(tab==='Flight'&&(cfg.track==='Waypoints'||(cfg.track==='BX profile'&&!['roll','pitch','yaw'].includes(k))));
  input.oninput=()=>{cfg.parameters[k]=input.value===''?null:Number(input.value);dirty()}
 }
 for(let b of $('tabs').children)b.classList.toggle('sel',b.textContent===tab)
}
function dirty(){$('preset').value='Custom';notice('Draft changes · Run to apply')}
function defaults(){
 const parameters=Object.fromEntries(Object.values(schema.fields).flat().map(([k,l,v])=>[k,v]));
 let name=$('preset').value,profile=schema.profiles[name];
 Object.assign(parameters,profile?.parameters||schema.presets[name]);
 cfg={schema:1,parameters,profile:name,descent:profile?.descent,route:profile?.route||schema.route,track:profile?'BX profile':'Analytic',radio:'Log distance',methods:schema.methods.filter(k=>['LS','WLS'].includes(k))};sync()
}
function sync(){
 edit();
 for(let k of ['radio','track']){$(k).value=cfg[k];$(k).onchange=()=>{cfg[k]=$(k).value;edit();dirty()}}
 $('methods').replaceChildren();schema.methods.forEach((s,i)=>{
  let l=node('label',$('methods'));l.style.color=colors[i%4];let b=node('input',l);b.type='checkbox';b.checked=cfg.methods.includes(s);l.append(s);
  b.onchange=()=>{cfg.methods=schema.methods.filter((_,k)=>$('methods').children[k].firstChild.checked);dirty()}
 })
}
function download(name,url){let a=document.createElement('a');a.href=url;a.download=name;a.click()}
function read(ext,fn){
 let e=$('file');e.accept=ext;e.value='';
 e.onchange=async()=>{try{if(e.files.length)fn((await e.files[0].text()).replace(/^\uFEFF/,''))}catch(err){notice(err.message)}};e.click()
}
$('save').onclick=()=>download('scenario.json',URL.createObjectURL(new Blob([JSON.stringify(cfg,null,2)])));
$('export').onclick=()=>download('ECHO-results.zip','export');
$('load').onclick=()=>read('.json',s=>{
 const d=JSON.parse(s);
 for(let [k,,v] of schema.fields.Bus) d.parameters[k]??=v;
 if(d.schema!==1||!schema.tracks.includes(d.track)||!schema.radios.includes(d.radio)||!d.methods.every(m=>schema.methods.includes(m))||Object.keys(cfg.parameters).some(k=>!(k in d.parameters)))throw Error('Incompatible scenario');
 cfg=d;cfg.route??=schema.route;sync();dirty()
});
$('edit').onclick=()=>{$('route').value=cfg.route.map(r=>r.join(',')).join('\n');$('dialog').showModal()};
$('import').onclick=()=>read('.csv',v=>$('route').value=v.replace(/^time_s,.*\n/,''));
$('close').onclick=()=>$('dialog').close();
$('apply').onclick=()=>{
 const rows=$('route').value.trim().split(/\r?\n/).map(s=>s.split(',').map(x=>x.trim()?Number(x):NaN));
 if(rows.length<2||rows.some((r,i)=>r.length!==7||!r.every(Number.isFinite)||(i?r[0]<=rows[i-1][0]:r[0]!==0))){$('routeMsg').textContent='Enter at least two rows of seven values with increasing time from zero.';return}
 cfg.route=rows;cfg.track='Waypoints';sync();dirty();$('dialog').close()
};
function play(v){playing=v;$('play').textContent=v?'Ⅱ':'▶'}
function toggle(){if(!data)return;if(pos>=data.frames.length-1)pos=0;play(!playing)}
$('play').onclick=toggle;
$('time').oninput=e=>{play(false);pos=+e.target.value};
function step(n){if(data){play(false);pos=clamp(Math.round(pos)+n,0,data.frames.length-1)}}
$('prev').onclick=()=>step(-1);$('next').onclick=()=>step(1);
window.onkeydown=e=>{if(e.target===document.body&&e.code==='Space'){e.preventDefault();toggle()}};
let rawCsv
$('csv').onclick=()=>read('.csv',async text=>{
 try{let names=await api('csv',{text});rawCsv=text;$('station').replaceChildren();options('station',names);$('stations').showModal()}catch(e){notice(e.message)}
});
$('observe').onclick=()=>{$('stations').close();cfg.csv=rawCsv;cfg.station=$('station').value;dirty();run(false)};
$('cancelCsv').onclick=()=>$('stations').close();
$('modules').onclick=()=>{
 const list=$('list');list.replaceChildren();
 for(const [name,ref,status,note] of schema.plan){
  const block=node('div',list);node('b',block,name+'  /  '+ref);node('small',block,status);node('p',block,note)
 }
 node('h3',list,'Registered estimators · '+schema.methods.join(' / '));
 if(data)for(let [name,channels] of Object.entries(data.systems)){
  node('h3',list,name+' · at cursor');for(let [key,values] of Object.entries(channels))node('p',list,key+'   '+values[Math.floor(pos)])
 }
 $('systems').showModal()
};
$('dismiss').onclick=()=>$('systems').close();

function panel(alg){
 document.body.classList.toggle('algorithmView',alg);
 $('overview').classList.toggle('sel',!alg);$('algorithms').classList.toggle('sel',alg);
 $('comparison').hidden=!alg;$('summary').hidden=alg;
 $('scope').textContent=alg?'Candidate errors · Median host time':'Budget estimates · At cursor'
}
$('overview').onclick=()=>panel(false);$('algorithms').onclick=()=>panel(true);
function dashboard(idx){
 const channels=data.systems['Storage & E-link'],sum=$('summary');
 const values=[['RF frames',data.frames[idx][8]],['E-link',channels['E-link online'][idx]?'Online':'Offline'],['Queue · kB',channels['E-link queue · kB'][idx].toFixed(1)],['SSD · MB',channels['Recorded · MB'][idx].toFixed(2)],['Energy · Wh',data.systems.Power['Energy budget · Wh'][idx].toFixed(2)]];
 sum.replaceChildren();
 for(const [name,val] of values){let cell=node('div',sum);node('small',cell,name);node('strong',cell,val)}
}

$('stop').onclick=()=>api('stop',{});
$('run').onclick=()=>run(false);$('batch').onclick=()=>run(true);
async function run(batch){
 if(busy)return;
 if(cfg.csv&&batch){notice('Select a synthetic preset for a campaign.');return}
 busy=true;play(false);for(let id of ['run','batch','export'])$(id).disabled=true;$('stop').hidden=false;
 try{
  notice('Calculating…');await api('run',{batch,config:cfg});
  while(true){
   await new Promise(r=>setTimeout(r,140));let status=await api('status');notice(status);
   if(status==='Ready')break;
   if(status==='Stopped'||status.startsWith('Error'))return
  }
  data=await api('data');cached='';let f=data.frames;
  pos=batch?f.length-1:Math.floor(f.length*.44);
  $('time').max=f.length-1;$('duration').textContent='/ '+clock(f.at(-1)[0]);
  $('source').textContent=data.config.csv?'CSV':data.config.track==='BX profile'?'SYNTHETIC · BX':'SYNTHETIC';
 $('seed').textContent=data.config.csv?data.config.station:' / SEED '+data.seed;
  panel(batch&&!!data.stats.length);
  $('stats').replaceChildren();data.stats.forEach((r,j)=>{
   let tr=node('tr',$('stats'));let [m,n,t,...vals]=r;
   [m,n+' / '+t,...vals,'—'].forEach(s=>node('td',tr,s));tr.firstChild.style.color=colors[j%4]
  });
  series=[f.map(r=>r[3]),f.map(r=>r[7]==='received'?data.rows[r[8]-1][5]:null),f.map(r=>data.config.csv?null:r[5])];
  notice(data.config.csv?'CSV · Choose preset to exit':batch?'Complete · Last seed shown':'Replay ready · Synthetic data');update(true)
 }catch(e){notice(e.message)}
 finally{busy=false;$('stop').hidden=true;$('run').disabled=$('batch').disabled=false;$('export').disabled=!data}
}
function clock(t){return [Math.floor(t/3600),Math.floor(t/60)%60,Math.floor(t)%60].map(v=>String(v).padStart(2,'0')).join(':')}
let lastIndex=-1;
function update(force=false){
 if(!data)return;
 const idx=Math.floor(pos),f=data.frames[idx],next=data.frames[idx+1]||f,u=pos-idx;
 const pose=f.slice(0,7).map((v,j)=>v+u*(next[j]-v));
 if(data.config.track==='Analytic'||data.config.track==='Dogleg'||data.config.track==='BX profile'){pose[4]=(pose[0]*data.config.parameters.yaw%360+360)%360;}
 else pose[4]=(f[4]+u*((next[4]-f[4]+540)%360-180)+360)%360;
 $('time').value=pos;$('time').style.setProperty('--progress',100*pos/Math.max(1,data.frames.length-1)+'%');
 $('clock').textContent=clock(pose[0]);
 if(lastIndex!==idx||force){
  lastIndex=idx;dashboard(idx);if(view>=3)payloadView.refresh(data,idx);$('state').textContent=f[7];$('state').style.color=f[7]==='received'?mint:gold;
  $('epoch').textContent=(idx+1)+' / '+data.frames.length;
  [...$('stats').children].forEach((tr,i)=>{
   let r=f[7]==='received'&&data.bytime[f[8]]?.[i];tr.lastChild.textContent=!r?'—':r[1]==='candidate'?(r[5]==null?'Unscored':Math.round(r[5])+' m'):r[1]
  })
 }
 const vals=[pose[3].toFixed(2),series[1][idx]?.toFixed(1)??'—',data.config.csv?'—':pose[5].toFixed(1)];
 metrics.forEach(([e,canvas],j)=>{e.textContent=vals[j];spark(canvas,series[j],pos,[mint,blue,gold][j])});
 [...$('angles').children].forEach((e,i)=>e.lastChild.textContent=data.config.csv?'—':pose[4+i].toFixed(1)+'°');
 attitude(pose);if(view>=3){payloadView.tick?.(pose);return}render(pose,idx,performance.now())
}
let prev=0,lastPaint=0;
function animate(now){
 const dt=Math.min(.1,(now-prev)/1000);prev=now;
 if(data&&!document.hidden){
  if(playing){pos=Math.min(data.frames.length-1,pos+dt*parseFloat($('speed').value)*2.5);if(pos===data.frames.length-1)play(false)}
  const moving=Math.abs(targetZoom-zoom)>.001;zoom=moving?zoom+(targetZoom-zoom)*(1-Math.exp(-12*dt)):targetZoom;
  if(playing||moving||drag||now-lastPaint>40){update();lastPaint=now}
 }
 requestAnimationFrame(animate)
}
let drag=null;
$('scene').onpointerdown=e=>{if(e.button)return;drag=[e.clientX,e.clientY];e.target.setPointerCapture(e.pointerId);if(view===2)seek(e)};
function seek(e){if(data){play(false);pos=clamp((e.offsetX-75)/(e.target.clientWidth-102),0,1)*(data.frames.length-1)}}
$('scene').onpointermove=e=>{if(!drag)return;if(!view){az+=(e.clientX-drag[0])*.45;el=clamp(el+(e.clientY-drag[1])*.35,5,85)}if(view===2)seek(e);drag=[e.clientX,e.clientY]};
$('scene').onlostpointercapture=()=>drag=null;
$('scene').onwheel=e=>{e.preventDefault();targetZoom=clamp(targetZoom*Math.exp(-e.deltaY*.001),.35,6)};
$('scene').oncontextmenu=e=>{
 e.preventDefault();if(view!==1||!data)return;
 const x=(e.offsetX-e.target.clientWidth/2)/scale+center[0],y=(e.target.clientHeight*.51-e.offsetY)/scale+center[1];
 if(x< -59||x>299||Math.abs(y)>119){notice('Outside search grid');return}
 cfg.parameters.east=+x.toFixed(3);cfg.parameters.north=+y.toFixed(3);$('tabs').children[1].click();dirty()
};
$('expand').onclick=()=>document.body.classList.toggle('wide');
$('reset').onclick=()=>{if(view>=3)return payloadView.reset();az=-16;el=32;targetZoom=1};
[...$('views').children].forEach((b,j)=>b.onclick=()=>{
 $('payload').hidden=j<3;
 if(j>=3)payloadView.open(data,Math.floor(pos),j===3);
 view=j;zoom=targetZoom=1;$('scene').animate([{opacity:.4,transform:'scale(1.015)'},{opacity:1,transform:'none'}],{duration:270,easing:'ease-out'});[...$('views').children].forEach(e=>e.classList.toggle('sel',e===b));
 $('legend').textContent=['Drag to orbit · Scroll to zoom','Natural Earth · Right click for TX','Drag to inspect samples','Illustrative mount','Drag to orbit · Scroll to zoom'][view]
});
async function init(){
 schema=await api('schema');options('preset',[...Object.keys(schema.profiles),...Object.keys(schema.presets),'Custom']);$('preset').lastChild.disabled=true;
 options('track',schema.tracks);options('radio',schema.radios);
 for(let t in schema.fields){let b=node('button',$('tabs'),t);b.onclick=()=>{tab=t;edit();for(let x of $('fields').children)x.animate([{opacity:.25,transform:'translateY(4px)'},{opacity:1}],{duration:160})}}
 $('preset').onchange=()=>{defaults();notice('Preset loaded · Run to apply')};defaults();
 for(let s of ['Altitude  /  km','Received power  /  dB','Roll  /  degrees']){
  let card=node('div',$('metrics'));card.className='metric';node('span',card,s);metrics.push([node('strong',card,'—'),node('canvas',card)])
 }
 for(let s of ['Yaw','Roll','Pitch']){let div=node('div',$('angles'));node('small',div,s);node('span',div,'—')}
 for(let f of (await api('land.geojson')).features){
  for(let poly of f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates){
   if(poly[0].some(([x,y])=>x>0&&x<44&&y>58&&y<76))land.push(poly[0].map(([x,y])=>[(x-21)*111.5*Math.cos(68*rad),(y-68)*111.5]))
  }
 }
 requestAnimationFrame(animate);setInterval(()=>api('status').catch(()=>notice('Session expired. Restart Studio.')),25000);await run(false)
}
init().catch(e=>notice(e.message))
