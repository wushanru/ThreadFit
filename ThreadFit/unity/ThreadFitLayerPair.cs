using System;
using System.Runtime.InteropServices;
using UnityEngine;

namespace ThreadFit {
// Single owner. Two triangle lists, e.g. a skirt and the overlapping hem of a coat.
// All points and directions must use the SAME coordinate system. Do not mix spaces.
public sealed class ThreadFitLayerPair : IDisposable {
    [StructLayout(LayoutKind.Sequential)]
    public struct Stats {
        public int candidates,point,edge,blocked,degenerate,moved,limited,passes;
        public float maxPush,maxDemand;
    }
    const string Dll="Accelerated";
    [DllImport(Dll,CallingConvention=CallingConvention.Cdecl)]
    static extern IntPtr fit_surface_open(int ni,int[] ta,int na,int no,int[] tb,int nb);
    [DllImport(Dll,CallingConvention=CallingConvention.Cdecl)]
    static extern void fit_surface_close(IntPtr p);
    [DllImport(Dll,CallingConvention=CallingConvention.Cdecl)]
    static extern int fit_surface_project(IntPtr p,Vector3[] a,int ni,Vector3[] b,int no,
        Vector3[] escape,float[] movable,int[] weld,float gap,float search,float slope,
        int passes,int smooth,[Out] Vector3[] result,out Stats stats);
    IntPtr handle;
    readonly int innerCount,outerCount;
    public ThreadFitLayerPair(int ni,int[] innerIndices,int no,int[] outerIndices) {
        if(ni<1||no<1||innerIndices==null||outerIndices==null||
           innerIndices.Length<3||outerIndices.Length<3||
           innerIndices.Length%3!=0||outerIndices.Length%3!=0)
            throw new ArgumentException("Need a pair of indexed triangle lists");
        handle=fit_surface_open(ni,innerIndices,innerIndices.Length,no,outerIndices,outerIndices.Length);
        if(handle==IntPtr.Zero)throw new ArgumentException("Invalid topology or capacity exceeded");
        innerCount=ni;outerCount=no;
    }
    // Call after all secondary deformation of the two panels. Reuse arrays.
    // result may be the outer array. A zero mobility locks a fitted point.
    public Stats Project(Vector3[] inner,Vector3[] outer,Vector3[] escape,Vector3[] result,
        float gap,float search,float[] mobility=null,int[] weld=null,
        float slope=.35f,int passes=3,int smooth=8) {
        if(handle==IntPtr.Zero)throw new ObjectDisposedException("ThreadFitLayerPair");
        if(inner==null||inner.Length!=innerCount||outer==null||outer.Length!=outerCount||
           escape==null||escape.Length!=outerCount||result==null||result.Length!=outerCount||
           (mobility!=null&&mobility.Length!=outerCount)||(weld!=null&&weld.Length!=outerCount)||
           ReferenceEquals(inner,result)||ReferenceEquals(escape,result))
            throw new ArgumentException("Check topology and output arrays");
        int code=fit_surface_project(handle,inner,innerCount,outer,outerCount,escape,mobility,weld,
            gap,search,slope,passes,smooth,result,out Stats stats);
        if(code!=0)throw new ArgumentException("ThreadFit surface error "+code);
        return stats;
    }
    // Only for runtime-owned meshes, immediately after Step60(publish:true).
    // External skinning or an extra mesh pass? Use Project on those final buffers.
    public Stats Apply(ThreadFitRuntime actor,int inner,int outer,Vector3[] escape,
        float gap,float search,float[] mobility=null,int[] weld=null,
        float slope=.35f,int passes=3,int smooth=8) {
        var a=actor.PublishedPoints(inner);
        var b=actor.PublishedPoints(outer);
        var stats=Project(a,b,escape,b,gap,search,mobility,weld,slope,passes,smooth);
        if(stats.moved!=0) {
            var mesh=actor.Meshes[outer];
            mesh.vertices=b;
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
        }
        return stats;
    }
    public void Dispose(){
        if(handle!=IntPtr.Zero){fit_surface_close(handle);handle=IntPtr.Zero;}
    }
}
}
