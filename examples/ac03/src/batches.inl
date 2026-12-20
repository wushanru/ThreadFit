// Reorders only disjoint constraints. A shared endpoint always has the same
// predecessor as the reference solver in both traversal directions.
#include <immintrin.h>
#include <cstring>
struct alignas(16) Site{
    float xyz[4] = {};
    operator V() const {return {xyz[0],xyz[1],xyz[2]};}
    Site& operator=(V a){xyz[0]=a.x;xyz[1]=a.y;xyz[2]=a.z;return *this;}
    Site& operator+=(V a){return *this=V(*this)+a;}
    Site& operator-=(V a){return *this=V(*this)-a;}
};
static_assert(sizeof(Site)==16);
struct Triple8{__m256 x,y,z;};
#if defined(_MSC_VER)
#define FI __forceinline
#else
#define FI inline __attribute__((always_inline))
#endif
FI Triple8 gatherSites(const Site* x,const int* p){
    __m128 a=_mm_load_ps(x[p[0]].xyz), b=_mm_load_ps(x[p[1]].xyz), c=_mm_load_ps(x[p[2]].xyz), d=_mm_load_ps(x[p[3]].xyz);
    __m128 e=_mm_load_ps(x[p[4]].xyz), f=_mm_load_ps(x[p[5]].xyz), g=_mm_load_ps(x[p[6]].xyz), h=_mm_load_ps(x[p[7]].xyz);
    _MM_TRANSPOSE4_PS(a,b,c,d);_MM_TRANSPOSE4_PS(e,f,g,h);
    return {_mm256_set_m128(e,a),_mm256_set_m128(f,b),_mm256_set_m128(g,c)};
}
FI void scatterSites(Site* x,const int* p,const Triple8& v){
    __m128 a=_mm256_castps256_ps128(v.x),b=_mm256_castps256_ps128(v.y),c=_mm256_castps256_ps128(v.z),d=_mm_setzero_ps();
    __m128 e=_mm256_extractf128_ps(v.x,1),f=_mm256_extractf128_ps(v.y,1),g=_mm256_extractf128_ps(v.z,1),h=_mm_setzero_ps();
    _MM_TRANSPOSE4_PS(a,b,c,d);_MM_TRANSPOSE4_PS(e,f,g,h);
    _mm_store_ps(x[p[0]].xyz,a);_mm_store_ps(x[p[1]].xyz,b);_mm_store_ps(x[p[2]].xyz,c);_mm_store_ps(x[p[3]].xyz,d);
    _mm_store_ps(x[p[4]].xyz,e);_mm_store_ps(x[p[5]].xyz,f);_mm_store_ps(x[p[6]].xyz,g);_mm_store_ps(x[p[7]].xyz,h);
}
FI Triple8 sub8(Triple8 a,Triple8 b){return{_mm256_sub_ps(a.x,b.x),_mm256_sub_ps(a.y,b.y),_mm256_sub_ps(a.z,b.z)};}
FI Triple8 add8(Triple8 a,Triple8 b){return{_mm256_add_ps(a.x,b.x),_mm256_add_ps(a.y,b.y),_mm256_add_ps(a.z,b.z)};}
FI Triple8 mul8(Triple8 a,__m256 f){return{_mm256_mul_ps(a.x,f),_mm256_mul_ps(a.y,f),_mm256_mul_ps(a.z,f)};}
struct alignas(32) Eight{
    int i[8],j[8];
    __m256 alpha,scale,w1,w2,L,lambda;
    explicit Eight(const Spring* p):L(_mm256_setzero_ps()),lambda(_mm256_setzero_ps()){
        for(int k=0;k<8;k++){i[k]=p[k].i;j[k]=p[k].j;}
#define PACK(name) name=_mm256_setr_ps(p[0].name,p[1].name,p[2].name,p[3].name,p[4].name,p[5].name,p[6].name,p[7].name)
        PACK(alpha);PACK(scale);PACK(w1);PACK(w2);
#undef PACK
    }
    void lengths(const V* base){
        alignas(32) float a[8];for(int k=0;k<8;k++)a[k]=length(base[j[k]]-base[i[k]]);
        L=_mm256_load_ps(a);
    }
    FI void solve8(Site* x){
        Triple8 a=gatherSites(x,i),b=gatherSites(x,j),d=sub8(b,a);
        __m256 r2=_mm256_add_ps(_mm256_add_ps(_mm256_mul_ps(d.x,d.x),_mm256_mul_ps(d.y,d.y)),_mm256_mul_ps(d.z,d.z));
        __m256 len=_mm256_sqrt_ps(_mm256_add_ps(r2,_mm256_set1_ps(1.e-18f)));
        __m256 step=_mm256_mul_ps(_mm256_sub_ps(_mm256_sub_ps(L,len),_mm256_mul_ps(alpha,lambda)),scale);
        lambda=_mm256_add_ps(lambda,step);
        Triple8 v=mul8(d,_mm256_div_ps(step,len));
        scatterSites(x,i,sub8(a,mul8(v,w1)));
        scatterSites(x,j,add8(b,mul8(v,w2)));
    }
};
struct Run{int b,e,r,s;};
struct Schedule{
    void rescale(float factor){
        for(auto& e:tail){
            e.alpha*=factor;e.scale=1.f/(e.alpha+e.w1+e.w2);
        }
        for(auto& b:blocks){
            b.alpha=_mm256_mul_ps(b.alpha,_mm256_set1_ps(factor));
            b.scale=_mm256_div_ps(_mm256_set1_ps(1.f),_mm256_add_ps(_mm256_add_ps(b.alpha,b.w1),b.w2));
        }
    }
    vector<Eight> blocks;
    vector<Spring> tail;
    vector<Run> groups;
    void prepare(int n,const vector<Spring>& input){
        vector<int> depth(n,0);vector<vector<Spring>> rounds;
        blocks.reserve(input.size()/8);
        for(auto& e:input){
            int d=max(depth[e.i],depth[e.j]);
            if(d>=int(rounds.size()))rounds.resize(d+1);
            rounds[d].push_back(e);depth[e.i]=depth[e.j]=d+1;
        }
        for(auto& round:rounds){
            const int n=int(round.size()),q=n/8;
            int b=int(blocks.size()),r=int(tail.size());
            for(int j=0;j<q;j++)blocks.emplace_back(&round[j*8]);
            tail.insert(tail.end(),round.begin()+8*q,round.end());
            groups.push_back({b,b+q,r,r+n-8*q});
        }
    }
    void reset(const V* base,bool shapeChange){
        if(shapeChange){
            for(auto& p:blocks)p.lengths(base);
            for(auto& e:tail)e.L=length(base[e.j]-base[e.i]);
        }
        for(auto& p:blocks)p.lambda=_mm256_setzero_ps();
        for(auto& e:tail)e.lambda=0;
    }
    template<class F> void apply(Site* x,bool forward,F scalar){
        int count=int(groups.size());
        for(int i=0;i<count;i++){
            auto g=groups[forward?i:count-1-i];
            for(int j=g.b;j<g.e;j++)blocks[j].solve8(x);
            for(int j=g.r;j<g.s;j++)scalar(tail[j]);
        }
    }
};
#undef FI
