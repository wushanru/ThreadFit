// Build with Cut.cpp using -std=c++17 -O3 -ffp-contract=off.
#include "Cut.h"
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#define ENSURE(v) do { if(!(v)) {std::fprintf(stderr,"failed at line %d\n",__LINE__);return 1;} }while(0)
int main(){
    using Clock=std::chrono::steady_clock;
    ENSURE(cut_grid(36,32,1.46f,1.29f,2.09f,.87f)==1221);
    ENSURE(cut_rod(0,0,.72f,.042f,1.12f));
    ENSURE(cut_tool(0,1));
    for(int j=0;j<40;j++)ENSURE(cut_step(0,0,0)==1);
    ENSURE(cut_feed(-.20f,1.33f,.16f,1.33f,1,0,0,0,0,1,.1f)==0);
    ENSURE(cut_metric(13)==1);
    for(int j=0;j<10;j++)ENSURE(cut_step(0,0,0)==1);
    cut_lift();
    ENSURE(cut_tool(.65f,1));
    ENSURE(cut_feed(-1.f,1.52f,1.f,1.35f,1,0,0,0,0,1,.08f)>0);
    cut_lift();ENSURE(cut_count(2)==2);ENSURE(cut_count(3)==1);
    auto t=Clock::now();
    for(int j=0;j<240;j++){
        ENSURE(cut_step(.1f,.85f,0)==1);ENSURE(std::isfinite(cut_metric(2)));
    }
    auto dt=std::chrono::duration<double,std::milli>(Clock::now()-t).count();
    std::printf("PASS 240 dynamic steps %d nodes, %d triangles, %.4f ms/step\n",cut_count(0),cut_count(1),dt/240.);
    ENSURE(cut_table(44,40,1.46f,1.29f)>0);
    ENSURE(table_line(-.1f,.64f,.61f,.64f)>0);
    ENSURE(table_commit()==1);
    ENSURE(table_line(.61f,.64f,1.5f,.64f)>0);
    ENSURE(table_commit()==2);
    ENSURE(table_take(0)>0);ENSURE(cut_count(2)==1);
    ENSURE(cut_release()==2);
    for(int j=0;j<180;j++)ENSURE(cut_step(0,0,0)==1);
    ENSURE(table_count(2)==2);
    std::puts("PASS isolated pattern, pick and drop");
    return 0;
}
