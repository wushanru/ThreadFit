// Unity adapter. Original AC01 source is included without modifying its outfit or constraints.
#include "Unified.cpp"
struct Xf{
 V x,y,z,t;
 V point(V q)const{return x*q.x+y*q.y+z*q.z+t;}
};
static V U(V p){return {-p.x,p.z,-p.y};}
static V F(V p){return {-p.x,-p.z,p.y};}
static float smooth(float a){a=sat(a);return a*a*(3-2*a);}
struct MapPoint{
 unsigned char i,j,k,pad;float a,b;
 V skin(V q,const Xf*t)const{
   V p=t[i].point(q);if(a>.999999f)return p;
   return p*a+t[j].point(q)*b+t[k].point(q)*(1.f-a-b);
 }
};
struct Wear{
 Puppet*p=nullptr;
 vector<MapPoint> w;
 vector<unsigned char> surface;
 int idx[9]={};
 V oldHips={};bool fresh=true;
 ~Wear(){
   if(p){for(auto x:p->track)free((void*)x);fit_draw_close(p->d);fit_close(p->s);delete p;}
 }
 const V* bind(int j){return j<3?p->s->items[j]->bind:p->d->patches[j].fixed;}
 V* buffer(int j){return j<3?p->s->items[j]->posed.data():p->layer[j].now.data();}
 void fitSkirt(const Xf*T){
   // Propagate the support of a moving leg to the drape, smoothly over each cross section.
   auto s=p->s->items[0];const auto&band=*s->band;const int width=band.folds*band.period;
   auto *g=buffer(0);auto *base=bind(0);auto *skin=buffer(5);auto*shoe=buffer(6);
   V anchor=T[16].point({0,-.022f,.926f});
   float dy[2][128]={},dx[2][128]={},knee[2]={},toward[2]={};
   float bend=smooth((1.f-T[2].z.z)/.65f);
   int rows=band.rows;if(rows>128)return;
   float H=hi(.35f,anchor.z-.087f);
   for(int l:{5,6}){
     auto&pts=p->layer[l].now;
     for(int i=0;i<(int)pts.size();i+=2){
       auto v=pts[i];if(v.z>anchor.z+.12f||bind(l)[i].z>.90f||(l==5&&fabsf(bind(l)[i].x)>.160f))continue;
       float z=(anchor.z-v.z)/H;int r=int(sat(z)*(rows-1));
       float y=v.y-anchor.y,x=v.x-anchor.x;
       if(l==5&&bind(l)[i].z>.41f&&bind(l)[i].z<.61f){
         float reach=(fabsf(y)-.136f)*smooth((v.z-anchor.z+.47f)/.28f);
         if(reach>knee[y<0]){knee[y<0]=reach;toward[y<0]=x;}
       }
       for(int h=max(0,r-6);h<=min(rows-1,r+6);h++){
         const float u=hi(0.f,(abs(h-r)-1)*.016f);
         float y0=hi(.122f+.147f*z,fabsf(bind(l)[i].y+.022f)+.034f);
         float x0=hi(.134f+.178f*z,fabsf(bind(l)[i].x)+.026f);
         float yy=fabsf(y)+.034f-y0-u*u*6.f,xx=fabsf(x)+.026f-x0-u*u*6.f;
         dy[y<0][h]=hi(dy[y<0][h],yy);dx[x<0][h]=hi(dx[x<0][h],xx);
       }
     }
   }
   for(int b=0;b<2;b++)for(float*s:{dy[b],dx[b]}){
     for(int j=1;j<rows;j++)s[j]=hi(s[j],s[j-1]-.012f);
     for(int j=rows-2;j>=0;j--)s[j]=hi(s[j],s[j+1]-.020f);
     for(int k=0;k<4;k++)for(int i=1;i<rows-1;i++)s[i]=(s[i-1]+2*s[i]+s[i+1])*.25f;
   }
   for(int j:{0,1,2}){
    V*verts=buffer(j);
    for(int i=0;i<p->n(j);i++){
     V q=bind(j)[i];
     if(q.z>=1.113f)continue;
     if(j==1&&((i>=19990&&i<27830)||(i>=27830&&q.z>.996f&&fabsf(q.x)>.141f)))continue;
     float grid=clamp((1.126f-q.z)*56.5f,0.f,rows-1.001f);
     int h=int(grid);float t=grid-h;
     auto at=[&](const float* values){return values[h]+(values[h+1]-values[h])*t;};
     float high=hi(knee[1],knee[0]);
     float amount=smooth(high/.29f);
     float f=smooth((1.113f-q.z)/(.248f+.136f*amount));
     float wide=hi(0.f,1.11f-q.z);
     float front=smooth((.084f+.07f*wide-q.y-.023f)/(.165f+.09f*wide));
     float travel[2]={};
     for(int d:{0,1}){
       float hold=knee[d]+.058f*smooth(knee[d]/.28f);
       travel[d]=hi(at(dy[d]),hold)*f;
     }
     float ry=travel[0]*(1-front)-travel[1]*front;
     float rx=(at(dx[q.x<0])+.035f*bend+.022f*amount)*smooth(fabsf(q.x)/.135f)*f;
     float follow=.67f*(toward[1]*front+toward[0]*(1-front))*amount*f;
     float raise=lo(.25f,high*.62f)*f*(knee[1]>knee[0]?front:1-front)+.15f*rx;
     V&v=verts[i];
     if(j==1){float padding=(.019f*amount+.036f*bend)*smooth((1.10f-q.z)/.17f);rx+=padding*smooth(fabsf(q.x)/.09f);ry+=(1-2*front)*padding;}
     v.y+=ry;v.x+=(q.x<0?-rx:rx)+follow;v.z+=raise;
     if(v.z<.16f){float z=v.z;v.z+=smooth((.16f-z)/.15f)*hi(.014f-z,0.f);v.z=hi(.012f,v.z);}
    }
   }
   float legSupport=smooth((.16f-hi(knee[0],knee[1]))/.065f);
   if(legSupport>0)p->join.project(*s,skin,shoe,bind(5),bind(6),p->n(5),p->n(6),.067f*legSupport);
 }
 // Project the sash along the centre-front of the skirt. A global hull can push
 // the ties out through a different panel when the support is already bent.
 void sash(bool solved){
   auto& a=*p->s->items[0];auto& b=*p->s->items[2];
   V*x=solved?a.current.data():a.posed.data(),*y=solved?b.current.data():b.posed.data();
   float support[160];for(auto&v:support)v=2.f;
   for(int i=0;i<a.h.m;i++){
     auto q=a.bind[i];if(fabsf(q.x)>.085f||q.y>-.035f)continue;
     int n=max(0,min(159,int(100*x[i].z)));support[n]=lo(support[n],x[i].y);
   }
   for(int i=1;i<160;i++)support[i]=lo(support[i],support[i-1]+.008f);
   for(int i=158;i>=0;i--)support[i]=lo(support[i],support[i+1]+.008f);
   for(int k=0;k<5;k++)for(int i=1;i<159;i++)support[i]=(support[i-1]+2*support[i]+support[i+1])*.25f;
   for(int i=0;i<b.h.m+b.h.extras;i++){
     float z=clamp(y[i].z*100.f,0.f,158.99f);int n=int(z);
     float front=support[n]+(z-n)*(support[n+1]-support[n])-.009f;
     y[i].y-=smooth((1.127f-b.bind[i].z)/.09f)*hi(0.f,y[i].y-front);
   }
 }
 void live(const Xf*T){
   for(int j:{0,1,2,3,4,5,6,8}){
    auto *base=bind(j);auto *x=buffer(j);auto*map=w.data()+idx[j];
    for(int i=0;i<p->n(j);i++)x[i]=map[i].skin(base[i],T);
   }
   // Keep lapels between the belt and the collar. Keep the cuff on the forearm.
   V *in=buffer(4);const V*src=bind(4);
   for(int i=4320;i<9812;i++){
      V x=src[i];float f=sat((x.z-1.155f)/.198f),front=sat((-x.y-.045f)/.07f);
      f+=front*(1-powf(1.f-f,3.5f)-f);
      // Clear the slightly fuller upper edge of the new body's undershirt.
      x.y-=.0105f*front*smooth((1.214f-x.z)/.031f);
      in[i]=mix(T[1].point(x),T[2].point(x),f);
   }
   for(int i=0;i<p->n(3);i++){
     V v=bind(3)[i];float c=smooth((-v.y-.058f)/.04f)*smooth((v.z-1.133f)/.020f);
     v.y-=c*.008f;
     buffer(3)[i]=T[1].point(v);
   }
   for(int j:{1,2}){
     auto*base=bind(j);auto*x=buffer(j);
     for(int i=0;i<p->n(j);i++){
       V v=base[i];float a=smooth((1.127f-v.z)/.22f);
       if(j==1 && (i>=19990&&i<27830))continue;
       if(j==1&&i>=27830&&fabsf(v.x)>.191f&&v.z>1.03f)continue;
       if(a>0)x[i]=mix(x[i],T[16].point(v),a);
     }
   }
   // Use the same smooth attachment field along both sides of each armhole,
   // including duplicated vertices of the edging.
   for(int i=0;i<p->n(1);i++){
      V v=bind(1)[i];float x=fabsf(v.x),z=v.z;
      if(z<.987f||x<.085f)continue;
      auto M=w[idx[1]+i];bool strip=(i>=19990&&i<27830)||(i>=27830&&M.i>=3&&M.i<=6);
      float arm=smooth((x-.089f-.21f*hi(0.f,1.235f-z))/.088f);
      if(strip)arm+= (1.f-arm)*smooth((1.162f-z)/.12f);
      float elbow=smooth((1.086f-z+.42f*(x-.222f)+.032f)/.136f);
      int side=v.x<0;
      V posed=mix(T[3+side].point(v),T[5+side].point(v),elbow);
      float waist=smooth((1.18f-z)/.132f);
      V trunk=mix(T[2].point(v),T[1].point(v),waist);
      V sleeve=mix(trunk,posed,arm);
      float use=(strip?1.f:smooth((z-1.016f)/.075f))*smooth((x-.085f)/.020f);
      buffer(1)[i]=mix(buffer(1)[i],sleeve,use);
   }
   fitSkirt(T);
   sash(false);
   p->s->referenceSpeed=0.f;
   memcpy(p->cloud.data(),buffer(5),p->n(5)*sizeof(V));
   memcpy(p->cloud.data()+p->n(5),buffer(6),p->n(6)*sizeof(V));
   fit_reference_body(p->s,p->cloud.data(),(int)p->cloud.size());
 }
};
API(hj_open) Wear* hj_open(const void*pr,int a,const char*mesh,int b,const MapPoint*w,int c,const unsigned char*m,int d){
 if(c!=2004996||d!=3431736)return nullptr;
 auto*g=fit_open(pr,a,4,0,60);if(!g)return nullptr;
 auto*draw=fit_draw_open(g,mesh,b,0);if(!draw){fit_close(g);return nullptr;}
 auto*p=ac_open(g,draw);if(!p){fit_draw_close(draw);fit_close(g);return nullptr;}
 auto*h=new Wear;h->p=p;h->w.assign(w,w+c/12);h->surface.assign(m,m+d);
 int off=0;for(int j=0;j<9;j++){h->idx[j]=off;off+=draw->patches[j].n;}
 if(off*12!=c){delete h;return nullptr;}
 return h;
}
API(hj_close) void hj_close(Wear*h){delete h;}
API(hj_reset) void hj_reset(Wear*h){fit_reset(h->p->s);h->fresh=true;}
API(hj_decode) int hj_decode(Wear*h,int j,const unsigned char*B,int size,int type,int n,const float*base,int floats){
 auto*p=h->p;if(j<0||j>9||n!=p->n(j)*(j==9?112:206)||n*3*type!=size||!(type==2||type==4))return -1;
 int stride=p->n(j)*3,N=n*3;
 if(type==2&&floats!=stride)return -2;
 if(p->track[j])return 0;
 auto*v=ac_track(p,j,n);if(!v)return -3;
 if(type==4){
   auto*r=(uint32_t*)v;
   for(int i=0;i<N;i++)r[i]=B[i]|(uint32_t(B[i+N])<<8)|(uint32_t(B[i+2*N])<<16)|(uint32_t(B[i+3*N])<<24);
   for(int t=0;t<N;t+=stride)for(int i=t+3;i<t+stride;i++)r[i]+=r[i-3];
   for(int i=stride;i<N;i++)r[i]+=r[i-stride];
 }else{
   vector<short> last(stride);float*r=(float*)v;
   for(int t=0;t<N;t+=stride)for(int i=0;i<stride;i++){
     int k=t+i;last[i]+=int(B[k])+(int(B[N+k])<<8);r[k]=float(base[i]+last[i]/25000.);
   }
 }
 return 0;
}
API(hj_step) int hj_step(Wear*h,const Xf*pose,int mode,int phase,float pressure,float embedded,const V*motion,const WindSource*wind,float inertia,float spin,int air,int solve){
 auto*p=h->p;auto*g=p->s;
 if(mode<0||mode>2)return -3;
 if(mode&&(!p->track[9]||phase<0||phase>=(mode==1?93:112)))return -4;
 fit_inertia(g,inertia,spin);fit_motion_air(g,air);
 V vel=motion[0];
 if(!mode){
    V pelvis=pose[16].t;
    if(!h->fresh)vel+=cap((pelvis-h->oldHips)*60.f,5.f);
    h->oldHips=pelvis;h->fresh=false;
 }
 fit_set_root_velocity(g,vel.x,vel.y,vel.z);auto om=cap(motion[1],26.f);
 fit_set_frame_spin(g,om.x,om.y,om.z,0,0,0);
 if(mode)ac_pose(p,mode==1?phase:0,mode==2?phase:0,mode==1,mode==2,pressure,embedded,solve);
 else h->live(pose);
 if(solve||!mode){
  const float opts[10]={0,0,0,0,0,0,1,1,1.38f,1};
  vector<Part::Outside> stored,coat;
  if(!mode)coat.swap(g->items[1]->outside);
  if(!mode)stored.swap(g->items[2]->outside);
  int k=fit_step_winds(g,opts,nullptr,0,wind,4);
  if(!mode){
   stored.swap(g->items[2]->outside);coat.swap(g->items[1]->outside);
   // Limit the last push to the small layer gap. Large pose corrections are
   // already shared by the layers upstream.
   auto&j=*g->items[1];
   for(auto q:j.outside){
      V&x=j.current[q.i];V out;float gap=j.parent->envelope.separation(x,out,q.margin);
      if(gap<q.margin)x+=cap(out*(q.margin-gap),.011f);
   }
   h->sash(true);
  }
  if(k)return k;
 }
 ac_draw(p);
 return 0;
}
API(hj_copy) int hj_copy(Wear*h,int j,V*out,V*n,int count){
 if(j<0||j>8||j==7||j==5)return -1;
 auto&q=h->p->d->patches[j];if(count!=q.n+q.uvSplit)return -2;
 for(int i=0;i<count;i++){out[i]=U(q.p[i]);n[i]=U(q.norm[i]);}
 return 0;
}
API(hj_head) void hj_head(Wear*h,V*dest){memcpy(dest,ac_head(h->p),48);}
API(hj_body) void hj_body(Wear*h,V*dst){
 const int N=155988;auto q=h->p;auto*c=q->layer[5].now.data();auto*M=ac_head(q);
 auto*i=(unsigned short*)h->surface.data();auto*w=(float*)(i+N*3);auto*amt=w+N*3;
 for(int j=0;j<N;j++){
  if(amt[j]<=0){V v=F(dst[j]);dst[j]=U(M[3]+M[0]*v.x+M[1]*v.y+M[2]*v.z);continue;}int k=j*3;V a=c[i[k]]*w[k]+c[i[k+1]]*w[k+1]+c[i[k+2]]*w[k+2];
  if(amt[j]<1){V rest=F(dst[j]);V target=M[3]+M[0]*rest.x+M[1]*rest.y+M[2]*rest.z;a=mix(target,a,amt[j]);}
  dst[j]=U(a);
 }
}
