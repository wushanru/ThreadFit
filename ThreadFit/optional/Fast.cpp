// ThreadFit streaming adapter. This object belongs to the GL thread, and
// never owns solver memory, the material, or the vertex arrays it uses.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <gl/GL.h>
#include <vector>
#include <array>
#include <cmath>
#include <cstdint>
#include <new>
#define API extern "C" __declspec(dllexport)
template<class T> T load(const char *name) {
    auto p=wglGetProcAddress(name);
    if(!p || uintptr_t(p)<=3 || uintptr_t(p)==~uintptr_t(0)) throw 1;
    return reinterpret_cast<T>(p);
}
#define GLFN(name,...) using name##Fn=void (APIENTRY*)(__VA_ARGS__);name##Fn name=load<name##Fn>("gl" #name)
struct Part {
    const void *pos,*norm;
    unsigned bytes,px,nx,vao,alt,indices;
    float group;
};
struct Program { int id,world,info,mix; };
struct Player {
    std::array<std::vector<Part>,3> tier;
    float pose[4],tex;
    double mix;
};
struct Batch {
    GLFN(UseProgram,GLuint);
    GLFN(Uniform4fv,GLint,GLsizei,const GLfloat*);
    GLFN(Uniform3f,GLint,GLfloat,GLfloat,GLfloat);
    GLFN(Uniform2f,GLint,GLfloat,GLfloat);
    GLFN(BindVertexArray,GLuint);
    GLFN(BindBuffer,GLenum,GLuint);
    GLFN(BufferSubData,GLenum,intptr_t,intptr_t,const void*);
    std::vector<Player> people;
    Program prog[2];
    Batch(int n,const Program* shaders):people(n){prog[0]=shaders[0];prog[1]=shaders[1];}
    void level(int i,int t,float lo,float hi,bool blend) {
        const auto& p=people[i];
        const auto& s=prog[blend];
        UseProgram(s.id);
        Uniform4fv(s.world,1,p.pose);
        if(blend)Uniform2f(s.mix,lo,hi);
        for(auto& r:p.tier[t]){
            Uniform3f(s.info,float(i+1),p.tex,r.group);
            if(r.bytes){
                BindBuffer(0x8892,r.px);
                BufferSubData(0x8892,0,r.bytes,r.pos);
                BindBuffer(0x8892,r.nx);
                BufferSubData(0x8892,0,r.bytes,r.norm);
            }
            BindVertexArray(blend?r.alt:r.vao);
            glDrawElements(GL_TRIANGLES,r.indices,GL_UNSIGNED_INT,nullptr);
        }
    }
};
API Batch* batch_open(int n,const Program* shaders) {
    if(n<=0||n>8192||!shaders||!wglGetCurrentContext())return nullptr;
    try {return new Batch(n,shaders);}catch(...){return nullptr;}
}
API int batch_part(Batch* b,int i,int t,const Part* part) {
    if(!b||!part||unsigned(i)>=b->people.size()||unsigned(t)>2||!part->vao||!part->alt||
       (part->bytes&&(!part->pos||!part->norm||!part->px||!part->nx)))return -1;
    try{b->people[i].tier[t].push_back(*part);return 0;}catch(...){return -2;}
}
API void batch_close(Batch* b){delete b;}
API int batch_frame(Batch* b,int count,const double* weights,const float* pose) {
    if(!b||!pose||!weights||count!=b->people.size())return -1;
    for(int i=0;i<count;++i){
        if(!(weights[i]>=0 && weights[i]<=2))return -2;
        auto& p=b->people[i];
        for(int j=0;j<4;j++)p.pose[j]=pose[i*5+j];
        p.tex=pose[i*5+4];
        p.mix=weights[i];
    }
    return 0;
}
// FitPublish ABI. Only call once the matching actor has completed this step.
API int batch_submit(void* ctx,int i) {
    Batch* b=(Batch*)ctx;
    if(!b||unsigned(i)>=b->people.size())return -1;
    double m=b->people[i].mix;
    int a=int(m);
    if(a==m)b->level(i,a,0,1,false);
    else {
        float x=float(m-a);
        // Only skip passes guaranteed to have an empty coverage mask.
        // Preserve exact boundary cases for either GLSL rounding rule.
        if(x<=0.875f)b->level(i,a,x,1,true);
        if(x>=0.125f)b->level(i,a+1,0,x,true);
    }
    return 0;
}
API int batch_draw(Batch*b,const int* idx,int n) {
    if(!idx||!b||n<0||n>b->people.size())return -1;
    for(int k=0;k<n;k++)if(batch_submit(b,idx[k]))return -2;
    return 0;
}
