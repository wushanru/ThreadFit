// Included in Fabric. All transient constraint data is rebuilt on a topology edit.
// The module uses a fixed 1/60 s step. Distance constraints are compliant;
// the four-node stencil resists changes of the normal across a shared edge.
struct Material {
    float gsm=115,air=.29f,tangent=.05f,damping=5.8f,friction=.16f,gap=.005f;
    float warp=.0225f,weft=.039f,shear=.12f,bend=.182f;
} mat;
struct Link {int a,b;float rest,alpha,lambda;};
struct Flex {int a,b,c,d;float u,v,w,x,stiff;};
struct Rod {float x,y,z,r,h;} rod{0,0,.58f,0,1};
struct Grip {int id=-1;V target{};} grip;
vector<Link> links;vector<Flex> folds;
vector<float> inv,areas,triArea;
vector<V> p0,acc;
vector<V> contactN;
int nsub=5,passes=5,enableContact=1,contactSelf=0,contactPairs=0,contactRod=0,contactFloor=0;
float elapsed=0,peak=0;
// Tension-only correction. Short links at a blade intersection are solved
// last. Only affected one-rings are revisited after each full pass.
vector<int> ordered,offsets,incident,marks,active,temp;
int epoch=0;
// A particle may be tethered only to a pinned point on its own bank.
// Distances follow actual material edges, so cuts can only free existing paths.
struct Path {int next,via;float L;};
vector<Path> range;
void tethers(){
  int n=(int)node.size();range.resize(n);vector<int> queue(n);
  int rp=0,wp=0;
  for(int j=0;j<n;j++){
    int fix=node[j].pin;
    range[j]={fix?1:0,j,fix?0.f:1.e8f};if(fix)queue[wp++]=j;
  }
  while(rp<wp){
    int k=queue[(rp++)%n];range[k].next=0;
    for(int j=offsets[k];j<offsets[k+1];j++){
        const auto &e=links[incident[j]];int v=e.a+e.b-k;
        float g=range[k].L+e.rest;
        if(g+1.e-6f<range[v].L){
            if(!range[v].next)queue[(wp++)%n]=v;
            range[v]={1,range[k].via,g};
        }
    }
  }
}
void checkRange(){
  for(int k:livePoint)if(range[k].L<1.e7f&&inv[k]){
    V q=node[range[k].via].p,delta=node[k].p-q;
    float d=mag2(delta),g=range[k].L*1.028f;
    if(d>g*g)node[k].p=q+delta*(g/sqrtf(d));
  }
}
void orderLinks(){
    int n=(int)node.size();
    ordered.clear();ordered.reserve(links.size());
    offsets.resize(n+1);memset(offsets.data(),0,(n+1)*sizeof(int));
    for(int b=0;b<7;b++){
        for(int j=0;j<(int)links.size();j++){
            float l=links[j].rest;
            int i=(l<.0008f)+(l<.002f)+(l<.005f)+(l<.011f)+(l<.023f)+(l<.04f);
            if(i==b){
                ordered.push_back(j);
                offsets[links[j].a+1]++;offsets[links[j].b+1]++;
            }
        }
    }
    for(int k=1;k<=n;k++)offsets[k]+=offsets[k-1];
    vector<int> ptr(offsets);
    incident.resize(ordered.size()*2);marks.resize(ordered.size());
    for(int id:ordered){
        incident[ptr[links[id].a]++]=id;
        incident[ptr[links[id].b]++]=id;
    }
}
// Accelerated feasibility projection for very narrow load-bearing paths.
vector<V> prior;
void accelLimit(){
    const int n=(int)node.size();
    bool need=false;
    for(int eid:liveLinks){auto&e=links[eid];
        float h=e.rest*1.045f;if(mag2(node[e.a].p-node[e.b].p)>h*h){need=true;break;}
    }
    if(!need)return;
    prior.resize(n);
    for(int j:livePoint)prior[j]=node[j].p;
    int rounds=88;
    for(int it=0;it<rounds;it++){
        float worst=0;
        for(int id:liveOrder){
            auto&e=links[id];
            V u=node[e.b].p-node[e.a].p;
            float goal=e.rest*1.020f;
            float d2=mag2(u);if(d2<=goal*goal)continue;
            float va=inv[e.a],vb=inv[e.b];if(va+vb<1.e-8f)continue;
            va=va>0;vb=vb>0;
            float w=sqrtf(d2);
            worst=max(worst,(w-goal)/max(e.rest,.001f));
            V delta=u*((1.f-goal/w)/(va+vb));
            node[e.a].p+=delta*va;node[e.b].p-=delta*vb;
        }
        if(worst<.016f||it+1==rounds)break;
        float beta=min(.965f,it/float(it+3));
        for(int j:livePoint){
            V x=node[j].p;
            node[j].p+=(x-prior[j])*beta;
            prior[j]=x;
        }
    }
}
void limitStrain(int last){
    const float cap=1.032f;
    const int maxPass=last?10:4;
    vector<int> *curr=&active,*other=&temp;
    for(int it=0;it<maxPass;it++){
        if(epoch>=2000000000){memset(marks.data(),0,marks.size()*sizeof(int));epoch=0;}
        epoch++;other->clear();
        auto revisit=[&](int v){
            for(int k=offsets[v];k<offsets[v+1];k++){
                int adj=incident[k];
                if(marks[adj]!=epoch){marks[adj]=epoch;other->push_back(adj);}
            }
        };
        for(int id:it?*curr:liveOrder){
            auto &b=links[id];
            Node &a=node[b.a],&c=node[b.b];
            V d=c.p-a.p;float ll=mag2(d),span=b.rest*cap;
            if(ll<=span*span)continue;
            float wa=inv[b.a],wb=inv[b.b];
            if(!(wa+wb))continue;
            if(it>4){wa=wa>0?1.f:0.f;wb=wb>0?1.f:0.f;}
            float s=sqrtf(ll);
            V corr=d*((1.f-span/s)/(wa+wb));
            a.p+=corr*wa;c.p-=corr*wb;
            if(s>span+(last?b.rest*.004f:b.rest*.017f)){
                if(wa)revisit(b.a);
                if(wb)revisit(b.b);
            }
        }
        if(!other->size())break;
        auto *old=curr;curr=other;other=old;
    }
    if(last)accelLimit();
    // End a displayed step in length order. A final correction to a long
    // spring otherwise magnifies relative error in a sub-millimetre bank.
    if(last)for(int it=0;it<12;it++){
        bool done=true;
        for(int id:liveOrder){
            auto &b=links[id];
            Node &a=node[b.a],&c=node[b.b];
            V d=c.p-a.p;float ll=mag2(d),span=b.rest*cap;
            if(ll<=span*span)continue;
            if(a.pin&&c.pin)continue;
            float s=sqrtf(ll);
            if(s>span+b.rest*.009f)done=false;
            V corr=d*((1.f-span/s)*(a.pin||c.pin?1.f:.5f));
            if(!a.pin)a.p+=corr;if(!c.pin)c.p-=corr;
        }
        if(done)break;
    }
}
bool sharedChart=false;
void rebuildSolver(){
    ownFeatures();reuse=0;touches.clear();contactHigh=false;
    int n=(int)node.size(),t=(int)face.size();
    links.clear();folds.clear();guards.clear();
    inv.resize(n);areas.resize(n);p0.resize(n);acc.resize(n);contactN.resize(n);triArea.resize(t);
    memset(areas.data(),0,n*sizeof(float));
    Edges linksDone;linksDone.init(t*3);
    for(int j=0;j<t;j++){
        Tri u=face[j];
        float ar=(float)area(u);triArea[j]=ar;
        for(int l=0;l<3;l++){
            int a=u[l],b=u[(l+1)%3],c=u[(l+2)%3];
            areas[a]+=ar/3;
            UV ab=node[b].uv-node[a].uv;
            double length=len(ab);int &other=linksDone.at(a,b);
            if(!other){
                double xx=ab.x*ab.x/(length*length);
                float g=(float)(xx*mat.weft+(1.-xx)*mat.warp+4*xx*(1.-xx)*mat.shear);
                links.push_back({a,b,(float)length,g,0});
                other=c+1;
            }else{
                int d=other-1;
                UV ac=node[c].uv-node[a].uv,ad=node[d].uv-node[a].uv;
                double h1=fabs(det(ab,ac)),h2=fabs(det(ab,ad));
                // The opposite vertices define an affine interpolation at the
                // common edge. Its residual vanishes for any flat affine map.

                double mix=h2/(h1+h2);
                UV ref=ac*mix+ad*(1.-mix);
                double f=(ab.x*ref.x+ab.y*ref.y)/(length*length);
                if(fabs(f)>2.5||h1+h2<1.e-10)continue;
                float span=(float)((h1+h2)/length);
                float k=.00165f/max(.00008f,span*span)*.018f/sizeBend();
                float strength=clampf(k,.001f,.24f);
                float height=(float)(min(h1,h2)/length);
                if(enableContact==2&&height<mat.gap*1.2f&&max(h1,h2)>2*min(h1,h2)){
                    float gain=.69f*(1.f-min(1.f,height/(1.25f*mat.gap)));
                    guards.push_back({a,b,c,d,(float)(f-1.),(float)-f,(float)mix,(float)(1.-mix),gain});
                }
                folds.push_back({a,b,c,d,(float)(f-1.),(float)-f,(float)mix,(float)(1.-mix),strength});
            }
        }
    }
    orderLinks(); tethers();
    if(enableContact==2){indexRim();hintBasis();}
    float mean=(float)(totalArea/max(1,n));
    for(int j=0;j<n;j++)inv[j]=node[j].pin?0.f:mean/max(areas[j],.12f*mean);
    newSet();
}
float sizeBend()const{return mat.bend*sqrtf(mat.gsm/115.f);}
void forces(V wind,float dt){
    memset(acc.data(),0,sizeof(V)*node.size());
    for(int k:liveTri){
        Tri u=face[k];Node &a=node[u[0]],&b=node[u[1]],&d=node[u[2]];
        V normal=unit(cross(b.p-a.p,d.p-a.p));
        V flow=wind-(a.v+b.v+d.v)*(1.f/3.f);
        float nv=dot(normal,flow);
        V drive=normal*(mat.air*fabsf(nv)*nv)+(flow-normal*nv)*(mat.tangent*.25f*norm(flow));
        drive=drive*(triArea[k]*(.5f*1.225f/3.f));
        acc[u[0]]+=drive;acc[u[1]]+=drive;acc[u[2]]+=drive;
    }
    float decay=1.f/(1.f+dt*.042f*mat.damping);
    for(int j:livePoint){
        Node &u=node[j];p0[j]=u.p;contactN[j]={};
        if(!inv[j]){u.v={};continue;}
        V a=acc[j]*(1000.f/(mat.gsm*max(areas[j],1.e-14f)));
        a.z-=9.81f;
        V dv=a*dt;
        if(mag2(dv)>4.f)dv=unit(dv)*2.f;
        u.v=(u.v+dv)*decay;
        u.p+=u.v*dt;
    }
}
void flex(){
    for(int bid:liveFlex){const Flex &b=folds[bid];
        Node &a=node[b.a],&v=node[b.b],&c=node[b.c],&d=node[b.d];
        float w0=inv[b.a]*b.u,w1=inv[b.b]*b.v,w2=inv[b.c]*b.w,w3=inv[b.d]*b.x;
        float den=w0*b.u+w1*b.v+w2*b.w+w3*b.x;
        if(den<1.e-9f)continue;
        V dp=((v.p-a.p)*b.v+(c.p-a.p)*b.w+(d.p-a.p)*b.x)*(b.stiff/den);
        a.p-=dp*w0;v.p-=dp*w1;c.p-=dp*w2;d.p-=dp*w3;
    }
}
void stretch(int r,float step){
    float compliance=.016f*(mat.gsm/115.f)*(.0033333333f/step)*(.0033333333f/step);
    int count=(int)liveLinks.size();
    int st=(r&1)?-1:1,j=st==1?0:count-1;
    for(int k=0;k<count;k++,j+=st){
        Link &b=links[liveLinks[j]];Node &u=node[b.a],&v=node[b.b];
        V e=v.p-u.p;float l2=mag2(e);
        if(l2<1e-18f)continue;
        float l=sqrtf(l2),w0=inv[b.a],w1=inv[b.b],alpha=b.alpha*compliance;
        if(!r)b.lambda=0;
        float d=(b.rest-l-alpha*b.lambda)/(w0+w1+alpha);
        b.lambda+=d;
        V dp=e*(d/l);u.p-=dp*w0;v.p+=dp*w1;
    }
}
void fixedContacts(int last,int skin=0){
    float gap=skin?min(.00125f,mat.gap*.31f):mat.gap*.64f;
    float radius=rod.r+gap;
    // A chord may cross the capsule even though both vertices are outside.
    // Project the closest points on the link and the clamped rod axis.
    if(rod.r>0)for(int eid:liveLinks){const Link &l=links[eid];
        Node &u=node[l.a],&v=node[l.b];
        if((u.p.z>rod.z+radius&&v.p.z>rod.z+radius)||(u.p.z<rod.z-radius&&v.p.z<rod.z-radius))continue;
        V d=v.p-u.p,off=u.p-V{rod.x,rod.y,rod.z};
        float yz=d.y*d.y+d.z*d.z;
        float t=clampf(-(off.y*d.y+off.z*d.z)/max(1.e-14f,yz),0,1);
        float s=off.x+t*d.x;
        if(fabsf(s)>rod.h){
            s=clampf(s,-rod.h,rod.h);
            t=clampf((d.x*s-dot(off,d))/max(1.e-14f,mag2(d)),0,1);
        }
        if(t<.0001f||t>.9999f)continue;
        V delta=off+d*t;delta.x-=s;
        float limit=rod.r+gap*.58f;
        float q=mag2(delta);
        if(q>=limit*limit)continue;
        float wa=inv[l.a]*(1-t),wb=inv[l.b]*t,den=wa*(1-t)+wb*t;
        if(den<=1.e-8f)continue;
        float dist=sqrtf(q);
        V n=dist>1.e-7f?delta*(1.f/dist):V{0,0,1};
        V motion=(u.p-p0[l.a])*(1-t)+(v.p-p0[l.b])*t;
        motion-=n*dot(n,motion);
        float mu=skin?0.f:mat.friction*1.8f+.1f;
        V shift=(n*(limit-dist)-motion*min(1.f,mu*(limit-dist)/max(1.e-8f,norm(motion))))*(1.f/den);
        u.p+=shift*wa;v.p+=shift*wb;
        if(last)contactRod++;
    }
    for(int j:livePoint){
        Node &a=node[j];if(!inv[j])continue;
        V n={};float dep=0;
        if(a.p.z<gap){
            n={0,0,1};dep=gap-a.p.z;
            if(last)contactFloor++;
        }else if(rod.r>0&&fabsf(a.p.z-rod.z)<radius){
            V c={rod.x+clampf(a.p.x-rod.x,-rod.h,rod.h),rod.y,rod.z};
            V v=a.p-c;
            float r=norm(v);
            if(r<radius){
                n=r>1e-7f?v*(1/r):V{0,0,1};
                dep=radius-r;if(last)contactRod++;
            }
        }
        if(dep>0){
            a.p+=n*dep;contactN[j]=n;
            V t=a.p-p0[j];t-=n*dot(t,n);
            float friction=skin?0.f:mat.friction*(n.z==1?1.15f:1.8f)+.10f;
            a.p-=t*min(1.f,friction*dep/max(1.e-9f,norm(t)));
        }
    }
}
// SELF_CONTACT
// Vertex / triangle contacts: grid of current vertices and a short swept
// plane test for the face interior. This is not exact triangle / triangle CCD.
struct Cell {int x,y,z,n;};
vector<Cell> cells;vector<int> buckets;
static unsigned cellKey(int x,int y,int z){
    return (unsigned)x*73856093u^(unsigned)y*19349663u^(unsigned)z*83492791u;
}
static V bary(V p,V a,V b,V c){
    V ab=b-a,ac=c-a,ap=p-a;
    float d1=dot(ab,ap),d2=dot(ac,ap);
    if(d1<=0&&d2<=0)return {1,0,0};
    V bp=p-b;float d3=dot(ab,bp),d4=dot(ac,bp);
    if(d3>=0&&d4<=d3)return {0,1,0};
    float vc=d1*d4-d3*d2;
    if(vc<=0&&d1>=0&&d3<=0){float v=d1/max(1.e-18f,d1-d3);return {1-v,v,0};}
    V cp=p-c;float d5=dot(ab,cp),d6=dot(ac,cp);
    if(d6>=0&&d5<=d6)return {0,0,1};
    float vb=d5*d2-d1*d6;
    if(vb<=0&&d2>=0&&d6<=0){float w=d2/max(1.e-18f,d2-d6);return {1-w,0,w};}
    float va=d3*d6-d5*d4;
    if(va<=0&&(d4-d3)>=0&&(d5-d6)>=0){
        float w=(d4-d3)/max(1.e-18f,(d4-d3)+(d5-d6));
        return {0,1-w,w};
    }
    float den=1.f/max(1.e-25f,va+vb+vc);
    float v=vb*den,w=vc*den;return {1-v-w,v,w};
}
// Create a contact on the previous, coherent surface. Keep its side for
// the substep, and use a unilateral constraint interleaved with in-plane strain.
struct Touch { int k,a,b,c; V w,n; float gap,scale; };
vector<Touch> touches;
vector<unsigned char> owner;
void ownFeatures(){
    Edges flags;flags.init((int)face.size()*3);
    vector<unsigned char> used(node.size(),0);
    owner.resize(face.size());
    for(int t=0;t<(int)face.size();t++){
        auto f=face[t];int own=0;
        for(int j=0;j<3;j++){
            int a=f[j],b=f[(j+1)%3];
            if(!used[a]){own|=1<<j;used[a]=1;}
            int &h=flags.at(a,b);if(!h){own|=8<<j;h=1;}
        }
        owner[t]=own;
    }
}
void candidate(int k,int a,int b,int c,float gap,float band,int own){
    if(k==a||k==b||k==c)return;
    if(asleep&&idle(k)&&idle(a))return;
    V x=p0[a],y=p0[b],z=p0[c],v=p0[k];
    V f=bary(v,x,y,z);
    if(f.x==0||f.y==0||f.z==0){
        int end=(f.x>.9999995f)?a:((f.y>.9999995f)?b:(f.z>.9999995f?c:-1));
        if(end>=0){
            if(k<end || !(own&(end==a?1:end==b?2:4)))return;
        }else if(!(own&(f.z==0?8:f.x==0?16:32)))return;
    }
    V old=(v-x)*f.x+(v-y)*f.y+(v-z)*f.z;
    float dd=mag2(old);
    if(dd>band*band||dd<1.e-13f)return;
    if(part[k]==part[a]||sharedChart){
        UV d=node[k].uv-(node[a].uv*f.x+node[b].uv*f.y+node[c].uv*f.z);
        if(d.x*d.x+d.y*d.y<gap*gap*2.25)return;

    }
    float dist=sqrtf(dd);
    V n=old*(1.f/dist);
    V q=(node[k].p-node[a].p)*f.x+(node[k].p-node[b].p)*f.y+(node[k].p-node[c].p)*f.z;
    if(dot(q,n)>gap+buf&&dist>gap+buf&&(enableContact==2||dist-dot(q,n)<.001f))return;
    float w=inv[k]+inv[a]*f.x*f.x+inv[b]*f.y*f.y+inv[c]*f.z*f.z;
    if(w<1.e-8f)return;
    if(asleep&&dist<gap+buf){ if(idle(k))wake(part[k]);if(idle(a))wake(part[a]); }
    touches.push_back({k,a,b,c,f,n,min(gap,dist+(enableContact==2?.001f:.00038f)),.88f/w});
}
void contactSolve(){
    for(const auto &r:touches){
        V &p=node[r.k].p,&a=node[r.a].p,&b=node[r.b].p,&c=node[r.c].p;
        V v=(p-a)*r.w.x+(p-b)*r.w.y+(p-c)*r.w.z;
        float dn=dot(v,r.n),depth=r.gap-dn;
        if(depth<=0)continue;
        V t=v-r.n*dn;
        {V q=(p0[r.k]-p0[r.a])*r.w.x+(p0[r.k]-p0[r.b])*r.w.y+(p0[r.k]-p0[r.c])*r.w.z;t-=q-r.n*dot(r.n,q);}
        float mu=mat.friction*.53f;
        V d=(r.n*min(depth,.012f)-t*min(1.f,mu*depth/max(1.e-8f,norm(t))))*r.scale;
        p+=d*inv[r.k];a-=d*(inv[r.a]*r.w.x);b-=d*(inv[r.b]*r.w.y);c-=d*(inv[r.c]*r.w.z);
        if(part[r.k]==part[r.a])contactSelf++;else contactPairs++;
    }
}
// Verlet neighbourhood. Refit after half the safety band is consumed.
vector<V> anchors;
int reuse=0;
float buf=0;bool contactHigh=false;
bool reusable(){
    if(!reuse||anchors.size()!=node.size())return false;
    float d2=buf*buf*.25f;
    for(int j=0;j<(int)node.size();j++)
        if(mag2(node[j].p-anchors[j])>d2 ||mag2(p0[j]-anchors[j])>d2)return false;
    --reuse;return true;
}
void collide(float dt){
    if(reusable())return;
    contactHigh=false; for(auto &v:node)if(mag2(v.v)>1.21f){contactHigh=true;break;}
    buf=(grip.id>=0?.0036f:.0048f); reuse=12; anchors=p0;
    touches.clear();int n=(int)node.size();unsigned size=64;
    while(size<(unsigned)4*n)size*=2;
    float gap=mat.gap*1.08f,margin=gap+max(buf,min(.018f,dt*(contactHigh?2.7f:1.65f)));
    float scale=1.f/clampf(1.28f*sqrtf((float)totalArea/n),.033f,.16f);
    cells.resize(n);buckets.resize(size);memset(buckets.data(),0,size*sizeof(int));
    auto cell=[&](float x){return (int)floorf(x*scale);};
    for(int j=0;j<n;j++){
        V p=p0[j];int x=cell(p.x),y=cell(p.y),z=cell(p.z);
        int &link=buckets[cellKey(x,y,z)&(size-1)];
        cells[j]={x,y,z,link};link=j+1;
    }
    for(int fi=0;fi<(int)face.size();fi++){
        Tri t=face[fi];
        V a=p0[t[0]],b=p0[t[1]],c=p0[t[2]];
        V normal=cross(b-a,c-a);float maxSep=mag2(normal)*margin*margin;
        V lo={min(a.x,min(b.x,c.x))-margin,min(a.y,min(b.y,c.y))-margin,min(a.z,min(b.z,c.z))-margin};
        V hi={max(a.x,max(b.x,c.x))+margin,max(a.y,max(b.y,c.y))+margin,max(a.z,max(b.z,c.z))+margin};
        int X=cell(hi.x),Y=cell(hi.y),Z=cell(hi.z);
        int x0=cell(lo.x),y0=cell(lo.y),z0=cell(lo.z);
        auto test=[&](int k){
            V p=p0[k];
            if(p.x<lo.x||p.x>hi.x||p.y<lo.y||p.y>hi.y||p.z<lo.z||p.z>hi.z)return;
            float side=dot(normal,p-a);if(side*side>maxSep)return;
            candidate(k,t[0],t[1],t[2],gap,margin,owner[fi]);
        };
        if((double)(X-x0+1)*(Y-y0+1)*(Z-z0+1)>512){
            for(int k=0;k<n;k++)test(k);
        }else{
            for(int z=z0;z<=Z;z++)for(int y=y0;y<=Y;y++)for(int x=x0;x<=X;x++){
                for(int h=buckets[cellKey(x,y,z)&(size-1)];h;h=cells[h-1].n){
                    const Cell &s=cells[h-1];
                    if(s.x==x&&s.y==y&&s.z==z)test(h-1);
                }
            }
        }
    }
}

#include "DetailContact.inl"

// Passive projections can only dissipate a piece's kinetic budget.
struct Energy {float before,after,scale;};
vector<Energy> budget;
void startBudget(){
    budget.resize(parts);memset(budget.data(),0,parts*sizeof(Energy));
    for(int k:livePoint)budget[part[k]].before+=areas[k]*mag2(node[k].v);
}
void endBudget(){
    for(int k:livePoint)budget[part[k]].after+=mag2(node[k].v)*areas[k];
    for(int i=0;i<parts;i++){
        auto &e=budget[i];float allow=e.before;
        e.scale=e.after<=allow||e.after<1.e-20f?1.f:sqrtf(allow/e.after);
        if(grip.id>=0&&part[grip.id]==i)e.scale=1.f;
    }
    for(int k:livePoint)if(inv[k])node[k].v=node[k].v*budget[part[k]].scale;
}
// Dissipate chatter relative to the motion during the full display interval.
void smoothFrame(){
    for(int k:livePoint)if(inv[k]){
        auto &u=node[k];
        V mean=(u.p-stepStart[k])*60.f;
        V diff=u.v-mean;
        float s=mag2(diff);
        if(s>.0004f){
            float w=.8f*min(1.f,s/max(.0025f,mag2(mean)));
            u.v-=diff*w;
        }
    }
}
// Keep the settled floor patch from walking under the final strain projection.
void floorFriction(float dt){
    float h=mat.gap*.64f;
    for(int k:livePoint)if(inv[k]){
       auto &u=node[k];
       if(u.p.z>h+.0002f)continue;
       float dz=max(0.f,h-u.p.z);
       V slip=u.p-p0[k];slip.z=0;
       float length=norm(slip);
       float travel=(mat.friction+0.10f)*max(dz,9.81f*dt*dt);
       if(p0[k].z<h+.0002f)travel+=min(.00032f,length*.38f);
       if(length>1.e-9f)u.p-=slip*min(1.f,travel/length);
       u.p.z=max(u.p.z,h);contactN[k]={0,0,1};
    }
}
void floorLimit(){
    float h=mat.gap*.64f;
    for(int r=0;r<8;r++){
        bool again=false;
        for(int e:liveOrder){
            const auto &l=links[e];
            auto &a=node[l.a],&b=node[l.b];
            if(a.p.z>h+.02f && b.p.z>h+.02f)continue;
            V d=b.p-a.p;float s=mag2(d);
            float g=l.rest*1.036f;
            if(s<=g*g || a.pin&&b.pin)continue;
            float len=sqrtf(s);
            again|=len>l.rest*1.044f;
            V push=d*((1-g/len)*(a.pin||b.pin?1.f:.5f));
            if(!a.pin)a.p+=push;if(!b.pin)b.p-=push;
        }
        if(!again)break;
    }
}
// A supported, slow patch can chatter between two valid projected states.
// Relax the contact residual only at rest. A common weight per island
// keeps lengths within the convex envelope of both configurations.
struct Residual {float peak,sum,w,scale;int support;};
vector<Residual> residual;
void relaxContacts(){
    if(grip.id>=0)return;
    residual.resize(parts);memset(residual.data(),0,sizeof(Residual)*parts);
    for(int k:livePoint){
        auto &r=residual[part[k]];
        float d=mag2(node[k].p-stepStart[k]);
        r.peak=max(r.peak,d);
        r.sum+=d*areas[k];r.w+=areas[k];
        if(node[k].p.z<mat.gap*.88f||mag2(contactN[k])>.2f)r.support+=2;
        else if(node[k].pin&&parts>1&&mag2(lastWind)<.001f)r.support=max(1,r.support);
    }
    for(auto &q:touches)if(part[q.k]!=part[q.a]){
       auto &a=residual[part[q.k]],&b=residual[part[q.a]];
       if(a.support||b.support)a.support=b.support=max(a.support,b.support);
    }
    for(int j=0;j<parts;j++){
        auto &r=residual[j];r.scale=1;
        if(!r.support||r.w<=0||r.peak>.000121f||r.sum>r.w*.00000256f||
           (grip.id>=0&&part[grip.id]==j)||(tool.active&&((tool.active==1&&part[tool.tri[0]]==j)||(tool.tip>=0&&part[tool.tip]==j))))continue;
        float v=max(sqrtf(r.sum/r.w)*680.f,sqrtf(r.peak)*91.f);
        r.scale=clampf(v,r.support>=2?.28f:.53f,1.f);
    }
    for(int k:livePoint){
        float blend=residual[part[k]].scale;
        if(blend<1.f&&inv[k]){
           Node &u=node[k];
           u.p=stepStart[k]+(u.p-stepStart[k])*blend;u.v=u.v*blend;
        }
    }
}
int step(V wind){
    if(!node.size()||!valid(wind)||mag2(wind)>10000.f)return 0;
    float dt=1.f/(60*nsub);
    contactSelf=contactPairs=contactRod=contactFloor=0;
    if(!beginMotion(wind)){elapsed+=1.f/60;return 1;}
    for(int sub=0;sub<nsub;sub++){
        forces(wind,dt);touchBlade(dt);startBudget();flex();
        for(int r=0;r<passes;r++){
            if(!r&&grip.id>=0&&grip.id<(int)node.size()){
                Node &u=node[grip.id];V d=grip.target-u.p;
                float m=norm(d);
                V pull=d*min(.55f,min(.0085f,dt*2.6f)/max(1.e-9f,m));
                for(int k:livePoint)if(inv[k]&&part[k]==part[grip.id]){
                    UV b=u.uv-node[k].uv;
                    float t=max(0.f,1.f-(float)(b.x*b.x+b.y*b.y)*210.f);
                    node[k].p+=pull*(t*t);
                }
            }
            stretch(r,dt);
            checkRange();
            if(enableContact&&!r){
                if(enableContact==2)detailContacts();
                else if(!sub||grip.id>=0||(sub==3&&contactHigh))collide(dt);
            }
            if(changed)schedules();
            if(enableContact==2){
                contactSolve();rimSolve();if(lips.size())lipSolve();
                guardSolve();orient();
                if(r==1||r==passes-1)foldStops();
            }else if(enableContact&&(grip.id>=0||r==1||r==passes-1))contactSolve();
            if(r==1||r==passes-1)fixedContacts(r==passes-1&&sub==nsub-1);
            else if(enableContact==2)for(int j:livePoint)if(inv[j])node[j].p.z=max(node[j].p.z,mat.gap*.64f);
        }
        limitStrain(sub==nsub-1);
        floorFriction(dt);
        if(sub==nsub-1&&contactFloor>0)floorLimit();
        if(enableContact==2){
            if(rod.r>0&&sub==nsub-1)fixedContacts(0,1);
            orient();
        }
        for(int k:livePoint){
            Node &u=node[k];if(!inv[k])continue;
            u.v=(u.p-p0[k])*(1.f/dt);
            V n=contactN[k];u.v-=n*min(0.f,dot(n,u.v));
            float vv=mag2(u.v);
            if(vv>225.f)u.v=u.v*(15.f/sqrtf(vv));
            if(!valid(u.p)||!valid(u.v))return -1;
        }
        endBudget();
    }
    relaxContacts();elapsed+=1.f/60;peak=0;
    for(auto &l:links)if(l.rest>.001f)peak=max(peak,norm(node[l.a].p-node[l.b].p)/l.rest-1.f);
    smoothFrame();sleepCheck();view();return 1;
}
// Connected material components are the smallest sleep unit. Sleeping
// vertices stay in proximity tests and can be awoken by a new contact.
struct Quiet {
    int still,pin,asleep,n;
};
vector<Quiet> islands;
vector<V> stepStart,quietStart;
vector<int> liveTri,livePoint,liveLinks,liveFlex,liveOrder;
int asleep=0,asleepV=0;
V lastWind={};
bool canSleep=true,changed=false;
bool idle(int k)const{return asleep&&islands[part[k]].asleep;}
void schedules(){
    asleep=asleepV=0;reuse=0;
    for(auto &i:islands)if(i.asleep){asleep++;asleepV+=i.n;}
    changed=false;
    liveTri.clear();liveLinks.clear();livePoint.clear();liveFlex.clear();liveOrder.clear();
    for(int i=0;i<(int)face.size();i++)if(!idle(face[i][0]))liveTri.push_back(i);
    for(int i=0;i<(int)node.size();i++)if(!idle(i))livePoint.push_back(i);
    for(int i=0;i<(int)links.size();i++)if(!idle(links[i].a))liveLinks.push_back(i);
    for(int i=0;i<(int)folds.size();i++)if(!idle(folds[i].a))liveFlex.push_back(i);
    for(int k:ordered)if(!idle(links[k].a))liveOrder.push_back(k);
}
void newSet(){
    islands.resize(parts);memset(islands.data(),0,sizeof(Quiet)*parts);
    stepStart.resize(node.size());quietStart.resize(node.size());
    for(int i=0;i<(int)node.size();i++){
        auto &d=islands[part[i]];d.n++;d.pin+=node[i].pin!=0;
        quietStart[i]=stepStart[i]=node[i].p;
    }
    schedules();
}
void wake(int piece){
    if(piece<0||piece>=parts)return;
    Quiet &d=islands[piece];d.still=0;
    if(d.asleep){d.asleep=0;changed=true;}
}
void wakeAll(){
    for(int j=0;j<parts;j++)wake(j);
    reuse=0;
}
bool beginMotion(V wind){
    if(mag2(lastWind-wind)>1.e-12f||!canSleep)wakeAll();
    lastWind=wind;
    if(tool.active==1)wake(part[tool.tri[0]]);
    if(grip.id>=0)wake(part[grip.id]);
    if(changed)schedules();
    if(asleep==parts)return false;
    for(int i:livePoint)stepStart[i]=node[i].p;
    return true;
}
// Rest requires support. A pile is allowed to settle as a group only
// after all parts are slow. Slivers must not veto it forever because of
// their ill-conditioned normals, nor may heavy sheets freeze as they slide.
struct StillGroup {float peak,mass,sum,drift,offset; int age,support,touch,user;};
vector<StillGroup> rest;
void sleepCheck(){
    if(!canSleep)return;
    Groups sets;sets.init(parts);
    if(enableContact)for(auto &r:touches)if(part[r.k]!=part[r.a]){
        V v=node[r.k].p-node[r.a].p*r.w.x-node[r.b].p*r.w.y-node[r.c].p*r.w.z;
        if(mag2(v)<r.gap*r.gap*1.12f)sets.join(part[r.k],part[r.a]);
    }
    if(enableContact==2)for(auto &h:lineHits)if(part[h.a]!=part[h.c]){
        V a=node[h.a].p,b=node[h.b].p,c=node[h.c].p,d=node[h.d].p;
        if(mag2((a-c)+(b-a)*h.x-(d-c)*h.y)<h.gap*h.gap*1.12f)sets.join(part[h.a],part[h.c]);
    }
    rest.resize(parts);memset(rest.data(),0,parts*sizeof(StillGroup));
    for(int j=0;j<parts;j++){
        auto &g=rest[sets.get(j)];auto &e=islands[j];
        if(!g.touch)g.age=e.still;
        else g.age=min(g.age,e.still);
        g.touch++;g.support+=e.pin;
    }
    if(grip.id>=0)rest[sets.get(part[grip.id])].user++;
    if(tool.active==1)rest[sets.get(part[tool.tri[0]])].user++;
    if(tool.active==2&&tool.tip>=0)rest[sets.get(part[tool.tip])].user++;
    for(int k:livePoint){
        auto &g=rest[sets.get(part[k])];
        V position=node[k].p;
        float d2=mag2(position-stepStart[k]);
        g.sum+=d2*areas[k];g.mass+=areas[k];g.peak=max(g.peak,d2);
        if(!g.age)quietStart[k]=position;
        float delta=mag2(quietStart[k]-position);
        g.drift+=delta*areas[k];g.offset=max(g.offset,delta);
        if(position.z<mat.gap*.77f||mag2(contactN[k])>.01f)g.support++;
    }
    for(int i=0;i<parts;i++){
        auto &e=islands[i];
        if(e.asleep)continue;
        auto &g=rest[sets.get(i)];
        bool pile=g.touch>2;
        float maxPoint=pile?.00175f:.00115f;
        float maxOffset=pile?.005f:.0028f;
        bool calm=g.support&&!g.user&&g.peak<maxPoint*maxPoint&&
                  g.sum<g.mass*.000195f*.000195f&&g.offset<maxOffset*maxOffset&&
                  g.drift<g.mass*.0016f*.0016f;
        e.still=calm?g.age+1:0;
        if(e.still>=36){e.asleep=1;changed=true;}
    }
    if(changed){
        for(int k:livePoint)if(islands[part[k]].asleep){node[k].v={};velocity[k]={};stepStart[k]=p0[k]=node[k].p;}
        schedules();
    }
}