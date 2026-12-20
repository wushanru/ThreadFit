#if UNITY_EDITOR
using UnityEngine;
using System;
using System.IO;
using System.Diagnostics;
using System.Globalization;

// Executable example: three otherwise isolated simulation handles use the
// same current body and each other's corrected INNER surfaces. No cloth playback.
namespace ThreadFit {
public static class ThreadFitDressCheck {
    static Vector3 Read(BinaryReader b) {
        float x=b.ReadSingle(),y=b.ReadSingle(),z=b.ReadSingle();
        return new Vector3(x,z,y);
    }
    static void Fill(BinaryReader b,Vector3[] points){
        for(int i=0;i<points.Length;i++)points[i]=Read(b);
    }
    static int Count(BinaryReader b,int cap){
        int k=b.ReadInt32();
        if(k<1||k>cap)throw new InvalidDataException("Invalid case size");
        return k;
    }
    sealed class Piece:IDisposable {
        public ThreadFitRuntime actor;
        public float reach;
        public Vector3[] guide,dir,offset,final;
        public Vector4[] planes;
        int[] drivers;
        Vector3[] rest,bind,current,axis,slip;
        bool direct;
        public void Prepare(int tick,int id,ThreadFitLayers g){
            actor.Displacement(0,offset);
            for(int k=0;k<drivers.Length;k++){
                int j=drivers[k];
                current[k]=direct ? guide[j] : rest[k]+(guide[j]-bind[k]);
                axis[k]=dir[j];
                slip[k]=offset[j];
            }
            g.Planes(id,tick,current,axis,planes,reach,.009f,slip);
        }
        public void Load(string dirName,int id,ThreadFitLayers g,BinaryReader b){
            string p=Path.Combine(dirName,"part"+id);
            actor=new ThreadFitRuntime(File.ReadAllBytes(p+".bytes"),File.ReadAllBytes(p+".mesh.bytes"));
            actor.CapsuleLimits(0,12,1.035f,2);
            int n=Count(b,2000000);
            int sweeps=b.ReadInt32(),c=actor.ControlCount(0);
            if(n!=actor.Meshes[0].vertexCount)
                throw new InvalidDataException("Wrong dense mesh");
            guide=new Vector3[n];dir=new Vector3[n];offset=new Vector3[n];final=new Vector3[n];
            planes=new Vector4[c];drivers=new int[c];rest=new Vector3[c];bind=new Vector3[c];
            current=new Vector3[c];axis=new Vector3[c];slip=new Vector3[c];
            actor.ControlMap(0,drivers,rest,bind);direct=true;
            for(int k=0;k<c;k++)direct &= rest[k].Equals(bind[k]);
            reach=b.ReadSingle();
            var free=new float[n];for(int j=0;j<n;j++)free[j]=b.ReadSingle();
            if(sweeps!=0)actor.SurfacePolicy(0,sweeps,free);
            g.Panel(id,n,actor.Meshes[0].triangles,.042f,free);
        }
        public void Dispose(){actor?.Dispose();}
    }
    // For regular runtime poses. Planes and space conversions are per step,
    // while meshes, mobility, layer rules and buffers are registered just once.
    static void Refuse(Action attempt){
        try{attempt();}
        catch(InvalidOperationException){return;}
        throw new Exception("Unexpected stale or duplicate submission");
    }
    public static void Run(){
        string root=Environment.GetEnvironmentVariable("THREADFIT_DRESS");
        string dest=Environment.GetEnvironmentVariable("THREADFIT_CAPTURE");
        if(string.IsNullOrEmpty(root)||string.IsNullOrEmpty(dest))throw new ArgumentException("Set THREADFIT_DRESS and THREADFIT_CAPTURE");
        using(var g=new ThreadFitLayers(4))
        using(var b=new BinaryReader(File.OpenRead(Path.Combine(root,"inputs.bin"))))
        using(var result=new BinaryWriter(File.Open(dest,FileMode.CreateNew,FileAccess.Write)))
        using(var timing=new StreamWriter(File.Open(dest+".csv",FileMode.CreateNew,FileAccess.Write))){
            if(b.ReadInt32()!=0x32534654)throw new InvalidDataException("Unknown test input");
            int frames=Count(b,100000),n=Count(b,2000000),nf=Count(b,12000000),nc=Count(b,64);
            if(nf%3!=0)throw new InvalidDataException("Incomplete triangles");
            var body=new Vector3[n];var indices=new int[nf];
            for(int i=0;i<nf;i++)indices[i]=b.ReadInt32();
            for(int j=0;j<nf;j+=3){int v=indices[j+1];indices[j+1]=indices[j+2];indices[j+2]=v;}
            g.Panel(0,n,indices);
            var pieces=new Piece[4];int steps=0,miss=0;float peak=0;
            try{
                for(int i=1;i<4;i++){
                    pieces[i]=new Piece();pieces[i].Load(root,i,g,b);
                }
                for(int i=2;i>=0;i--)for(int j=3;j>i;j--)g.Contact(i,j,i==0?.0025f:.0035f,.055f);
                double toMs=1000.0/Stopwatch.Frequency;
                timing.WriteLine("tick,solverAndMeshMs,layerMs,totalMs,residual,pushM");
                for(int k=0;k<frames;k++){
                    var velocity=Read(b);var angular=-Read(b);var pivot=Read(b);
                    for(int j=0;j<2;j++){
                        var v=Read(b);var gradient=Read(b);float bias=b.ReadSingle();
                        for(int i=1;i<4;i++)pieces[i].actor.SetWind(j,v,gradient,bias);
                    }
                    for(int j=0;j<nc;j++){
                        var a=Read(b);float ra=b.ReadSingle();var end=Read(b);float rb=b.ReadSingle();
                        for(int i=1;i<4;i++)pieces[i].actor.SetCapsule(j,a,ra,end,rb);
                    }
                    Fill(b,body);
                    for(int i=1;i<4;i++){Fill(b,pieces[i].guide);Fill(b,pieces[i].dir);}
                    long start=Stopwatch.GetTimestamp(),physics=0;
                    g.Begin(k,3,8,.045f);
                    g.Put(0,k,body);
                    for(int i=1;i<4;i++){
                        var p=pieces[i];
                        p.Prepare(k,i,g);
                        long t=Stopwatch.GetTimestamp();
                        p.actor.Pose(0,p.guide,p.planes);
                        p.actor.Step60(velocity,angular,pivot,nc);
                        physics+=Stopwatch.GetTimestamp()-t;
                        g.Put(i,k,p.actor,0,p.dir);
                    }
                    var status=g.Solve();
                    g.Publish();
                    long elapsed=Stopwatch.GetTimestamp()-start;
                    if(status.moved>0)steps++;
                    if(!status.InBandClear)miss++;
                    peak=Math.Max(peak,status.maxPush);
                    timing.WriteLine(string.Format(CultureInfo.InvariantCulture,"{0},{1:F6},{2:F6},{3:F6},{4},{5:R}",
                        k,physics*toMs,(elapsed-physics)*toMs,elapsed*toMs,status.unresolved,status.maxPush));
                    for(int i=1;i<4;i++){
                        var p=pieces[i];
                        g.Read(i,p.final);
                        var published=p.actor.Meshes[0].vertices;
                        for(int j=0;j<p.final.Length;j++){
                            Vector3 v=p.final[j];
                            if(!float.IsFinite(v.sqrMagnitude)||!v.Equals(published[j]))
                                throw new Exception("Published vertex mismatch");
                            result.Write(v.x);result.Write(v.z);result.Write(v.y);
                        }
                    }
                }
                Refuse(()=>g.Publish());
                Refuse(()=>g.Begin(frames-1));
                g.Begin(frames);
                Refuse(()=>g.Put(1,frames,pieces[1].actor,0,pieces[1].dir));
                Refuse(()=>g.Put(0,frames-1,body));
                Refuse(()=>g.Solve());
                g.Reset();
                if(b.BaseStream.Position!=b.BaseStream.Length||steps==0||miss!=0)
                    throw new Exception("Unexpected coverage, frame length or unresolved pair: "+miss);
                UnityEngine.Debug.Log("THREADFIT OK layers=3 handles=3 panels=4 ticks="+frames+" corrected="+steps+" peak_m="+peak+" residual="+miss);
            }finally{foreach(var p in pieces)p?.Dispose();}
        }
    }
}
}
#endif
