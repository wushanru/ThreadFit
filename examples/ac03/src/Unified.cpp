// A provides the exact reference surfaces. ThreadFit C integrates perturbations in the moving frame.
#include "Flow.cpp"
#include "BlendContact.inl"
struct Puppet {
 BlendContact join;
 Garment*s;Draw*d;
 struct Layer{std::vector<V> now;} layer[9];
 const V* track[10]={};std::vector<V> cloud;
 int n(int j)const{return j==7?4:d->patches[j==9?1:j].n;}
};
API(ac_open) Puppet* ac_open(Garment*g,Draw*d){
 if(!d||d->count!=9||!g||g->count!=3||fit_reference_mode(g,1)||fit_reference_topology(g,d))return nullptr;
 auto*p=new Puppet;p->s=g;p->d=d;
 for(int j=0;j<9;j++)p->layer[j].now.resize(p->n(j));
 p->cloud.resize(p->n(5)+p->n(6));
 for(int j=0;j<3;j++)fit_lock_cut(g,j,1);
 fit_set_incidence(g,.37f);return p;
}
API(ac_track) V* ac_track(Puppet*p,int j,int n){
 if(j<0||j>=10||n!=p->n(j)*(j==9?112:206))return nullptr;
 V*q=(V*)malloc(n*sizeof(V));p->track[j]=q;return q;
}
API(ac_pose) void ac_pose(Puppet*p,int wi,int ri,float walk,float run,float pressure,float embedded,int awake){
 auto*g=p->s;g->referenceSpeed=embedded;
 const float idle=1.f-run-walk;
 for(int j=0;j<9;j++){
  int n=p->n(j);V*dst=j<3?g->items[j]->posed.data():p->layer[j].now.data();
  auto*b=p->track[j],*w=b+(1+wi)*n,*r=b+(94+ri)*n;
  float mixCold=j==1?run*(1-pressure):0;
  if(idle==1||walk==1||(run==1&&(mixCold==1||mixCold==0))){
    memcpy(dst,idle==1?b:walk==1?w:mixCold==1?p->track[9]+ri*n:r,n*sizeof(V));
  }else{
    for(int i=0;i<n;i++)dst[i]=b[i]*idle+w[i]*walk+r[i]*run;
    if(mixCold>0){
      auto*cold=p->track[9]+ri*n;
      for(int i=0;i<n;i++)dst[i]+=(cold[i]-r[i])*mixCold;
    }
  }
 }
 const float transition=max(walk*run,max(idle*run,walk*idle));
 if(transition>.0001f)p->join.project(*g->items[0],p->layer[5].now.data(),p->layer[6].now.data(),p->track[5],p->track[6],p->n(5),p->n(6),transition);
 if(awake){
  memcpy(p->cloud.data(),p->layer[5].now.data(),p->n(5)*sizeof(V));
  memcpy(p->cloud.data()+p->n(5),p->layer[6].now.data(),p->n(6)*sizeof(V));
  fit_reference_body(g,p->cloud.data(),p->cloud.size());
 }else{
  g->frame.sample(g->rootVelocity,g->hz);
  for(int j=0;j<3;j++){
   auto&a=*g->items[j];
   memcpy(a.current.data(),a.posed.data(),p->n(j)*sizeof(V));
  }
 }
}
API(ac_settle) float ac_settle(Puppet*p,float decay){
 float high=0;
 for(int j=0;j<3;j++){
  Part&a=*p->s->items[j];
  for(int i=0;i<p->n(j);i++){
   V q=a.current[i]-a.posed[i];high=hi(high,dot(q,q));
   if(decay<1)a.current[i]=a.posed[i]+q*decay;
  }
 }
 return sqrtf(high);
}
API(ac_head) V* ac_head(Puppet*p){return p->layer[7].now.data();}
API(ac_draw) void ac_draw(Puppet*p){
 for(int j=0;j<9;j++){
   if(j==7)continue;
   auto&q=p->d->patches[j];
   auto*x=p->layer[j].now.data();
   if(j<3)memcpy(x,p->s->items[j]->current.data(),q.n*sizeof(V));
   if(j==5)memcpy(q.p.data(),x,q.n*sizeof(V));else q.bake(x,false);
 }
}
#include "Audit.inl"
// Slot 7 is unused by the pair audit. Use it to check the Unity body after
// skinning, independently of the low resolution collision carrier.
API(verify_skin) void verify_skin(Diagnostics*b,const V*x,int nv,const int*t,int ni){
 auto&m=b->list[7];if(!m)m=new collisionAudit::Mesh(nv,ni/3,(collisionAudit::T*)t);
 m->fit((collisionAudit::P*)x);
}
