const cp=require('fs'),{performance}=require('perf_hooks'),{exports:c}=new WebAssembly.Instance(new WebAssembly.Module(cp.readFileSync(process.argv[2]||'Cut.wasm')),{wasi_snapshot_preview1:{random_get(p,n){return 0},proc_exit(){throw Error()}}})
c._initialize?.()
const f=(k=0)=>new Float32Array(c.memory.buffer,c.cut_view(k),3*c.cut_count(0))
const profiles=JSON.parse(cp.readFileSync('../threadfit_materials/materials.json')).materials
function run(mat,id,travel,hold,xx=.57,y=.03,z=1.85,steps=420,mode=1,mu=-1,ns=5){
 const a=profiles[mat].physics,b=a.compliance;c.cut_material(a.gsm,a.air,a.tangent,a.damping,mu>=0?mu:a.friction,a.free_gap_mm,b.warp,b.weft,b.shear,b.bend)
 c.cut_rod(0,0,.72,.042,1.12);c.cut_grid(36,32,1.46,1.29,2.09,.87)
 c.cut_settings(ns,5,1)
 for(let j=0;j<55;j++)c.cut_step(0,0,0)
 let start=Array.from(f().slice(id*3,id*3+3)),marks=[]
 for(let j=0;j<travel+hold;j++){
  let g=Math.min(1,(j+1)/travel)
  c.cut_grip(id,...start.map((x,k)=>x+g*([xx,y,z][k]-x)));c.cut_step(0,0,0)
 }
 c.cut_grip(-1,0,0,0)
 for(let j=0;j<=steps;j++){
  if([0,60,steps].includes(j)){
   let p=f().slice(3*id,3*id+3),d=Math.hypot(...start.map((x,k)=>x-p[k]))
   marks.push([j,...Array.from(p,x=>+x.toFixed(3)),Math.round(d*1000),c.cut_metric(4),...crossing()])
  }
  c.cut_step(0,0,0)
 }
 if(marks[2][6]||marks[2][4]>90)throw Error('persistent self intersection or stuck corner '+JSON.stringify(marks))
 console.log(mat,id,travel,hold,marks.map(x=>[x[4],x[6]]).flat().join(" "),c.cut_count(7))
}
function crossing(){
 const n=c.cut_count(0),nt=c.cut_count(1),p=f(),idx=new Uint32Array(c.memory.buffer,c.cut_view(2),3*nt),uv=new Float32Array(c.memory.buffer,c.cut_view(1),2*n)
 const point=k=>Array.from(p.subarray(k*3,3*k+3))
 const cr=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
 const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]]
 const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
 const cells=new Map(),key=(x,y,z)=>1e6*x+1e3*y+z
 const visit=(a,b,d,cb)=>{
   for(let x=Math.floor(20*Math.min(a[0],b[0],d[0]));x<=20*Math.max(a[0],b[0],d[0]);x++)
   for(let y=Math.floor(20*Math.min(a[1],b[1],d[1]));y<=20*Math.max(a[1],b[1],d[1]);y++)
   for(let z=Math.floor(20*Math.min(a[2],b[2],d[2]));z<=20*Math.max(a[2],b[2],d[2]);z++) cb(key(x,y,z))
 }
 for(let j=0;j<idx.length;j+=3){
    let [a,b,d]=[point(idx[j]),point(idx[j+1]),point(idx[j+2])]
    visit(a,b,d,k=>{if(!cells.has(k))cells.set(k,[]);cells.get(k).push(j)})
 }
 let pairs=new Set(),visited=new Set(),worst=0
 for(let j=0;j<idx.length;j++){
  let k=idx[j],l=idx[j%3===2?j-2:j+1],lo=Math.min(k,l),hi=k+l-lo,id=lo*n+hi
  if(visited.has(id))continue;visited.add(id)
  let a=point(k),b=point(l),r=sub(b,a)
  visit(a,b,b,v=>{
   for(let t of (cells.get(v)||[])){
    let x=idx[t],y=idx[t+1],z=idx[t+2]
    if(x===k||x===l||y===k||y===l||z===k||z===l)continue
    let o=point(x),e1=sub(point(y),o),e2=sub(point(z),o)
    let h=cr(r,e2),D=dot(e1,h)
    if(Math.abs(D)<1e-13)continue
    let s=sub(a,o),u=dot(s,h)/D
    if(u<1.e-5||u>=.99999)continue
    let q=cr(s,e1),v=dot(r,q)/D
    if(v<1e-5||u+v>=.99999)continue
    let t0=dot(e2,q)/D
    if(t0<1e-5||t0>.99999)continue
    pairs.add(id*nt+t/3)
    worst=Math.max(worst,Math.min(t0,1-t0)*Math.sqrt(dot(r,r))*1000)
   }
  })
 }
 return [pairs.size,+worst.toFixed(2)]
}
let list=[[2,0,9,40],[2,36,9,40,-.57,.03,1.85],[2,0,13,42,.68,-.02,2.15],[1,0,9,40],[2,37*7,12,38,.56,-.06,2.04],[2,37*4,32,72,.64,.004,1.21],[1,36,24,75,-.62,.06,1.87],[2,0,12,19,.68,0,1.6],[4,0,8,44,.63,.06,2.14],[0,0,7,46,.51,.041,1.99]]
for(let args of list.slice(0,process.argv[3]?+process.argv[3]:10)){
 let [mat,id,tr,hold,x,y,z]=args
 run(mat,id,tr,hold,x,y,z,+(process.argv[4]||480))
}
