// Optional test using authorized local demo data. No downloads, no eval.
'use strict'
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict')
const {gunzipSync}=require('node:zlib')
const {ClothRuntime,StepGame,TRACK}=require('./driver.cjs')
const expected=require('./expected.json')
function source(input){
    const isDir=fs.statSync(input).isDirectory()
    const manifest=isDir?JSON.parse(fs.readFileSync(path.join(input,'manifest.json'),'utf8')).chunks:null
    const html=isDir?null:fs.readFileSync(input)
    return k=>{
        assert(Object.hasOwn(expected.resourceDigests,k))
        const bytes=isDir?Buffer.concat(manifest[k].map(([h,n])=>{
            assert(/^[a-f0-9]{64}$/.test(h))
            const p=fs.readFileSync(path.join(input,'data',h+'.bin'))
            assert.equal(p.length,n)
            return p
        })):(()=>{
            const tag='id="raw_'+k+'">',i=html.indexOf(tag)
            assert(i>=0,'Use a matching offline run.html or a local static directory')
            const end=html.indexOf('</script>',i)
            assert(end>i)
            return Buffer.from(html.subarray(i+tag.length,end).toString('ascii'),'base64')
        })()
        const raw=gunzipSync(bytes,{maxOutputLength:128*1024*1024})
        assert.equal(crypto.createHash('sha256').update(raw).digest('hex'),expected.resourceDigests[k],k)
        return Uint8Array.from(raw).buffer
    }
}
const sets={
 none:[],
 side:[[2,Math.PI/2,0]],
 front:[[5,0,0]],
 strong:[[10,.3,0]],
 multi:[[4,0,0],[5,1.6,1],[5,4.2,2],[3,6.22,4]]
};
function wind(o,id){
 const c=sets[id];o.streams.forEach((s,i)=>{const [speed,bearing,zone]=c[i]||[0,0,0];Object.assign(s,{speed,bearing,zone})})
}
function route(o,k,scale=1){
 let go=null,run=false,brake=false,spin=0,label,flow='side';
 if(k<100)label='stand';
 else if(k<230){label='walk';go=0}
 else if(k<390){label='run';go=0;run=true}
 else if(k<450){label='brake';brake=true}
 else if(k<610){label='turn';go=k<490?0:k<540?2.7:-.42;run=true}
 else if(k<790){label='multi';go=k<710?0:-2.43;run=true;flow='multi'}
 else if(k<880){label='spin';spin=k<830?.9:0;flow='front'}
 else if(k<1000){label='strong';go=0;run=true;flow='strong'}
 else if(k<1250){label='calmRun';go=0;run=true;flow='none'}
 else if(k<1340){label='calmStop';brake=true;flow='none'}
 else {label='calmIdle';flow='none'}
 wind(o,flow);if(scale!==1)o.streams.forEach(s=>s.speed*=scale);
 o.tick(go,run,brake,spin);o.publish();
 return label;
}


async function main(){
 if(!process.argv[2])throw Error('Pass the path to an authorized local run.html or static site directory. See README.')
 const get=source(process.argv[2])
 const o=await StepGame.build({wasm:get('wasm'),profile:get('profile'),track:TRACK,mesh:get('mesh')},ClothRuntime,get)
 const hash=crypto.createHash('sha256')
 const cases={}
 for(let i=0;i<expected.frames;i++){
    const label=route(o,i)
    cases[label]=(cases[label]||0)+1
    if(i%15===0)for(const j of expected.patches){
       const a=o.a.patches[j]
       for(const key of ['x','normal']) hash.update(Buffer.from(o.a.memory,a[key],a.n*12))
    }
 }
 assert.deepEqual(cases,expected.cases)
 const digest=hash.digest('hex')
 assert.equal(digest,expected.digestEvery15)
 console.log('PASS',expected.frames,'ticks. Sample digest every 15 ticks',digest)
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
