namespace collisionAudit {
using namespace std;
struct P{float x,y,z;};
struct V{
 double x,y,z;
 V operator-(V b)const{return{x-b.x,y-b.y,z-b.z};}
 V cross(V b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
 double dot(V b)const{return x*b.x+y*b.y+z*b.z;}
};
inline V v(P p){return {p.x,p.y,p.z};}
inline P down(P a,P b){return {min(a.x,b.x),min(a.y,b.y),min(a.z,b.z)};}
inline P up(P a,P b){return {max(a.x,b.x),max(a.y,b.y),max(a.z,b.z)};}
struct B {
 P lo,hi;
 B merge(B b)const{return{down(lo,b.lo),up(hi,b.hi)};}
 bool overlap(B b)const{return lo.x<=b.hi.x&&lo.y<=b.hi.y&&lo.z<=b.hi.z&&b.lo.x<=hi.x&&b.lo.y<=hi.y&&b.lo.z<=hi.z;}
 float extent()const{return (hi.x-lo.x)+(hi.y-lo.y)+(hi.z-lo.z);}
};
struct T {int a[3];};
inline bool plane(V n,V a,V b,V c){
 double x=n.dot(a),y=n.dot(b),z=n.dot(c);
 return (x>0&&y>0&&z>0)||(x<0&&y<0&&z<0);
}
inline bool axis(V n,V a,V b,V c,V d,V e,V f){
 double x=n.dot(a),y=n.dot(b),z=n.dot(c),i=n.dot(d),j=n.dot(e),k=n.dot(f);
 return max(x,max(y,z))<min(i,min(j,k))||max(i,max(j,k))<min(x,min(y,z));
}
inline bool sat(P*A,P*C,T t,T u){
 V root=v(A[t.a[0]]),a={},b=v(A[t.a[1]])-root,c=v(A[t.a[2]])-root;
 V d=v(C[u.a[0]])-root,e=v(C[u.a[1]])-root,f=v(C[u.a[2]])-root;
 V n=b.cross(c);if(plane(n,d,e,f))return false;
 V m=(e-d).cross(f-d);if(plane(m,a-d,b-d,c-d))return false;
 V i[]={b,c-b,a-c},j[]={e-d,f-e,d-f};
 for(auto x:i)for(auto y:j)if(axis(x.cross(y),a,b,c,d,e,f))return false;
 for(auto x:i)if(axis(x.cross(n),a,b,c,d,e,f))return false;
 for(auto y:j)if(axis(y.cross(m),a,b,c,d,e,f))return false;
 return true;
}
struct K{int left,right,first,last;B b;};
struct Mesh{
 int nv;vector<T> tris;vector<int> order;vector<K> nodes;vector<B> boxes;vector<P> pts;
 Mesh(int n,int count,T*p):nv(n),tris(p,p+count),order(count),boxes(count),pts(n){
  for(int i=0;i<count;i++)order[i]=i;
 }
 int split(int start,int end){
  int k=(int)nodes.size();nodes.push_back({-1,-1,start,end,{}});
  if(end-start<=4)return k;
  B total=boxes[order[start]];
  for(int i=start+1;i<end;i++)total=total.merge(boxes[order[i]]);
  auto l=total.lo,h=total.hi;float a=h.x-l.x,b=h.y-l.y,c=h.z-l.z;
  int axis=a>=b&&a>=c?0:b>=c?1:2;
  auto mean=[&](int i){auto u=boxes[i];return (&u.lo.x)[axis]+(&u.hi.x)[axis];};
  int mid=(start+end)/2;
  int low=start,high=end-1;
  while(low<high){
    int x=low,y=high;float pivot=mean(order[(low+high)/2]);
    while(x<=y){
      while(mean(order[x])<pivot)x++;
      while(mean(order[y])>pivot)y--;
      if(x<=y){int tmp=order[x];order[x++]=order[y];order[y--]=tmp;}
    }
    if(mid<=y)high=y;else if(mid>=x)low=x;else break;
  }
  int r=split(start,mid),s=split(mid,end);
  nodes[k].left=r;nodes[k].right=s;return k;
 }
 void fit(const P*q){
  memcpy(pts.data(),q,nv*sizeof(P));
  for(int i=0;i<tris.size();i++){
   auto t=tris[i];auto a=q[t.a[0]],b=q[t.a[1]],c=q[t.a[2]];
   boxes[i]={down(down(a,b),c),up(up(a,b),c)};
  }
  if(!nodes.size())split(0,(int)tris.size());
  for(int i=(int)nodes.size()-1;i>=0;i--){
   auto&node=nodes[i];
   if(node.left<0){
    auto b=boxes[order[node.first]];
    for(int k=node.first+1;k<node.last;k++)b=b.merge(boxes[order[k]]);
    node.b=b;
   }else node.b=nodes[node.left].b.merge(nodes[node.right].b);
  }
 }
};
inline int weld(int x,int width){return x/width*(width-1)+x%width%(width-1);}
inline bool shares(T a,T b,int w){for(int i:a.a)for(int j:b.a)if(i==j||(w&&weld(i,w)==weld(j,w)))return true;return false;}
struct Check{
 Mesh&A;Mesh&B;int width,limit,*result;
 int n=0;
 void run(int ia,int ib){
  K&a=A.nodes[ia],&b=B.nodes[ib];
  if(!a.b.overlap(b.b))return;
  bool self=&A==&B;
  if(self&&ia==ib&&a.left>=0){run(a.left,a.left);run(a.left,a.right);run(a.right,a.right);return;}
  if(a.left>=0&&(b.left<0||a.b.extent()>=b.b.extent())){run(a.left,ib);run(a.right,ib);return;}
  if(b.left>=0){run(ia,b.left);run(ia,b.right);return;}
  for(int h=a.first;h<a.last;h++)for(int g=b.first;g<b.last;g++){
   if(self&&g<=h)continue;
   int i=A.order[h],j=B.order[g];
   if(!A.boxes[i].overlap(B.boxes[j]))continue;
   auto t=A.tris[i],u=B.tris[j];if(self&&shares(t,u,width))continue;
   if(sat(A.pts.data(),B.pts.data(),t,u)){
    if(n<limit){result[2*n]=i;result[2*n+1]=j;}n++;
   }
  }
 }
};

}
struct Diagnostics{
    collisionAudit::Mesh *list[9]={};
};
API(verify_new) Diagnostics* verify_new(){return new Diagnostics;}
API(verify_frame) void verify_frame(Diagnostics*b,Puppet*p,int j){
    auto&v=p->d->patches[j];auto& m=b->list[j];
    if(!m)m=new collisionAudit::Mesh(v.n,v.indexCount/3,(collisionAudit::T*)v.smoothTri.data());
    m->fit((collisionAudit::P*)p->layer[j].now.data());
}
API(verify_pair) int verify_pair(Diagnostics*b,int i,int j,V*out,int cap){
    auto&a=*b->list[i];auto&c=*b->list[j];
    int pairs[2048];cap=min(1024,cap);
    collisionAudit::Check k{a,c,0,cap,pairs};k.run(0,0);
    for(int t=0;t<min(k.n,cap);t++){
        auto tri=a.tris[pairs[2*t]];
        V v={};
        for(int l:tri.a){auto u=a.pts[l];v+=V{u.x,u.y,u.z};}
        out[t]=v*(1.f/3.f);
    }
    return k.n;
}
