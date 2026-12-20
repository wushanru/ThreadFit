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
const methods={}
for(let test=0;test<Number(process.argv[3]||110);test++){
 c.cut_grid(36,32,1.46,1.29,2.09,.87)
 c.cut_material(72,.219,.046,4.55,.14,5,.028,.043,.218,.46)
 for(let j=0;j<12;j++) c.cut_step(0,0,0)
 for(let j=0;j<29;j++) c.cut_step(0,.7,0)
 let tip=-1,last=-1.03,dt=0
 const project=x=>proj(x,0,1.455-.343*x)
 while(last<1.03){
    const x=last+.016+rand()*(last<-.27||last>.24?.024:.002)
    const p=f(c.cut_view(0),c.cut_count(0)*3)
    const a=tip<0?project(last):proj(...p.subarray(tip*3,tip*3+3)),b=project(x)
    const result=c.cut_continue(tip,...a,...b,...rt,...up)
    if(result<0){methods[result]=(methods[result]||0)+1}
    const q=f(c.cut_view(0),c.cut_count(0)*3)
    let min=.03
    tip=-1
    if(result>0)for(let j=0;j<q.length;j+=3){
       const v=proj(q[j],q[j+1],q[j+2]),r=Math.hypot(v[0]-b[0],v[1]-b[1])
       if(r<min){min=r;tip=j/3}
    }
    if(min>.00024)tip=-1
    const k=x<-.28||x>.24?.44:.31
    dt+=k
    while(dt>=1){dt--;c.cut_step(0,.7,0)}
    last=x
 }
 const r=c.cut_count(2)
 methods['parts'+r]=(methods['parts'+r]||0)+1
}
console.log(methods)

assert.deepEqual(methods,{parts2:Number(process.argv[3]||110)})
