async function mountDesk(){
 const raw=Uint8Array.from(atob(data),x=>x.charCodeAt(0))
 let c
 const module=await WebAssembly.instantiate(raw,{wasi_snapshot_preview1:{
   random_get(p,n){crypto.getRandomValues(new Uint8Array(c.memory.buffer,p,n));return 0},
   proc_exit(n){throw Error('WASM '+n)}
 }})
 c=module.instance.exports;c._initialize?.()
 const flat=$('fabric'),ctx=flat.getContext('2d'),count=k=>c.table_count(k)
 const display=(n,k,T=Uint32Array)=>new T(c.memory.buffer,c.table_view(k),n).slice()
 let W,H,s,ox,oy,D,w=1.46,h=1.29,stock=0,choice=0
 let pieces=[],mesh=null,wire=null,selected=0,selectedAnchor=null
 let pattern=[],edit=null,tool='draw',history=[],texture=null,auto=null
 let preview=false,renderer=null,az=.19,el=.15,zoom=1,orbit=null,wait=false,buffer=0
 let lastT=0,rcost=[],version=0,released=false,notice,dtCost=0,segments=0,commitMs=0
 function toast(t){
   clearTimeout(notice);$('toast').textContent=t;$('toast').style.opacity=1
   notice=setTimeout(()=>$('toast').style.opacity=0,2600)
 }
 function syncUi(){
   const p=pieces[selected]
   const busy=!!auto||!!edit
   $('choices').hidden=$('tools').hidden=preview
   $('flying').hidden=!preview
   $('work').classList.toggle('preview',preview)
   flat.hidden=preview;canvas.hidden=!preview
   $('mode').textContent=preview?(wait?'已暂停':'布片解算中'):auto?'正在裁剪':tool==='choose'?'选择裁片':'平铺裁剪'
   $('draw').classList.toggle('on',tool==='draw');$('choose').classList.toggle('on',tool==='choose')
   $('stock').hidden=choice===2;$('mirrorbox').hidden=$('paperNote').hidden=choice!==2
   $('try').hidden=choice===2
   $('try').disabled=busy||!p||p.tris<2||p.area<.001
   $('svg').disabled=busy||!p;$('undo').disabled=busy||!history.length
   $('solo').disabled=busy||pieces.length<2
   $('example').hidden=!pattern.length
   $('guide').parentElement.hidden=!pattern.length
   $('example').disabled=busy
   $('example').textContent=auto?'沿样线裁剪中…':history.length?'重铺并沿样线裁剪':'沿样线裁剪'
   $('pieces').textContent=pieces.length
   $('area').textContent=p?(p.area*1e4).toFixed(p.area<.05?1:0):'—'
   $('points').textContent=(preview?c.cut_count(0):count(0)).toLocaleString()
   $('ptName').textContent=preview?'解算点':'网格点'
   $('selection').textContent=p?'选片 '+(selected+1)+' / '+pieces.length:''
   $('measure').textContent=Math.round(w*100)+' × '+Math.round(h*100)+' cm'
   $('segment').textContent=segments?(dtCost/segments).toFixed(3)+' ms':'—'
   $('join').textContent=segments?commitMs.toFixed(2)+' ms':'—'
   if(!preview)$('clock').textContent='平铺 · 未运行'
   $('pause').textContent=wait?'继续':'暂停'
   $('letGo').disabled=released
   for(const b of $('styles').children)b.classList.toggle('on',+b.dataset.kind===choice)
   $('info').textContent=preview?'拖动画面旋转 · 滚轮缩放 · 松手观察落地':
     auto?'按样线逐段裁开，落刀完成后自动选中成品':
     tool==='choose'?'点击成品或余料来选片，取消「只看选片」可查看整张材料':
     choice===2?'画一条闭合曲线试试，靠近起点松手会自动闭合':'自由画线裁剪 · 末端靠近起点可闭合 · Ctrl + Z 撤销'
   $('note').textContent=choice===2?'对称裁切基于平面几何，导出选片包含镂空边界。':preview?'仅选中的布片参与重力、风和接触。显示数字为完整物理步的 CPU 时间。':'平铺时仅更新切口附近的网格。样线是演示轮廓，未加缝份。'
   $('solo').checked=pieces.length>1&&$('solo').checked
   flat.style.cursor=tool==='choose'?'pointer':'crosshair'
 }
 function index(){
   const t=performance.now(),m=c.table_commit()
   commitMs=performance.now()-t
   if(m<=0)throw Error('无法更新裁片')
   let n=count(0),uv=display(2*n,1,Float32Array),idx=display(count(1)*3,2),part=display(n,3),bound=display(count(5)*2,4)
   mesh={uv,idx,part,bound}
   pieces=Array.from({length:m},()=>({area:0,edge:new Map(),loops:[],path:new Path2D(),tris:0,minX:w,minY:h,maxX:0,maxY:0}))
   for(let j=0;j<idx.length;j+=3){
      let a=idx[j]*2,b=idx[j+1]*2,d=idx[j+2]*2,p=pieces[part[idx[j]]]
      p.tris++;p.area+=.5*((uv[b]-uv[a])*(uv[d+1]-uv[a+1])-(uv[d]-uv[a])*(uv[b+1]-uv[a+1]))
      if(!p.center)p.center=[(uv[a]+uv[b]+uv[d])/3,(uv[a+1]+uv[b+1]+uv[d+1])/3]
   }
   for(let j=0;j<bound.length;j+=2){
      let a=bound[j],b=bound[j+1],p=pieces[part[a]]
      if(p.edge.has(a))throw Error('布边分叉，需检查裁片')
      p.edge.set(a,b)
   }
   for(let p of pieces){
     while(p.edge.size){
       let k=p.edge.keys().next().value,first=k,loop=[]
       do{
         if(k==null||!p.edge.has(k))throw Error('未封合的布边')
         let a=uv[k*2],b=uv[k*2+1]
         if(!loop.length)p.path.moveTo(a,b);else p.path.lineTo(a,b)
         p.minX=Math.min(a,p.minX);p.maxX=Math.max(a,p.maxX)
         p.minY=Math.min(b,p.minY);p.maxY=Math.max(b,p.maxY)
         loop.push([a,b])
         let next=p.edge.get(k);p.edge.delete(k);k=next
       }while(k!==first)
       p.path.closePath();p.loops.push(loop)
     }
   }
   wire=null
   if(selectedAnchor)selected=pick(...selectedAnchor,true)
   if(selected<0||selected>=m)selected=largest()
 }
 function largest(){
    let p=0;for(let j=1;j<pieces.length;j++)if(pieces[j].area>pieces[p].area)p=j
    return p
 }
 function pick(x,y,all=false){
    ctx.save();ctx.resetTransform();let id=-1
    for(let j=0;j<pieces.length;j++){
       if(!all&&$('solo').checked&&j!==selected)continue
       let p=pieces[j]
       if(x>=p.minX&&x<=p.maxX&&y>=p.minY&&y<=p.maxY&&ctx.isPointInPath(p.path,x,y,'evenodd')){id=j;break}
    }
    ctx.restore();return id
 }
 function command(batch,measure=true){
   const start=performance.now()
   let n=0
   for(const line of batch)for(let j=1;j<line.length;j++){
      let v=c.table_line(...line[j-1],...line[j])
      if(v<0)throw Error(v===-1?'已到网格容量':'刀路未通过几何检查 '+v)
      n++
   }
   if(measure){dtCost+=performance.now()-start;segments+=n}
 }
 function restore(){
   c.cut_table(44,40,w,h);dtCost=segments=0
   for(const a of history)command(a)
   index()
 }
 function complete(batch){
   dtCost=segments=0
   try{
      command(batch)
      index()
   }catch(e){
      restore();syncUi();paint();toast(e.message+'，保留上一版裁片');return
   }
   history.push(batch)
   if(pieces.length>1){tool='choose';if(!example)$('solo').checked=false}
   syncUi();paint()
 }
 function reset(next=choice){
   auto=null;edit=null;history=[];selected=0;selectedAnchor=null;choice=next
   w=choice===2?.42:1.46;h=choice===2?.42:1.29
   pattern=patternSet(choice,w,h);tool='draw'
   $('solo').checked=false;$('guide').checked=true;$('mirror').checked=true
   if(choice===1||choice===0)stock=choice===0?0:1
   $('stock').selectedIndex=stock
   texture=choice===2?null:textile(stock)
   restore();syncUi();resize()
 }
 function example(){
   if(!pattern.length||auto)return
   const m=stock;reset();stock=m;$('stock').selectedIndex=m
   if(choice!==2)texture=textile(stock)
   $('guide').checked=true
   auto={time:performance.now(),done:0,steps:pattern.reduce((a,b)=>a+b.length-1,0),paths:[],at:0,j:1}
   dtCost=segments=0;syncUi();requestAnimationFrame(trace)
 }
 function trace(now){
   if(!auto)return
   let a=auto,goal=Math.min(a.steps,Math.floor(a.steps*Math.max(0,(now-a.time)/(choice===2?2100:1450))))
   try{
     while(a.done<goal){
       const l=pattern[a.at]
       if(a.j===1)a.paths.push([l[0]])
       command([[l[a.j-1],l[a.j]]])
       a.paths.at(-1).push(l[a.j])
       a.done++;a.j++;if(a.j===l.length){a.at++;a.j=1}
     }
     if(a.done===a.steps){
        auto=null;index();history.push(pattern);tool='choose'
        selected=pick(.5*w,(choice===2?.566:.49)*h,true)
        if(selected<0)selected=largest()
        selectedAnchor=pieces[selected].center
        $('solo').checked=true;$('guide').checked=false;syncUi();paint();return
     }
   }catch(e){auto=null;restore();syncUi();paint();toast(e.message);return}
   paint();requestAnimationFrame(trace)
 }
 function resize(){
   W=$('space').clientWidth;H=$('space').clientHeight;D=clamp(devicePixelRatio,1,2)
   for(const x of [flat,canvas]){x.width=Math.round(W*D);x.height=Math.round(H*D)}
   s=Math.min((W-74)/w,(H-60)/h)
   ox=(W-s*w)/2+6;oy=(H+s*h)/2+7
   if(preview)drawLive();else paint()
 }
 function getWire(){
   const {idx,uv,part}=mesh
   const path=new Path2D()
   for(let j=0;j<idx.length;j+=3){
     if($('solo').checked&&part[idx[j]]!==selected)continue
     let k=idx[j]*2;path.moveTo(uv[k],uv[k+1])
     for(let i=1;i<3;i++){let k=idx[j+i]*2;path.lineTo(uv[k],uv[k+1])}
     path.closePath()
   }
   return path
 }
 function paint(){
   if(!mesh||!s||preview)return
   const g=ctx
   g.setTransform(D,0,0,D,0,0);g.clearRect(0,0,W,H)
   // Rulers and registration marks on the work mat.
   const x0=ox-12,top=oy-s*h-12,step=w<.5?.01:.02
   g.font='11px "Segoe UI", sans-serif';g.textAlign='center';g.fillStyle='#796f5a'
   g.strokeStyle='#a09278';g.lineWidth=.75
   g.beginPath();g.moveTo(ox-1,top);g.lineTo(ox+w*s,top);g.moveTo(x0,oy);g.lineTo(x0,oy-s*h)
   const spacing=w<.5?5:Math.max(5,Math.ceil(48/(s*step*5))*5)
   for(let i=0;i<=(w+1e-5)/step;i++){
      const x=ox+i*step*s,z=i%spacing===0
      g.moveTo(x,top);g.lineTo(x,top-(z?7:3));if(z)g.fillText(Math.round(i*step*100),x,top-10)
   }
   g.textAlign='right'
   for(let i=0;i<=(h+1e-5)/step;i++){
      const y=oy-i*step*s,z=i%spacing===0
      g.moveTo(x0,y);g.lineTo(x0-(z?7:3),y);if(z)g.fillText(Math.round(i*step*100),x0-11,y+4)
   }
   g.stroke()
   g.fillText('cm',x0-1,top-9)
   g.save();g.translate(ox,oy);g.scale(s,-s)
   g.fillStyle='rgba(146,126,92,.055)';g.fillRect(0,0,w,h)
   g.beginPath();g.lineWidth=.65/s
   for(let i=step;i<w-1.e-6;i+=step){g.moveTo(i,0);g.lineTo(i,h)}
   for(let i=step;i<h-1.e-6;i+=step){g.moveTo(0,i);g.lineTo(w,i)}
   g.strokeStyle='rgba(117,107,79,.125)';g.stroke()
   const solo=$('solo').checked&&pieces.length>1
   function drawPart(p,chosen){
      g.save()
      if(!chosen&&pieces.length>1)g.globalAlpha=.65
      if(chosen){
         g.fillStyle='#69523d';g.shadowColor='rgba(65,41,23,.29)';g.shadowBlur=12*D;g.shadowOffsetY=6*D
         g.fill(p.path,'evenodd');g.shadowColor='transparent';g.shadowBlur=0;g.shadowOffsetY=0
      }
      g.clip(p.path,'evenodd')
      if(choice===2){
        const grad=g.createLinearGradient(0,0,.39,.42)
        grad.addColorStop(0,'#a42221');grad.addColorStop(.65,'#c03327');grad.addColorStop(1,'#b32521')
        g.fillStyle=grad;g.fillRect(0,0,w,h)
      }else{
        g.translate(0,h);g.scale(1,-1);g.drawImage(texture,0,0,w,h)
      }
      g.restore()
      g.lineWidth=(chosen&&pieces.length>1?1.5:.9)/s
      g.strokeStyle=chosen&&pieces.length>1&&!solo?'#ffe8ae':choice===2?'#8a2621':'rgba(49,39,27,.4)'
      g.stroke(p.path)
   }
   if(!solo)for(let j=0;j<pieces.length;j++)if(j!==selected)drawPart(pieces[j],false)
   if(pieces[selected])drawPart(pieces[selected],true)
   if($('net').checked){
      wire??=getWire();g.strokeStyle='#f6ecc0ac';g.lineWidth=.72/s;g.stroke(wire)
   }
   function ink(lines,mask){
      if(!lines.length)return
      const path=new Path2D()
      for(const seg of lines){
         path.moveTo(...seg[0]);for(let i=1;i<seg.length;i++)path.lineTo(...seg[i])
      }
      g.save();g.lineJoin='round'
      if(mask)g.setLineDash([5/s,3/s])
      g.lineWidth=(mask?3.2:3.4)/s;g.strokeStyle=mask?'rgba(49,41,23,.42)':'#4b3020b8';g.stroke(path)
      g.lineWidth=(mask?1.55:1.9)/s;g.strokeStyle=mask?'#fffbde':'#ffd577';g.stroke(path);g.restore()
      if(!mask){
         const a=lines.at(-1).at(-1)
         g.beginPath();g.arc(...a,4/s,0,TAU);g.fillStyle='#fff9e2';g.fill()
      }
   }
   if($('guide').checked&&!solo)ink(pattern,true)
   if(edit)ink(symmetry(edit.p),false)
   if(auto)ink(auto.paths,false)
   g.restore()
 }
 function symmetry(p){return reflections(p,w,h,choice===2&&$('mirror').checked?8:1)}
 const uv=e=>{let r=flat.getBoundingClientRect();return [(e.clientX-r.left-ox)/s,(oy-e.clientY+r.top)/s]}
 function setTool(which){
   tool=which
   if(tool==='draw')$('solo').checked=false
   wire=null;syncUi();paint()
 }
 flat.onpointerdown=e=>{
   if(auto||edit||e.button!==0)return
   const p=uv(e)
   if(tool==='choose'){
      const i=pick(...p)
      if(i>=0){selected=i;selectedAnchor=p;wire=null;syncUi();paint()}
      else toast($('solo').checked?'取消「只看选片」可选其他裁片':'请点到裁片内')
      return
   }
   edit={id:e.pointerId,p:[p]};flat.setPointerCapture(e.pointerId);paint()
 }
 flat.onpointermove=e=>{
   if(edit?.id!==e.pointerId)return
   const p=uv(e),a=edit.p.at(-1)
   if(Math.hypot(p[0]-a[0],p[1]-a[1])*s<4)return
   edit.p.push(p);paint()
 }
 flat.onpointerup=e=>{
   if(edit?.id!==e.pointerId)return
   const points=edit.p;edit=null
   let last=uv(e),a=points[0],b=points.at(-1)
   if(points.length>=4&&Math.hypot(last[0]-a[0],last[1]-a[1])*s<12)last=a
   if(Math.hypot(last[0]-b[0],last[1]-b[1])*s>.15)points.push(last)
   if(points.length===1){setTool('choose');const i=pick(...last);if(i>=0){selected=i;selectedAnchor=last};syncUi();paint();return}
   complete(symmetry(points))
 }
 flat.onpointercancel=flat.onlostpointercapture=()=>{if(edit){edit=null;syncUi();paint()}}
 function exportPattern(){
    let p=pieces[selected]
    const mm=x=>+(x*1000).toFixed(4)
    const x=mm(p.maxX-p.minX),y=mm(p.maxY-p.minY)
    const edges=p.loops.map(line=>'M'+line.map(([a,b])=>mm(a-p.minX)+' '+mm(p.maxY-b)).join(' L')+' Z').join(' ')
    const data='<svg xmlns="http://www.w3.org/2000/svg" width="'+x+'mm" height="'+y+'mm" viewBox="0 0 '+x+' '+y+'"><title>ThreadFit pattern '+(selected+1)+'</title><path d="'+edges+'" fill="'+(choice===2?'#b72d25':'#265d51')+'" fill-rule="evenodd" /></svg>'
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data],{type:'image/svg+xml;charset=utf-8'}))
    a.download='ThreadFit-'+['衣片','绣布','窗花','裁片'][choice]+'-'+(selected+1)+'.svg';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
 }
 let raf=0
 function drawLive(){
    if(!preview||!renderer)return
    const n=c.cut_count(0),t=c.cut_count(1)
    const a=(k,n,T=Float32Array)=>new T(c.memory.buffer,c.cut_view(k),n)
    const pos=a(0,n*3)
    renderer.update({pos,uv:a(1,n*2),idx:a(2,t*3,Uint32Array),edges:a(4,c.cut_count(5)*2,Uint32Array),pin:a(6,n,Uint32Array),ver:c.cut_count(6),width:w,height:h,generation:version,table:true})
    const a0=W/H,eye=[Math.sin(az)*Math.cos(el),-Math.cos(az)*Math.cos(el),Math.sin(el)],right=[Math.cos(az),Math.sin(az),0],up=cross(eye,right)
    const current=pieces[selected],x=current.maxX-current.minX,z=current.maxY-current.minY
    const size=(released?Math.max(2.18,1.35*x/a0):Math.max(.50,z*1.5,1.32*x/a0,1.2*x))/zoom
    const focus=[0,0,released?.79:1.65-z*.56]
    renderer.render({eye,right,up,focus,w:size*a0,h:size},{support:!released,wire:$('net').checked})
 }
 function play(t){
    if(!preview)return
    let dt=clamp((t-lastT)*.001,0,.084);lastT=t
    if(!wait){
       buffer=Math.min(.08,buffer+dt)
       let steps=0
       while(buffer>=1/60&&steps<3){
          const wind=+$('air').value,now=performance.now()
          const ret=c.cut_step(wind*.35,wind*.93675,0)
          rcost.push(performance.now()-now)
          if(rcost.length>50)rcost.shift()
          if(ret!==1){wait=true;toast('选片解算失败，请重试');break}
          buffer-=1/60;steps++
       }
       if(steps){
          $('clock').textContent=(rcost.reduce((a,b)=>a+b,0)/rcost.length).toFixed(2)+' ms'
          drawLive()
       }
    }
    raf=requestAnimationFrame(play)
 }
 function lift(){
    if(auto||choice===2)return
    renderer??=makeRenderer(c)
    c.cut_rod(0,0,0,0,0)
    const a=materials[stock].physics,b=a.compliance
    if(!c.cut_material(a.gsm,a.air,a.tangent,a.damping,a.friction,a.free_gap_mm,b.warp,b.weft,b.shear,b.bend))throw Error('面料数据无效')
    const n=c.table_take(selected)
    if(n<=0){toast('请先选择一片有面积的布');return}
    renderer.print(stock);version++
    released=wait=false;preview=true;buffer=0;rcost=[]
    az=.21;el=.22;zoom=1
    syncUi();resize();lastT=performance.now();cancelAnimationFrame(raf);raf=requestAnimationFrame(play)
 }
 function back(){
    preview=false;cancelAnimationFrame(raf);syncUi();resize()
 }
 function undo(){
    if(preview||edit||auto||!history.length)return
    history.pop();restore();$('solo').checked=false;selectedAnchor=null
    setTool('draw')
 }
 for(let [i,m] of materials.entries())$('stock').add(new Option(m.name+'　·　'+m.physics.gsm+' g/m²',i))
 for(let b of $('styles').children)b.onclick=()=>reset(+b.dataset.kind)
 $('stock').onchange=e=>{stock=e.target.selectedIndex;texture=textile(stock);paint()}
 $('clear').onclick=()=>{const a=stock;reset();if(choice!==2&&stock!==a){stock=a;$('stock').selectedIndex=a;texture=textile(a);paint()}}
 $('guide').onchange=paint
 $('net').onchange=()=>preview?drawLive():paint()
 $('solo').onchange=()=>{wire=null;if($('solo').checked)setTool('choose');else paint()}
 $('example').onclick=example;$('try').onclick=$('redo').onclick=lift;$('return').onclick=back
 $('draw').onclick=()=>setTool('draw');$('choose').onclick=()=>setTool('choose')
 $('undo').onclick=undo;$('svg').onclick=exportPattern
 $('pause').onclick=()=>{wait=!wait;buffer=0;syncUi()}
 $('letGo').onclick=()=>{c.cut_release();released=true;wait=false;zoom=1;syncUi();drawLive()}
 $('air').oninput=()=>{$('airRead').textContent=(+$('air').value).toFixed(1)+' m/s'}
 canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);orbit=[e.clientX,e.clientY]}
 canvas.onpointermove=e=>{
    if(!orbit)return
    az-=(e.clientX-orbit[0])*.009;el=clamp(el+(e.clientY-orbit[1])*.009,-.23,1.5)
    orbit=[e.clientX,e.clientY];drawLive()
 }
 canvas.onlostpointercapture=canvas.onpointerup=canvas.onpointercancel=()=>orbit=null
 canvas.onwheel=e=>{e.preventDefault();zoom=clamp(zoom*Math.exp(-.001*e.deltaY),.5,4);drawLive()}
 window.addEventListener('resize',resize)
 window.addEventListener('keydown',e=>{
   if((e.ctrlKey||e.metaKey)&&e.code==='KeyZ'){e.preventDefault();undo()}
   if(e.code==='Escape'){if(preview)back();else{edit=null;if(auto){auto=null;restore()}syncUi();paint()}}
 })
 reset(0)
 window.patternDesk={c,get shapes(){return pieces},get selected(){return selected},get working(){return !!auto},get live(){return preview},get xy(){return [ox,oy,s,w,h]},get cost(){return rcost.slice()}}
}
function failed(e){$('error').textContent=e.message||String(e);console.error(e)}
window.addEventListener('error',e=>$('error').textContent=e.message)
mountDesk().catch(failed)
