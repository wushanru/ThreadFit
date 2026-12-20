import fs from 'node:fs'
import assert from 'node:assert/strict'
const {exports:c}=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(process.argv[2]||new URL('Cut.wasm',import.meta.url))),{wasi_snapshot_preview1:{random_get(p,n){crypto.getRandomValues(new Uint8Array(c.memory.buffer,p,n));return 0},proc_exit(){throw Error()}}})
c._initialize?.()
const mesh=k=>new Float32Array(c.memory.buffer,c.cut_view(k),c.cut_count(0)*3)
const profiles=JSON.parse(fs.readFileSync('../threadfit_materials/materials.json')).materials
assert.equal(typeof c.cut_feed,'function')
function test(sharp,mat=2,speed=.70,limit=.295,origin=0){
 let a=profiles[mat].physics,b=a.compliance
 c.cut_material(a.gsm,a.air,a.tangent,a.damping,a.friction,a.free_gap_mm,b.warp,b.weft,b.shear,b.bend)
 c.cut_grid(36,32,1.46,1.29,2.09,.87)
 c.cut_tool(sharp,1)
 for(let i=0;i<35;i++)c.cut_step(0,0,0)
 let start=mesh(0).slice(),pos=origin,entry=null,dis=0,load=0,cuts=0,delay=0
 while(pos<limit-1.e-5){
  let next=Math.min(limit,pos+speed/60)
  let rc=c.cut_feed(pos,1.446,next,1.446,1,0,0,0,0,1,1/60)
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
 console.log(JSON.stringify(result));return result
}
const dull=test(0),worn=test(.21),home=test(.55),fresh=test(.93),silk=test(.55,1),denim=test(.55,4),fast=test(.55,2,2.4),slow=test(.55,2,.24)
assert(!dull.cuts&&dull.dragMm>8)
assert(worn.entry>home.entry&&home.entry>fresh.entry)
assert(home.entry<200&&home.dragMm>1)
assert(silk.entry<denim.entry)
assert(fast.entry<=slow.entry+20)
assert.equal(test(.68,2,1.75,.91,-.91).pieces,2)
console.log('PASS partial load, drag, release, sharpness, speed, materials, through-cut')
