// Advance the demonstration knife in physical time, independently of
// rendering speed. A hand stroke always takes the pointer's own path.
function feedDemo(n,path,move){
 if(n<22||n>55)return null
 let x=0
 for(let k=0;k<3;k++){
   const j=(n-22)*3+k
   const a=-1.03+3.75*j/180
   x=Math.min(1.05,-1.03+3.75*(j+1)/180)
   if(a<x)move(path(a),path(x),1/180)
 }
 return x
}
async function mount(){
 const bytes=Uint8Array.from(atob(data),s=>s.charCodeAt(0))
 let c
 const result=await WebAssembly.instantiate(bytes,{wasi_snapshot_preview1:{
   random_get(p,n){crypto.getRandomValues(new Uint8Array(c.memory.buffer,p,n));return 0},
   proc_exit(code){throw Error('WASM '+code)}
 }})
 c=result.instance.exports;c._initialize?.()
 const view=makeRenderer(c)
 const f=(p,n)=>new Float32Array(c.memory.buffer,p,n),i=(p,n)=>new Uint32Array(c.memory.buffer,p,n)
 const w=1.46,h=1.29,stage=$('main')
 let cols=36,rows=32,material=1,dir=0,wind=.8,mode='cut',paused=false,speed=1
 let generation=0,clamped=true,bamboo=false,dirty=true,cutPeak=null,wire=false
 let az=-.115,el=.202,zoom=1,home=1.4,span=2.16,focus=home,target=span,panX=0,panY=0
 let W,H,D,cam,active=null,tip=-1,trail=[],noticeTimer,showDemo=null
 let cost=[],frameTimes=[],last=performance.now(),bank=0,lastData=0,frame=0,debug={cuts:[],steps:0}
 const xyz=(p,k)=>[p[3*k],p[3*k+1],p[3*k+2]]
 function read(){
   const n=c.cut_count(0),nt=c.cut_count(1)
   return {width:w,height:h,generation,pos:f(c.cut_view(0),3*n),uv:f(c.cut_view(1),2*n),idx:i(c.cut_view(2),3*nt),edges:i(c.cut_view(4),2*c.cut_count(5)),pin:i(c.cut_view(6),n),ver:c.cut_count(6)}
 }
 function resize(){
    dirty=true;W=stage.clientWidth;H=stage.clientHeight;D=clamp(devicePixelRatio,1,2)
    canvas.width=over.width=Math.round(W*D);canvas.height=over.height=Math.round(H*D)
    ctx.setTransform(D,0,0,D,0,0);camera()
 }
 function camera(){
   const eye=[Math.sin(az)*Math.cos(el),-Math.cos(az)*Math.cos(el),Math.sin(el)],right=[Math.cos(az),Math.sin(az),0],up=cross(eye,right)
   const aspect=W/H
   const size=Math.max(span,(bamboo?2.53:1.91)/aspect)/zoom
   const at=add([0,0,focus],add(mul(right,panX),mul(up,panY)))
   cam={eye,right,up,focus:at,w:size*aspect,h:size,s:H/size,ox:dot(at,right),oy:dot(at,up)}
 }
 function screen(v){return [(dot(v,cam.right)-cam.ox)*cam.s+.5*W,.5*H-(dot(v,cam.up)-cam.oy)*cam.s]}
 function local(x,y){return [cam.ox+(x-.5*W)/cam.s,cam.oy+(.5*H-y)/cam.s]}
 function project(v){return [dot(v,cam.right),dot(v,cam.up)]}
 function fitWide(){
    home=.99;target=3.08
 }
 function note(msg){
   clearTimeout(noticeTimer);$('notice').textContent=msg;$('notice').style.opacity=1
   noticeTimer=setTimeout(()=>$('notice').style.opacity=0,2450)
 }
 function chooseMode(m){
    mode=m;canvas.style.cursor=m==='cut'?'crosshair':'grab'
    for(const b of $('modes').children)b.classList.toggle('active',m===b.dataset.mode)
    help()
 }
 function help(text){
    const guides={cut:'拖过布面直接划切，切换到牵引可拉动布料',grab:'拖动自由布点，松手后观察回弹',orbit:'拖动画面旋转，滚轮缩放'}
    $('guide').textContent=text||(debug.cuts.length&&mode==='cut'?'可以继续切断片，或用牵引检查连接':guides[mode])
 }
 function setPause(x){
   paused=x;bank=0;$('play').innerHTML=icon(x?'play':'pause')+(x?'继续':'暂停')
   $('led').style.background=x?'#a27730':'';$('state').textContent=x?'已暂停':'实时解算'
 }
 function setSpeed(x){speed=x;$('speed').value=String(x).replace(/^0\./,'.')}
 function setWire(x){wire=x;$('wire').checked=x}
 function setRod(x){
    bamboo=x;$('bamboo').checked=x
    c.cut_rod(0,0,.72,x?.042:0,1.12)
    if(x)fitWide()
 }
 function fabric(j){
    material=j
    const a=materials[j].physics,b=a.compliance
    if(!c.cut_material(a.gsm,a.air,a.tangent,a.damping,a.friction,a.free_gap_mm,b.warp,b.weft,b.shear,b.bend))throw Error('面料数据无效')
    view.print(j);$('density').textContent=a.gsm+' g/m²';$('mat').selectedIndex=j
 }
 function blowing(x,orient=dir){
    wind=x;dir=orient;$('windOut').textContent=wind.toFixed(1);$('wind').value=x
    for(const b of $('directions').children)b.classList.toggle('active',dir===Number(b.dataset.dir))
 }
 function reset(wide=false,keepPause=false){
   stopInteraction();freshStroke();showDemo=null;debug.cuts.length=0;debug.steps=0;cutPeak=null;cost=[];generation++
   clamped=true;trail=[];tip=-1;dirty=true;zoom=1;panX=panY=0;az=-.115;el=.202
   home=1.4;target=2.16
   if(wide||bamboo)fitWide()
   span=target;focus=home;camera()
   c.cut_grid(cols,rows,w,h,2.09,.87)
   // Let only gravity settle the hanging folds. No motion data is loaded.
   for(let j=0;j<12;j++)c.cut_step(0,0,0)
   setPause(keepPause&&paused)
   help('从布外划向另一侧试试');drawData(performance.now())
 }
 function drape(){
   setRod(true);blowing(0);reset(true);chooseMode('cut')
   const p=read(),src=[],idx=Array.from(p.idx)
   for(let j=0;j<p.pin.length;j++){
      const u=p.uv[2*j],v=p.uv[2*j+1],t=v-h*.5
      src.push(u-w*.5,.98*t,1.54+t*.199,u,v,0,0,0,0)
   }
   if(!c.cut_stage(src.length/9,idx.length/3))throw Error('暂存空间不足')
   f(c.cut_view(7),src.length).set(src);i(c.cut_view(8),idx.length).set(idx)
   if(c.cut_import()!==1)throw Error('导入失败')
   clamped=false;generation++;dirty=true;az=.67;el=.31;focus=home=.81;target=span=2.62;setSpeed(.5);camera()
   help('无风落杆 · 可以继续切割或牵引');note('已切换为水平释放，风速已归零')
 }
 function release(){
   if(!clamped){note('布夹已松开');return}
   c.cut_release();generation++;clamped=false;dirty=true;fitWide()
   help('所有布片已释放，可继续切割')
 }
 function simulate(){
   const flow=[[0,wind,0],[wind,0,0],[0,-wind,0],[-wind,0,0]][dir]
   const beforeSleep=c.cut_count(7),t=performance.now(),ok=c.cut_step(...flow)
   cost.push(performance.now()-t);if(cost.length>55)cost.shift()
   if(ok!==1){setPause(true);throw Error('求解中断，请重置')}
   if(c.cut_count(7)!==c.cut_count(2)||beforeSleep!==c.cut_count(7))dirty=true
   debug.steps++;frame++
 }
 function nearest(q,range,skipPins=false){
   const {pos,pin}=read()
   let best=-1,score=range*range
   for(let k=0;k<pin.length;k++){
      if(skipPins&&pin[k])continue
      const p=xyz(pos,k),d=project(p)
      const r=(d[0]-q[0])**2+(d[1]-q[1])**2
      if(r>range*range)continue
      const value=r-(skipPins?.001:1e-12)*dot(p,cam.eye)
      if(value<score){score=value;best=k}
   }
   return best
 }
 function stroke(a,b){
   if(tip>=0)a=project(xyz(read().pos,tip))
   const t=performance.now()
   const cnt=c.cut_continue(tip,...a,...b,...cam.right,...cam.up)
   const dt=performance.now()-t
   cutPeak=Math.max(cutPeak||0,dt)
   if(cnt<0){note(cnt===-1?'已达网格容量，请重置':'本段未通过网格检查，已保留原拓扑 · '+cnt);tip=-1;return cnt}
   tip=cnt>0?nearest(b,.00024):-1
   if(cnt>0){
     debug.cuts.push([debug.steps,...a,...b,cnt,c.cut_count(2)]);dirty=true
     if(c.cut_count(3)>0)fitWide()
   }
   return cnt
 }
 // Cut along each projected pointer segment. Keep the current crack tip on the
 // moving surface. Grabbing uses cut_grip and never feeds a cut segment.
 let wasOpen=false
 function freshStroke(){tip=-1;cutPeak=null;wasOpen=false}
 function finishBlade(){tip=-1}
 function feed(a,b){
   const n=stroke(a,b)
   if(n>0)wasOpen=true
   return n
 }
 function startDemo(){
   setRod(false);blowing(.7,0);reset();setWire(false);setSpeed(1);chooseMode('cut')
   showDemo={n:0,point:null};help('斜切演示 · 拖动布面可随时接手')
 }
 function tickDemo(){
   const d=showDemo
   if(!d)return
   const n=++d.n
   if(n===34){setSpeed(.1);setWire(true);help('0.1× 慢放 · 观察切口两侧的真实三角形')}
   if(n===43)setSpeed(.25)
   if(n===58){setWire(false);setSpeed(1);help(c.cut_count(3)>0?'已切透 · 下半片自由落下':wasOpen?'局部切口 · 布面仍相连':'刀路没有切到布面')}
   if(n>=99){showDemo=null;tip=-1;help();return}
   const x=feedDemo(n,x=>project([x,0,1.455-.343*x]),feed)
   if(x!==null){
     d.point=screen([x,0,1.455-.343*x]);trail.push([...d.point,performance.now()])
   }else if(d.point){d.point=null;finishBlade()}
 }
 function stopInteraction(){
   if(active?.mode==='grab')c.cut_grip(-1,0,0,0)
   if(active?.mode==='cut'){
       finishBlade()
       if(!active.count)note('刀路没有切到布面')
   }
   active=null;tip=-1
 }
 function pointer(e){let r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]}
 function motion(e,finish=false){
   if(!active||e.pointerId!==active.id)return
   const [x,y]=pointer(e),a=active,dx=x-a.x,dy=y-a.y
   if(a.mode==='cut'){
      if(Math.hypot(dx,dy)<(finish?.12:clamp(.009*cam.s,3.2,9)))return
      const b=local(x,y)
      const count=feed(a.q,b)
      a.q=b
      a.count+=Math.max(count,0)
      trail.push([x,y,performance.now()])
   }else if(a.mode==='orbit'){
      az-=dx*.008;el=clamp(el+dy*.007,.045,1.48);camera()
   }else if(a.mode==='pan'){
      panX-=dx/cam.s;panY+=dy/cam.s;camera()
   }else if(a.mode==='grab'){
      const [rx,ry]=local(x,y)
      const p=add(add(mul(cam.right,rx),mul(cam.up,ry)),mul(cam.eye,a.depth));p[2]=Math.max(.01,p[2])
      c.cut_grip(a.node,...p)
   }
   a.x=x;a.y=y
 }
 canvas.onpointerdown=e=>{
    if(active)return
    const [x,y]=pointer(e)
    const tool=(e.shiftKey||e.button===1)?'pan':e.button===2?'orbit':mode
    if(showDemo){showDemo=null;finishBlade();tip=-1;help()}
    const q=local(x,y)
    active={mode:tool,x,y,q,id:e.pointerId,count:0,stamp:e.timeStamp}
    canvas.setPointerCapture(e.pointerId)
    if(tool==='grab'){
       let k=nearest(q,Math.max(.058,21/cam.s),true)
       if(k<0){active=null;note('请靠近一个自由布点');return}
       if(paused)note('已暂停，按逐帧观察牵引')
       active.node=k;active.depth=dot(xyz(read().pos,k),cam.eye)
    }
    if(tool==='cut'){freshStroke();trail=[[x,y,performance.now()]];cutPeak=0}
 }
 canvas.onpointermove=e=>motion(e)
 canvas.onpointerup=e=>{if(active&&e.pointerId===active.id){motion(e,true);stopInteraction();help()}}
 canvas.onlostpointercapture=canvas.onpointercancel=()=>stopInteraction()
 canvas.oncontextmenu=e=>e.preventDefault()
 canvas.ondblclick=()=>resetCamera()
 canvas.onwheel=e=>{
   e.preventDefault();if(active)return;const [x,y]=pointer(e),a=local(x,y)
   zoom=clamp(zoom*Math.exp(-e.deltaY*.00093),.48,5);camera()
   const b=local(x,y);panX+=a[0]-b[0];panY+=a[1]-b[1];camera()
 }
 function resetCamera(){az=0;el=.09;zoom=1;panX=panY=0;camera()}
 function paint(now){
   ctx.clearRect(0,0,W,H);ctx.lineCap='round';ctx.lineJoin='round'
   trail=trail.filter(k=>now-k[2]<165)
   if(trail.length>1){
      ctx.save();ctx.shadowColor='#a86412';ctx.shadowBlur=6
      for(let j=1;j<trail.length;j++){
        ctx.beginPath();ctx.moveTo(...trail[j-1].slice(0,2));ctx.lineTo(...trail[j].slice(0,2))
        ctx.lineWidth=1.8;ctx.strokeStyle='rgba(255,243,192,'+Math.max(0,1-(now-trail[j][2])/165)+')';ctx.stroke()
      }
      ctx.restore()
   }
   if(c.cut_metric(13)===1&&(active?.mode==='cut'||showDemo?.point)){
      const x=(c.cut_metric(10)-cam.ox)*cam.s+.5*W,y=.5*H-(c.cut_metric(11)-cam.oy)*cam.s
      let [bx,by]=showDemo?.point||[active.x,active.y]
      ctx.save();ctx.lineWidth=1.8;ctx.strokeStyle='#ffebb0';ctx.fillStyle='#863723';ctx.shadowColor='#714112';ctx.shadowBlur=4
      ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(bx,by);ctx.stroke()
      ctx.beginPath();ctx.arc(x,y,4,0,TAU);ctx.fill();ctx.stroke()
      ctx.lineWidth=2.4;ctx.beginPath();ctx.arc(bx,by,12,-PI*.5,-PI*.5+TAU*score);ctx.stroke();ctx.restore()
   }
   const q=showDemo?.point
   if(q){
     ctx.save();ctx.translate(...q);ctx.rotate(.33)
     ctx.scale(clamp(cam.s/430,.6,1.35),clamp(cam.s/430,.6,1.35))
     ctx.shadowColor='#402c1d6b';ctx.shadowBlur=5;ctx.shadowOffsetY=4
     const blade=new Path2D('M2 1Q-31 -21 -115 -21L-115 -7Q-53 -9 2 1')
     const g=ctx.createLinearGradient(0,-20,0,1)
     g.addColorStop(0,'#697779');g.addColorStop(.55,'#d0e5e3');g.addColorStop(1,'#fbf7dc')
     ctx.fillStyle=g;ctx.fill(blade);ctx.strokeStyle='#6b5740';ctx.lineWidth=.75;ctx.stroke(blade)
     ctx.shadowBlur=0;ctx.shadowOffsetY=0
     ctx.fillStyle='#362b24';ctx.fillRect(-169,-20,54,12)
     ctx.fillStyle='#bc9145';ctx.fillRect(-119,-30,5,31);ctx.fillRect(-170,-21,6,14)
     ctx.strokeStyle='#e5be71';ctx.stroke(new Path2D('M-161 -19l7 10 7 -10 7 10 7 -10 7 10'))
     ctx.strokeStyle='#fffde9';ctx.lineWidth=2;ctx.stroke(new Path2D('M-113 -7Q-53 -9 2 1'))
     ctx.restore()
   }
   if(active?.mode==='grab'){
     ctx.strokeStyle='#fff6cf';ctx.lineWidth=2.2;ctx.beginPath()
     ctx.arc(...screen(xyz(read().pos,active.node)),7,0,TAU);ctx.stroke()
   }
   // Project a world-space wind vector into the current view.
   if(wind>.01&&W>440){
      const v=[[0,1,0],[1,0,0],[0,-1,0],[-1,0,0]][dir]
      const a=Math.atan2(-dot(v,cam.up),dot(v,cam.right))
      ctx.save();ctx.translate(42,H-58)
      ctx.beginPath();ctx.arc(0,0,24,0,TAU);ctx.fillStyle='#fcf9efae';ctx.fill()
      ctx.strokeStyle='#77654445';ctx.lineWidth=1;ctx.stroke()
      ctx.save();ctx.rotate(a);ctx.fillStyle='#356459';ctx.fill(new Path2D('M-15 -1.6H4V-6L16 0L4 6V1.6H-15Z'));ctx.restore()
      ctx.fillStyle='#655f50';ctx.font='11px sans-serif';ctx.textAlign='center';ctx.fillText('风向',0,40);ctx.restore()
   }
 }
 function drawData(t){
   $('clock').textContent=(debug.steps/60).toFixed(2)+' s'
   $('rest').textContent=c.cut_count(7)+' / '+c.cut_count(8).toLocaleString()
   $('islands').textContent=c.cut_count(2);$('loose').textContent=c.cut_count(3);$('nverts').textContent=c.cut_count(0).toLocaleString()
   $('counts').textContent=c.cut_count(1).toLocaleString()+' / '+(c.cut_count(4)+c.cut_metric(3)).toLocaleString()
   $('cost').textContent=cost.length?(cost.reduce((a,b)=>a+b,0)/cost.length).toFixed(2)+' ms':'—'
   $('bladeCost').textContent=cutPeak===null?'—':cutPeak.toFixed(2)+' ms'
   $('strain').textContent=(c.cut_metric(2)*100).toFixed(1)+'%'
   if(paused||c.cut_count(7)===c.cut_count(2))$('fps').textContent=paused?'单步待命':'布面休眠'
   else if(frameTimes.length>5)$('fps').textContent=Math.round(1000*(frameTimes.length-1)/Math.max(1,t-frameTimes[0]))+' FPS'
   if(t>lastData+430){
      $('hz').textContent=paused?'暂停 · 1 步 = 1/60 s':Math.round(frame*1000/Math.max(1,t-lastData))+' 步 / 秒'
      lastData=t;frame=0
   }
 }
 let lastCam=null
 function draw(){
   const state=[az,el,span,focus,panX,panY,zoom,W,H,D,wire,bamboo,clamped]
   if(!dirty&&lastCam&&state.every((v,i)=>v===lastCam[i]))return false
   lastCam=state
   if(dirty){view.update(read());dirty=false}
   view.render(cam,{clamped,bamboo,wire});return true
 }
 function loop(now){
   const dt=clamp((now-last)/1000,0,.073);last=now
   frameTimes.push(now);if(frameTimes.length>50)frameTimes.shift()
   if(!paused){
     bank=Math.min(.083,bank+dt*speed)
     let steps=0
     while(bank>=1/60&&steps<3){tickDemo();simulate();bank-=1/60;steps++}
   }
   if(!active&&(!showDemo||showDemo.n>55)){
     const u=1-Math.exp(-dt*6)
     focus+=Math.abs(home-focus)<1.e-6?home-focus:(home-focus)*u;span+=Math.abs(target-span)<1.e-6?target-span:(target-span)*u
   }
   const refresh=dirty;camera();draw();paint(now)
   if(now-lastData>430||paused&&refresh)drawData(now)
   else $('clock').textContent=(debug.steps/60).toFixed(2)+' s'
   requestAnimationFrame(loop)
 }
 function frameAdvance(){
    setPause(true);tickDemo();simulate();draw();drawData(performance.now())
 }
 document.addEventListener('keydown',e=>{
   if(e.target.tagName==='SELECT'||e.target.tagName==='INPUT'||e.altKey||e.ctrlKey||e.metaKey)return
   switch(e.code){
     case 'Space':e.preventDefault();setPause(!paused);break
     case 'KeyR':reset();break
     case 'KeyG':setWire(!wire);break
     case 'Period':frameAdvance();break
     case 'Digit1':chooseMode('cut');break
     case 'Digit2':chooseMode('grab');break
     case 'Digit3':chooseMode('orbit');break
   }
 })
 $('demo').onclick=startDemo;$('drape').onclick=drape;$('front').onclick=resetCamera
 $('play').onclick=()=>setPause(!paused);$('reset').onclick=()=>{setSpeed(1);reset()}
 $('wire').onchange=e=>setWire(e.target.checked);$('bamboo').onchange=e=>setRod(e.target.checked)
 $('step').onclick=frameAdvance;$('speed').onchange=e=>{if(showDemo)finishBlade();showDemo=null;setSpeed(+e.target.value);help()}
 $('detail').checked=false
 $('detail').onchange=e=>{
    const fine=e.target.checked
    stopInteraction();showDemo=null
    if(!c.cut_settings(fine?12:5,fine?8:5,fine?2:1))throw Error('接触设置失败')
    $('contactBudget').textContent=fine?'精细 · 12 子步':'标准 · 5 子步'
    cost=[];dirty=true;bank=0
    note(fine?'增加布边接触检查 · 碎片多时开销较大':'保留切口 · 已恢复标准接触')
 }
 $('drop').onclick=()=>{showDemo=null;release()}
 $('wind').oninput=e=>blowing(+e.target.value)
 $('full').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch{note('浏览器未允许全屏')}}
 for(let [j,m] of materials.entries())$('mat').add(new Option(m.name+'　·　'+m.feel,j))
 $('mat').onchange=e=>{fabric(e.target.selectedIndex);note('保留当前切口，已更新面料参数')}
 for(const b of $('modes').children)b.onclick=()=>chooseMode(b.dataset.mode)
 for(const b of $('directions').children)b.onclick=()=>blowing(wind,+b.dataset.dir)
 window.addEventListener('resize',resize)
 document.addEventListener('visibilitychange',()=>{last=performance.now();bank=0})
 resize();fabric(material);reset();draw()
 window.threadFit={c,read,debug,screen,blade:stroke,feed,freshStroke,finishBlade,simulate,view,draw,get camera(){return cam},get paused(){return paused},drape,reset}
 last=performance.now();lastData=last;requestAnimationFrame(loop)
}
function error(e){$('error').textContent='无法继续运行 · '+(e.message||e);console.error(e)}
window.addEventListener('error',e=>$('error').textContent=e.message)
mount().catch(error)
