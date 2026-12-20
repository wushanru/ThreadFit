// Optional high-precision mode for Cut. Included in Fabric, after the fast path.
// Unilateral separation of newly exposed banks while a finite blade
// passes. Neither position nor velocity changes at the topology edit.
struct Lip {int a,b; V side;float t0;};
vector<Lip> lips;
void openLip(int a,int b,int c,int d,int p,int q) {
    V ab=node[b].p-node[a].p;
    if(mag2(ab)<1.e-14f)return;
    V dir=unit(ab),ac=node[p].p-node[q].p;
    V n=ac-dir*dot(dir,ac);
    if(mag2(n)<1.e-16f)return;
    n=unit(n);
    if(a!=d)lips.push_back({a,d,n,elapsed});
    if(b!=c)lips.push_back({b,c,n,elapsed});
}
void lipSolve() {
    int m=0;
    for(auto r:lips){
        if(elapsed-r.t0>.15f)continue;
        V &a=node[r.a].p,&b=node[r.b].p;
        V v=a-b;
        if(mag2(v)>.00001225f)continue;
        float s=inv[r.a]+inv[r.b];
        if(s<1.e-8f)continue;
        float delta=.00016f-dot(r.side,v);
        if(delta>0){
            V d=r.side*(min(.0004f,delta)*.90f/s);
            a+=d*inv[r.a];b-=d*inv[r.b];
        }
        lips[m++]=r;
    }
    lips.resize(m);
}
// A cut can leave millimetre-wide slivers between the kerf and an old
// edge. A full fold there would have a smaller diameter than the cloth.
// Regularise only those hinges; the affine residual vanishes on flat cloth.
vector<Flex> guards;
// Unilateral angular stop only when opposite sides of a shared edge
// fold back onto each other. There is no restoring angle in the free range.
void foldStops(){
    for(int i:liveFlex){
        const auto &f=folds[i];
        V &a=node[f.a].p,&b=node[f.b].p,&c=node[f.c].p,&d=node[f.d].p;
        V axis=b-a,u=c-a,v=d-a;
        float l=mag2(axis);if(l<1.e-15f)continue;
        float x=dot(u,axis)/l,y=dot(v,axis)/l;
        u-=axis*x;v-=axis*y;
        float uv=dot(u,v);if(uv<=0)continue;
        float uu=mag2(u),vv=mag2(v);
        if(uu<1.e-13f||vv<1.e-13f||uv*uv<.56f*uu*vv)continue;
        float ra=sqrtf(uu),rb=sqrtf(vv);
        V dir=u*(1.f/ra)-v*(1.f/rb);float q=norm(dir);
        float stop=clampf(mat.gap*2.45f/min(ra,rb),.28f,.635f);
        if(q>=stop||q<1.e-7f)continue;
        float t=rb/(ra+rb);
        float wc=t,wd=t-1.f,wb=-x*wc-y*wd,wa=-wc-wd-wb;
        float z=inv[f.a]*wa*wa+inv[f.b]*wb*wb+inv[f.c]*wc*wc+inv[f.d]*wd*wd;
        if(z<=1.e-8f)continue;
        V adj=dir*(min(.0035f,.82f*(stop-q)*t*ra)/(z*q));
        a+=adj*(inv[f.a]*wa);b+=adj*(inv[f.b]*wb);
        c+=adj*(inv[f.c]*wc);d+=adj*(inv[f.d]*wd);
    }
}
void guardSolve() {
    for(auto &b:guards){
        if(asleep&&idle(b.a))continue;
        V &a=node[b.a].p,&d=node[b.b].p,&p=node[b.c].p,&q=node[b.d].p;
        float w0=inv[b.a]*b.u,w1=inv[b.b]*b.v,w2=inv[b.c]*b.w,w3=inv[b.d]*b.x;
        float den=w0*b.u+w1*b.v+w2*b.w+w3*b.x;
        if(den<1.e-10f)continue;
        V r=(d-a)*b.v+(p-a)*b.w+(q-a)*b.x;
        V dp=r*(b.stiff/den);
        a-=dp*w0;d-=dp*w1;p-=dp*w2;q-=dp*w3;
    }
}
// Very short material links have unreliable directions after projection
// onto a hard surface. Use the local deformation gradient of an incident
// triangle as a one-sided orientation guard, never changing the cut topology.
struct Basis {int a,b,c;float quality;};
struct Hint {int a,b,u,v,w;float x,y;};
vector<Hint> hints;
void hintBasis(){
    hints.clear();
    vector<Basis> bases(node.size(),Basis{});
    for(auto f:face){
        int a=f[0],b=f[1],c=f[2];
        double r=area(f);
        for(int k=0;k<3;k++){
            Basis &h=bases[f[k]];
            if(h.quality<r)h={a,b,c,(float)r};
        }
    }
    for(const Link &link:links){
        if(link.rest>.00011f)continue;
        auto &a=bases[link.a],&b=bases[link.b];
        Basis g=a.quality>=b.quality?a:b;
        if(g.quality<2.e-6f)continue;
        UV e=node[link.b].uv-node[link.a].uv;
        UV u=node[g.b].uv-node[g.a].uv,v=node[g.c].uv-node[g.a].uv;
        double d=det(u,v);
        float x=(float)(det(e,v)/d),y=(float)(det(u,e)/d);
        if(fabsf(x)+fabsf(y)<.2f)hints.push_back({link.a,link.b,g.a,g.b,g.c,x,y});
    }
}
void orient(){
    for(auto h:hints){
        if(asleep&&idle(h.a))continue;
        V &a=node[h.a].p,&b=node[h.b].p;
        V e=(node[h.v].p-node[h.u].p)*h.x+(node[h.w].p-node[h.u].p)*h.y;
        V d=b-a;
        float q=mag2(e),s=inv[h.a]+inv[h.b];
        if(q<1.e-16f||s<1.e-9f||dot(d,e)>=q*.62f)continue;
        V push=e*((.79f-dot(d,e)/q)/s);
        b+=push*inv[h.b];a-=push*inv[h.a];
    }
}
// A point/triangle test misses an edge crossing through the middle of a
// large face. Test interior line contacts on the exposed boundary pairs.
struct SegmentBox {V lo,hi;};
struct RimHit {int a,b,c,d;float x,y;V n;float gap,scale;};
vector<SegmentBox> boxes;
vector<Cell> edgeCells;vector<int> edgeHeads;
vector<unsigned char> rim;vector<int> rimEdges;
vector<RimHit> lineHits;
void indexRim(){
    rimEdges.clear();lineHits.clear();
    rim.resize(links.size());memset(rim.data(),0,links.size());
    for(auto &b:borders){
        for(int j=offsets[b.a];j<offsets[b.a+1];j++){
            int id=incident[j];const auto &l=links[id];
            if(l.a==b.b||l.b==b.b){rim[id]=1;rimEdges.push_back(id);break;}
        }
    }
}
void linePair(int key,int index,float gap,float margin){
    if(rim[index]&&index<=key)return;
    const auto &A=links[key],&B=links[index];
    int a=A.a,b=A.b,c=B.a,d=B.b;
    if(a==c||a==d||b==c||b==d)return;
    if(asleep&&idle(a)&&idle(c))return;
    V ua=p0[b]-p0[a],ub=p0[d]-p0[c],w=p0[a]-p0[c];
    float aa=mag2(ua),bb=mag2(ub),ab=dot(ua,ub),aw=dot(ua,w),bw=dot(ub,w);
    float den=aa*bb-ab*ab;
    if(den<=max(1.e-27f,1.e-7f*aa*bb))return;
    float s=ab*bw-bb*aw,t=aa*bw-ab*aw;
    if(s<=0||t<=0||s>=den||t>=den)return;
    s/=den;t/=den;
    V old=w+ua*s-ub*t;
    float d2=mag2(old);if(d2>margin*margin||d2<1.e-13f)return;
    if(part[a]==part[c]||sharedChart){
        UV r=node[a].uv*(1-s)+node[b].uv*s-node[c].uv*(1-t)-node[d].uv*t;
        if(r.x*r.x+r.y*r.y<2.25*gap*gap)return;
    }
    float l=sqrtf(d2);
    V n=old*(1.f/l);
    V pred=node[a].p-node[c].p+(node[b].p-node[a].p)*s-(node[d].p-node[c].p)*t;
    if(l>gap+buf&&dot(pred,n)>gap+buf)return;
    float total=inv[a]*(1-s)*(1-s)+inv[b]*s*s+inv[c]*(1-t)*(1-t)+inv[d]*t*t;
    if(total<1.e-8f)return;
    if(asleep&&l<gap+buf){if(idle(a))wake(part[a]);if(idle(c))wake(part[c]);}
    lineHits.push_back({a,b,c,d,s,t,n,min(gap,l+.001f),.86f/total});
}
vector<int> testEdges;
void rimSearch(float gap,float margin,float scale){
    lineHits.clear();
    if(!rimEdges.size())return;
    int n=(int)links.size();
    unsigned size=64;while(size<2*(unsigned)n)size*=2;
    edgeHeads.resize(size);memset(edgeHeads.data(),0,size*sizeof(int));
    edgeCells.resize(n);boxes.resize(n);
    V ext={};
    auto cell=[&](float x){return (int)floorf(x*scale);};
    for(int k=0;k<n;k++){
        const auto &e=links[k];
        if(e.rest<gap*1.26f)continue;
        auto &a=swept[e.a],&b=swept[e.b];
        V lo=boxMin(a.lo,b.lo),hi=boxMax(a.hi,b.hi);
        V p=(lo+hi)*.5f;
        ext=boxMax(ext,(hi-lo)*.5f);
        boxes[k]={lo,hi};
        int x=cell(p.x),y=cell(p.y),z=cell(p.z);
        int &link=edgeHeads[cellKey(x,y,z)&(size-1)];
        edgeCells[k]={x,y,z,link};link=k+1;
    }
    V m={margin,margin,margin};
    testEdges.clear();
    for(int k=0;k<n;k++){
        auto &e=links[k];if(e.rest<gap*1.26f)continue;
        auto &x=boxes[k];
        // A sharp fold between exposed features can also cross the floor
        // layer. Test interior edges near fixed obstacles as well.
        rim[k]=rim[k]==1?1:(x.lo.z<6.f*gap?2:0);
        if(rim[k])testEdges.push_back(k);
    }
    for(int k:testEdges){
        if(links[k].rest<gap*1.26f)continue;
        V a=boxes[k].lo-m,b=boxes[k].hi+m;
        auto test=[&](int j){
            auto &r=boxes[j];
            if(a.x<=r.hi.x&&b.x>=r.lo.x&&a.y<=r.hi.y&&b.y>=r.lo.y&&a.z<=r.hi.z&&b.z>=r.lo.z)
                if(links[j].rest>=gap*1.26f)linePair(k,j,gap,1.e4f);
        };
        int x0=cell(a.x-ext.x),y0=cell(a.y-ext.y),z0=cell(a.z-ext.z);
        int X=cell(b.x+ext.x),Y=cell(b.y+ext.y),Z=cell(b.z+ext.z);
        if((double)(X-x0+1)*(Y-y0+1)*(Z-z0+1)>512){for(int j=0;j<n;j++)test(j);continue;}
        for(int z=z0;z<=Z;z++)for(int y=y0;y<=Y;y++)for(int x=x0;x<=X;x++){
            for(int h=edgeHeads[cellKey(x,y,z)&(size-1)];h;h=edgeCells[h-1].n){
                auto c=edgeCells[h-1];
                if(c.x==x&&c.y==y&&c.z==z)test(h-1);
            }
        }
    }
}
void rimSolve(){
    for(auto &h:lineHits){
        V &a=node[h.a].p,&b=node[h.b].p,&c=node[h.c].p,&d=node[h.d].p;
        V v=(a-c)+(b-a)*h.x-(d-c)*h.y;
        float dn=dot(v,h.n),pen=h.gap-dn;
        if(pen<=0)continue;
        V q=(p0[h.a]-p0[h.c])+(p0[h.b]-p0[h.a])*h.x-(p0[h.d]-p0[h.c])*h.y;
        V tang=v-q-h.n*dot(v-q,h.n);
        V dx=(h.n*min(pen,.012f)-tang*min(1.f,.53f*mat.friction*pen/max(1.e-8f,norm(tang))))*h.scale;
        a+=dx*(inv[h.a]*(1-h.x));b+=dx*(inv[h.b]*h.x);
        c-=dx*(inv[h.c]*(1-h.y));d-=dx*(inv[h.d]*h.y);
        if(part[h.a]==part[h.c])contactSelf++;else contactPairs++;
    }
}
// Predict a local swept box per point. Global speed peaks must not
// expand every other patch's narrow phase.
vector<SegmentBox> swept;
V boxMin(V a,V b)const{return {min(a.x,b.x),min(a.y,b.y),min(a.z,b.z)};}
V boxMax(V a,V b)const{return {max(a.x,b.x),max(a.y,b.y),max(a.z,b.z)};}
bool meets(const SegmentBox&b,V lo,V hi)const{
    return b.lo.x<=hi.x&&b.hi.x>=lo.x&&b.lo.y<=hi.y&&b.hi.y>=lo.y&&b.lo.z<=hi.z&&b.hi.z>=lo.z;
}
void detailContacts(){
    if(reusable())return;
    buf=(grip.id>=0?.0036f:.0048f); reuse=12; anchors=p0;
    touches.clear();int n=(int)node.size();unsigned size=64;
    while(size<(unsigned)4*n)size*=2;
    float gap=mat.gap*1.08f,margin=gap+buf;
    float scale=1.f/clampf(1.28f*sqrtf((float)totalArea/n),.033f,.16f);
    cells.resize(n);buckets.resize(size);memset(buckets.data(),0,size*sizeof(int));
    auto cell=[&](float x){return (int)floorf(x*scale);};
    V ext={},d={margin,margin,margin};
    swept.resize(n);
    for(int j=0;j<n;j++){
        V a=p0[j],b=node[j].p;
        V lo=boxMin(a,b),hi=boxMax(a,b);
        swept[j]={lo,hi};ext=boxMax(ext,hi-lo);
        V p=(a+b)*.5f;
        int x=cell(p.x),y=cell(p.y),z=cell(p.z);
        int &link=buckets[cellKey(x,y,z)&(size-1)];
        cells[j]={x,y,z,link};link=j+1;
    }
    ext=ext*.5f;
    rimSearch(gap,margin,scale);
    for(int fi=0;fi<(int)face.size();fi++){
        Tri t=face[fi];
        auto &a=swept[t[0]],&b=swept[t[1]],&c=swept[t[2]];
        V lo=boxMin(a.lo,boxMin(b.lo,c.lo))-d;
        V hi=boxMax(a.hi,boxMax(b.hi,c.hi))+d;
        int X=cell(hi.x+ext.x),Y=cell(hi.y+ext.y),Z=cell(hi.z+ext.z);
        int x0=cell(lo.x-ext.x),y0=cell(lo.y-ext.y),z0=cell(lo.z-ext.z);
        auto test=[&](int k){
            if(k==t[0]||k==t[1]||k==t[2]||!meets(swept[k],lo,hi))return;
            candidate(k,t[0],t[1],t[2],gap,1.e4f,owner[fi]);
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
