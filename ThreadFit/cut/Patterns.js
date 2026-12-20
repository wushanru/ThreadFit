// Closed contours in metres. Local origin is the bottom left of the sheet.
function patternSet(choice,w,h){
 const tau=2*Math.PI,at=(x,y)=>[x*w,y*h]
 const radial=(turn,r,a)=>at(.5+Math.cos(turn)*r-Math.sin(turn)*a,.5+Math.sin(turn)*r+Math.cos(turn)*a)
 function path(n,f){return Array.from({length:n},(_,i)=>f(tau*i/n,i/n))}
 function loop(p){return p.concat([p[0]])}
 if(choice===0){
   // A single blouse panel with a curved neckline and a cut-on short sleeve.
   const p=[at(.419,.866)]
   const bez=(a,b,c,d,e,f,n=8)=>{
     const x=p.at(-1)
     for(let i=1;i<=n;i++){const t=i/n,u=1-t
        p.push([x[0]*u**3+w*t*(3*a*u*u+3*c*u*t+e*t*t),x[1]*u**3+h*t*(3*b*u*u+3*d*u*t+f*t*t)])}
   }
   bez(.417,.746,.583,.746,.581,.866,18)
   bez(.646,.853,.697,.818,.742,.804,6)
   p.push(at(.935,.744),at(.881,.544),at(.756,.58))
   bez(.678,.60,.69,.493,.704,.41,9)
   p.push(at(.759,.139))
   bez(.635,.106,.365,.106,.241,.139,21)
   p.push(at(.296,.41))
   bez(.31,.493,.322,.60,.244,.58,9)
   p.push(at(.119,.544),at(.065,.744),at(.258,.804))
   bez(.303,.818,.354,.853,.419,.866,6)
   p[p.length-1]=p[0]
   return [p]
 }
 if(choice===1){
   return [loop(path(160,t=>{
       const r=.354+.026*Math.cos(12*t)+.008*Math.cos(24*t)
       return at(.5+Math.cos(t)*r*h/w,.5+Math.sin(t)*r)
   }))]
 }
 if(choice!==2)return []
 const lines=[loop(path(160,t=>radial(t,.433+.027*Math.cos(8*t),0)))]
 const almond=(phi,r0,r1,b,wave)=>loop(path(26,t=>{
   const u=(1-Math.cos(t))*.5
   return radial(phi,r0+(r1-r0)*u,b*Math.sin(t)*(.6+.57*u)+wave*u*(1-u))
 }))
 lines.push(loop(path(26,t=>radial(t,.045+.007*Math.cos(8*t),0))))
 for(let k=0;k<8;k++){
    const a=tau*k/8
    lines.push(almond(a,.089,.314,.038,.055))
    lines.push(almond(a+tau/16,.167,.366,.039,.055))
    lines.push(loop(path(14,t=>radial(a,.378+.024*Math.cos(t),.024*Math.sin(t)))))
 }
 return lines
}
function reflections(points,w,h,times=1){
 if(times<=1)return [points]
 return Array.from({length:times},(_,i)=>{
    const a=(i>>1)*4*Math.PI/times,c=Math.cos(a),s=Math.sin(a)
    return points.map(([u,v])=>{let x=u-w*.5,y=(v-h*.5)*(i%2?-1:1);return [w*.5+c*x-s*y,h*.5+s*x+c*y]})
 })
}
