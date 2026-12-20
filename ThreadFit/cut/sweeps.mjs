import fs from 'node:fs'
import assert from 'node:assert/strict'
const {exports:c}=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(process.argv[2]||new URL('Cut.wasm',import.meta.url))),{wasi_snapshot_preview1:{random_get(p,n){crypto.getRandomValues(new Uint8Array(c.memory.buffer,p,n));return 0},proc_exit(){throw Error()}}})
c._initialize?.()
const mesh=k=>new Float32Array(c.memory.buffer,c.cut_view(k),c.cut_count(0)*3)
const profiles=JSON.parse(fs.readFileSync('../threadfit_materials/materials.json')).materials
assert.equal(typeof c.cut_feed,'function')
function test(sharp,mat=2,speed=.70,limit=.88,origin=-.88,level=1.446,slope=0){
 let a=profiles[mat].physics,b=a.compliance
 c.cut_material(a.gsm,a.air,a.tangent,a.damping,a.friction,a.free_gap_mm,b.warp,b.weft,b.shear,b.bend)
 c.cut_grid(36,32,1.46,1.29,2.09,.87)
 c.cut_tool(sharp,1)
 for(let i=0;i<35;i++)c.cut_step(0,0,0)
 let start=mesh(0).slice(),pos=origin,entry=null,dis=0,load=0,cuts=0,delay=0
 while(pos<limit-1.e-5){
  let next=Math.min(limit,pos+speed/60)
  let rc=c.cut_feed(pos,level+slope*pos,next,level+slope*next,1,0,0,0,0,1,1/60)
  assert(rc>=0,'feed '+rc)
  load=Math.max(load,c.cut_metric(8))
  if(rc){entry??=next-origin;cuts+=rc}
  assert.equal(c.cut_step(0,0,0),1)
  if(!entry){
   let p=mesh(0)
   for(let k=0;k<start.length;k+=3)if(Math.abs(start[k+2]-1.446)<.1)dis=Math.max(dis,Math.abs(p[k]-start[k]))
  }
  pos=next
 }
 c.cut_lift()
 if(!entry)assert.equal(c.cut_count(0),1221)
 const result={sharp,mat,speed,entry:entry?Math.round(entry*1000):Infinity,dragMm:+(1000*dis).toFixed(1),load:+load.toFixed(3),cuts,pieces:c.cut_count(2)}
 return result
}

const all=[]
let k=0, clean=0
for(const mat of [2,1,4])for(const sharp of [.68,.40,.94])for(const [spd,lvl,sl] of [[1.75,1.446,0],[3.3,1.462,-.4],[2.1,1.394,.25],[1.37,1.721,-.13],[.92,1.246,.072]]){
 let out=test(sharp,mat,spd,.91,-.91,lvl,sl)
 out.id=k++
 let n=c.cut_count(0),p=c.cut_count(2),a=new Array(p).fill(0),parts=new Int32Array(c.memory.buffer,c.cut_view(3),n),uv=new Float32Array(c.memory.buffer,c.cut_view(1),2*n),tri=new Int32Array(c.memory.buffer,c.cut_view(2),c.cut_count(1)*3)
 for(let j=0;j<tri.length;j+=3){
  let A=tri[j],B=tri[j+1],C=tri[j+2]
  a[parts[A]]+=Math.abs((uv[2*B]-uv[2*A])*(uv[2*C+1]-uv[2*A+1])-(uv[2*C]-uv[2*A])*(uv[2*B+1]-uv[2*A+1]))*.5
 }
 out.sizes=a.sort((x,y)=>y-x)
 all.push(out)
 if(p===2)clean++
 else console.log(out.id,mat,sharp,spd,'pieces',p,...out.sizes.map(x=>+x.toFixed(7)))
}
console.log('clean',clean,'of',all.length)
if(process.argv[3])fs.writeFileSync(process.argv[3],JSON.stringify(all))

assert.equal(clean,all.length)
