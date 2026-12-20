import fs from 'node:fs'
import assert from 'node:assert/strict'
const {exports:c}=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(process.argv[2]||new URL('Cut.wasm',import.meta.url))),{wasi_snapshot_preview1:{random_get(p,n){crypto.getRandomValues(new Uint8Array(c.memory.buffer,p,n));return 0},proc_exit(){throw Error()}}})
c._initialize?.()
const f=(k=0)=>new Float32Array(c.memory.buffer,c.cut_view(k),3*c.cut_count(0))
const step=(n=1,w=0)=>{for(let j=0;j<n;j++)assert.equal(c.cut_step(0,w,0),1)}
const cut=(ax,ay,bx,by)=>c.cut_line(ax,ay,bx,by,1,0,0,0,0,1)
const n=k=>c.cut_count(k)
const log=(tag)=>console.log(tag,'pieces',n(2),'sleeping',n(7),'rest points',n(8),'active',n(0)-n(8))
c.cut_grid(28,26,1.2,1.2,2.16,0)
step(25)
assert(cut(-.82,2.033,.78,2.031)>0)
let first=-1
for(let k=1;k<=450;k++){
 step()
 if(n(7)>0&&first<0){first=k;log(k)}
 if(k==28)assert(f()[2]<.33,'the released panel must fall while the rail is stationary')
 if(n(7)==2)break
}
log('rest')
assert(first>0)
assert.equal(n(7),2)
assert.equal(n(8),n(0))
const zero=f().slice(),t=performance.now()
step(200)
console.log('asleep ms/step',(performance.now()-t)/200)
assert.deepEqual(f().slice(),zero)
assert.equal(c.cut_impulse(0,0,0,2.1),1)
step(2);assert.equal(n(7),1)
assert.equal(c.cut_impulse(0,0,2.1,0),1)
step(2);assert(Math.abs(f()[1]-zero[1])>.004,'tangent of folded stack can block a vertical impulse, check a transverse one')
log('impulse');assert.equal(n(7),1)
step(1,4);assert.equal(n(7),0)
step(80,4);assert.notDeepEqual(f().slice(),zero)
console.log('PASS separate contact islands, wake on impulse + wind')
c.cut_rod(0,0,.5,0,0)
c.cut_grid(15,15,.8,.9,1.4,0)
step(220);assert.equal(n(7),1)
c.cut_grip(0,-.2,.09,.74);step(2);assert.equal(n(7),0)
c.cut_grip(-1,0,0,0)
step(660);assert(n(7))
assert(cut(-1,1,1,.95)>0);assert.equal(n(7),0)
step(8);assert.equal(n(3),1)
console.log('PASS grip and re-cut wake')
c.cut_grid(32,28,1.2,1.2,2.16,0)
assert(cut(0,.8,0,2.6)>0);step(140)
assert.equal(n(2),2);assert.equal(n(7),2)
const oldPos=f().slice()
assert(cut(.07,1.39,.75,1.66)>0)
assert.equal(n(7),1,'a cut must not wake an unrelated sleeping panel')
const asleepPoints=n(8)
assert(asleepPoints>300)
// These two adjacent panels are separated by one cut. They initially
// exert no pressure, then the loosened right bank can hit the left.
step(4);assert.equal(n(7),1);assert.equal(c.cut_metric(5),0)
for(let j=0;j<oldPos.length;j+=3)if(oldPos[j]<-.05){
 assert.equal(f()[j+2],oldPos[j+2])
}
let hit=false
for(let i=0;i<15;i++){step();if(c.cut_metric(5)>0){hit=true;break}}
assert(hit&&n(7)===0,'contact with falling bank wakes the neighbour')
console.log('PASS contact wake',c.cut_metric(5))
c.cut_grid(32,28,1.2,1.2,2.16,0);step(150)
assert.equal(n(7),1)
assert.equal(c.cut_pin(28*33,-.59,.015,2.125),1);step()
assert.equal(n(7),0)
console.log('PASS preserve unrelated panel, then wake on pin motion',asleepPoints)

const xyz=[],tris=[]
for(const offset of [-.66,.26]){
 const base=xyz.length/9
 for(let j=0;j<=10;j++)for(let k=0;k<=10;k++){
   xyz.push(offset+k*.04,0,.64+j*.04,k*.04,j*.04,0,0,0,j===10?1:0)
   if(j&&k){let d=j*11+k+base;tris.push(d-12,d-11,d,d-12,d,d-1)}
 }
}
assert(c.cut_stage(xyz.length/9,tris.length/3))
new Float32Array(c.memory.buffer,c.cut_view(7),xyz.length).set(xyz)
new Uint32Array(c.memory.buffer,c.cut_view(8),tris.length).set(tris)
assert.equal(c.cut_import(),1);step(160)
assert.equal(n(7),2)
const beforePanel=f().slice(0,121*3)
assert(cut(.24,.76,.72,.76)>0)
assert.equal(n(7),1);assert.equal(n(8),121)
step(60);assert(n(7)>=1);assert.deepEqual(f().slice(0,121*3),beforePanel)
console.log('PASS retain fully separated island for 60 steps')
