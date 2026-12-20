// ThreadFit / Cut - independent dynamic topology module. MIT.
#ifdef __wasm__
#include "../runtime/src/tiny.h"
#define API(n) extern "C" __attribute__((export_name(#n)))
#else
#include <stdint.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <algorithm>
#include <vector>
#ifdef _WIN32
#define API(n) extern "C" __declspec(dllexport)
#else
#define API(n) extern "C" __attribute__((visibility("default")))
#endif
#endif
using std::vector;
using std::min;
using std::max;

namespace cut {
struct V {
    float x,y,z;
    V operator+(V b) const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b) const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(float k) const{return {x*k,y*k,z*k};}
    V& operator+=(V b){return *this=*this+b;}
    V& operator-=(V b){return *this=*this-b;}
};
inline float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline float mag2(V a){return dot(a,a);}
inline float norm(V a){return sqrtf(mag2(a));}
inline V unit(V a){return a*(1.f/sqrtf(max(1e-22f,mag2(a))));}
inline float clampf(float a,float l,float h){return max(l,min(h,a));}
inline bool valid(V a){return isfinite(a.x)&&isfinite(a.y)&&isfinite(a.z);}
struct UV {
    double x,y;
    UV operator+(UV b) const{return {x+b.x,y+b.y};}
    UV operator-(UV b) const{return {x-b.x,y-b.y};}
    UV operator*(double k) const{return {x*k,y*k};}
};
inline double det(UV a,UV b){return a.x*b.y-a.y*b.x;}
inline double len(UV a){return sqrt(a.x*a.x+a.y*a.y);}
struct Node {
    V p,v;
    UV uv; // Cartesian coordinates of the flat cut pattern in metres
    int pin;
};
struct Tri {int a[3];int operator[](int q) const{return a[q];}};
struct Pair {int a,b;};
struct Groups {
    vector<int> root;
    void init(int n){root.resize(n);for(int k=0;k<n;k++)root[k]=k;}
    int get(int x){int r=x;while(root[r]!=r)r=root[r];while(x!=r){int y=root[x];root[x]=r;x=y;}return r;}
    void join(int x,int y){x=get(x);y=get(y);if(x!=y)root[max(x,y)]=min(x,y);}
};
// Integer, open-addressed edge dictionary. Entries are never erased individually.
struct Entry {uint64_t key; int value;};
struct Edges {
    vector<Entry> arr; unsigned mask=0;
    void init(int maxEntries){
        unsigned n=16;while(n<(unsigned)maxEntries*2)n<<=1;
        mask=n-1;arr.resize(n);memset(arr.data(),0,sizeof(Entry)*n);
    }
    int &at(int a,int b){
        uint64_t k=((uint64_t)(min(a,b)+1)<<32)|(unsigned)max(a,b);
        uint64_t h=(k^(k>>30))*0xbf58476d1ce4e5b9ull;
        unsigned i=(unsigned)((h^(h>>27))*0x94d049bb133111ebull>>32)&mask;
        while(arr[i].key && arr[i].key!=k)i=(i+1)&mask;
        arr[i].key=k;return arr[i].value;
    }
};
inline int next(int i){return i%3==2?i-2:i+1;}
inline int prev(int i){return i%3==0?i+2:i-1;}
struct Fabric {
    static constexpr int maxN=32000,maxT=58000;
    bool table=false;
    int maxPatch=maxT;
    vector<Node> node;
    vector<Tri> face;
    vector<int> part;
    vector<Pair> borders,slices;
    vector<V> points,velocity;
    vector<float> coords;
    vector<int> pins;
    vector<float> staging;
    vector<Tri> stagedFaces;
    int parts=0,loose=0,edges=0,revision=0;
    double totalArea=0;
    double area(int a,int b,int c)const{return det(node[b].uv-node[a].uv,node[c].uv-node[a].uv)*.5;}
    double area(Tri f)const{return area(f[0],f[1],f[2]);}
    int vert(int c)const{return face[c/3][c%3];}
    int add(int a,int b,double t){
        const Node x=node[a],y=node[b];
        Node v={x.p+(y.p-x.p)*(float)t,x.v+(y.v-x.v)*(float)t,x.uv+(y.uv-x.uv)*t,x.pin&&y.pin};
        int i=(int)node.size();node.push_back(v);return i;
    }
    void view(){
        int n=(int)node.size();
        points.resize(n);velocity.resize(n);coords.resize(2*n);pins.resize(n);
        for(int j=0;j<n;j++){
            auto &v=node[j];points[j]=v.p;velocity[j]=v.v;
            coords[j*2]=(float)v.uv.x;coords[2*j+1]=(float)v.uv.y;pins[j]=v.pin;
        }
    }
    void rebuild();
    int grid(int w,int h,float width,float height,float top,float gather);
    int line(double ax,double ay,double bx,double by,V right,V up,int track=-1,int chart=-1);
    // physics
    #include "Solver.inl"
    #include "Blade.inl"
};
static Fabric fab;
void Fabric::rebuild(){
    const int n=(int)node.size(),nt=(int)face.size();
    Groups ds;ds.init(n);
    Edges ed;ed.init(nt*3);
    totalArea=0;edges=parts=loose=0;
    for(int t=0;t<nt;t++){
        Tri u=face[t];totalArea+=area(u);
        ds.join(u[0],u[1]);ds.join(u[1],u[2]);
        for(int j=0;j<3;j++){
            int &e=ed.at(u[j],u[(j+1)%3]);if(e==0)edges++;e++;
        }
    }
    vector<int> id(n,0),bound(n,0);
    for(int j=0;j<n;j++)if(node[j].pin)bound[ds.get(j)]=1;
    part.resize(n);
    for(int j=0;j<n;j++){
        int k=ds.get(j);if(!id[k]){id[k]=++parts;loose+=1-bound[k];}
        part[j]=id[k]-1;
    }
    borders.clear();slices.clear();
    for(auto t:face)for(int j=0;j<3;j++){
        int a=t[j],b=t[(j+1)%3];
        if(ed.at(a,b)==1)borders.push_back({a,b});
    }
    revision++;if(!table)rebuildSolver();view();
}
int Fabric::grid(int w,int h,float width,float height,float top,float gather){
    if(w<1||h<1||w>256||h>256||(w+1)*(h+1)>maxN||2*w*h>maxT||
       !(width>0&&height>0&&width<100&&height<100&&fabsf(top)<100&&fabsf(gather)<=1))return -1;
    lift();tool.strokes=0;sharedChart=true;lips.clear();node.clear();face.clear();grip={};elapsed=peak=0;
    double step=width/w,full=0;
    vector<float> y(w+1),x(w+1);x[0]=0;
    for(int j=0;j<=w;j++){
        y[j]=gather*width*.033f*sinf(j*25.13274123f/w);
        if(j>0){double d=y[j]-y[j-1];full+=sqrt(max(.10*step*step,step*step-d*d));x[j]=(float)full;}
    }
    for(int r=0;r<=h;r++)for(int j=0;j<=w;j++){
        double m=(double)width*j/w,z=(double)height*r/h;
        node.push_back({{float(x[j]-.5*full),y[j],float(top-height+z)},{},{m,z},r==h});
        if(r&&j){
            int d=r*(w+1)+j,a=d-w-2,b=a+1,c=d-1;
            if((j+r)%2){face.push_back({a,b,c});face.push_back({b,d,c});}
            else {face.push_back({a,b,d});face.push_back({d,c,a});}
        }
    }
    rebuild();return (int)node.size();
}
struct Side {double t,e;};
struct Hit {double t;int a,b;double f;};
struct Split {int a,b,k; double frac; int next;};
struct Chord {int a,b;int inner;};
struct Small {
    Tri q[22];int n;
    bool edge(int a,int b,int k){
        for(int j=0;j<n;j++)for(int l=0;l<3;l++){
            int u=q[j][l],v=q[j][(l+1)%3],w=q[j][(l+2)%3];
            if((u==a&&v==b)||(u==b&&v==a)){
                q[j]={u,k,w};q[n++]={k,v,w};return true;
            }
        }
        return false;
    }
    bool inner(int k,Fabric &f){
        // An endpoint can fall exactly on a diagonal introduced by the
        // preceding split, e.g. a stroke toward the opposite vertex.
        // Split both incident faces rather than making a zero-area fan.
        for(int j=0;j<n;j++)for(int l=0;l<3;l++){
            int a=q[j][l],b=q[j][(l+1)%3];
            if(fabs(f.area(a,b,k))>1.e-13)continue;
            UV e=f.node[b].uv-f.node[a].uv,d=f.node[k].uv-f.node[a].uv;
            double t=d.x*e.x+d.y*e.y;
            if(t<=0||t>=e.x*e.x+e.y*e.y)continue;
            for(int i=j+1;i<n;i++)for(int v=0;v<3;v++){
                if(q[i][v]==b&&q[i][(v+1)%3]==a)
                    return edge(a,b,k)&&edge(a,b,k);
            }
        }
        for(int j=0;j<n;j++){
            int a=q[j][0],b=q[j][1],c=q[j][2];
            if(f.area(a,b,k)>0&&f.area(b,c,k)>0&&f.area(c,a,k)>0){
                q[j]={a,b,k};q[n++]={b,c,k};q[n++]={c,a,k};return true;
            }
        }
        return false;
    }
};
// A finite projected stroke. All pieces of a folded mesh touched along
// the viewing ray are eligible. Original vertex indices survive the edit.
int Fabric::line(double ax,double ay,double bx,double by,V right,V up,int track,int chart){
    const int n=(int)node.size(),nt=(int)face.size();
    double dx=bx-ax,dy=by-ay,L=sqrt(dx*dx+dy*dy);
    if(!nt || !(L>1e-6&&L<1e4)||!valid(right)||!valid(up))return 0;
    dx/=L;dy/=L;
    const double eps=chart>=0?1.e-8:(table?.000002:(enableContact==2&&tool.active==2?.000002:.00006));
    // Estimate the tangent plane of the local pattern at the crack tip.
    // A very thin, inverted facet just behind the blade must not be hit
    // a second time as if it were a new fold on the far side of the cloth.
    // Use a weighted linear fit, anchored at the exact tracked endpoint.
    double xx=0,xy=0,yy=0,rx=0,ry=0,ux=0,uy=0;
    bool local=tool.active==2&&chart<0&&track>=0&&track<n;
    UV tip{}; V tp{};
    if(local){
        tip=node[track].uv;tp=node[track].p;
        for(int j=0;j<n;j++){
           UV q=node[j].uv-tip;double d=q.x*q.x+q.y*q.y;
           if(d<.00003||d>.0025||part[j]!=part[track])continue;
           V p=node[j].p-tp;
           if(mag2(p)>.0036f)continue;
           double w=1./(.00016+d),r=dot(p,right),u=dot(p,up);
           xx+=w*q.x*q.x;xy+=w*q.x*q.y;yy+=w*q.y*q.y;
           rx+=w*q.x*r;ry+=w*q.y*r;ux+=w*q.x*u;uy+=w*q.y*u;
        }
        double det=xx*yy-xy*xy;
        if(det<.02)local=false;
        else{
           double r=(rx*yy-ry*xy)/det,u=(ux*yy-uy*xy)/det;
           ry=(ry*xx-rx*xy)/det;uy=(uy*xx-ux*xy)/det;rx=r;ux=u;
        }
    }
    vector<int> ends;
    vector<Side> sides(n);
    double low=1e20,high=-low;
    auto classify=[&](int i){
        V p=node[i].p;double x=(table||chart>=0?node[i].uv.x:dot(p,right))-ax,y=(table||chart>=0?node[i].uv.y:dot(p,up))-ay;
        if(local&&part[i]==part[track]){
            UV q=node[i].uv-tip;
            double d=q.x*q.x+q.y*q.y;
            if(d<.000144&&mag2(node[i].p-tp)<.000324f){
                double t=min(1.,(.000144-d)/.000080);
                x+=t*(rx*q.x+ry*q.y-x);
                y+=t*(ux*q.x+uy*q.y-y);
            }
        }
        double d=dx*y-dy*x;
        double t=x*dx+y*dy;
        // A vertex behind a tracked tip must keep its side: forcing it
        // onto the infinite line can remove the first micron of a stroke.
        double tol=(chart<0&&(t<-eps||t>L+eps))?0.0000005:eps;
        if(fabs(d)<tol){d=0;if(fabs(t)<eps)t=0;else if(fabs(t-L)<eps)t=L;}
        sides[i]={t,d};
        low=min(low,d);high=max(high,d);
    };
    if(table){for(Tri t:face)for(int k=0;k<3;k++)classify(t[k]);}
    else for(int i=0;i<n;i++)classify(i);
    if(low>eps||high<-eps)return 0;
    // One edge may contain both endpoints of a collinear stroke.
    Edges lookup;lookup.init(nt*3);
    vector<Split> splits;vector<Chord> chords(nt);
    auto onEdge=[&](int a,int b,double f){
        if(a>b){int k=a;a=b;b=k;f=1.-f;}
        if(f<=1e-6)return a;
        if(f>=1.-1e-6)return b;
        int &idx=lookup.at(a,b);
        for(int h=idx;h;h=splits[h-1].next){
            const Split &s=splits[h-1];
            if(fabs(s.frac-f)<1e-5)return s.k;
            if(s.next&&splits[s.next-1].next)return -1;
        }
        int i=add(a,b,f);
        splits.push_back({a,b,i,f,idx});idx=(int)splits.size();
        return i;
    };
    auto fail=[&](int err){node.resize(n);return err;};
    int count=0;
    for(int j=0;j<nt;j++){
        auto u=face[j];if(chart>=0&&part[u[0]]!=chart)continue;Hit hh[4];int m=0;
        for(int e=0;e<3;e++){
            int a=u[e],b=u[(e+1)%3];
            Side s=sides[a],r=sides[b];
            if(s.e==0)hh[m++]={s.t,a,a,0};
            else if(s.e*r.e<0){
                double f=s.e/(s.e-r.e);
                hh[m++]={s.t+(r.t-s.t)*f,a,b,f};
            }
        }
        if(m!=2)continue;
        Hit g=hh[0],h=hh[1];if(g.t>h.t){g=hh[1];h=hh[0];}
        double start=max(0.,g.t),stop=min(L,h.t),span=h.t-g.t;
        if(stop-start<=1e-7)continue;
        bool along=g.a==g.b&&h.a==h.b;
        int inner=0;
        auto point=[&](Hit p,Hit q,double t,int bit){
            if(fabs(t-p.t)<=min(eps,.25*span))return p.a==p.b?p.a:onEdge(p.a,p.b,p.f);
            if(along)return onEdge(g.a,h.a,(t-g.t)/span);
            double f=(t-p.t)/(q.t-p.t);
            Node a=node[p.a],b=node[p.b],c=node[q.a],d=node[q.b];
            auto mix=[&](V a,V b,V c,V d){
                V x=a+(b-a)*(float)p.f,y=c+(d-c)*(float)q.f;
                return x+(y-x)*(float)f;
            };
            UV x=a.uv+(b.uv-a.uv)*p.f,y=c.uv+(d.uv-c.uv)*q.f;
            int k=(int)node.size();
            node.push_back({mix(a.p,b.p,c.p,d.p),mix(a.v,b.v,c.v,d.v),x+(y-x)*f,0});
            inner|=bit;return k;
        };
        int a=point(g,h,start,1),b=point(h,g,stop,2);
        if(a==b&&a>=0&&a<n)continue;
        if(a==b||a<0||b<0)return fail(-2);
        if(chart<0&&tool.active==2&&stop==L)ends.push_back(b);
        chords[j]={a,b,inner};count++;
    }
    if(!count)return fail(0);
    if(node.size()>maxN)return fail(-1);
    // Conforming refinements are also applied to a non-crossing neighbour.
    vector<Tri> out;out.reserve(nt+count*4);
    Edges seam;seam.init(nt*3+count*15);
    for(int j=0;j<nt;j++){
        Tri u=face[j];Small t;t.q[0]=u;t.n=1;
        for(int e=0;e<3;e++){
            int a=u[e],b=u[(e+1)%3];int h=lookup.at(a,b);
            if(!h)continue;
            Split s=splits[h-1];
            if(!t.edge(a,b,s.k))return fail(-3);
            if(s.next){
                Split r=splits[s.next-1];
                if(r.next||!t.edge(s.k,r.frac<s.frac?s.a:s.b,r.k))return fail(-3);
            }
        }
        Chord c=chords[j];
        if(c.a!=c.b){
            if((c.inner&1)&&!t.inner(c.a,*this))return fail(-4);
            if((c.inner&2)&&!t.inner(c.b,*this))return fail(-4);
            bool found=false;
            for(int l=0;l<t.n;l++)for(int e=0;e<3;e++){
                int a=t.q[l][e],b=t.q[l][(e+1)%3];
                if((a==c.a&&b==c.b)||(a==c.b&&b==c.a))found=true;
            }
            if(!found)return fail(-5);
            seam.at(c.a,c.b)=1;
        }
        for(int l=0;l<t.n;l++)out.push_back(t.q[l]);
    }
    int faces=(int)out.size();
    if(faces>maxT)return fail(-1);
    // Connected fans of face corners retain a common node. A crack tip
    // inside a face remains linked to the uncut material around the tip.
    Groups fan;fan.init(faces*3);
    Edges mates;mates.init(faces*3);
    vector<Pair> severed;
    auto vertex=[&](int k){return out[k/3][k%3];};
    double areaNow=0;
    for(int t=0;t<faces;t++){
        double ar=area(out[t]);if(!(ar>1e-15))return fail(-6);areaNow+=ar;
        for(int k=3*t;k<3*t+3;k++){
            int a=vertex(k),b=vertex(next(k));
            int &i=mates.at(a,b);
            if(i==0)i=k+1;
            else {
                if(i<0||vertex(i-1)!=b)return fail(-7);
                int c=i-1;
                if(seam.at(a,b))severed.push_back({c,k});
                else {fan.join(k,next(c));fan.join(next(k),c);}
                i=-1;
            }
        }
    }
    if(!severed.size())return fail(0);
    if(fabs(areaNow-totalArea)>max(1e-12,totalArea*1e-10))return fail(-8);
    vector<int> seen(node.size(),0),map(faces*3,-1);
    vector<unsigned char> touched;
    if(table){
        touched.resize(n);
        for(auto s:severed)for(int k:{s.a,next(s.a)}){
            int v=vertex(k);if(v<n)touched[v]=1;
        }
    }
    for(int k=0;k<faces*3;k++){
        int &dst=map[fan.get(k)],v=vertex(k);
        if(table&&v<n&&!touched[v])continue;
        if(dst<0){
            if(!seen[v]){seen[v]=1;dst=v;}
            else {seen[v]=2;Node copy=node[v];dst=(int)node.size();node.push_back(copy);}
        }
        out[k/3].a[k%3]=dst;
    }
    // An isolated incision with two interior tips needs a free node on
    // each bank, even when the incision fits entirely into one triangle.
    for(auto s:severed){
        int a=vertex(s.a),b=vertex(next(s.a));
        if(a==vertex(next(s.b))&&b==vertex(s.b)){
            for(int c:{s.a,s.b}){
                int p=vertex(c),q=vertex(next(c)),r=vertex(prev(c)),mid=add(p,q,.5);
                out[c/3].a[next(c)%3]=mid;
                out.push_back({mid,q,r});
            }
        }
    }
    if(node.size()>maxN||out.size()>maxT)return fail(-1);
    if(table){
        if((int)out.size()>maxPatch)return fail(-1);
        face=out;return (int)severed.size();
    }
    // Keep only sleep states from unmodified, disconnected material.
    // Old indices survive line(). Any touched island necessarily owns a
    // vertex of its old face in the chord list, including interior cuts.
    vector<int> resting;
    if(asleep){
        vector<int> affected(parts,0);
        for(int j=0;j<nt;j++)if(chords[j].a!=chords[j].b)affected[part[face[j][0]]]=1;
        for(int j=0;j<n;j++)if(!affected[part[j]]&&idle(j))resting.push_back(j);
    }
    if(enableContact==2)for(auto s:severed){
        int a=vertex(s.a),b=vertex(next(s.a)),c=vertex(s.b),d=vertex(next(s.b));
        int p=vertex(prev(s.a)),q=vertex(prev(s.b));
        if(node[a].uv.x==node[d].uv.x&&node[a].uv.y==node[d].uv.y)
            openLip(a,b,c,d,p,q);
        else openLip(a,b,d,a,p,q);
    }
    face=out;rebuild();
    if(resting.size()){
        for(int k:resting){
            auto &i=islands[part[k]];i.asleep=1;i.still=36;p0[k]=node[k].p;
        }
        schedules();
    }
    if(chart<0&&tool.active==2){
        double best=1e20;tool.tip=-1;
        for(int k:ends)if(k<(int)seen.size()&&seen[k]==1){
             V p=node[k].p;
             double x=dot(p,right)-bx,y=dot(p,up)-by,d=x*x+y*y;
             if(d<best){tool.tip=k;best=d;}
        }
    }
    int changes=(int)severed.size();
    // With a foreshortened or turned triangle the outgoing screen ray may
    // leave a very short bridge at the previous tip. Model the blade's
    // 2.5 mm maximum contact width in pattern space only for a continuing stroke.
    // Never join independent sheets or resume an unrelated cut automatically.
    if(chart<0&&track>=0&&track<n&&seen[track]==1){
        double best=.0025;int target=-1;
        auto consider=[&](int v){
            if(v<n||v>=(int)seen.size()||seen[v]!=1||part[v]!=part[track])return;
            double len2=len(node[v].uv-node[track].uv);
            if(len2<1.e-6||len2>=best||mag2(node[v].p-node[track].p)>max(7.e-6f,.64f*mat.gap*mat.gap))return;
            best=len2;target=v;
        };
        for(auto s:severed){
            // In a single-face incision one half-edge now ends at the
            // new midpoint. Inspect *both* banks to find both actual tips.
            consider(vertex(s.a));consider(vertex(next(s.a)));
            consider(vertex(s.b));consider(vertex(next(s.b)));
        }
        if(target>=0){
            UV a=node[track].uv,b=node[target].uv;
            int bridged=line(a.x,a.y,b.x,b.y,{},{},-1,part[track]);
            changes+=max(0,bridged);
        }
    }
    return changes;
}
}
using namespace cut;
API(cut_grid) int cut_grid(int w,int h,float width,float height,float top,float gather){return fab.grid(w,h,width,height,top,gather);}
API(cut_line) int cut_line(float ax,float ay,float bx,float by,float rx,float ry,float rz,float ux,float uy,float uz){
    fab.lift();return fab.line(ax,ay,bx,by,{rx,ry,rz},{ux,uy,uz});
}
API(cut_continue) int cut_continue(int track,float ax,float ay,float bx,float by,float rx,float ry,float rz,float ux,float uy,float uz){
    fab.lift();return fab.line(ax,ay,bx,by,{rx,ry,rz},{ux,uy,uz},track);
}
API(cut_count) int cut_count(int k){
    switch(k){
        case 0:return (int)fab.node.size();case 1:return (int)fab.face.size();
        case 2:return fab.parts;case 3:return fab.loose;case 4:return fab.edges;
        case 5:return (int)fab.borders.size();case 6:return fab.revision;
        case 7:return fab.asleep;case 8:return fab.asleepV;case 9:return (int)(fab.touches.size()+fab.lineHits.size());
    }
    return 0;
}
API(cut_view) const void* cut_view(int k){
    switch(k){
        case 0:return fab.points.data();case 1:return fab.coords.data();case 2:return fab.face.data();
        case 3:return fab.part.data();case 4:return fab.borders.data();case 5:return fab.velocity.data();
        case 6:return fab.pins.data();case 7:return fab.staging.data();case 8:return fab.stagedFaces.data();
    }
    return nullptr;
}

API(cut_step) int cut_step(float x,float y,float z){return fab.step({x,y,z});}
API(cut_rod) int cut_rod(float x,float y,float z,float radius,float halfLength){
    if(!valid({x,y,z})||!(radius>=0&&radius<100&&halfLength>=0&&halfLength<500))return 0;
    fab.wakeAll();fab.rod={x,y,z,radius,halfLength};return 1;
}
API(cut_settings) int cut_settings(int substeps,int iterations,int contact){
    if(substeps<1||substeps>32||iterations<2||iterations>64)return 0;
    int next=contact==2?2:(contact!=0);
    bool detailChanged=(next==2)!=(fab.enableContact==2);
    fab.wakeAll();fab.nsub=substeps;fab.passes=iterations;fab.enableContact=next;
    if(detailChanged){
        fab.lips.clear();fab.lineHits.clear();
        if(fab.node.size()&&!fab.table)fab.rebuildSolver();
    }
    return 1;
}
API(cut_material) int cut_material(float gsm,float air,float tan,float damp,float friction,float gap_mm,float warp,float weft,float shear,float bend){
    if(!(gsm>1&&gsm<=5000&&air>=0&&air<5&&tan>=0&&tan<3&&damp>=0&&damp<100&&friction>=0&&friction<3&&
       gap_mm>=1&&gap_mm<=50&&warp>.00001&&warp<1&&weft>.00001&&weft<1&&shear>0&&shear<5&&bend>.001&&bend<10))return 0;
    fab.mat={gsm,air,tan,damp,friction,gap_mm*.001f,warp,weft,shear,bend};
    if(fab.face.size())fab.rebuildSolver();
    return 1;
}
API(cut_metric) float cut_metric(int k){
    switch(k){
      case 0:return (float)fab.totalArea;case 1:return fab.elapsed;case 2:return fab.peak;
      case 3:return (float)fab.folds.size();case 4:return (float)fab.contactSelf;
      case 5:return (float)fab.contactPairs;case 6:return (float)fab.contactRod;
      case 7:return (float)fab.contactFloor;
      case 8:return fab.tool.load;case 9:return fab.tool.extension;
      case 10:return fab.tool.active==1?dot(fab.anchor(),fab.tool.right):fab.tool.cx;
      case 11:return fab.tool.active==1?dot(fab.anchor(),fab.tool.up):fab.tool.cy;
      case 12:return (float)fab.tool.strokes;case 13:return (float)fab.tool.active;
      case 14:return fab.resistance();case 15:return (float)fab.tool.tip;
    }
    return 0;
}
API(cut_grip) int cut_grip(int k,float x,float y,float z){
    if(k<0){fab.grip={};return 1;}
    if(k>=(int)fab.node.size()||!valid({x,y,z})||fab.node[k].pin)return 0;
    fab.grip={k,{x,y,z}};return 1;
}
API(cut_release) int cut_release(){
    fab.lift();int m=0;for(auto &u:fab.node)if(u.pin){u.pin=0;m++;}
    if(m)fab.rebuild();return m;
}
API(cut_impulse) int cut_impulse(int k,float x,float y,float z){
    if(k<0||k>=(int)fab.node.size()||!valid({x,y,z})||fab.node[k].pin)return 0;
    fab.wake(fab.part[k]);fab.node[k].v+=V{x,y,z};fab.velocity[k]=fab.node[k].v;return 1;
}
// Staging isolates bad application data from the live solver.
API(cut_stage) int cut_stage(int n,int t){
    if(n<3||n>Fabric::maxN||t<1||t>Fabric::maxT)return 0;
    fab.staging.resize(9*n);fab.stagedFaces.resize(t);return 1;
}
API(cut_import) int cut_import(){
    int n=(int)fab.staging.size()/9,t=(int)fab.stagedFaces.size();
    if(n<3||t<1)return 0;
    vector<Node> nn(n);
    for(int j=0;j<n;j++){
        float* p=fab.staging.data()+9*j;
        for(int k=0;k<9;k++)if(!(fabsf(p[k])<1000))return -1;
        nn[j]={{p[0],p[1],p[2]},{p[5],p[6],p[7]},{p[3],p[4]},p[8]!=0};
    }
    Edges verify;verify.init(t*3);
    vector<int> used(n,0);
    for(auto q:fab.stagedFaces){
        for(int j=0;j<3;j++)if(q[j]<0||q[j]>=n)return -2;
        UV a=nn[q[0]].uv,b=nn[q[1]].uv,c=nn[q[2]].uv;
        if(!(det(b-a,c-a)>2.e-12))return -3;
        for(int j=0;j<3;j++){
            int x=q[j],y=q[(j+1)%3];used[x]=1;
            int &v=verify.at(x,y);
            if(!v)v=x+1;else if(v==y+1)v=-1;else return -4;
        }
    }
    for(int v:used)if(!v)return -5;
    fab.lift();fab.tool.strokes=0;fab.sharedChart=false;fab.lips.clear();fab.grip={};fab.node=nn;fab.face=fab.stagedFaces;fab.elapsed=fab.peak=0;fab.rebuild();return 1;
}
API(cut_pin) int cut_pin(int k,float x,float y,float z){
    if(k<0||k>=(int)fab.node.size()||!fab.node[k].pin||!valid({x,y,z}))return 0;
    fab.wake(fab.part[k]);fab.node[k].p=fab.points[k]={x,y,z};return 1;
}
API(cut_sleep) int cut_sleep(int on){if(on!=0&&on!=1)return 0;fab.canSleep=on!=0;fab.wakeAll();fab.schedules();return 1;}

API(cut_tool) int cut_tool(float sharpness,float force){
    if(!(sharpness>=0&&sharpness<=1&&force>=.1f&&force<=4.f))return 0;
    fab.lift(); fab.tool.sharp=sharpness;fab.tool.pressure=force;return 1;
}
API(cut_resistance) int cut_resistance(float factor){
    if(!(factor>=.05f&&factor<=20.f))return 0;
    fab.tool.resist=factor;return 1;
}
API(cut_feed) int cut_feed(float ax,float ay,float bx,float by,float rx,float ry,float rz,float ux,float uy,float uz,float seconds){
    return fab.feed(ax,ay,bx,by,{rx,ry,rz},{ux,uy,uz},seconds);
}
API(cut_lift) void cut_lift(){fab.lift();}

#include "Table.inl"