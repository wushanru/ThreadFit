// MIT. Use only on an existing GPU position stream between simulation and final contacts.
// Coordinates and rest positions in metres, same local frame. One owner, one stream at a time.
using System;
using System.Collections.Generic;
using UnityEngine;

namespace ThreadFit {
public sealed class ThreadFitStretch : IDisposable {
    struct Edge {public uint to;public float rest;}
    readonly ComputeShader cs;
    readonly int project,audit,commit,n,groups;
    ComputeBuffer row,edge,weights,scratch,wake,measure;
    static bool Finite(float x){return !float.IsNaN(x)&&!float.IsInfinity(x);}
    public ThreadFitStretch(ComputeShader shader,Vector3[] rest,int[] triangles,float[] mobility=null) {
        if(!shader||!SystemInfo.supportsComputeShaders)throw new NotSupportedException("Compute shader required");
        if(rest==null||rest.Length==0||rest.Length>128*65535||triangles==null||triangles.Length%3!=0)
            throw new ArgumentException("Check rest and triangles");
        n=rest.Length;groups=(n+127)/128;
        if(mobility!=null&&mobility.Length!=n)throw new ArgumentException("Expected one weight per vertex");
        float[] w=new float[n];int[] r=new int[n+1];
        for(int i=0;i<n;i++){
            w[i]=mobility==null?1f:mobility[i];
            if(!Finite(rest[i].sqrMagnitude)||!(w[i]>=0f&&w[i]<=1f))throw new ArgumentException("Invalid rest or mobility");
        }
        var seen=new HashSet<ulong>();
        var links=new List<Vector2Int>();
        void Link(int a,int b) {
            if((uint)a>=(uint)n||(uint)b>=(uint)n)throw new ArgumentException("Triangle index");
            if(a==b||!seen.Add(((ulong)(uint)Math.Min(a,b)<<32)|(uint)Math.Max(a,b)))return;
            float d=(rest[a]-rest[b]).magnitude;
            if(!Finite(d))throw new ArgumentException("Nonfinite length");
            if(d<.000024f)return;
            r[a+1]++;r[b+1]++;links.Add(new Vector2Int(a,b));
        }
        for(int i=0;i<triangles.Length;i+=3){
            Link(triangles[i],triangles[i+1]);Link(triangles[i+1],triangles[i+2]);Link(triangles[i+2],triangles[i]);
        }
        for(int k=0;k<n;k++)r[k+1]=checked(r[k]+r[k+1]);
        var e=new Edge[Math.Max(1,r[n])];var at=(int[])r.Clone();
        foreach(var pair in links){
            int a=pair.x,b=pair.y;float d=(rest[a]-rest[b]).magnitude;
            e[at[a]++]=new Edge{to=(uint)b,rest=d};e[at[b]++]=new Edge{to=(uint)a,rest=d};
        }
        cs=shader;project=cs.FindKernel("Project");audit=cs.FindKernel("ProjectAudit");commit=cs.FindKernel("Commit");
        try {
            row=new ComputeBuffer(n+1,4);row.SetData(r);
            edge=new ComputeBuffer(e.Length,8);edge.SetData(e);
            weights=new ComputeBuffer(n,4);weights.SetData(w);
            scratch=new ComputeBuffer(n,12);
            wake=new ComputeBuffer(2*n,4);wake.SetData(new int[2*n]);
        } catch {Dispose();throw;}
    }
    /// Run the stretch stage in place. No CPU readback or per-frame topology build.
    public void Solve(ComputeBuffer xyz,int passes=5,bool reuse=true,float minRatio=0f,
                      float maxRatio=1.109f,float gain=.69f,float maxStep=.0014f){
        Dispatch(xyz,passes,reuse,minRatio,maxRatio,gain,maxStep,false);
    }
    /// Verification only. This updates xyz and synchronously reads one counter.
    public int CheckSkips(ComputeBuffer xyz,int passes=5,float minRatio=0f,
                          float maxRatio=1.109f,float gain=.69f,float maxStep=.0014f){
        if(scratch==null)throw new ObjectDisposedException(nameof(ThreadFitStretch));
        if(measure==null)measure=new ComputeBuffer(1,4);
        var result=new int[1];measure.SetData(result);
        Dispatch(xyz,passes,true,minRatio,maxRatio,gain,maxStep,true);
        measure.GetData(result);return result[0];
    }
    void Dispatch(ComputeBuffer xyz,int passes,bool reuse,float min,float max,float gain,float step,bool trace){
        if(scratch==null)throw new ObjectDisposedException(nameof(ThreadFitStretch));
        if(xyz==null||!xyz.IsValid()||xyz.stride!=12||xyz.count!=n)throw new ArgumentException("Expected a structured float3 buffer");
        if(passes<1||passes>96||!(min>=0&&min<=1&&max>=1&&gain>=0&&gain<=1&&step>0)||!Finite(max)||!Finite(step))
            throw new ArgumentException("Invalid stretch limits or pass count");
        int k=trace?audit:project;
        cs.SetInt("_TFSize",n);cs.SetInt("_TFLocal",reuse?1:0);
        cs.SetVector("_TFLimits",new Vector4(min,max,gain,step));
        cs.SetBuffer(k,"_TFRow",row);cs.SetBuffer(k,"_TFEdge",edge);cs.SetBuffer(k,"_TFMobility",weights);
        cs.SetBuffer(k,"_TFWake",wake);
        if(trace)cs.SetBuffer(k,"_TFCount",measure);
        for(int i=0;i<passes;i++){
            bool even=(i&1)==0;
            cs.SetInt("_TFPass",i);cs.SetInt("_TFLast",i+1==passes?1:0);
            cs.SetBuffer(k,"_TFIn",even?xyz:scratch);cs.SetBuffer(k,"_TFOut",even?scratch:xyz);
            cs.Dispatch(k,groups,1,1);
        }
        if((passes&1)!=0){
            cs.SetBuffer(commit,"_TFIn",scratch);cs.SetBuffer(commit,"_TFOut",xyz);
            cs.Dispatch(commit,groups,1,1);
        }
    }
    public void Dispose(){
        row?.Dispose();edge?.Dispose();weights?.Dispose();scratch?.Dispose();wake?.Dispose();measure?.Dispose();
        row=edge=weights=scratch=wake=measure=null;
    }
}
}