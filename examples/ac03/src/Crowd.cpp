// CPU scheduler. No dropped frames or approximate substitutes when busy.
// Compile separately so the same dispatcher can test unmodified older DLLs.
#define FIT_TEAM_BUILD
#include "Crowd.h"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <thread>
#include <mutex>
#include <condition_variable>
#include <chrono>
#include <vector>
#include <memory>
#include <functional>
#ifdef _WIN32
#define EXPORT extern "C" __declspec(dllexport)
#else
#define EXPORT extern "C" __attribute__((visibility("default")))
#endif
struct FitTeam {
    struct Cost { Fit* key=nullptr; double us=0; };
    using Clock=std::chrono::steady_clock;
    std::vector<Cost> est;
    std::vector<int> order,rank;
    std::vector<unsigned char> ready;
    bool streaming=false;
    bool anyReady=false;
    std::vector<int> finished;
    std::condition_variable published;
    std::vector<std::thread> pool;
    FitOps ops;
    FitJob* jobs=nullptr;
    int total=0;
    std::atomic<int> head{0};
    std::mutex guard;
    std::condition_variable wake,allDone;
    unsigned long long epoch=0;
    int pending=0;
    bool quit=false;
    FitTeam(int cap,FitOps api):est(cap),order(cap),rank(cap),ready(cap),ops(api){finished.reserve(cap);}
    ~FitTeam(){
        { std::lock_guard<std::mutex> lock(guard); quit=true; }
        wake.notify_all();
        for(auto& t:pool)t.join();
    }
    void drain(bool single=false){
        for(;;){
            int slot=head.fetch_add(1,std::memory_order_relaxed);
            if(slot>=total)return;
            int i=order[slot];FitJob& j=jobs[i];
            auto begin=Clock::now();
            int rc=ops.root(j.actor,j.root[0],j.root[1],j.root[2]);
            if(!rc)rc=ops.advance(j.actor,j.params,j.capsules,j.nc,j.winds,j.nw);
            if(!rc&&j.draw)rc=ops.render(j.draw,j.actor);
            j.result=rc;
            double us=std::chrono::duration<double,std::micro>(Clock::now()-begin).count();
            Cost& c=est[i];
            // A pre-emption should not change ordering for many frames.
            if(c.key==j.actor)c.us+=.2*(std::min(us,2*c.us)-c.us);
            else c.us=us;
            c.key=j.actor;
            if(streaming){
                {std::lock_guard<std::mutex> lock(guard);ready[i]=1;
                 if(anyReady&&rank[i]<total)finished.push_back(i);}
                published.notify_one();
            }
            if(single)return;
        }
    }
    void worker(){
        unsigned long long seen=0;
        std::unique_lock<std::mutex> lock(guard);
        for(;;){
            wake.wait(lock,[&]{return quit||seen!=epoch;});
            if(quit)return;
            seen=epoch;
            lock.unlock();drain();lock.lock();
            if(--pending==0)allDone.notify_one();
        }
    }
    int run(FitJob* batch,int n,const int* queue=nullptr,int visible=0,FitPublish publish=nullptr,void* user=nullptr,bool any=false){
        if(n<0||n>int(order.size())||(!batch&&n))return -1;
        if(visible<0||visible>n||(visible&&(!queue||!publish)))return -4;
        if(!n)return 0;
        streaming=visible>0;
        anyReady=any;finished.clear();
        if(streaming){
            std::fill_n(rank.begin(),n,n);
            std::fill_n(ready.begin(),n,0);
            for(int k=0;k<visible;k++){
                int i=queue[k];
                if(i<0||i>=n||rank[i]!=n||!batch[i].draw)return -4;
                rank[i]=k;
            }
        }
        for(int i=0;i<n;i++){
            const auto& j=batch[i];
            if(!j.actor||j.nc<0||j.nc>64||j.nw<0||j.nw>4||(j.nc&&!j.capsules)||
               (j.nw&&!j.winds)||!std::isfinite(j.weight))return -2;
            order[i]=i;
        }
        auto end=order.begin()+n;
        // No two workers may mutate the same native buffer.
        for(int field=0;field<2;field++){
            auto key=[&](int i)->void*{if(field)return batch[i].draw;return batch[i].actor;};
            std::sort(order.begin(),end,[&](int i,int j){return std::less<void*>()(key(i),key(j));});
            for(int i=1;i<n;i++)if(key(order[i])&&key(order[i])==key(order[i-1]))return -3;
        }
        auto weight=[&](int i)->double{return est[i].key==batch[i].actor?est[i].us:batch[i].weight;};
        // In a large crowd, processes with the same topology reuse the same
        // read-only blocks. Keep cohorts close when estimated costs are in
        // the same factor-of-two band. Always pull work from one shared queue.
        const bool group=n>=int(pool.size()+1)*3;
        std::sort(order.begin(),end,[&](int i,int j){
#ifdef FAST_TIER
            // A slow hidden actor can otherwise hold the barrier after all visible
            // workers finish. Reorder only the independent opaque submission path.
            if(streaming && anyReady && !pool.empty()){
                double u=weight(i),v=weight(j);
                if(u!=v)return u>v;
                return rank[i]<rank[j];
            }
#endif
            if(streaming&&rank[i]!=rank[j])return rank[i]<rank[j];
            double u=weight(i),v=weight(j);
            if(group && std::ilogb(std::max(1.,u))==std::ilogb(std::max(1.,v))
                 && batch[i].weight!=batch[j].weight)return batch[i].weight>batch[j].weight;
            return u>v;
        });
        jobs=batch;total=n;head.store(0,std::memory_order_relaxed);
        int failed=0;
        if(pool.empty()||n==1){
            if(!streaming)drain();
            else for(int k=0;k<n;k++){
                drain(true);
                if(k<visible&&!failed){
                    int i=queue[k];
                    if(batch[i].result||publish(user,i))failed=i+1;
                }
            }
        }
        else {
            {std::lock_guard<std::mutex> lock(guard);pending=int(pool.size());++epoch;}
            wake.notify_all();
            if(streaming){
                for(int k=0;k<visible;k++){
                    int i=queue[k];
                    // Help with the first wave if there is work left. Never
                    // consume an unfinished result or a prior frame's mesh.
                    if(k==0&&!anyReady)drain(true);
                    {std::unique_lock<std::mutex> lock(guard);
                     if(anyReady){
                         published.wait(lock,[&]{return !finished.empty();});
                         i=finished.back();finished.pop_back();
                     }else published.wait(lock,[&]{return ready[i]!=0;});}
                    if(batch[i].result||publish(user,i)){failed=i+1;break;}
                }
            }
            drain();
            std::unique_lock<std::mutex> lock(guard);
            allDone.wait(lock,[&]{return pending==0;});
        }
        for(int i=0;i<n;i++)if(jobs[i].result)return i+1;
        return failed?-5:0;
    }
};
EXPORT FitTeam* fit_team_open(int lanes,int capacity,const FitOps* ops){
    if(lanes<1||lanes>64||capacity<1||capacity>8192||!ops||!ops->root||!ops->advance||!ops->render)return nullptr;
    try{
        std::unique_ptr<FitTeam> t(new FitTeam(capacity,*ops));
        for(int i=1;i<std::min(lanes,capacity);i++)
            t->pool.emplace_back(&FitTeam::worker,t.get());
        return t.release();
    }catch(...){return nullptr;}
}
EXPORT int fit_team_sizeof_job(void){return int(sizeof(FitJob));}
EXPORT void fit_team_close(FitTeam* t){delete t;}
EXPORT int fit_team_step(FitTeam* t,FitJob* batch,int n){return t?t->run(batch,n):-1;}
EXPORT int fit_team_stream(FitTeam* t,FitJob* batch,int n,const int* order,int visible,FitPublish fn,void* ctx){
    return t?t->run(batch,n,order,visible,fn,ctx):-1;
}
EXPORT int fit_team_ready(FitTeam* t,FitJob* batch,int n,const int* order,int visible,FitPublish fn,void* ctx){
    return t?t->run(batch,n,order,visible,fn,ctx,true):-1;
}
