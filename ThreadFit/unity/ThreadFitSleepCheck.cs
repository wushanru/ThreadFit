#if UNITY_EDITOR
using System;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace ThreadFit {
/// Verification only. Never attach to a runtime update loop.
public static class ThreadFitSleepCheck {
    static void Require(bool ok,string why) { if(!ok) throw new InvalidOperationException(why); }
    static bool Same(Vector3 a, Vector3 b) {
        for(int axis=0;axis<3;axis++)
            if(BitConverter.SingleToInt32Bits(a[axis])!=BitConverter.SingleToInt32Bits(b[axis]))return false;
        return true;
    }
    public static void Check() {
        const int W=31,H=23,N=W*H;
        var path=AssetDatabase.FindAssets("ThreadFitStretch t:ComputeShader");
        Require(path.Length==1,"Import one ThreadFitStretch.compute.");
        Run(AssetDatabase.LoadAssetAtPath<ComputeShader>(AssetDatabase.GUIDToAssetPath(path[0])),W,H,N);
        Native();
    }
    static void Run(ComputeShader shader,int W,int H,int N) {
        var rest=new Vector3[N];var weight=new float[N];
        var indices=new int[6*(W-1)*(H-1)];
        int offset=0;
        for(int i=0;i<N;i++) {
            int x=i%W,y=i/W;
            rest[i]=new Vector3(.018f*x,-.018f*y,0f);
            weight[i]=y==0?0f:y<3?.5f:1f;
            if(x>0&&y>0) {
                indices[offset++]=i;indices[offset++]=i-W;indices[offset++]=i-1;
                indices[offset++]=i-1;indices[offset++]=i-W;indices[offset++]=i-W-1;
            }
        }
        var a=new Vector3[N];var b=new Vector3[N];
        var raw=(Vector3[])rest.Clone();
        long saved=0,visits=0;
        using(var dense=new ComputeBuffer(N,12))
        using(var sparse=new ComputeBuffer(N,12))
        using(var step=new ThreadFitStretch(shader,rest,indices,weight)) {
            for(int tick=0;tick<84;tick++){
                Array.Copy(rest,raw,N);
                if(tick%7!=0){
                    int i=2*W+(tick*157)%(N-2*W);
                    raw[i].z=.018f*(tick%3+1);raw[i].x+=.026f;
                    if(tick%5==0)for(int j=W;j<N;j+=3)raw[j].x-=(j%4)*.009f;
                }
                dense.SetData(raw);sparse.SetData(raw);
                int passes=1+tick%12;
                step.Solve(dense,passes,false,.82f,1.07f,.69f);
                step.Solve(sparse,passes,true,.82f,1.07f,.69f);
                dense.GetData(a);sparse.GetData(b);
                for(int k=0;k<N;k++){
                    Require(Same(a[k],b[k]),"Sparse output differs on a follow-up pass");
                    Require(!float.IsNaN(a[k].sqrMagnitude)&&!float.IsInfinity(a[k].sqrMagnitude),"Nonfinite");
                    if(weight[k]==0)Require(Same(a[k],raw[k]),"Pin moved");
                }
                sparse.SetData(raw);
                int skip=step.CheckSkips(sparse,passes,.82f,1.07f,.69f);
                sparse.GetData(b);
                for(int k=0;k<N;k++)Require(Same(a[k],b[k]),"Trace and shipping kernel differ");
                Require(skip>=0&&skip<=N*(passes-1),"Count");
                if(tick%7==0)Require(skip==N*(passes-1),"Rest should need just one pass");
                visits+=N*passes;saved+=skip;
            }
        }
        Require(saved>0,"No skipped work");
        Debug.Log("THREADFIT SLEEP GPU OK "+SystemInfo.graphicsDeviceName+" "+SystemInfo.graphicsDeviceType+
          " | 84 x "+N+" vertices | skipped "+saved+" of "+visits+" stretch visits");
    }
    static void Native(){
        string path=Environment.GetEnvironmentVariable("THREADFIT_SLEEP_SAMPLE");
        if(String.IsNullOrEmpty(path))return;
        // This check can operate without a scene. The input is the generated pair of flat panels.
        using(var actor=new ThreadFitRuntime(File.ReadAllBytes(path),File.ReadAllBytes(Path.ChangeExtension(path,"mesh.bytes")))){
           actor.LocalSleep(5);
           for(int i=0;i<20;i++)actor.Step60();
           Require(actor.Sleeping(0)&&actor.Sleeping(1),"CPU sleep");
           actor.SetWind(0,Vector3.forward*4);actor.Step60();
           Require(!actor.Sleeping(0)&&!actor.Sleeping(1),"CPU wake");
        }
        Debug.Log("THREADFIT SLEEP CPU OK");
    }
}
}
#endif
