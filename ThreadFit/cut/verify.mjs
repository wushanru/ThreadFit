import fs from 'node:fs'
import assert from 'node:assert/strict'
const mod = new WebAssembly.Module(fs.readFileSync(process.argv[2]||new URL('Cut.wasm',import.meta.url)))
const {exports:c}=new WebAssembly.Instance(mod,{wasi_snapshot_preview1:{random_get(p,n){crypto.getRandomValues(new Uint8Array(c.memory.buffer,p,n));return 0},proc_exit(code){throw Error('exit '+code)}}})
c._initialize?.()
const f=(p,n)=>new Float32Array(c.memory.buffer,p,n), i=(p,n)=>new Int32Array(c.memory.buffer,p,n)
const blade=(ax,az,bx,bz)=>c.cut_line(ax,az,bx,bz,1,0,0,0,0,1)
function inspect(){
  const n=c.cut_count(0),nt=c.cut_count(1)
  const pos=f(c.cut_view(0),n*3).slice(), uv=f(c.cut_view(1),n*2).slice(),tri=i(c.cut_view(2),nt*3).slice()
  const edges = new Map(), used=new Set()
  let area=0
  for(let t=0;t<tri.length;t+=3){
    const [a,b,d]=tri.subarray(t,t+3)
    const a2=(uv[b*2]-uv[a*2])*(uv[d*2+1]-uv[a*2+1])-(uv[d*2]-uv[a*2])*(uv[b*2+1]-uv[a*2+1])
    assert(a2>0,'positive material area '+a2)
    area+=a2*.5
    for(let j=0;j<3;j++){
      let x=tri[t+j],y=tri[t+(j+1)%3]
      assert(x>=0&&x<n);used.add(x)
      const k=x<y?x+':'+y:y+':'+x
      edges.set(k,(edges.get(k)||0)+1)
    }
  }
  assert.equal(used.size,n)
  assert(pos.every(Number.isFinite))
  assert(Math.max(...edges.values())<=2)
  return {n,nt,area,pos,uv,tri,parts:c.cut_count(2),loose:c.cut_count(3),edges:edges.size}
}
function base(){assert(c.cut_grid(24,20,1.4,1.2,2.2,0)>0);return inspect()}
const sameArea=(a,b)=>assert(Math.abs(a.area-b.area)<2e-6,'rest area '+a.area+' '+b.area)
{
  const a=base()
  assert.equal(a.parts,1);assert.equal(a.loose,0)
  assert(blade(-.9,1.82,.07,1.61)>0)
  const b=inspect();sameArea(a,b);assert(b.n>a.n);assert.equal(b.parts,1)
  assert(blade(.07,1.61,.82,1.53)>0)
  const d=inspect();sameArea(a,d);assert.equal(d.parts,2);assert.equal(d.loose,1)
  console.log('PASS partial + continue',d.n,d.nt,d.parts)
}

function route(name,path,count,loose){
  const start=base()
  for(let k=1;k<path.length;k++){
    if(!path[k]||!path[k-1])continue
    const value=blade(...path[k-1],...path[k])
    assert(value>=0,name+' segment '+k+' failed '+value)
    sameArea(start,inspect())
  }
  const b=inspect()
  assert.equal(b.parts,count,name);assert.equal(b.loose,loose,name)
  console.log('PASS',name,b.n,b.nt,b.parts,b.loose)
}
route('grid horizontal+vertical',[[-1,1.6],[1,1.6],null,[0,2.4],[0,.8]],4,2)
route('isolated tips',[[.005,1.607],[.013,1.617]],1,0)
route('along part of one edge',[[.005,1.6],[.013,1.6]],1,0)
route('closed polygon',[[-.22,1.9],[.4,1.66],[.11,1.2],[-.22,1.9]],2,1)
route('oblique cross',[[-1,1.21],[1,1.91],null,[.85,1.19],[-.8,1.764]],4,3)
route('repeat same path',[[-1,1.55],[1,1.74],[-1,1.55]],2,1)
route('continuous curve',Array.from({length:57},(_,j)=>[(j-28)/36,1.63+Math.sin(j*.22)*.28]),2,1)
route('T-junction',[[-1,1.6],[1,1.6],null,[.3,1.6],[.28,.65]],3,2)
route('self cross',[[-1,1.2],[.51,1.95],[-.45,1.96],[.96,1.28]],3,2)
{
 const start=base(), log=[]
 let seed=173
 function rand(){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
 for(let k=0;k<20;k++){
   const t=performance.now()
   const changes=blade(-.8,1.03+rand()*1.13,.8,1.03+rand()*1.13)
   log.push(performance.now()-t)
   assert(changes>0,'slice '+k+' '+changes)
   sameArea(start,inspect())
 }
 const e=inspect();assert(e.parts>=21);console.log('PASS twenty strokes',e.n,e.nt,e.parts,e.edges,Math.max(...log).toFixed(2)+' ms peak',c.memory.buffer.byteLength)
}

const sample=(v,n)=>f(c.cut_view(v),n).slice()
const run=(steps,vx=0,vy=0,vz=0)=>{for(let k=0;k<steps;k++)assert.equal(c.cut_step(vx,vy,vz),1)}
{
  const init=base()
  c.cut_rod(0,0,.62,0,0)
  run(8,0,1.5)
  const p=inspect(),v=sample(5,p.n*3)
  assert(blade(-1,1.63,1,1.6)>0)
  const q=inspect()
  assert.deepEqual(q.pos.slice(0,p.pos.length),p.pos);assert.deepEqual(sample(5,p.n*3),v)
  const ids=i(c.cut_view(3),q.n).slice()
  const rem=ids[0],top=ids[init.n-1];assert.notEqual(rem,top)
  const before=q.pos[2]
  run(18)
  const r=inspect()
  assert(r.pos[2]<before-.24);assert.equal(r.pos[3*init.n-1],p.pos[3*init.n-1])
  const z=r.pos[2]+.31
  assert(blade(-.87,z,.91,z+.06)>0)
  const s=inspect();sameArea(init,s);assert.equal(s.parts,3)
  run(72)
  const a=inspect();let zmin=Infinity
  for(let k=2;k<a.pos.length;k+=3)zmin=Math.min(zmin,a.pos[k])
  assert(zmin>=-.00001&&zmin<.03);assert(a.pos[3*init.n-1]===p.pos[3*init.n-1])
  console.log('PASS release + air + re-cut moving fragment + floor',zmin)
}

const mesh=(sheets)=>{
  const data=[],tri=[]
  for(const sheet of sheets){
    const m=sheet.cols||14,n=sheet.rows||12,j=data.length/9
    for(let y=0;y<=n;y++)for(let x=0;x<=m;x++){
      const u=sheet.width*x/m,v=sheet.height*y/n
      data.push(...sheet.pos(u,v,x,y),u,v,...(sheet.vel||[0,0,0]),+(sheet.fix?.(x,y)||0))
      if(x&&y){
        const k=j+y*(m+1)+x,a=k-m-2
        tri.push(a,a+1,k,k,k-1,a)
      }
    }
  }
  assert(c.cut_stage(data.length/9,tri.length/3))
  f(c.cut_view(7),data.length).set(data)
  i(c.cut_view(8),tri.length).set(tri)
  assert.equal(c.cut_import(),1)
  return inspect()
}
{
 const horizontal=z=>({width:.84,height:.72,pos:(u,v)=>[u-.42,v-.36,z]})
 c.cut_rod(0,0,.6,0,0)
 mesh([{...horizontal(.72),fix:()=>1},horizontal(.99)])
 let count=0
 for(let j=0;j<42;j++){run(1);count+=c.cut_metric(5)}
 const s=inspect();let min=1e3,avg=0
 for(let j=s.n/2;j<s.n;j++){min=Math.min(min,s.pos[j*3+2]);avg+=s.pos[j*3+2]/(s.n/2)}
 assert(min>=.7199&&avg>.721&&avg<.75,'layers '+min+' '+avg)
 assert(count>0)
 console.log('PASS separate layers',count,min,avg)
 // Same panel folded back, no discontinuity in the rest pattern.
 mesh([{width:.84,height:1.56,rows:26,pos:(u,v)=>[u-.42,(v<.78?v:1.56-v)-.39,v<.78?.72:.72+Math.min(.12,(v-.72))],fix:(x,y)=>y<=12}])
 count=0
 for(let j=0;j<30;j++){run(1);count+=c.cut_metric(4)}
 const r=inspect()
 assert(count>0);assert(r.pos[3*r.n-1]>.69,'self '+r.pos[3*r.n-1]);console.log('PASS self contact',count)
}
{
 c.cut_rod(0,0,.72,.042,1.1)
 mesh([{width:1.1,height:1.18,cols:24,rows:28,pos:(u,v)=>[u-.55,.97*(v-.59),1.26+.2431*(v-.59)]}])
 let hit=0,min=1,skin=1
 const ids=i(c.cut_view(2),c.cut_count(1)*3).slice()
 const sub=(p,a,b)=>p[a]-p[b]
 for(let k=0;k<120;k++){
    run(1);hit+=c.cut_metric(6)
    const p=sample(0,c.cut_count(0)*3)
    for(let j=0;j<p.length;j+=3)min=Math.min(min,Math.hypot(p[j+1],p[j+2]-.72))
    for(let j=0;j<ids.length;j+=3){
      let sign=0
      for(let a=0;a<3;a++){
        const u=ids[j+a]*3+1,w=ids[j+(a+1)%3]*3+1, x=p[u],y=p[u+1]-.72, dx=sub(p,w,u),dy=sub(p,w+1,u+1)
        const t=Math.min(1,Math.max(0,-(x*dx+y*dy)/Math.max(1e-16,dx*dx+dy*dy)))
        skin=Math.min(skin,Math.hypot(x+dx*t,y+dy*t))
        sign+=Math.sign(x*dy-y*dx)
      }
      if(Math.abs(sign)===3)skin=0
    }
 }
 const s=inspect()
 assert(hit>0&&min>=.04198&&skin>=.04198,'rod penetration vertex '+min+' inside '+skin)
 console.log('drape',s.pos[2],s.pos[s.pos.length-1], Math.max(...s.pos.filter((x,k)=>k%3===2)),skin)
 assert(s.pos[2]<.61&&s.pos[s.pos.length-1]<.61&&Math.max(...s.pos.filter((x,k)=>k%3===2))>.74,'rod balance')
 console.log('PASS rail',hit,'min radius',min,'surface',skin)
}

{
  // A local impulse on one bank must not be transmitted through a severed link.
  c.cut_settings(5,5,0)
  c.cut_rod(0,0,0,0,0)
  function compare(kick){
    base();blade(-1,1.54,1,1.54)
    const n=c.cut_count(0),parts=i(c.cut_view(3),n).slice()
    if(kick)assert(c.cut_impulse(12,0,-3,0))
    run(12)
    const p=sample(0,3*n)
    return [p.filter((v,j)=>parts[j/3|0]===parts[0]),p.filter((v,j)=>parts[j/3|0]!==parts[0])]
  }
  const a=compare(false),b=compare(true)
  assert.deepEqual(a[1],b[1]);assert.notDeepEqual(a[0],b[0])
  console.log('PASS no coupling across severed seam')
  c.cut_settings(5,5,1)
}
function quant(list,p){return list.slice().sort((x,y)=>x-y)[Math.floor((list.length-1)*p)]}
function timing(a){
 const ms=x=>+x.toFixed(4)
 return {mean:ms(a.reduce((sum,x)=>sum+x,0)/a.length),p50:ms(quant(a,.5)),p95:ms(quant(a,.95)),peak:ms(Math.max(...a))}
}
if(process.argv.includes('--bench')){
  const profiles=JSON.parse(fs.readFileSync(new URL('../threadfit_materials/materials.json',import.meta.url))).materials
  const report={seed:173,minutesUTC:new Date().toISOString(),node:process.version,unit:'ms/step, 60Hz',cases:[]}
  for(const {id,physics:m} of profiles){
    const r=m.compliance
    c.cut_grid(32,28,1.46,1.29,2.09,.77)
    c.cut_material(m.gsm,m.air,m.tangent,m.damping,m.friction,m.free_gap_mm,r.warp,r.weft,r.shear,r.bend)
    c.cut_rod(0,.12,.54,.042,1.15)
    run(12,0,.7)
    const before=[],after=[],cuts=[],strain=[],events=[],vt=[]
    const start=inspect()
    let min=100,peak=0
    for(let k=0;k<180;k++){
      if([33,44,56,62].includes(k)){
        const cmd={33:[-.92,1.38,.87,1.49],44:[-.85,1.61,.87,1.9],56:[-.28,.08,.46,1.32],62:[.54,.06,-.32,1.27]}[k]
        const now=performance.now()
        const count=blade(...cmd);cuts.push(performance.now()-now)
        assert(count>=0,id+' cut failed '+count);sameArea(start,inspect())
        events.push([k,count,c.cut_count(0),c.cut_count(4),c.cut_count(2)])
      }
      const now=performance.now()
      run(1,.22,k<88?.7:-.6)
      const ms=performance.now()-now
      if(k<32)before.push(ms)
      if(k>=62)after.push(ms)
      for(let j=2,b=sample(0,3*c.cut_count(0));j<b.length;j+=3)min=Math.min(min,b[j])
      peak=Math.max(peak,c.cut_metric(2));strain.push(c.cut_metric(2))
      vt.push(c.cut_metric(4)+c.cut_metric(5))
    }
    assert(min>=-.0001);assert(c.cut_count(2)>=3)
    const end=inspect()
    report.cases.push({id,before:timing(before),after:timing(after),cuts:timing(cuts),events,peakStretch:peak,p95Stretch:quant(strain,.95),minZ:min,vertexFaceContacts:vt.reduce((a,b)=>a+b),memoryBytes:c.memory.buffer.byteLength,areaDelta:end.area-start.area})
    console.log(id,timing(before).mean,timing(after).mean,timing(cuts).peak,peak.toFixed(4),end.n,end.parts)
  }
  fs.writeFileSync(process.argv[process.argv.indexOf('--bench')+1],JSON.stringify(report,null,2))
}
