struct TilePlan{
    struct Lane {int begin=0,end=0;};
    vector<Lane> stripe;
    vector<GuideMetric::Link> edges;
    int n=0,bulk=0;
    vector<int> mark;
    void init(const GuideMetric&metric,int size,int nsplit){
       if(n==nsplit)return;
       n=nsplit;
       mark.assign(size,0);
       vector<char>join(size,0);
       vector<int>offset(size+1);
       for(auto&e:metric.edges){
         if(e.j-e.i==1)join[e.j]=1;
         offset[e.i+1]++;offset[e.j+1]++;
       }
       int start=0;
       for(int j=1;j<=size;j++)if(j==size||!join[j]){
          int len=j-start;
          for(int i=start;i<j;i++)mark[i]=std::min(n-1,((i-start)*2+1)*n/(len*2));
          start=j;
       }
       for(int i=0;i<size;i++)offset[i+1]+=offset[i];
       auto add=offset;vector<int>adj(offset.back());
       for(auto&e:metric.edges)adj[add[e.i]++]=e.j,adj[add[e.j]++]=e.i;
       // Move ragged corners to the side with more incident material edges.
       for(int t=0;t<4;t++)for(int j=0;j<size;j++){
          int i=t&1?size-1-j:j;
          int win=mark[i];int hist[16]={};
          for(int k=offset[i];k<offset[i+1];k++)hist[mark[adj[k]]]++;
          for(int k=0;k<n;k++)if(hist[k]>hist[win])win=k;
          mark[i]=win;
       }
       stripe.resize(n);
       edges.clear();edges.reserve(metric.edges.size());
       for(int k=0;k<n;k++){
          int begin=(int)edges.size();
          for(const auto&e:metric.edges)if(mark[e.i]==k&&mark[e.j]==k)edges.push_back(e);
          stripe[k]={begin,int(edges.size())};
       }
       bulk=(int)edges.size();
       for(auto&e:metric.edges)if(mark[e.i]!=mark[e.j])edges.push_back(e);
    }
    static inline void relax(GuideMetric::Link&e,V*d){
       V a=d[e.i],b=d[e.j],q=a-b;float l=dot(q,q);
       if(l<=e.limit*1.001f)return;
       q=q*sqrtf(e.limit/l);
       if(dot(a,a)>dot(b,b))d[e.i]=b+q;else d[e.j]=a-q;
    }
    inline void forward(V*d,int b,int e){for(int k=b;k<e;k++)relax(edges[k],d);}
    inline void reverse(V*d,int b,int e){for(int k=e;k>b;)relax(edges[--k],d);}
};
