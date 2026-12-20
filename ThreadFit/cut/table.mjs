import fs from 'node:fs'
import assert from 'node:assert/strict'
const {exports:c}=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(process.argv[2]||new URL('Cut.wasm',import.meta.url))),{wasi_snapshot_preview1:{random_get(p,n){crypto.getRandomValues(new Uint8Array(c.memory.buffer,p,n));return 0},proc_exit(){throw Error()}}})
c._initialize?.()
const init=(x=36,y=32,w=1.46,h=1.29)=>assert(c.cut_table(x,y,w,h)>0)
const cnt=k=>c.table_count(k)
const array=(k,n,T=Uint32Array)=>new T(c.memory.buffer,c.table_view(k),n)
const all=()=>{assert(c.table_commit()>=1); const n=cnt(0),t=cnt(1),parts=cnt(2),e=cnt(5)
 const p=array(1,n*2,Float32Array),tri=array(2,t*3),groups=array(3,n),boundary=array(4,e*2)
 const areas=new Array(parts).fill(0),used=new Uint8Array(n)
 let edges=new Map
 for(let i=0;i<t*3;i+=3){
    const [a,b,d]=tri.slice(i,i+3)
    assert(a<n&&b<n&&d<n)
    const area=.5*((p[2*b]-p[2*a])*(p[2*d+1]-p[2*a+1])-(p[2*d]-p[2*a])*(p[2*b+1]-p[2*a+1]))
    assert(area>=-2.e-10,'triangle '+i/3+' area '+area)
    assert.equal(groups[a],groups[b]);assert.equal(groups[b],groups[d])
    areas[groups[a]]+=area
    for(let j=0;j<3;j++){
      let a=tri[i+j],b=tri[i+(j+1)%3],k=Math.min(a,b)*65536+Math.max(a,b)
      used[a]=1;edges.set(k,(edges.get(k)||0)+1)
    }
 }
 for(let i=0;i<boundary.length;i+=2){
    let a=boundary[i],b=boundary[i+1],key=Math.min(a,b)*65536+Math.max(a,b)
    assert.equal(edges.get(key),1);edges.delete(key)
 }
 assert(used.every(x=>x));assert([...edges.values()].every(x=>x===2))
 return {n,t,e,parts,areas,group:groups.slice(),sum:areas.reduce((a,b)=>a+b)}
}
const results=[],one=(a,b)=>{
 let t=performance.now(),r=c.table_line(...a,...b),dt=performance.now()-t
 assert(r>=0,'error '+r+' from '+a+' to '+b)
 results.push(dt);return r
}
function path(points,close=false){
  for(let j=1;j<points.length;j++)one(points[j-1],points[j])
  if(close)one(points.at(-1),points[0])
}
init()
const orig=all()
assert.equal(orig.parts,1)
path([[0,.52],[.50,.52]])
assert.equal(all().parts,1)
one([.50,.52],[1.50,.52])
let p=all()
assert.equal(p.parts,2);assert(Math.abs(p.sum-orig.sum)<1.e-6)
path([[.03,.10],[.48,.08],[.49,.24],[.16,.25]],true)
assert.equal(all().parts,3)
console.log('PASS semi-cut, continuation, closed outline')
const set=[[[.13,.18],[.28,.18],[.28,.39],[.13,.39]],[[.8,.55],[.99,.55],[.99,.7],[.8,.7]]]
init(52,46)
for(const x of set)path(x,true)
p=all()
assert.equal(p.parts,3)
for(const a of [.15*.21,.19*.15])assert(p.areas.some(b=>Math.abs(b-a)<1e-6),'missing '+a)
const id=p.areas.indexOf(Math.min(...p.areas))
const before=JSON.stringify(p.areas)
assert(c.table_take(id)>0)
assert.equal(c.cut_count(2),1)
assert.equal(c.cut_count(0),p.group.filter(i=>i===id).length)
assert(Math.abs(c.cut_metric(0)-p.areas[id])<.000001)
assert(c.cut_release()>0)
for(let i=0;i<80;i++)assert.equal(c.cut_step(0,0,0),1)
const z=new Float32Array(c.memory.buffer,c.cut_view(0),3*c.cut_count(0))
assert(z.every(Number.isFinite))
assert(Math.min(...z.filter((v,k)=>k%3===2))<.02)
assert.equal(JSON.stringify(all().areas),before)
console.log('PASS pick just one pattern, simulate, drop, preserve remainder')
init(70,62)
results.length=0
const shapes=[]
for(let j=0;j<7;j++)for(let i=0;i<8;i++){
 const center=[.12+i*.173,.12+j*.17],points=[]
 for(let k=0;k<30;k++){
   let u=k*Math.PI/15,r=.058+.012*Math.cos(u*5)
   points.push([center[0]+Math.cos(u)*r,center[1]+Math.sin(u)*r])
 }
 shapes.push(points);path(points,true)
}
const t=performance.now(),done=c.table_commit(),finish=performance.now()-t
p=all()
console.log('56 closed patterns',done,p.parts,'area',p.sum,'points',p.n,'tri',p.t)
assert.equal(p.parts,57);assert(Math.abs(p.sum-orig.sum)<1e-5)
results.sort((a,b)=>a-b)
console.log('MS',JSON.stringify({count:results.length,avg:results.reduce((a,b)=>a+b)/results.length,p95:results[Math.floor(.95*results.length)],p99:results[Math.floor(.99*results.length)],max:results.at(-1),commit:finish}))
init()
assert.equal(c.table_line(0,0,NaN,1),-10)
assert.equal(c.table_take(-1),-1)
assert.equal(all().parts,1)
console.log('PASS bad inputs leave pattern intact')
