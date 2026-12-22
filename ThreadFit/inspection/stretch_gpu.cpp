// MIT. Standalone D3D11 cross-check for ThreadFitStretch.compute, Windows x64.
// Compile in a scratch folder with a VS x64 Native Tools prompt:
// cl /nologo /EHsc /O2 /std:c++17 stretch_gpu.cpp d3d11.lib d3dcompiler.lib
// stretch_gpu.exe path\to\ThreadFitStretch.compute
#define NOMINMAX
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <cmath>
#include <cstring>
#include <cstdio>
#include <vector>
#include <stdexcept>
#include <set>
#include <algorithm>

using Microsoft::WRL::ComPtr;
static void require(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
static void gpu(HRESULT h){require(SUCCEEDED(h),"Direct3D failure");}
using shader=ComPtr<ID3D11ComputeShader>;
struct V {float x,y,z;};
struct Edge {UINT to;float length;};
struct Options {UINT n,pass,last,reuse;float low,high,gain,maxStep;};
struct Stream {
    ComPtr<ID3D11Buffer> buf;
    ComPtr<ID3D11UnorderedAccessView> write;
    ComPtr<ID3D11ShaderResourceView> read;
};
struct Tester {
    ComPtr<ID3D11Device> d;
    ComPtr<ID3D11DeviceContext> c;
    ComPtr<ID3D11Buffer> uniform;
    shader full,proof,store;
    shader compile(const wchar_t*file,const char*entry){
        ComPtr<ID3DBlob> code,log;
        HRESULT hr=D3DCompileFromFile(file,nullptr,nullptr,entry,"cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&code,&log);
        if(FAILED(hr)&&log)std::fwrite(log->GetBufferPointer(),1,log->GetBufferSize(),stderr);
        gpu(hr); shader a;gpu(d->CreateComputeShader(code->GetBufferPointer(),code->GetBufferSize(),nullptr,&a));return a;
    }
    explicit Tester(const wchar_t*path){
        D3D_FEATURE_LEVEL level;
        gpu(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&d,&level,&c));
        require(level>=D3D_FEATURE_LEVEL_11_0,"D3D11 required");
        ComPtr<IDXGIDevice> gd;ComPtr<IDXGIAdapter> ad;DXGI_ADAPTER_DESC a{};
        gpu(d.As(&gd));gpu(gd->GetAdapter(&ad));gpu(ad->GetDesc(&a));std::printf("Adapter %ls\n",a.Description);
        full=compile(path,"Project");proof=compile(path,"ProjectAudit");store=compile(path,"Commit");
        D3D11_BUFFER_DESC desc{};desc.Usage=D3D11_USAGE_DEFAULT;desc.ByteWidth=sizeof(Options);
        desc.BindFlags=D3D11_BIND_CONSTANT_BUFFER;gpu(d->CreateBuffer(&desc,nullptr,&uniform));
        c->CSSetConstantBuffers(0,1,uniform.GetAddressOf());
    }
    template<class T>Stream buffer(const std::vector<T>&init){
        Stream v;
        D3D11_BUFFER_DESC desc{};desc.Usage=D3D11_USAGE_DEFAULT;desc.ByteWidth=UINT(init.size()*sizeof(T));
        desc.BindFlags=D3D11_BIND_SHADER_RESOURCE|D3D11_BIND_UNORDERED_ACCESS;
        desc.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;desc.StructureByteStride=sizeof(T);
        D3D11_SUBRESOURCE_DATA start{};start.pSysMem=init.data();gpu(d->CreateBuffer(&desc,&start,&v.buf));
        D3D11_SHADER_RESOURCE_VIEW_DESC sr{};sr.ViewDimension=D3D11_SRV_DIMENSION_BUFFER;sr.Buffer.NumElements=UINT(init.size());
        gpu(d->CreateShaderResourceView(v.buf.Get(),&sr,&v.read));
        D3D11_UNORDERED_ACCESS_VIEW_DESC u{};u.ViewDimension=D3D11_UAV_DIMENSION_BUFFER;u.Buffer.NumElements=UINT(init.size());
        gpu(d->CreateUnorderedAccessView(v.buf.Get(),&u,&v.write));return v;
    }
    void copy(Stream&v,void*dst,size_t bytes){
        D3D11_BUFFER_DESC desc;v.buf->GetDesc(&desc);require(bytes==desc.ByteWidth,"Read size");
        desc.Usage=D3D11_USAGE_STAGING;desc.BindFlags=desc.MiscFlags=desc.StructureByteStride=0;
        desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;ComPtr<ID3D11Buffer> tmp;gpu(d->CreateBuffer(&desc,nullptr,&tmp));
        c->CopyResource(tmp.Get(),v.buf.Get());D3D11_MAPPED_SUBRESOURCE m{};
        gpu(c->Map(tmp.Get(),0,D3D11_MAP_READ,0,&m));std::memcpy(dst,m.pData,bytes);c->Unmap(tmp.Get(),0);
    }
    void run(UINT w,UINT h,UINT steps){
        UINT n=w*h;
        std::vector<V> rest(n),base(n),got(n),raw;
        std::vector<std::vector<Edge>> edges(n);std::vector<float> weights(n);
        std::set<std::pair<UINT,UINT>> known;
        auto link=[&](UINT i,UINT j){
            if(!known.insert(std::minmax(i,j)).second)return;
            float x=rest[i].x-rest[j].x,y=rest[i].y-rest[j].y,r=std::sqrt(x*x+y*y);
            edges[i].push_back({j,r});edges[j].push_back({i,r});
        };
        for(UINT i=0;i<n;i++){
            UINT x=i%w,y=i/w;rest[i]={x*.018f,-float(y)*.018f,0.f};weights[i]=!y?0.f:y<3?.5f:1.f;
            if(x&&y){link(i,i-w);link(i-w,i-1);link(i-1,i);link(i-1,i-w-1);link(i-w-1,i-w);}
        }
        std::vector<UINT> start{0};std::vector<Edge> flat;
        for(auto &r:edges){flat.insert(flat.end(),r.begin(),r.end());start.push_back(UINT(flat.size()));}
        auto row=buffer(start),edge=buffer(flat),weight=buffer(weights),xyz=buffer(rest),scratch=buffer(rest);
        auto marks=buffer(std::vector<UINT>(2*n)),trace=buffer(std::vector<UINT>(1));
        auto launch=[&](Stream&src,Stream&dst,shader&kernel,Options opts){
            c->UpdateSubresource(uniform.Get(),0,nullptr,&opts,0,0);
            ID3D11ShaderResourceView* sr[]={row.read.Get(),edge.read.Get(),weight.read.Get(),src.read.Get()};
            ID3D11UnorderedAccessView* u[]={dst.write.Get(),marks.write.Get(),trace.write.Get()};
            c->CSSetShaderResources(0,4,sr);c->CSSetUnorderedAccessViews(0,3,u,nullptr);
            c->CSSetShader(kernel.Get(),nullptr,0);c->Dispatch((n+127)/128,1,1);
            ID3D11ShaderResourceView* none[4]={};ID3D11UnorderedAccessView* empty[3]={};
            c->CSSetShaderResources(0,4,none);c->CSSetUnorderedAccessViews(0,3,empty,nullptr);
        };
        long long skipped=0,visits=0,changes=0;
        for(UINT j=0;j<steps;j++){
            raw=rest;UINT passes=1+j%12;
            if(j%7!=0){
                UINT i=2*w+(j*157)%(n-2*w);
                raw[i].z=.018f*(j%3+1);raw[i].x+=.026f;
                if(j%5==0)for(UINT k=w;k<n;k+=3)raw[k].x-=(k%4)*.009f;
            }
            for(UINT mode=0;mode<3;mode++){
                c->UpdateSubresource(xyz.buf.Get(),0,nullptr,raw.data(),0,0);
                Options params{n,0,0,UINT(mode>0),.82f,1.07f,.69f,.0014f};
                UINT zero=0;
                c->UpdateSubresource(trace.buf.Get(),0,nullptr,&zero,0,0);
                for(UINT i=0;i<passes;i++){
                    params.pass=i;params.last=UINT(i+1==passes);
                    launch((i&1)?scratch:xyz,(i&1)?xyz:scratch,mode==2?proof:full,params);
                }
                if(passes&1)launch(scratch,xyz,store,params);
                copy(xyz,got.data(),n*sizeof(V));
                if(mode==0)base=got;else require(!std::memcmp(base.data(),got.data(),n*sizeof(V)),"Positions differ");
                require(!std::memcmp(got.data(),rest.data(),w*sizeof(V)),"Fixed row moved");
                for(auto p:got)require(std::isfinite(p.x+p.y+p.z),"Invalid point");
                if(mode==2){
                    UINT saved=0;copy(trace,&saved,sizeof(saved));
                    require(saved<=n*(passes-1),"Bad count");
                    if(j%7==0)require(saved==n*(passes-1),"Expected exact rest after a single sweep");
                    visits+=n*passes;skipped+=saved;
                    changes+=!!std::memcmp(got.data(),raw.data(),n*sizeof(V));
                }
            }
        }
        require(skipped>0&&changes>0,"No measured activity");
        std::printf("PASS %u x %u, %u ticks, %lld changed. %lld/%lld stretch visits skipped. Dense = local = audit.\n",w,h,steps,changes,skipped,visits);
    }
};
int wmain(int argc,wchar_t**argv){
    try{require(argc==2,"Supply ThreadFitStretch.compute");Tester test(argv[1]);test.run(31,23,84);test.run(179,147,52);return 0;}
    catch(const std::exception&e){std::fprintf(stderr,"%s\n",e.what());return 1;}
}
