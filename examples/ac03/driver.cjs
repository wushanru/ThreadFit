// The example uses the AC03 adapter, not the generic Panel ABI.
// Feed one tick per 1/60 s. Publish the final pose at display rate.
'use strict'
const TRACK={
  "0": {
    "n": 15372,
    "type": 4,
    "frames": 206
  },
  "1": {
    "n": 34128,
    "type": 4,
    "frames": 206
  },
  "2": {
    "n": 3948,
    "type": 4,
    "frames": 206
  },
  "3": {
    "n": 13232,
    "type": 2,
    "frames": 206
  },
  "4": {
    "n": 17102,
    "type": 2,
    "frames": 206
  },
  "5": {
    "n": 26205,
    "type": 4,
    "frames": 206
  },
  "6": {
    "n": 5600,
    "type": 4,
    "frames": 206
  },
  "7": {
    "n": 4,
    "type": 4,
    "frames": 206
  },
  "8": {
    "n": 801,
    "type": 2,
    "frames": 206
  },
  "9": {
    "n": 34128,
    "type": 4,
    "frames": 112
  }
}
class ClothRuntime {
  static async load(bytes) {
    let api;
    const imports={wasi_snapshot_preview1:{random_get(p,n){
      // Used only by the WASI runtime during module startup.
      if(!api)return 1;
      for(let j=0;j<n;j+=65536)crypto.getRandomValues(new Uint8Array(api.memory.buffer,p+j,Math.min(n-j,65536)));
      return 0;
    }}};
    api=(await WebAssembly.instantiate(bytes,imports)).instance.exports;
    if(api._initialize)api._initialize();
    return api;
  }
  constructor(api,profile,mesh,substeps=4,hz=60){
    this.api=api;
    const copy=(bytes,fn)=>{
      const size=bytes.byteLength,p=api.fit_alloc(size);
      if(!p)throw Error('布料内存不足');
      try{new Uint8Array(api.memory.buffer,p,size).set(new Uint8Array(bytes));return fn(p,size)}
      finally{api.fit_free(p)}
    };
    this.h=copy(profile,(p,n)=>api.fit_open(p,n,substeps,0,hz));
    if(!this.h)throw Error('无法载入布料裁片');
    this.hz=hz;
    this.d=0;this.buf=0;
    this.parts=Array.from({length:api.fit_parts(this.h)},(_,i)=>({
      x:api.fit_xyz(this.h,i),dx:api.fit_motion(this.h,i),stats:api.fit_stats(this.h,i),
      count:api.fit_count(this.h,i),nodes:api.fit_nodes(this.h,i)
    }));
    if(mesh){
      this.d=copy(mesh,(p,n)=>api.fit_draw_open(this.h,p,n,0));
      if(!this.d){this.close();throw Error('网格与裁片版本不一致')}
      this.patches=Array.from({length:api.fit_draw_count(this.d)},(_,i)=>{
        const r=j=>api.fit_draw_read(this.d,i,j);
        return {id:i,group:r(0),part:r(1),n:r(2),count:r(3),tri:r(4),colors:r(5),uv:r(6),x:r(7),normal:r(8)};
      });
    }
    this.buf=api.fit_alloc(4*(10+8*64+4*7));
    if(!this.buf){this.close();throw Error('无法分配输入缓冲区')}
    // Use a stable 4 x 7 float array, independent of WASM memory growth.
    this.sources=null;
    this.input=new Float32Array([0,0,0,0,0,0,1,1,1,1]);
    this.view=null;
  }
  get memory(){return this.api.memory.buffer}
  read(p,n){return new Float32Array(this.memory,p,n)}
  reset(){this.api.fit_reset(this.h);this.refresh()}
  refresh(){if(this.d&&this.api.fit_draw_update(this.d,this.h)!==0)throw Error('绘制数据无效')}
  step(capsules=null){
    if(!this.h)throw Error('已释放布料实例');
    const n=capsules?capsules.length/8:0;
    if(!Number.isInteger(n)||n>64)throw Error('碰撞体参数错误');
    if(!this.view||this.view.buffer!==this.memory)this.view=this.read(this.buf,550);
    this.view.set(this.input,0);if(n)this.view.set(capsules,10);
    let err;
    if(this.sources){
      const amount=this.sources.length/7;
      if(!Number.isInteger(amount)||amount<1||amount>4)throw Error('风源参数错误');
      this.view.set(this.sources,522);
      err=this.api.fit_step_winds(this.h,this.buf,this.buf+40,n,this.buf+522*4,amount);
    }else err=this.api.fit_step(this.h,this.buf,this.buf+40,n);
    if(err!==0)throw Error('风场输入无效 '+err);
  }
  close(){
    if(this.buf)this.api.fit_free(this.buf);if(this.d)this.api.fit_draw_close(this.d);if(this.h)this.api.fit_close(this.h);
    this.h=this.d=this.buf=0;
  }
}
'use strict';
const TAU=2*Math.PI,bound=(n,a,b)=>Math.min(b,Math.max(a,n));
const ease=x=>(x=bound(x,0,1),x*x*(3-2*x));
const pairSpec=[[0,5,'裙 / 身体代理'],[0,6,'裙 / 鞋'],[0,1,'裙 / 外套'],[1,5,'外套 / 身体代理'],[1,4,'外套 / 中衣'],[4,5,'中衣 / 身体代理'],[2,0,'系带 / 裙'],[2,1,'系带 / 外套'],[2,5,'系带 / 身体代理']];
const zones=[[0,0,0,1],[0,0,3,-2.1],[0,0,-3,3.1],[-3.5,0,0,.5],[3.5,0,0,.5]];
const tints=['#20786d','#b46442','#586797','#937237'];
function decodeTrack(a,p,meta,raw,r){
 const B=new Uint8Array(raw),frame=meta.n*3,n=frame*meta.frames;
 const dst=a.read(p,n);
 if(!p||B.length!==n*meta.type)throw Error('动作数据不匹配');
 if(meta.type===4){
   const v=new Uint32Array(a.memory,p,n);
   for(let i=0;i<n;i++)v[i]=B[i]|B[n+i]<<8|B[2*n+i]<<16|B[3*n+i]<<24;
   for(let j=0;j<n;j+=frame)for(let i=j+3;i<j+frame;i++)v[i]+=v[i-3];
   for(let i=frame;i<n;i++)v[i]+=v[i-frame];
 }else{
   const rest=new Float32Array(r),last=new Int16Array(frame);
   for(let j=0;j<n;j+=frame)for(let i=0;i<frame;i++){
     const h=j+i; last[i]+=B[h]|B[n+h]<<8;dst[h]=rest[i]+last[i]/25000;
   }
 }
}
class StepGame{
 static async build(raw,rt,loader){
  const api=await rt.load(raw.wasm);
  const a=new rt(api,raw.profile,raw.mesh,4,60),g=new StepGame(a);
  for(let [k,m] of Object.entries(raw.track)){
    const p=api.ac_track(g.avatar,+k,m.n*m.frames);
    if(!p)throw Error('动作轨道 '+k+' 不兼容');
    decodeTrack(a,p,m,await loader('t'+k),m.type===2?await loader('r'+k):null);
    g.ptr.push(p);
  }
  g.reset();
  return g;
 }
 constructor(a){
   this.a=a;const api=this.api=a.api;
   this.avatar=api.ac_open(a.h,a.d);if(!this.avatar)throw Error('服装版本不匹配');
   this.inspect=api.verify_new();this.out=api.fit_alloc(1024*12);
   this.ptr=[];
   this.streams=tints.map((color,k)=>({speed:0,bearing:k*Math.PI/2,color,zone:0}));
   this.slot=0;this.useWind=this.useInertia=true;
   a.sources=new Float32Array(28);a.input[8]=1.38;
 }
 get wind(){return this.streams[this.slot].speed}
 set wind(n){this.streams[this.slot].speed=n}
 get bearing(){return this.streams[this.slot].bearing}
 set bearing(n){this.streams[this.slot].bearing=n}
 reset(){
   this.api.fit_reset(this.a.h);
   this.count=this.v=this.turn=this.yaw=this.x=this.y=this.fast=this.blend=this.goal=this.prevV=this.prevTurn=this.quiet=0;
   this.startV=this.startBlend=this.startFast=0;this.timer=18;this.duration=16;
   this.touch=null;this.awake=false;this.cycle=0;this.pressure=1;this.I=0;this.J=0;this.delta=0;
   this.tick(null,false,false);this.publish();
 }
 field(){
   let energy=0,x=0,y=0,ceiling=100,active=false;
   for(let i=0;i<4;i++){
     const f=this.streams[i],j=7*i,ang=f.bearing+this.yaw;
     const Z=zones[f.zone],A=this.a.sources;
     A[j]=Math.sin(ang)*f.speed;A[j+1]=Math.cos(ang)*f.speed;A[j+2]=0;
     A.set(Z,j+3);active||=f.speed>0;
     const t=ease(Z[2]*.9+Z[3]),v=f.speed*t;
     energy+=v*v;ceiling=Math.max(ceiling,v*v);x+=A[j]*t*v;y+=A[j+1]*t*v;
   }
   const scale=Math.sqrt(Math.min(1,ceiling/(energy||1))/(energy||1));
   this.ax=x*scale;this.ay=y*scale;
   this.relative=Math.hypot(this.ax,this.ay+(this.useWind?this.v:0));
   return active;
 }
 tick(heading,run,brake,spin=0){
   const t0=performance.now(),api=this.api,a=this.a,go=heading!==null&&!brake;
   let da=go?Math.atan2(Math.sin(heading-this.yaw),Math.cos(heading-this.yaw)):0;
   let turn=go?bound(13*da,-8.8,8.8):spin*6.4;
   this.turn=Math.abs(turn)<.001?0:turn;
   this.yaw+=this.turn/60;
   const target=go?(run?3.24:1.19):0;
   if(target!==this.goal||(brake&&this.duration!==8&&this.v>0)){
     this.startV=this.v;this.startBlend=this.blend;this.startFast=this.fast;
     this.goal=target;this.duration=brake?8:16;this.timer=0;
   }
   this.timer++;
   this.v=this.startV+(target-this.startV)*ease(this.timer/this.duration);
   this.blend=this.startBlend+(+go-this.startBlend)*ease(this.timer/16);
   this.fast=go?(this.startFast+(+run-this.startFast)*ease(this.timer/16)):this.startFast;
   if(this.blend>0){
     const cadence=2/93+(3/112-2/93)*this.fast;
     this.cycle=(this.cycle+cadence*Math.min(1,this.v/(1.19+2.05*this.fast)))%6;
     this.I=Math.round(this.cycle*93/2+17)%93;
     this.J=Math.round(this.cycle*112/3+12)%112;
   }else{this.cycle=0;this.fast=0}
   this.x+=Math.sin(this.yaw)*this.v/60;this.y-=Math.cos(this.yaw)*this.v/60;
   const ambient=this.field();
   const wr=this.fast*this.blend,ww=this.blend-wr;
   // The A pair differs only in its coat pressure. Remove the reference contribution
   // from the apparent flow before integrating the residual. Never change inertia input.
   const ref=this.useWind?Math.min(this.v,Math.max(0,this.v+this.ay)):0;
   const desired=(ref/3.24)**2;
   this.pressure+=.32*(desired-this.pressure);
   if(Math.abs(this.pressure-desired)<.0001||wr===0)this.pressure=desired;
   const covered=wr*ref;
   const changing=(this.blend>0&&this.blend<1)||(wr>0&&ww>0);
   const force=changing||ambient||(this.useWind&&(this.v-covered>.0001||this.turn!==0))||
     (this.useInertia&&(this.v!==this.prevV||this.turn!==0||this.prevTurn!==0));
   // Bypass only the secondary solver when unloaded. Its reference never stops moving.
   this.quiet=force?0:this.quiet+1;
   if(force)this.awake=true;
   if(this.awake&&this.quiet>=100){
     this.awake=false;this.delta=0;api.fit_reset(a.h);
   }
   api.fit_set_root_velocity(a.h,0,-this.v,0);api.fit_set_frame_spin(a.h,0,0,this.turn,0,0,0);
   api.fit_inertia(a.h,this.useInertia?.45:0,this.useInertia?.40:0);api.fit_motion_air(a.h,this.useWind?3:0);
   api.ac_pose(this.avatar,this.I,this.J,ww,wr,this.pressure,covered,+this.awake);
   const t1=performance.now();
   if(this.awake){
     a.step();
     if(this.quiet>52)this.delta=api.ac_settle(this.avatar,1-ease((this.quiet-52)/48));
   }
   this.prevV=this.v;this.prevTurn=this.turn;this.count++;
   const t2=performance.now();
   this.rigMs=t1-t0;this.solveMs=t2-t1;this.cpuMs=t2-t0;
 }
 publish(){
   const t=performance.now();this.api.ac_draw(this.avatar);this.meshMs=performance.now()-t;
 }
 probe(){
   let t0=performance.now(),api=this.api,h=this.inspect;
   for(let j of [0,1,2,4,5,6])api.verify_frame(h,this.avatar,j);
   const rows=pairSpec.map(([i,j,label])=>{
     const n=api.verify_pair(h,i,j,this.out,1024);
     return {i,j,label,n,points:n?this.a.read(this.out,Math.min(n,1024)*3).slice():[]};
   });
   if(this.checkSkin)rows.push(...this.checkSkin());
   return this.touch={rows,time:performance.now()-t0,count:this.count};
 }
}

module.exports = {ClothRuntime,StepGame,TRACK}
