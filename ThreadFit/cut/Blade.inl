// Compliant contact for an interactive blade. Widths and work thresholds
// are game parameters, not measured forces or a certification of a fabric.
struct Blade {
    float dragWork=0,depth=0;
    float sharp=.53f,pressure=1.f,resist=1.f,load=0,extension=0,cx=0,cy=0;
    int active=0,strokes=0,tip=-1;
    Tri tri{}; V w{},right{},up{},aim{};
} tool;
void lift(){
    tool.active=0;tool.load=tool.extension=0;tool.tip=-1;
}
V anchor()const{
    auto q=tool.tri;V b=tool.w;
    return node[q[0]].p*b.x+node[q[1]].p*b.y+node[q[2]].p*b.z;
}
void touchBlade(float dt){
    if(tool.active!=1)return;
    V x=anchor(),axis=cross(tool.right,tool.up),d=tool.aim-x;
    d-=axis*dot(axis,d);
    float l=norm(d);
    float contact=clampf(l/.038f,0.f,1.f);
    // A compliant patch is pulled along the surface. Damping acts on the
    // motion relative to the tool, not on the whole sheet.
    float indent=clampf(.26f*contact*tool.pressure+(dot(x,axis)-tool.depth)*12.f,-.8f,.8f);
    V target=d*min(27.f,.84f/max(l,1.e-7f))-axis*indent;
    for(int j:livePoint)if(inv[j]>0&&part[j]==part[tool.tri[0]]){
        float r2=mag2(node[j].p-x);
        if(r2>.0064f)continue;
        float t=1.f-r2/.0064f;
        V &v=node[j].v;
        V inc=(target-v)*min(.56f,dt*96.f*t*t*tool.pressure);
        v+=inc;node[j].p+=inc*dt;
    }
}
// Clip the feed line to each projected triangle. Resolve equal entries
// toward the camera. The incision itself still passes through the stack.
bool firstHit(float ax,float ay,float bx,float by,V X,V Y){
    float hit=1.00001f,front=-1.e20f;
    V eye=cross(X,Y);
    for(Tri q:face){
        V a=node[q[0]].p,b=node[q[1]].p,c=node[q[2]].p;
        float u=dot(a,X),v=dot(a,Y);
        float x1=dot(b-a,X),y1=dot(b-a,Y),x2=dot(c-a,X),y2=dot(c-a,Y);
        float D=x1*y2-y1*x2;
        if(fabsf(D)<1.e-12f)continue;
        float s=((ax-u)*y2-(ay-v)*x2)/D,t=(x1*(ay-v)-y1*(ax-u))/D;
        float ds=((bx-ax)*y2-(by-ay)*x2)/D,dt=(x1*(by-ay)-y1*(bx-ax))/D;
        float start=0,stop=1;
        auto side=[&](float k,float h){
            if(h>1.e-12f)start=max(start,-k/h);
            else if(h<-1.e-12f)stop=min(stop,-k/h);
            else if(k<-.000005f)stop=-1;
        };
        side(s,ds);side(t,dt);side(1-s-t,-ds-dt);
        if(start>hit+.000005f||stop-start<.000001f)continue;
        s+=ds*start;t+=dt*start;
        V w={1-s-t,s,t};
        float depth=dot(a*w.x+b*w.y+c*w.z,eye);
        if(start>hit-.000005f&&depth<front)continue;
        front=depth;hit=start;tool.tri=q;tool.w=w;
    }
    return hit<=1.f;
}
float resistance()const{
    float gram=clampf(sqrtf(mat.gsm/115.f),.56f,2.5f);
    float lining=clampf(1.f+.65f*(mat.friction-.16f),.75f,1.55f);
    return tool.resist*gram*lining;
}
int feed(float ax,float ay,float bx,float by,V X,V Y,float dt){
    if(!valid(X)||!valid(Y)||fabsf(dot(X,Y))>.002f||fabsf(mag2(X)-1.f)>.002f||fabsf(mag2(Y)-1.f)>.002f||
        !valid({ax,ay,bx})||!isfinite(by)||!(dt>0.f&&dt<=1.f))return -10;
    float dx=bx-ax,dy=by-ay,l=sqrtf(dx*dx+dy*dy);
    if(!(l>.000001f&&l<100.f))return 0;
    if(tool.active==0){
        if(!firstHit(ax,ay,bx,by,X,Y))return 0;
        tool.dragWork=0;tool.active=1;tool.right=X;tool.up=Y;tool.depth=dot(anchor(),cross(X,Y));
        wake(part[tool.tri[0]]);
    }
    float speed=clampf(l/dt,0.f,4.f);
    float f=1-tool.sharp;
    float drag=resistance()*(.0035f+.19f*f*f)/tool.pressure;
    if(tool.active==1){
        V at=anchor();
        ax=dot(at,X);ay=dot(at,Y);
        dx=bx-ax;dy=by-ay;
        float extension=sqrtf(dx*dx+dy*dy);
        tool.aim=X*bx+Y*by;
        tool.cx=ax;tool.cy=ay;
        // Spring work is proportional to squared relative extension.
        // A sliding edge needs less initial indentation. Simply holding the
        // handle still supplies no extra work and never triggers a timed cut.
        float needed=drag/(.87f+.26f*speed);
        // Friction work on the loading branch. Only actual travel in
        // contact counts, so a stationary blade cannot saw by waiting.
        float travel=min(l,extension);
        float normDrag=max(.0002f,drag);
        tool.dragWork+=travel*min(extension,normDrag)/(normDrag*normDrag);
        float q=extension/max(.0002f,needed);
        q=sqrtf(q*q+.48f*tool.dragWork);
        tool.extension=extension;
        tool.load=min(1.f,q*q);
        if(tool.sharp<.005f||q<1.f){tool.load=min(tool.sharp<.005f?.99f:1.f,tool.load);return 0;}
        tool.strokes++;tool.active=2;tool.load=1.f;
        if(extension>.000002f){
            // Include the bank edge even if the contacted face is exactly
            // tangent to the ray when the tool starts to penetrate.
            float eps=min(.00012f,.005f*extension)/extension;
            ax-=dx*eps;ay-=dy*eps;
        }
    }else{
        if(tool.tip>=0){V a=node[tool.tip].p;ax=dot(a,X);ay=dot(a,Y);}
        tool.load=clampf((.15f+.67f*f)*resistance()/(.90f+.23f*speed),.03f,1.f);
    }
    int previous=tool.tip;
    int result=line(ax,ay,bx,by,X,Y,previous);
    if(result<=0){lift();return result;}
    tool.active=2;tool.cx=bx;tool.cy=by;
    float rr=.00024f*.00024f;int dst=tool.tip;
    if(dst<0)for(int k=0;k<(int)node.size();k++){
       float x=dot(node[k].p,X)-bx,y=dot(node[k].p,Y)-by;
       float a=x*x+y*y;
       if(a<=rr){dst=k;rr=a;}
    }
    tool.tip=dst;
    if(dst<0)tool.active=0;
    else if(inv[dst]){
       V direction=unit(X*(bx-ax)+Y*(by-ay));
       // A sliding edge still exerts drag and pressure. Spread momentum
       // over its local footprint to keep it independent of mesh refinement.
       V axis=cross(X,Y);
       float impulse=min(.14f,l*tool.load*3.2f)*tool.pressure;
       V push=(direction-axis*.34f)*impulse;
       for(int k:livePoint)if(inv[k]&&part[k]==part[dst]){
          const auto d=node[k].uv-node[dst].uv;
          float f=1.f-(float)(d.x*d.x+d.y*d.y)/(.047f*.047f);
          if(f>0){node[k].v+=push*(f*f);velocity[k]=node[k].v;}
       }
    }
    return result;
}
