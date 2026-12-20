#if UNITY_EDITOR
using UnityEngine;
using UnityEditor;
using System;
using System.IO;
namespace ThreadFit {
 public static class ThreadFitSmoke {
    static void CheckEdges(){
        var ids=new[]{0,1,2};
        var inner=new[]{new Vector3(-.07f,-.01f,0),new Vector3(.07f,0,0),new Vector3(-.07f,.01f,0)};
        var raw=new[]{new Vector3(-.01f,-.07f,-.008f),new Vector3(0,.07f,-.008f),new Vector3(.01f,-.07f,-.008f)};
        var normal=new[]{Vector3.forward,Vector3.forward,Vector3.forward};
        using(var pair=new ThreadFitLayerPair(3,ids,3,ids)){
            var pinned=pair.Project(inner,raw,normal,raw,.002f,.025f,new float[3]);
            if(pinned.blocked==0||raw[0].z!=-.008f)throw new Exception("Pin mismatch");
            var response=pair.Project(inner,raw,normal,raw,.002f,.025f);
            if(response.edge<=0||response.point!=0||Mathf.Abs(raw[0].z-.002f)>.00001f)
                throw new Exception("Crossing edges missed");
            Debug.Log("THREADFIT OK edges="+response.edge+" push_m="+response.maxPush);
        }
    }
    static Vector3[] ReadPoints(string path){
        using(var f=new BinaryReader(File.OpenRead(path))){
            var p=new Vector3[checked((int)(f.BaseStream.Length/12))];
            for(int j=0;j<p.Length;j++)p[j]=new Vector3(f.ReadSingle(),f.ReadSingle(),f.ReadSingle());
            return p;
        }
    }
    static void CheckFitted(string dir){
        var profile=File.ReadAllBytes(Path.Combine(dir,"example.bytes"));
        var display=File.ReadAllBytes(Path.Combine(dir,"mesh.bytes"));
        using(var live=new ThreadFitRuntime(profile,display))
        using(var cache=new ThreadFitRuntime(profile,display)){
            var cloud=ReadPoints(Path.Combine(dir,"body.bin"));
            var input=new Vector3[3][];
            var travel=new float[3][];
            for(int i=0;i<3;i++){
                input[i]=ReadPoints(Path.Combine(dir,"unity-"+i+".bin"));
                travel[i]=new float[live.PrimaryCount(i)];
            }
            foreach(var owner in new[]{live,cache}){
                owner.UseFittedGuide();
                owner.LinkWorkers(new[]{0,3,2,1, 3,2,1,0, 5,1,1,0});
                owner.SetWind(0,new Vector3(1,0,3));
            }
            using(var pair=new ThreadFitLayerPair(input[0].Length,live.Meshes[0].triangles,input[1].Length,live.Meshes[1].triangles)){
                var normals=new Vector3[input[1].Length];
                for(int j=0;j<normals.Length;j++)normals[j]=Vector3.forward;
                float moved=0;
                for(int frame=0;frame<80;frame++){
                    for(int j=0;j<3;j++){live.Pose(j,input[j]);cache.Pose(j,input[j]);}
                    live.SetReferenceBody(cloud);
                    for(int j=0;j<3;j++){live.MeasureTravel(j,travel[j]);cache.SetTravel(j,travel[j]);}
                    live.Step60();cache.Step60();
                    if(live.WorkerStatus!=1||cache.WorkerStatus!=1)throw new Exception("Unexpected fallback");
                    for(int k=0;k<3;k++){
                        var a=live.Meshes[k].vertices;var b=cache.Meshes[k].vertices;
                        for(int i=0;i<a.Length;i++){
                            if(!a[i].Equals(b[i])||!float.IsFinite(a[i].sqrMagnitude))
                                throw new Exception("Cached travel mismatch");
                            moved=Mathf.Max(moved,Vector3.Distance(a[i],input[k][i]));
                        }
                    }
                    pair.Apply(live,0,1,normals,.002f,.035f);
                }
                if(moved<.0001f)throw new Exception("No displacement");
                Debug.Log("THREADFIT OK fitted moved_m="+moved+" worker="+live.WorkerStatus);
            }
        }
    }
    public static void Check(){
        string path=Environment.GetEnvironmentVariable("THREADFIT_DATA");
        if(string.IsNullOrEmpty(path))throw new Exception("Set THREADFIT_DATA to the scenes.py output directory");
        CheckEdges();
        CheckFitted(Path.Combine(path,"fitted"));
        foreach(string id in new[]{"courier","bed"}){
            var stem=Path.Combine(path,id,"Fabric");
            using(var runtime=new ThreadFitRuntime(File.ReadAllBytes(stem+".bytes"),File.ReadAllBytes(stem+".mesh.bytes"))){
                bool bed=id=="bed";
                runtime.Force(bed?new Vector3(0,-9.81f,0):Vector3.zero);
                runtime.SetWind(0,bed?Vector3.zero:new Vector3(0,0,2));
                if(!bed)runtime.CapsuleLimits(0);
                if(!bed)runtime.SetCapsule(0,new Vector3(0,.84f,0),.157f,new Vector3(0,1.32f,0),.146f);
                if(runtime.LayerCount!=(bed?1:2))throw new Exception("Layer count mismatch");
                runtime.Step60(capsuleCount:bed?0:1);
                var start=runtime.Meshes[0].vertices;
                for(int j=1;j<120;j++)runtime.Step60(capsuleCount:bed?0:1);
                var last=runtime.Meshes[0].vertices;
                float delta=0;
                for(int j=0;j<last.Length;j++){
                    if(!float.IsFinite(last[j].sqrMagnitude))throw new Exception("Nonfinite cloth");
                    delta=Math.Max(delta,Vector3.Distance(last[j],start[j]));
                }
                if(delta<.01f)throw new Exception("No cloth response");
                Debug.Log("THREADFIT OK "+id+" layers="+runtime.LayerCount+" moved_m="+delta);
            }
        }
    }
 }
}
#endif
