import {createHash} from 'node:crypto'
import fs from 'node:fs'
import {performance} from 'node:perf_hooks'
const [wasm,output,scenario='ring',duration='240',mat='2']=process.argv.slice(2)
const {exports:c}=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(wasm)),{env:{nowtf:()=>performance.now()},wasi_snapshot_preview1:{random_get(p,n){crypto.getRandomValues(new Uint8Array(c.memory.buffer,p,n));return 0},proc_exit(code){throw Error('exit '+code)}}})
c._initialize?.()
const f=(p,n)=>new Float32Array(c.memory.buffer,p,n)
const profiles=JSON.parse(fs.readFileSync('../threadfit_materials/materials.json')).materials
const a=profiles[+mat].physics,b=a.compliance
c.cut_material(a.gsm,a.air,a.tangent,a.damping,a.friction,a.free_gap_mm,b.warp,b.weft,b.shear,b.bend)
c.cut_rod(0,0,.72,.042,1.12)
const body=()=>c.cut_grid(36,32,1.46,1.29,2.09,.87)
body();for(let j=0;j<40;j++)c.cut_step(0,0,0)
body();let matched=!['live','strip','rails'].includes(scenario); if(!matched)for(let j=0;j<12;j++)c.cut_step(0,0,0)
const rows=[],stats=[],cuts=[]
const count=k=>c.cut_count(k)
let last=null,prev=null,trace=[],lasts=[],jumps=[],bigs=[]
function life(p){
 if(!last || !prev || p.length!==last.length||last.length!==prev.length)return
 let max=0,rms=0,peak=0,count=0,i=0,z=0,head=0,roll=0
 for(let k=0;k<p.length;k+=3){
  let a=0,d=0
  for(let j=k;j<k+3;j++){a+=(p[j]-2*last[j]+prev[j])**2;d+=(p[j]-last[j])**2}
  if(a>peak){peak=a;i=k/3;z=p[k+2]}
  if(p[k+2]>1.95)head=Math.max(d,head)
  if(a>1.e-6)count++
  rms+=a
  max=Math.max(max,d)
 }
 const mm=a=>+(Math.sqrt(a)*1000).toFixed(3)
 trace.push([mm(max),mm(peak),mm(rms*3/p.length),count,i,+z.toFixed(3),mm(head),c.cut_count(8)])
}
function step(wind=0,phase='fall'){
 let t=performance.now()
 if(c.cut_step(0,wind,0)!==1)throw Error('step')
 let time=performance.now()-t
 const n=count(0),p=f(c.cut_view(0),3*n),vel=f(c.cut_view(5),3*n)
 let max=0,en=0,maxj=0,free=0,top=0,floor=0,rod=0,height=0
 for(let j=0;j<3*n;j+=3){
  const v=vel[j]**2+vel[j+1]**2+vel[j+2]**2
  if(!Number.isFinite(v))throw Error('nonfinite')
  en+=v; max=Math.max(max,v)
  if(p[j+2]>1.93)top=Math.max(top,v)
  if(p[j+2]<.09)floor=Math.max(floor,v)
  if(Math.abs(p[j+2]-.72)<.064)rod=Math.max(rod,v)
  if(last&&j<last.length)maxj=Math.max(maxj,(last[j]-p[j])**2+(last[j+1]-p[j+1])**2+(last[j+2]-p[j+2])**2)
 }
 life(p)
 prev=last;last=p.slice()
 const row={phase,time,n,parts:count(2),strain:c.cut_metric(2),peak:Math.sqrt(max),rms:Math.sqrt(en/n),jump:Math.sqrt(maxj)*1000,top:Math.sqrt(top),floor:Math.sqrt(floor),rod:Math.sqrt(rod),self:c.cut_metric(4),other:c.cut_metric(5),sleep:count(7),rest:count(8)}
 if(c.cut_timing)for(let [k,name] of ['forces','bend','stretch','selfMs','fix','limit','visits','iters','candidates','checks'].entries())row[name]=c.cut_timing(k)
 rows.push(row)
}
function cut(path,live=false){
 let tip=-1
 for(let i=1;i<path.length;i++){
  let a=path[i-1],b=path[i]
  if(tip>=0){let p=f(c.cut_view(0),3*count(0));a=[p[3*tip],p[3*tip+2]]}
  let t=performance.now(),rc=c.cut_continue(tip,...a,...b,1,0,0,0,0,1)
  const ms=performance.now()-t
  cuts.push({a,b,rc,ms,n:count(0),parts:count(2)})
  tip=-1
  if(rc>0){
   let p=f(c.cut_view(0),3*count(0)),best=.00024**2
   for(let k=0;k<count(0);k++){let d=(p[3*k]-b[0])**2+(p[3*k+2]-b[1])**2;if(d<best){best=d;tip=k}}
  }
  if(live)step(.8,'edit')
 }
}
const curve=(n,fn)=>Array.from({length:n+1},(_,j)=>fn(j/n*2*Math.PI,j/n))
if(scenario==='ring'||scenario==='live'||scenario==='pile'){
 let live=scenario==='live'
 cut(curve(86,(t,u)=>[.368*Math.cos(t*1.06)+.06*Math.cos(t*3.2),1.458+.274*Math.sin(t*1.06)+.028*Math.sin(t*7)]),live)
 cut(curve(41,(t,u)=>[-.72+1.51*u,1.003+.282*Math.sin(t*1.9)]),live)
 cut(curve(53,(t,u)=>[-.52+1.06*u,1.345+.442*Math.cos(t*2.1)]),live)
 if(scenario==='pile'){
   for(let j=0;j<9;j++)cut([[-.8,1.01+j*.118],[.8,1.934-j*.087]])
 }
}else if(scenario==='strip'){
 cut(curve(49,(t,u)=>[-.75+1.11*u,2.035+.025*Math.cos(3.44*t)]))
 cut(curve(64,(t,u)=>[.326-.217*u+.033*Math.sin(4.32*t),2.113-1.42*u]))
 cut(curve(20,(t,u)=>[.12+.17*u,1.03+.19*u]))
}else if(scenario==='rails'){
 cut([[-.9,2.013],[.96,2.048]])
}else if(scenario==='lines'){
 for(let j=0;j<12;j++)cut([[-.8,.913+j*.094],[.84,1.92-j*.076]])
}
const sum=(a,k)=>a.reduce((s,r)=>s+r[k],0)/a.length
const q=(a,k,t)=>a.map(r=>r[k]).sort((x,y)=>x-y)[Math.floor((a.length-1)*t)]
const n=x=>+x.toFixed(4)
function summary(a){
 if(!a.length)return{}
 return Object.fromEntries([...Object.keys(a[0]).filter(k=>typeof a[0][k]==='number').map(k=>[k,n(sum(a,k))]),...['time','ms','strain','jump'].filter(k=>k in a[0]).map(k=>[k+'99',n(q(a,k,.99))])])
}
let digest=createHash('sha256')
for(const [k,size] of [[0,count(0)*3],[1,count(0)*2],[2,count(1)*3],[5,count(0)*3],[6,count(0)]])
 digest.update(new Uint8Array(c.memory.buffer,c.cut_view(k),4*size))
const ident=digest.digest('hex')
for(let j=0;j<+duration;j++)step(j<50?.8:0,j<50?'wind':'calm')
const out={scenario,ident,matched,mat,duration,n:count(0),t:count(1),parts:count(2),loose:count(3),mem:c.memory.buffer.byteLength/1048576,errors:cuts.filter(x=>x.rc<0).length,knife:summary(cuts),all:summary(rows),end:summary(rows.slice(-60)),trace,cuts,rows}
fs.writeFileSync(output,JSON.stringify(out))
console.log(scenario,+mat,out.n,out.parts,out.errors,[out.all.time,out.all.time99,out.end.time,out.end.time99],ident.slice(0,10),'last disp. mm',out.end.jump,'rest',out.end.rest)
