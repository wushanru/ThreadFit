function makeRenderer(api){
 const gl=canvas.getContext('webgl2',{alpha:false,antialias:true,preserveDrawingBuffer:true})
 if(!gl)throw Error('需要支持 WebGL 2 的浏览器，请打开硬件加速。')
 const vs='#version 300 es\n'+[
 'layout(location=0)in vec3 p;layout(location=1)in vec3 n;layout(location=2)in vec2 uv;',
 'uniform mat4 M,L;out vec3 P,N;out vec2 T;out vec4 S;',
 'void main(){P=p;N=n;T=uv;S=L*vec4(p,1.);gl_Position=M*vec4(p,1.);}'
 ].join('\n')
 const fs='#version 300 es\n'+[
 'precision highp float;precision highp sampler2DShadow;',
 'uniform sampler2D brocade;uniform sampler2DShadow shadow;uniform int kind;',
 'in vec3 P,N;in vec2 T;in vec4 S;out vec4 color;',
 'uniform vec3 dye,eye,sun;uniform float glossy;',
 'float noise(vec2 p){vec3 p3=fract(vec3(p.xyx)*.1031);p3+=dot(p3,p3.yzx+33.33);return fract((p3.x+p3.y)*p3.z);}',
 'float shade(float radius){',
 ' vec3 s=S.xyz*.5+.5;if(max(abs(s.x-.5),abs(s.y-.5))>.49)return 1.;',
 ' s.z-=kind==0?.00078:.0007;float k=0.;',
 ' for(int i=-2;i<=2;i++)for(int j=-2;j<=2;j++)k+=texture(shadow,s+vec3(vec2(i,j)*radius,0.));',
 ' return k*.04;}',
 'void main(){',
 ' if(kind>=4){color=vec4(dye,kind==4?.42:1.);return;}',
 ' vec3 n=normalize(N);if(dot(n,eye)<0.)n=-n;',
 ' float facing=clamp(dot(n,eye),0.,1.);',
 ' if(kind==2){',
 '   vec3 base=mix(vec3(.945,.933,.901),vec3(.865,.838,.783),smoothstep(-1.,3.8,P.y));',
 '   float sh=shade(.00155);',
 '   float grain=(noise(gl_FragCoord.xy)-.5)*.014;',
 '   color=vec4(base*(.83+.17*sh)-.038*min(1.,dot(P.xy,P.xy)*.14)+grain,1.);return;}',
 ' float sh=shade(.00059);float nd=dot(n,sun);',
 ' float k=.695+.096*n.z+(.286*max(0.,nd)+.066*abs(nd))*sh;',
 ' k+=.083*max(0.,dot(n,vec3(.7,-.58,.25)));',
 ' float rim=pow(1.-facing,3.);vec3 h=normalize(eye+sun);',
 ' float spec=pow(max(dot(n,h),0.),28.)*sh;',
 ' if(kind==0){',
 '   vec3 c=texture(brocade,T).rgb;',
 '   float weave=(noise(floor(T*vec2(2000.,1400.)))-.5)*.047;',
 '   float fiber=.5+.5*sin(1300.*T.x)*sin(1890.*T.y);',
 '   float metallic=smoothstep(.48,.89,c.g);',
 '   float sheen=(.25+.75*pow(max(0.,dot(h,n)),8.))*(.062+.088*glossy)*sh;',
 '   float glint=spec*(.11*glossy+.14*metallic)+rim*(.10+.08*glossy);',
 '   float contact=smoothstep(.001,.065,P.z);',
 '   vec3 col=c*(k+weave+.018*fiber)*(.79+.21*contact)+(glint+sheen)*vec3(1.,.82,.64);',
 '   color=vec4(col,1.);',
 ' }else{',
 '   float bark=kind==3?.067*(noise(floor(T*vec2(38.,210.)))-.5):0.;',
 '   float metal=kind==3?.08:.24;',
 '   color=vec4(dye*(k+bark)+(spec*metal+.04*rim)*vec3(1.,.91,.63),1.);',
 ' }',
 '}'].join('\n')
 function compile(typ,s){const sh=gl.createShader(typ);gl.shaderSource(sh,s);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));return sh}
 function program(v,f){let p=gl.createProgram();gl.attachShader(p,compile(gl.VERTEX_SHADER,v));gl.attachShader(p,compile(gl.FRAGMENT_SHADER,f));gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));return p}
 const pr=program(vs,fs),depth=program(vs,'#version 300 es\nprecision highp float;void main(){}')
 const U={};for(const k of ['M','L','brocade','shadow','kind','dye','eye','sun','glossy'])U[k]=gl.getUniformLocation(pr,k)
 const UM=gl.getUniformLocation(depth,'M'),sun=unit([-.62,-.77,1.1])
 const shadow=gl.createTexture(),target=gl.createFramebuffer(),size=2048
 gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,shadow)
 gl.texStorage2D(gl.TEXTURE_2D,1,gl.DEPTH_COMPONENT24,size,size)
 for(let k of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,k,gl.CLAMP_TO_EDGE)
 for(let k of [gl.TEXTURE_MAG_FILTER,gl.TEXTURE_MIN_FILTER])gl.texParameteri(gl.TEXTURE_2D,k,gl.LINEAR)
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_MODE,gl.COMPARE_REF_TO_TEXTURE)
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_FUNC,gl.LEQUAL)
 gl.bindFramebuffer(gl.FRAMEBUFFER,target)
 gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.TEXTURE_2D,shadow,0)
 gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE)
 if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('阴影缓冲初始化失败')
 gl.bindFramebuffer(gl.FRAMEBUFFER,null)
 const pattern=gl.createTexture();gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,pattern)
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR)
 for(let k of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,k,gl.CLAMP_TO_EDGE)
 const ext=gl.getExtension('EXT_texture_filter_anisotropic')
 if(ext)gl.texParameterf(gl.TEXTURE_2D,ext.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(8,gl.getParameter(ext.MAX_TEXTURE_MAX_ANISOTROPY_EXT)))
 gl.useProgram(pr);gl.uniform1i(U.brocade,0);gl.uniform1i(U.shadow,1)
 let look=1
 function print(m){look=m;gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,textile(m));gl.generateMipmap(gl.TEXTURE_2D)}
 function ortho(rt,up,eye,at,w,h){
   rt=mul(rt,2/w);up=mul(up,2/h);eye=mul(eye,-.085)
   return new Float32Array([rt[0],up[0],eye[0],0,rt[1],up[1],eye[1],0,rt[2],up[2],eye[2],0,-dot(rt,at),-dot(up,at),-dot(eye,at),1])
 }
 const sl=unit(cross([0,0,1],sun)),lm=ortho(sl,cross(sun,sl),sun,[0,0,.88],4.6,4.6)
 const buffer=(target,a)=>{const b=gl.createBuffer();gl.bindBuffer(target,b);if(a)gl.bufferData(target,a,gl.STATIC_DRAW);return b}
 function geometry(p,n,uv,indices,kind,dye,vao){
   const o={vao:vao||gl.createVertexArray(),kind,dye,count:indices?.length||0}
   gl.bindVertexArray(o.vao)
   function attr(k,d,a){const v=buffer(gl.ARRAY_BUFFER,a&&new Float32Array(a));gl.vertexAttribPointer(k,d,gl.FLOAT,false,0,0);gl.enableVertexAttribArray(k);return v}
   o.p=attr(0,3,p);o.n=attr(1,3,n);o.t=attr(2,2,uv)
   o.tris=buffer(gl.ELEMENT_ARRAY_BUFFER,indices&&new Uint32Array(indices))
   return o
 }
 const floor=geometry([-18,-18,0,18,-18,0,18,18,0,-18,18,0],[0,0,1,0,0,1,0,0,1,0,0,1],new Float32Array(8),[0,1,2,0,2,3],2,[1,1,1])
 function tubes(list,kind,dye){
   let p=[],n=[],t=[],i=[]
   for(const [a,b,r,s=24] of list){
     let axis=unit(sub(b,a)),u=unit(cross(axis,Math.abs(axis[2])>.9?[0,1,0]:[0,0,1])),v=cross(axis,u)
     let start=p.length/3
     for(let end=0;end<=1;end++){
       const at=end?b:a
       for(let j=0;j<s;j++){
         let h=TAU*j/s,dir=add(mul(u,Math.cos(h)),mul(v,Math.sin(h)))
         p.push(...add(at,mul(dir,r)));n.push(...dir);t.push(end,j/s)
       }
       let cap=p.length/3
       p.push(...at);n.push(...mul(axis,end?1:-1));t.push(0,0)
       for(let j=0;j<s;j++){
         let m=start+j,l=start+(j+1)%s
         if(!end)i.push(m,l,m+s+1,m+s+1,l,l+s+1,cap,l,m)
         else i.push(cap,m+s+1,l+s+1)
       }
     }
   }
   return geometry(p,n,t,i,kind,dye)
 }
 const tube=(s,e,y,z,r)=>[[s,y,z],[e,y,z],r,32]
 const staff=tubes([tube(-.86,.86,0,2.154,.014)],3,[.31,.18,.115])
 const gold=[.801,.562,.265],brass=tubes([-.87,.87].map(x=>tube(x-.026,x+.026,0,2.154,.022)),1,gold)
 const rail=tubes([tube(-1.12,1.12,0,.72,.042)],3,[.68,.493,.25])
 const joints=tubes([-.98,-.56,-.095,.38,.91].flatMap(x=>[tube(x-.005,x+.005,0,.72,.0455),tube(x+.009,x+.014,0,.72,.0433)]),3,[.43,.31,.146])
 const bars=tubes([-1.024,1.024].map(x=>[[x,0,0],[x,0,.71],.023]),3,[.488,.325,.18])
 const rope=tubes([-1.025,1.025].flatMap(x=>Array.from({length:9},(_,k)=>tube(x-.023+k*.005,x-.018+k*.005,0,.72,.047))),1,[.35,.174,.123])
 const feet=tubes([-1.025,1.025].map(x=>[[x,-.29,.02],[x,.29,.02],.022]),3,[.52,.34,.151])
 const cloth=geometry(null,null,null,null,0,[1,1,1])
 let revision=-1,normals,wire=gl.createBuffer(),rim=gl.createBuffer(),rimCount=0,clips=null,clampRevision=-1
 function destroy(o){if(!o)return;gl.deleteVertexArray(o.vao);for(let k of [o.p,o.n,o.t,o.tris])gl.deleteBuffer(k)}
 function makeClips(pin,points,table){
   let a=[]
   for(let j=0;j<pin.length;j++)if(pin[j]){
      const x=points[3*j],y=points[3*j+1]
      if(table){
         const z=points[3*j+2]
         a.push([[x,0,3.5],[x,y,z],.002,8],tube(x-.013,x+.013,y,z,.009))
      }else if(j%4===0||j===pin.length-1){
         a.push([[x,0,2.151],[x,y,2.088],.0045,10],tube(x-.012,x+.012,0,2.154,.0176),tube(x-.014,x+.014,y,2.09,.0095))
      }
   }
   destroy(clips);clips=a.length?tubes(a,1,gold):null
 }
 function update(data){
   const {pos,uv,idx,edges,pin,ver}=data
   if(ver!==revision){
     revision=ver
     gl.bindVertexArray(cloth.vao)
     const map=new Float32Array(uv.length)
     for(let j=0;j<map.length;j+=2){map[j]=uv[j]/data.width;map[j+1]=1-uv[j+1]/data.height}
     gl.bindBuffer(gl.ARRAY_BUFFER,cloth.t);gl.bufferData(gl.ARRAY_BUFFER,map,gl.STATIC_DRAW)
     const lines=new Uint32Array(idx.length*2)
     for(let j=0;j<idx.length;j++){
        lines[2*j]=idx[j];lines[2*j+1]=idx[j%3===2?j-2:j+1]
     }
     for(const [buf,arr] of [[wire,lines],[rim,edges],[cloth.tris,idx]]){
       gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,buf);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,arr,gl.STATIC_DRAW)
     }
     rimCount=edges.length;cloth.count=idx.length;normals=new Float32Array(pos.length)
     if(clampRevision!==data.generation){makeClips(pin,pos,data.table);clampRevision=data.generation}
   }
   normals.fill(0)
   for(let j=0;j<idx.length;j+=3){
     const a=idx[j]*3,b=idx[j+1]*3,c=idx[j+2]*3
     const x=pos[b]-pos[a],y=pos[b+1]-pos[a+1],z=pos[b+2]-pos[a+2],l=pos[c]-pos[a],m=pos[c+1]-pos[a+1],n=pos[c+2]-pos[a+2]
     const u=y*n-z*m,v=z*l-x*n,w=x*m-y*l
     normals[a]+=u;normals[a+1]+=v;normals[a+2]+=w
     normals[b]+=u;normals[b+1]+=v;normals[b+2]+=w
     normals[c]+=u;normals[c+1]+=v;normals[c+2]+=w
   }
   gl.bindVertexArray(cloth.vao)
   gl.bindBuffer(gl.ARRAY_BUFFER,cloth.p);gl.bufferData(gl.ARRAY_BUFFER,pos,gl.DYNAMIC_DRAW)
   gl.bindBuffer(gl.ARRAY_BUFFER,cloth.n);gl.bufferData(gl.ARRAY_BUFFER,normals,gl.DYNAMIC_DRAW)
 }
 function render(cam,settings){
   const parts=[cloth]
   if(settings.clamped){parts.push(staff,brass);if(clips)parts.push(clips)}
   if(settings.support&&clips)parts.push(clips)
   if(settings.bamboo)parts.push(rail,joints,bars,rope,feet)
   function drawObject(o,shadowPass){
      gl.bindVertexArray(o.vao)
      if(!shadowPass){gl.uniform1i(U.kind,o.kind);gl.uniform3fv(U.dye,o.dye)}
      gl.drawElements(gl.TRIANGLES,o.count,gl.UNSIGNED_INT,0)
   }
   gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.disable(gl.BLEND)
   gl.bindFramebuffer(gl.FRAMEBUFFER,target);gl.viewport(0,0,size,size)
   gl.clear(gl.DEPTH_BUFFER_BIT);gl.useProgram(depth);gl.uniformMatrix4fv(UM,false,lm)
   for(const o of parts)drawObject(o,true)
   gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,canvas.width,canvas.height)
   gl.useProgram(pr)
   gl.clearColor(.836,.813,.756,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
   gl.uniformMatrix4fv(U.L,false,lm)
   gl.uniformMatrix4fv(U.M,false,ortho(cam.right,cam.up,cam.eye,cam.focus,cam.w,cam.h))
   gl.uniform3fv(U.eye,cam.eye);gl.uniform3fv(U.sun,sun)
   gl.uniform1f(U.glossy,[.48,1,.13,.06,.03,.2,.3,.15,.22][look])
   drawObject(floor,false)
   gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(0,1)
   for(const o of parts)drawObject(o,false)
   gl.disable(gl.POLYGON_OFFSET_FILL)
   gl.bindVertexArray(cloth.vao);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)
   gl.depthRange(0,.99986);gl.depthMask(false)
   function lines(buf,n,kind,col){
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,buf);gl.uniform3fv(U.dye,col);gl.uniform1i(U.kind,kind)
      gl.drawElements(gl.LINES,n,gl.UNSIGNED_INT,0)
   }
   if(settings.wire)lines(wire,cloth.count*2,4,[.87,.959,.88])
   lines(rim,rimCount,5,settings.wire?[1,.75,.255]:[.84,.558,.26])
   gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,cloth.tris);gl.depthMask(true);gl.depthRange(0,1);gl.disable(gl.BLEND)
 }
 return {render,print,update,gl}
}
