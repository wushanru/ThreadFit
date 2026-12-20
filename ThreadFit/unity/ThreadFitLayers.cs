using System;
using System.Runtime.InteropServices;
using UnityEngine;

namespace ThreadFit {
// Fixed topology, explicit inside-to-outside panel IDs, one owner per instance.
// Directional final guard. Do not use a head or free arm as a whole-body shell.
// The solver copies all positions. No edits to the physics state or UVs.
public sealed class ThreadFitLayers : IDisposable {
    [StructLayout(LayoutKind.Sequential)]
    public struct Summary {
        public int moved,degenerate,pairs,unresolved;
        public float maxPush,remaining;
        public bool InBandClear => unresolved==0 && degenerate==0;
    }
    [StructLayout(LayoutKind.Sequential)]
    public struct ContactInfo {
        public int inner,outer,before,after,blocked,limited,edge,passes;
        public float demand,remaining;
    }
    const string Dll="Accelerated";
    const CallingConvention CC=CallingConvention.Cdecl;
    [DllImport(Dll,CallingConvention=CC)] static extern IntPtr fit_layers_open(int count);
    [DllImport(Dll,CallingConvention=CC)] static extern void fit_layers_close(IntPtr g);
    [DllImport(Dll,CallingConvention=CC)] static extern int fit_layers_panel(IntPtr g,int id,int n,
        int[] faces,int indices,float limit,float[] mobility,int[] weld);
    [DllImport(Dll,CallingConvention=CC)] static extern int fit_layers_contact(IntPtr g,int a,int b,float gap,float search);
    [DllImport(Dll,CallingConvention=CC)] static extern int fit_layers_begin(IntPtr g,int frame,int passes,int smooth,float slope);
    [DllImport(Dll,CallingConvention=CC)] static extern int fit_layers_put(IntPtr g,int id,int frame,
        Vector3[] pos,int n,Vector3[] dir);
    [DllImport(Dll,CallingConvention=CC)] static extern int fit_layers_solve(IntPtr g,out Summary summary);
    [DllImport(Dll,CallingConvention=CC)] static extern int fit_layers_planes(IntPtr g,int id,int tick,
        Vector3[] guide,int n,Vector3[] axis,Vector3[] offset,float reach,float padding,[Out] Vector4[] result);
    [DllImport(Dll,CallingConvention=CC)] static extern int fit_layers_read(IntPtr g,int id,[Out] Vector3[] pos,int count);
    [DllImport(Dll,CallingConvention=CC)] static extern int fit_layers_report(IntPtr g,[Out] ContactInfo[] pairs,int capacity);
    [DllImport(Dll,CallingConvention=CC)] static extern int fit_layers_reset(IntPtr g);

    struct Slot {
        public int vertices,part;
        public bool update,external,submitted;
        public ThreadFitRuntime actor;
        public long last;
    }
    IntPtr handle;
    readonly Slot[] slot;
    ContactInfo[] report=Array.Empty<ContactInfo>();
    // Keep native arithmetic in the same order as the physical integrator.
    // Reflection XZY also reverses mesh winding. Buffers grow during setup.
    Vector3[] pos,axisBuffer,delta;
    static Vector3 Sim(Vector3 v)=>new Vector3(v.x,v.z,v.y);
    static Vector3[] Convert(Vector3[] input,ref Vector3[] dest){
        if(input==null)return null;
        if(dest==null||dest.Length<input.Length)dest=new Vector3[input.Length];
        for(int i=0;i<input.Length;i++)dest[i]=Sim(input[i]);
        return dest;
    }
    bool solved,published,changed;
    public int PairCount=>report.Length;
    public ThreadFitLayers(int count){
        if(count<2||count>128)throw new ArgumentOutOfRangeException(nameof(count));
        slot=new Slot[count];handle=fit_layers_open(count);
        if(handle==IntPtr.Zero)throw new InvalidOperationException("Cannot open contact group");
    }
    void Open(){if(handle==IntPtr.Zero)throw new ObjectDisposedException("ThreadFitLayers");}
    void Valid(int id){Open();if((uint)id>=(uint)slot.Length)throw new ArgumentOutOfRangeException(nameof(id));}
    static void Check(int code){
        if(code==-5)throw new InvalidOperationException("Duplicate, missing or stale contact input. Check Begin, Put, Solve, Publish.");
        if(code!=0)throw new ArgumentException("ThreadFit layer error "+code);
    }
    public void Panel(int id,int count,int[] faces,float maxPush=.025f,float[] mobility=null,int[] weld=null){
        Valid(id);
        if(faces==null||count<1||(mobility!=null&&mobility.Length!=count)||(weld!=null&&weld.Length!=count))
            throw new ArgumentException("Invalid panel or mask size");
        if(faces.Length<3||faces.Length%3!=0)throw new ArgumentException("Expected triangle lists in Unity winding");
        int[] tri=new int[faces.Length];
        for(int j=0;j<faces.Length;j+=3){
            tri[j]=faces[j];tri[j+1]=faces[j+2];tri[j+2]=faces[j+1];
        }
        Check(fit_layers_panel(handle,id,count,tri,tri.Length,maxPush,mobility,weld));
        slot[id].vertices=count;
    }
    public void Contact(int inner,int outer,float gap=.003f,float search=.03f){
        Valid(inner);Valid(outer);
        Check(fit_layers_contact(handle,inner,outer,gap,search));
        Array.Resize(ref report,report.Length+1);
    }
    public void Begin(int tick,int passes=3,int smooth=6,float slope=.14f){
        Open();Check(fit_layers_begin(handle,tick,passes,smooth,slope));solved=published=changed=false;
        for(int i=0;i<slot.Length;i++)slot[i].submitted=slot[i].update=false;
    }
    void Submit(int id,int tick,Vector3[] xyz,Vector3[] escape){
        int n=slot[id].vertices;
        if(xyz==null||xyz.Length!=n||(escape!=null&&escape.Length!=n))
            throw new ArgumentException("Position or direction array length");
        Check(fit_layers_put(handle,id,tick,Convert(xyz,ref pos),n,Convert(escape,ref axisBuffer)));
    }
    // For current-frame skin, guide, or a final host-owned display surface.
    public void Put(int id,int tick,Vector3[] xyz,Vector3[] escape=null){
        Valid(id);Submit(id,tick,xyz,escape);slot[id].external=true;
    }
    // For Step60(publish:true) meshes sharing the same local coordinate frame.
    public void Put(int id,int tick,ThreadFitRuntime actor,int part,Vector3[] escape=null){
        Valid(id);
        if(actor==null)throw new ArgumentNullException(nameof(actor));
        ref Slot s=ref slot[id];
        if(s.actor==actor&&s.part==part&&s.last==actor.SimulationStep)
            throw new InvalidOperationException("Step this actor before reusing the panel");
        foreach(var other in slot)
            if(other.submitted&&!other.external&&other.actor==actor&&other.part==part)
                throw new InvalidOperationException("Do not bind the same output mesh twice");
        var positions=actor.PublishedPoints(part);
        Submit(id,tick,positions,escape);
        s.external=false;s.submitted=true;s.actor=actor;s.part=part;s.last=actor.SimulationStep;
    }
    // Complete all previously submitted inner panels. Take the current
    // contact planes at the control guide, optionally using tangential slip.
    public void Planes(int id,int tick,Vector3[] guide,Vector3[] axis,Vector4[] result,
        float reach=.1f,float padding=0,Vector3[] offset=null){
        Valid(id);
        if(guide==null||axis==null||result==null||axis.Length!=guide.Length||
           result.Length!=guide.Length||(offset!=null&&offset.Length!=guide.Length))
            throw new ArgumentException("Expected equally sized arrays at the control grid");
        Check(fit_layers_planes(handle,id,tick,Convert(guide,ref pos),guide.Length,
            Convert(axis,ref axisBuffer),Convert(offset,ref delta),reach,padding,result));
        for(int i=0;i<result.Length;i++){
            var v=result[i];result[i]=new Vector4(v.x,v.z,v.y,v.w);
        }
    }
    public Summary Solve(){
        Open();Check(fit_layers_solve(handle,out var result));
        Check(fit_layers_report(handle,report,report.Length));
        solved=true;changed=result.moved!=0;
        if(changed)foreach(var link in report){
            // Without a first-scan hit on at least one source, a child
            // cannot have moved. Avoid uploading its mesh and normals again.
            if(link.before!=0)slot[link.outer].update=true;
        }
        return result;
    }
    public ContactInfo Pair(int index){
        Open();if(!solved)throw new InvalidOperationException("Call Solve first");
        return report[index];
    }
    public void Read(int id,Vector3[] output){
        Valid(id);
        if(output==null||output.Length!=slot[id].vertices)throw new ArgumentException("Output size mismatch");
        Check(fit_layers_read(handle,id,output,output.Length));
        for(int i=0;i<output.Length;i++)output[i]=Sim(output[i]);
    }
    // Only automatic actor submissions are published here. Use Read for host buffers.
    public void Publish(){
        Open();if(!solved||published)throw new InvalidOperationException("Expected one Publish after Solve");
        foreach(var s in slot)if(!s.external){
            if(s.actor.SimulationStep!=s.last)throw new InvalidOperationException("An actor advanced before Publish");
            s.actor.PublishedPoints(s.part);
        }
        published=true;
        if(!changed)return;
        for(int i=0;i<slot.Length;i++){
            var s=slot[i];if(s.external||!s.update)continue;
            var p=s.actor.PublishedPoints(s.part);
            Read(i,p);
            var m=s.actor.Meshes[s.part];
            m.vertices=p;m.RecalculateNormals();m.RecalculateBounds();
        }
    }
    public void Reset(){
        Open();Check(fit_layers_reset(handle));solved=published=changed=false;
        for(int i=0;i<slot.Length;i++)slot[i].actor=null;
    }
    public void Dispose(){
        if(handle!=IntPtr.Zero){fit_layers_close(handle);handle=IntPtr.Zero;}
    }
}
}
