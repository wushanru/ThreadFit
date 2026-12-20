import fs from 'node:fs'
import assert from 'node:assert/strict'
const mod = new WebAssembly.Module(fs.readFileSync(process.argv[2]||new URL('Cut.wasm',import.meta.url)))
const {exports:c}=new WebAssembly.Instance(mod,{wasi_snapshot_preview1:{random_get(p,n){crypto.getRandomValues(new Uint8Array(c.memory.buffer,p,n));return 0},proc_exit(code){throw Error('exit '+code)}}})
c._initialize?.()
const f=(p,n)=>new Float32Array(c.memory.buffer,p,n), i=(p,n)=>new Int32Array(c.memory.buffer,p,n)
let seed=177
const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
const eye=[Math.sin(-.115)*Math.cos(.202),-Math.cos(-.115)*Math.cos(.202),Math.sin(.202)]
const rt=[Math.cos(-.115),Math.sin(-.115),0]
const up=[-eye[2]*rt[1],eye[2]*rt[0],eye[0]*rt[1]-eye[1]*rt[0]]
const proj=(x,y,z)=>[x*rt[0]+y*rt[1],x*up[0]+y*up[1]+z*up[2]]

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
const materials=JSON.parse(fs.readFileSync('../threadfit_materials/materials.json')).materials
const project=x=>proj(x,0,1.455-.343*x)
let runs=0,problems=0
for(let mat=0;mat<9;mat++)for(let sharp of [0,.21,.40,.55,.93,1]){
 const a=materials[mat].physics,b=a.compliance
 c.cut_material(a.gsm,a.air,a.tangent,a.damping,a.friction,a.free_gap_mm,b.warp,b.weft,b.shear,b.bend)
 c.cut_grid(36,32,1.46,1.29,2.09,.87);c.cut_tool(sharp,1)
 for(let j=0;j<12;j++)c.cut_step(0,0,0)
 for(let j=1;j<=56;j++){
   feedDemo(j,project,(a,b,dt)=>assert(c.cut_feed(...a,...b,...rt,...up,dt)>=0))
   c.cut_step(0,.7,0)
 }
 c.cut_lift()
 let parts=c.cut_count(2)
 if(parts!==(sharp?2:1)){console.log('Unexpected split',mat,sharp,parts,c.cut_count(0));problems++}
 runs++
}
console.log('demo variants',runs,'faults',problems)
assert.equal(problems,0)
