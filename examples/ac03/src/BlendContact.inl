// During a crossfade, a new overlap can arise even between two clear references.
// Reuse the solver's support planes per leg. Propagate corrections away from
// the contact patch in the metric of the blended panel.
struct BlendContact {
 vector<V> field,leg[2];
 vector<float> strength;
 void project(Part& a,const V*skin,const V*shoe,const V*skin0,const V*shoe0,int ns,int nf,float depth){
  if(!a.band||depth<=0)return;
  int n=a.h.m;V*x=a.posed.data();float height=-1.f;
  for(int k=0;k<2;k++)leg[k].clear();
  for(int k=0;k<nf;k++){
    leg[shoe0[k].x<0].push_back(shoe[k]);height=hi(height,shoe[k].z);
  }
  height+=.25f;
  for(int k=0;k<ns;k++)if(skin[k].z<height+.035f)leg[skin0[k].x<0].push_back(skin[k]);
  V foot[2]={};int nfSide[2]={};
  for(int i=0;i<nf;i++){int k=shoe0[i].x<0;foot[k]+=shoe[i];nfSide[k]++;}
  for(int k=0;k<2;k++)foot[k]=foot[k]*(1.f/max(1,nfSide[k]));
  Guard hull[2];for(int k=0;k<2;k++)if(hull[k].set(leg[k].data(),leg[k].size()))return;
  field.resize(n);strength.resize(n);
  for(int passId=0;passId<2;passId++){
  memset(field.data(),0,n*sizeof(V));memset(strength.data(),0,n*sizeof(float));
  int first=n,last=0;
  for(int i=0;i<n;i++){
    V v=x[i];if(v.z>height)continue;
    for(int k=0;k<2;k++){
      if(v.z<hull[k].cage.bottom-.004f)continue;
      const float margin=passId?.003f:.006f;
      V dir;float d=hull[k].cage.separation(v,dir,margin);
      if(d<margin){
        // When deeply inside a moving shoe, its closest face can be the
        // opposite face. Search along the panel's original exterior instead.
        V ray=a.bind[i];ray.z=0;ray=ray*(1.f/length(ray));
        V radial={v.x,v.y,0};
        float out=sat((length(radial)-.20f)*8.f);
        ray=mix(ray,radial*(1.f/length(radial)),out);ray=ray*(1.f/length(ray));
        // A high swing can leave the toe below the panel. Do not pull the
        // cloth back across the sole when an inner contact can simply slide off.
        float under=sat((foot[k].z-v.z-.032f)*25.f)*sat((dot(foot[k]-v,ray)-.015f)*24.f);
        float reach=margin-d,along=dot(ray,dir);
        if(!passId&&along<.995f){
          const auto& c=hull[k].cage;
          float z=clamp((v.z-c.bottom)*c.step,.0f,Envelope::H-1.001f);
          int r=int(z);float t=z-r; float far=1.f;
          for(int h=0;h<Envelope::N;h++){
            V n=Envelope::plane(h);float angle=dot(n,ray);
            if(angle>.1f){
              float dist=c.bound[r].d[h]*(1.f-t)+c.bound[r+1].d[h]*t-dot(n,v);
              far=min(far,(margin+dist)/angle);
            }
          }
          float amount=sat((.995f-along)*10.f)*sat(reach/.002f)*(1.f-under);
          dir=mix(dir,ray,amount);reach+=(far-reach)*amount;
        }
        float a=lo(reach,passId?.018f:.137f)*sat(depth*15.f)*sat((height-v.z)*22.f);
        V move=cap(dir*a,a*1.12f);
        if(a>strength[i]){strength[i]=a;field[i]=move;}
        first=min(i,first);last=max(i,last);
      }
    }
  }
  if(first>=n)return;
  auto&b=*a.band;
  int w=b.folds*b.period;
  first=max(b.first,first-11*w);last=min(n-1,last+11*w);
  auto send=[&](int i,int j){
    float d=strength[i]-strength[j];if(d<=.0006f)return;
    float s=strength[i]-.245f*length(x[i]-x[j]);
    if(s>strength[j]){field[j]=field[i]*(s/strength[i]);strength[j]=s;}
  };
  for(int iter=0;iter<2;iter++){
   for(int i=first;i<=last;i++)if(strength[i]>0){
     int l=i+1-(((i-b.first+1)%w)==0?w:0);send(i,l);if(i+w<=last)send(i,i+w);
   }
   for(int i=last;i>=first;i--)if(strength[i]>0){
     int l=i-1+(((i-b.first)%w)==0?w:0);send(i,l);if(i-w>=first)send(i,i-w);
   }
  }
  for(int pass=0;pass<3;pass++)for(int i=first;i<=last;i++)if(strength[i]>0){
    V v=field[i]*4.f;
    v+=field[i-1+(((i-b.first)%w)==0?w:0)];v+=field[i+1-(((i-b.first+1)%w)==0?w:0)];
    v+=field[i+w<=last?i+w:i];v+=field[i-w>=first?i-w:i];
    field[i]=v*.125f;
  }
  for(int i=first;i<=last;i++)x[i]+=field[i];
  }
 }
};
