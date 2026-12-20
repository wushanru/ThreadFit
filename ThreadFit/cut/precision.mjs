import fs from "node:fs"
import assert from "node:assert/strict"
export const presets=JSON.parse(fs.readFileSync(new URL('../threadfit_materials/materials.json',import.meta.url),'utf8')).materials
const module=new WebAssembly.Module(fs.readFileSync(process.env.CUT_FILE||new URL('Cut.wasm',import.meta.url)))
export function create(cfg){
 const {exports:c}=new WebAssembly.Instance(module,{wasi_snapshot_preview1:{
   random_get(p,n){crypto.getRandomValues(new Uint8Array(c.memory.buffer,p,n));return 0},
   proc_exit(code){throw new Error("WASI exit "+code)}
 }})
 c._initialize?.()
 const a=presets.find(b=>b.id===cfg.kind).physics,b=a.compliance
 assert.equal(c.cut_material(a.gsm,a.air,a.tangent,a.damping,a.friction,a.free_gap_mm,b.warp,b.weft,b.shear,b.bend),1)
 assert.equal(c.cut_settings(cfg.sub||12,cfg.pass||8,cfg.contact??2),1)
 c.cut_sleep(0)
 return c
}
export function init(c,u,location,velocity,pinned){
 const {W,H,nx,ny}=u;let nv=(nx+1)*(ny+1),nt=nx*ny*2
 assert.equal(c.cut_stage(nv,nt),1)
 const f=new Float32Array(c.memory.buffer,c.cut_view(7),nv*9)
 const t=new Int32Array(c.memory.buffer,c.cut_view(8),nt*3)
 let k=0
 for(let j=0;j<=ny;j++)for(let i=0;i<=nx;i++){
  const a=i/nx,b=j/ny,m=i+j*(nx+1)
  f.set([...location(a,b),a*W,b*H,...velocity(a,b),Number(pinned(i,j))],m*9)
  if(j===ny||i===nx)continue
  const l=m+nx+1
  t.set((i+j)%2?[m,m+1,l,m+1,l+1,l]:[m,m+1,l+1,m,l+1,l],k)
  k+=6
 }
 assert.equal(c.cut_import(),1)
}
export function get(c,k){
 let i=[3,2,3,1,2,3,1][k],n=k==2?1:k==4?5:0
 return new ([0,1,5].includes(k)?Float32Array:Int32Array)(c.memory.buffer,c.cut_view(k),c.cut_count(n)*i)
}
export function capture(c,fr){
 const x=get(c,0),v=get(c,5),id=get(c,3),n=c.cut_count(0),t=c.cut_count(1)
 const stats=Array.from({length:16},(_,i)=>c.cut_metric(i))
 const counts=Array.from({length:10},(_,i)=>c.cut_count(i))
 const r=Array.from({length:c.cut_count(2)},()=>({zmin:9,zmax:-10,sum:0,n:0,y:0,x:0,lo:9,hi:-9,peak:0}))
 for(let i=0;i<n;i++){
  const h=r[id[i]],k=i*3,z=x[k+2]
  h.zmin=Math.min(h.zmin,z);h.zmax=Math.max(h.zmax,z);h.sum+=z;h.n++;h.y+=x[k+1];h.x+=x[k]
  h.lo=Math.min(h.lo,x[k+1]);h.hi=Math.max(h.hi,x[k+1])
  h.peak=Math.max(h.peak,Math.hypot(v[k],v[k+1],v[k+2]))
 }
 for(let a of r){a.mean=a.sum/a.n;a.y/=a.n;a.x/=a.n}
 return {fr,n,t,r,stats,counts}
}
export function tape(out){
 const fd=out?fs.openSync(out+".bin","w"):null
 const frames=[];let topo=-1,count=0,ofs=0
 function save(v){
   if(!out)return
   const o=ofs;ofs+=v.byteLength
   const n=fs.writeSync(fd,Buffer.from(v.buffer,v.byteOffset,v.byteLength));assert.equal(n,v.byteLength)
   return [o,v.length]
 }
 function next(c,k,more={}){
   let info=capture(c,k)
   const z=c.cut_count(6)
   if(z!==topo){
     topo=z; info.start=[1,2,3,4,6].map(v=>save(get(c,v)))
     count++
   }
   Object.assign(info,more,{data:save(get(c,0))})
   frames.push(info)
   return info
 }
 function close(metadata){
   if(out){fs.closeSync(fd);fs.writeFileSync(out+".json",JSON.stringify({metadata,count,frames}))}
   return frames
 }
 return {next,close}
}

export function falling(options,out){
 const u=Object.assign({
    kind:'cotton',W:1.18,H:1.18,nx:36,ny:36,y0:.0,rx:0,ry:0,rz:1.04,rad:.024,rod:true,
    top:2.4,tilt:.52,vy:0.,vz:-.03,angle:0,swing:0,
    start:4,span:14,sharp:.79,force:1.15,bladeY:.21,slope:.04,
    wind:[0,0,0],length:180,sub:12,pass:8
 },options)
 let c=create(u),{next,close}=tape(out),bounds=0,first=-1,last=-1,split=-1
 const rx=u.tilt,tilt=Math.sin(rx),offset=Math.cos(rx)
 init(c,u,(a,b)=>[(a-.5)*u.W,u.y0+(b-.5)*u.H*offset,u.top+(b-.5)*u.H*tilt+u.angle*(a-.5)],
    (a,b)=>[0,u.vy,u.vz+u.swing*(a-.5)],()=>false)
 assert.equal(c.cut_rod(u.rx,u.ry,u.rz,u.rod?u.rad:0,.96),1)
 assert.equal(c.cut_tool(u.sharp,u.force),1)
 next(c,0)
 const p=t=>[u.W*1.26*(t-.5),u.bladeY+u.slope*(t-.5)]
 for(let i=1;i<=u.length;i++){
   let blade=null,cuts=0,ms=0
   if(i>=u.start&&i<u.start+u.span){
      for(let j=0;j<4;j++){
        const a=(i-u.start+j/4)/u.span,b=(i-u.start+(j+1)/4)/u.span
        let rc=c.cut_feed(...p(a),...p(b),1,0,0,0,1,0,1/240)
        assert.ok(rc>=0,'Cut failed '+i+' '+rc)
        if(rc){cuts+=rc;last=i;if(first<0)first=i}
        blade=p(b)
      }
   }
   if(i===u.start+u.span)c.cut_lift()
   const ts=performance.now();assert.equal(c.cut_step(...u.wind),1);ms=performance.now()-ts
   let info=next(c,i,{blade,cuts,ms})
   if(info.r.length>=2&&split<0)split=i
   if(info.stats[6]>0&&!bounds)bounds=i
 }
 const frames=close({u,first,last,split,bounds})
 let bottom=frames.at(-1).r.sort((a,b)=>b.n-a.n)
 const summary={first,last,split,rod:bounds,parts:bottom.length,area:Math.max(...frames.map(f=>Math.abs(f.stats[0]-frames[0].stats[0]))),
  high:bottom.map(b=>+b.zmax.toFixed(2)),low:bottom.map(b=>+b.zmin.toFixed(2)),peakStretch:+Math.max(...frames.map(f=>f.stats[2])).toFixed(4),lastSpeed:+bottom[0].peak.toFixed(3),ms:+(frames.reduce((s,q)=>s+(q.ms||0),0)/u.length).toFixed(2)}
 console.log(out||u.ry,JSON.stringify(summary))
 return frames
}

export const cases=[
 {ry:-.441},{ry:-.441,rod:false},
 {ry:-.411},{ry:-.471},
 {ry:-.441,slope:-.052,bladeY:.16},{ry:-.441,slope:.072,bladeY:.185,rod:false},
 {ry:-.426,tilt:.455},{ry:-.406,tilt:.47,rod:false},
 {ry:-.440,nx:42,ny:42},{ry:-.441,nx:31,ny:31,rod:false},
 {ry:-.315,kind:'linen'},{ry:-.315,kind:'linen',rod:false},
 {ry:-.457,kind:'silk'},{ry:-.386,kind:'silk',rod:false},
 {ry:-.305,kind:'denim'},{ry:-.305,kind:'denim',rod:false}
]
if(process.argv[1]?.endsWith('precision.mjs')){
 if(!process.argv[2])throw Error('node precision.mjs <fresh-output-directory> [--full]')
 const dir=process.argv[2]
 fs.mkdirSync(dir,{recursive:false})
 const n=process.argv.includes('--full')?cases.length:2
 for(let i=0;i<n;i++)falling({...cases[i],length:i<2?245:116},dir+'/cut4-'+i)
}
