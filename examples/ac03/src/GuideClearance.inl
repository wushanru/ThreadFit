// Conservative displacement allowance for an already fitted, moving reference.
// Build one continuous proximity field per character in pose coordinates.
// This is an optional contact proxy for a guide, not a signed-volume solver.
struct GuideClearance {
    vector<float> grid;
    static constexpr float pitch=.036f;
    V origin{};
    int nx=0,ny=0,nz=0;
    bool active=false;
    static inline float blend(float a,float b,float u){return a+(b-a)*u;}
    inline void sweep(int step,int rows,float* a){
        for(int j=1;j<rows;j++){
            float* b=a+step*j;
            for(int x=0;x<step;x++)b[x]=lo(b[x],b[x-step]+pitch);
        }
        for(int j=rows-2;j>=0;j--){
            float* b=a+step*j;
            for(int x=0;x<step;x++)b[x]=lo(b[x],b[x+step]+pitch);
        }
    }
    int update(const V*points,int n){
        active=false;
        if(!n)return 0;
        if(!points||n<0||n>500000)return -1;
        V a=points[0],b=a;
        for(int i=0;i<n;i++){
            V p=points[i];
            if(!good(p)||dot(p,p)>1.e6f)return -1;
            a={lo(a.x,p.x),lo(a.y,p.y),lo(a.z,p.z)};
            b={hi(b.x,p.x),hi(b.y,p.y),hi(b.z,p.z)};
        }
        // Snap grid in actor space. Samples beyond the boundary use the
        // distance to the grid plus its border values, not a hard cutoff.
        auto snap=[](float v){return float(int(v/pitch)-3)*pitch;};
        origin={snap(a.x),snap(a.y),snap(a.z)};
        V dims=(b-origin)*(1.f/pitch);
        nx=(int(dims.x)+11)&~7;ny=int(dims.y)+4;nz=int(dims.z)+4;
        if(nx>200||ny>200||nz>200||nx*ny*nz>1200000)return -2;
        int plane=nx*ny;
        grid.resize(plane*nz);
        for(float& x:grid)x=10.f;
        for(int i=0;i<n;i++){
            V q=(points[i]-origin)*(1.f/pitch);
            int x=int(q.x),y=int(q.y),z=int(q.z);
            V r={q.x-x,q.y-y,q.z-z};
            float* t=grid.data()+x+nx*y+plane*z;
            for(int k=0;k<=1;k++)for(int j=0;j<=1;j++){
                float* v=t+j*nx+k*plane;
                float d=(r.y-j)*(r.y-j)+(r.z-k)*(r.z-k);
                v[0]=lo(v[0],r.x*r.x+d);
                v[1]=lo(v[1],(1.f-r.x)*(1.f-r.x)+d);
            }
        }
        for(float& x:grid)x=x>4.f?1.f:sqrtf(x)*pitch;
        for(int j=0;j<ny*nz;j++){
            float* v=grid.data()+nx*j;
            for(int i=1;i<nx;i++)v[i]=lo(v[i],v[i-1]+pitch);
            for(int i=nx-2;i>=0;i--)v[i]=lo(v[i],v[i+1]+pitch);
        }
        for(int z=0;z<nz;z++)sweep(nx,ny,grid.data()+z*plane);
        sweep(plane,nz,grid.data());
        active=true;return 0;
    }
    inline float allowance(V p)const{
        V q=(p-origin)*(1.f/pitch);
        V s={clamp(q.x,0.f,nx-1.001f),clamp(q.y,0.f,ny-1.001f),clamp(q.z,0.f,nz-1.001f)};
        int x=int(s.x),y=int(s.y),z=int(s.z);
        float u=s.x-x,v=s.y-y,w=s.z-z;
        int plane=nx*ny;
        const float* a=grid.data()+x+y*nx+z*plane;
        auto row=[&](const float* t){return blend(blend(t[0],t[1],u),blend(t[nx],t[nx+1],u),v);};
        float dist=blend(row(a),row(a+plane),w)+pitch*length(q-s);
        // Subtract padding for sampled skin, triangle span and interpolation.
        // Reduce the L1 estimate to leave room for non-axial motion.
        float h=hi(0.f,dist-.039f);
        return .45f*h*(h/(h+.017f));
    }
    void project(const V* ref,V* d,V* x,int n,GuideMetric& metric)const{
        for(int i=0;i<n;i++){
            float r=0.f;
            if(dot(d[i],d[i])>1.e-12f){
                r=allowance(ref[i]);

                d[i]=cap(d[i],r);
            }

            x[i]=ref[i]+d[i];
        }
        if(metric.ready)metric.relax(ref,d,x,n);
    }
};
