// Procedural textile print. Surface shading, grain and grazing sheen are added in the shader.
const palette=['#28776f','#ad3427','#245a71','#b0844d','#344b74','#693a4b','#557673','#93412c','#54495d']
function textile(index){
 const el=document.createElement('canvas'),g=el.getContext('2d')
 el.width=2048;el.height=2048
 let seed=425
 function random(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
 g.scale(2.048,2.048);g.lineCap='round';g.lineJoin='round'
 const gold='#f1c36f',pale='#ffe6a0',dark='#532419',cream='#ffecd1',rust='#ce743b'
 function line(d,col,w=1,fill=null){
    const p=new Path2D(d);if(fill){g.fillStyle=fill;g.fill(p)}
    if(w){g.lineWidth=w;g.strokeStyle=col;g.stroke(p)}
 }
 function oval(x,y,r,s,col,fill,angle=0,w=1){
    g.beginPath();g.ellipse(x,y,r,s,angle,0,TAU);if(fill){g.fillStyle=fill;g.fill()}
    if(col){g.strokeStyle=col;g.lineWidth=w;g.stroke()}
 }
 function local(x,y,size,a,fn){g.save();g.translate(x,y);g.rotate(a);g.scale(size,size);fn();g.restore()}
 function flower(x,y,size,a,bright){
   local(x,y,size,a,()=>{
    for(let k=0;k<5;k++){
      g.rotate(TAU/5)
      line('M0 2C-7 -2 -19 -19 -10 -26Q-5 -30 0 -27Q6 -31 11 -25C18 -18 9 -3 0 2',bright?gold:pale,1.15,bright?cream:'#8a2924')
      for(let j=-2;j<=2;j++)line('M0 0Q'+j*3+' -8 '+j*3.9+' -19',bright?'#e4b58b':rust,.65)
    }
    oval(0,0,5.3,5.3,null,gold)
    for(let k=0;k<16;k++){
      g.rotate(TAU/16)
      const r=7+random()*6
      line('M0 0L0 '+r,dark,.63);oval(0,r,1,1,null,bright?rust:pale)
    }
   })
 }
 function leaf(x,y,size,a,base){
   local(x,y,size,a,()=>{
     line('M0 0 Q-18 -25 8 -60 Q24 -26 0 0',gold,1.2,base)
     line('M0 0 Q1 -25 8 -58',gold,.9)
     for(let j=1;j<8;j++){
         let t=j/8
         line('M'+t*t*8+' '+(-t*56)+'l'+(8*Math.sin(t*PI))+' -10',gold,.7)
         line('M'+t*t*8+' '+(-t*56)+'l'+(-8*Math.sin(t*PI))+' -9',gold,.7)
     }
   })
 }
 function cloud(x,y,size){
    local(x,y,size,0,()=>{
      const d='M-95 0H26C60 0 63 -37 41 -37C13 -37 23 -9 35 -15Q46 -20 38 -26M-43 0C-57 -32 -25 -38 -14 -23C-9 -70 39 -55 33 -36M-53 9H77C88 9 89 -5 75 -5H47M-93 18H23'
      line(d,gold,1.8)
    })
 }
 g.fillStyle=palette[index];g.fillRect(0,0,1000,1000)
 g.globalAlpha=.105
 for(let j=-1;j<13;j++)for(let k=-1;k<13;k++){
    let x=k*92+(j&1)*46,y=j*84
    local(x,y,1,0,()=>{
       for(let a=0;a<4;a++){g.rotate(PI*.5);line('M0 0 C-22 -16 -12 -35 0 -42 C12 -35 22 -16 0 0M0 -8Q-9 -22 0 -31 Q9 -22 0 -8',pale,1)}
       oval(0,0,3,3,null,pale)
    })
 }
 g.globalAlpha=1
 for(let j=0;j<4;j++){
   g.save();g.translate(500,500);g.rotate(PI*.5*j);g.translate(-500,-500)
   g.fillStyle='#18040438';g.fillRect(0,0,1000,11)
   for(let [i,w] of [[12,3.5],[20,1],[27,1.6],[58,1],[64,3],[70,1]]){
      g.lineWidth=w;g.strokeStyle=gold;g.beginPath();g.moveTo(i,i);g.lineTo(1000-i,i);g.stroke()
   }
   for(let x=80;x<940;x+=24)local(x,42,1,0,()=>line('M-12 0L0 -10L12 0L0 10ZM-5 0L0 -4L5 0L0 4Z',gold,1.8))
   line('M73 118H110V88H88V111H121V70M70 130H136V70',gold,2)
   g.restore()
 }
 g.globalAlpha=.66
 ;[[203,232,.8],[750,184,.84],[819,319,.5],[213,592,.6],[779,701,.88],[605,828,.68],[300,774,.91],[847,526,.49]].forEach(v=>cloud(...v))
 g.globalAlpha=1
 local(500,494,1,0,()=>{
  g.scale(.89,1)
  for(let [r,w] of [[280,1.8],[273,5],[262,1]])oval(0,0,r,r,gold,null,0,w)
  for(let j=0;j<96;j++){g.rotate(TAU/96);oval(0,-267,1.5,1.5,null,pale)}
  g.globalAlpha=.075;oval(0,0,260,260,null,gold);g.globalAlpha=1
  g.save();g.beginPath();g.arc(0,0,259,0,TAU);g.clip()
  for(let j=0;j<35;j++){
    const a=(-80+j*10),b=Math.sqrt(259*259-a*a)
    g.globalAlpha=.28;line('M'+(-b)+' '+a+'H'+b,gold,.77);g.globalAlpha=1
  }
  oval(61,-82,81,81,pale,gold,0,2);oval(61,-82,90,90,gold,null,0,1.3)
  g.globalAlpha=.77
  for(let j=0;j<10;j++){
    let y=82+18*j
    line('M-280 '+y+'q56 -28 112 0t112 0t112 0t112 0t112 0',gold,1.65)
    line('M-280 '+(y+6)+'q56 -28 112 0t112 0t112 0t112 0t112 0',gold,.8)
  }
  g.restore();g.globalAlpha=1
  // Embroidered swallow
  const bird=(x,y,k,a)=>local(x,y,k,a,()=>{
    line('M-126 12Q-63 -6 -30 -16Q-62 -77 -45 -136Q-3 -65 53 -35Q85 -60 101 -38L136 -42L105 -29Q101 -12 74 -6Q52 9 -3 9Q-32 36 -99 49Q-66 22 -60 8Z',gold,1.7,'#342e29')
    line('M-65 4Q-38 -14 13 -11Q61 -32 88 -20Q60 9 -6 5L-93 44Q-51 15 -46 4Z',cream,1.4,cream)
    line('M-13 0Q69 -24 178 97Q99 68 46 72Q19 59 -13 0Z',gold,2,'#47372d')
    for(let i=0;i<6;i++){
      line('M10 7Q'+(58-i*6)+' '+(4+i*7)+' '+(163-i*18)+' '+(89-i*4),gold,.95)
      line('M24 -31Q'+(-14-i*6)+' -50 '+(-43-i*1.1)+' '+(-123+i*14),gold,.95)
    }
    oval(90,-39,2.35,2.35,null,pale)
  })
  bird(37,-30,.88,-.18);bird(120,-166,.34,.06)
 })
 const brown='#532f22'
 line('M65 902Q170 733 264 697Q337 597 330 534L348 420L344 530L314 648L406 601L264 714L166 796L110 902Z',gold,1.6,brown)
 for(const b of ['M142 806Q211 688 157 555M177 663L120 627','M240 717Q321 692 423 724L497 718M416 722L463 689','M327 544Q263 496 215 418M313 533L263 541','M308 629Q361 537 441 525','M345 448L397 394'])line(b,brown,5)
 ;[[138,831,1.1,-1],[168,759,.9,-.5],[167,680,.67,.52],[283,707,1.1,2.55],[399,714,.62,2.15],[325,518,.73,-.26],[348,581,.7,.2],[273,486,.65,-.2],[362,421,.56,.05]].forEach(v=>leaf(...v,'#38584e'))
 ;[[173,746,1.27],[225,711,.67],[135,633,.9],[162,574,.74],[265,714,1.15],[331,698,.63],[390,712,.82],[455,695,.86],[497,717,.38],[313,619,1.34],[318,560,.8],[394,538,.83],[435,526,.45],[332,475,1.23],[275,500,.8],[239,451,.63],[219,419,.44],[392,398,.53],[267,541,.65],[129,833,.72]].forEach((v,j)=>flower(...v,random()*TAU,j%4!==1))
 local(818,831,.82,-.6,()=>{
   leaf(-2,12,.85,.72,brown);leaf(-13,-18,.7,-.24,'#38584e')
   flower(-11,-12,.95,1,true);flower(44,-42,.68,.2,false)
 })
 g.globalAlpha=.5
 for(let j=0;j<140;j++){
   let x=95+810*random(),y=95+810*random()
   if(Math.hypot(x-510,y-480)<195)continue
   oval(x,y,.7+random()*2,.75+random()*1.8,null,pale,TAU*random())
 }
 return el
}
