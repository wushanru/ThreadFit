using System;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.Rendering;

// Import runtime/src/Accelerated.dll to Assets/Plugins/x86_64. No scene dependency.
// Unity XYZ -> simulation XZY. A reflection changes the sign of angular velocity.
namespace ThreadFit {
public sealed class ThreadFitRuntime : IDisposable {
    const string Dll="Accelerated";
    const CallingConvention CC=CallingConvention.Cdecl;
    [DllImport(Dll, CallingConvention=CC)] static extern IntPtr fit_open(byte[] bytes,int n,int substeps,int iterations,int rate);
    [DllImport(Dll, CallingConvention=CC)] static extern void fit_close(IntPtr h);
    [DllImport(Dll, CallingConvention=CC)] static extern void fit_reset(IntPtr h);
    [DllImport(Dll, CallingConvention=CC)] static extern void fit_discontinuity(IntPtr h);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_count(IntPtr h,int layer);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_parts(IntPtr h);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_lock_cut(IntPtr h,int part,int enable);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_set_incidence(IntPtr h,float incidence);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_set_root_velocity(IntPtr h,float x,float y,float z);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_set_frame_spin(IntPtr h,float x,float y,float z,float px,float py,float pz);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_inertia(IntPtr h,float translation,float rotation);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_motion_air(IntPtr h,int mask);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_pose(IntPtr h,int layer,Vector3[] xyz,int n,IntPtr plane);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_step_winds(IntPtr h,float[] inputs,float[] colliders,int count,float[] streams,int n);
    [DllImport(Dll, CallingConvention=CC)] static extern IntPtr fit_draw_open(IntPtr h,byte[] b,int n,int unity);
    [DllImport(Dll, CallingConvention=CC)] static extern void fit_draw_close(IntPtr d);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_draw_count(IntPtr d);
    [DllImport(Dll, CallingConvention=CC)] static extern IntPtr fit_draw_read(IntPtr d,int i,int query);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_draw_update(IntPtr d,IntPtr h);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_capsule_limits(IntPtr h,int layer,int passes,float ratio,float slip);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_reference_mode(IntPtr h,int on);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_reference_topology(IntPtr h,IntPtr d);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_reference_body(IntPtr h,Vector3[] points,int n);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_reference_size(IntPtr h,int layer);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_reference_measure(IntPtr h,int layer,[Out]float[] values,int n);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_reference_budget(IntPtr h,int layer,float[] values,int n);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_reference_transition(IntPtr h,int layer,Vector3[] samples,int[] layout,int n,float weight,float height,float padding);
    [DllImport(Dll, CallingConvention=CC)] static extern IntPtr fit_pool_open(int slots,IntPtr masks);
    [DllImport(Dll, CallingConvention=CC)] static extern void fit_pool_close(IntPtr p);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_pool_link(IntPtr h,IntPtr p,int[] layout,int n);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_pool_status(IntPtr h);

    Vector3[] collision = Array.Empty<Vector3>();
    Vector3[] ConvertSamples(Vector3[] a) {
        int n=a==null?0:a.Length;
        if(n==0)return null;
        if(collision.Length<n)collision=new Vector3[n];
        for(int j=0;j<n;j++)collision[j]=Sim(a[j]);
        return collision;
    }
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_surface_policy(IntPtr h,int part,int passes,float[] weights,int n);
    // Optional adaptive guard in ordinary mode. Supply movement weights on the
    // primary display vertices. The native side takes a copy at configuration time.
    public void SurfacePolicy(int layer,int passes=0,float[] mobility=null) {
        Open();
        if(mobility!=null && (mobility.Length==0||passes==0))
            throw new ArgumentException("Expected primary movement weights and 2..96 sweeps");
        Check(fit_surface_policy(h,layer,passes,mobility,mobility?.Length??0));
    }
    public void CapsuleLimits(int layer,int passes=16,float ratio=1.03f,float slip=3f) {
        Open();Check(fit_capsule_limits(h,layer,passes,ratio,slip));
    }
    // Select once before the first Pose. Requires a fitted base in every frame.
    public void UseFittedGuide(){
        Open();Check(fit_reference_mode(h,1));Check(fit_reference_topology(h,d));
    }
    public void SetReferenceBody(Vector3[] localPoints=null){
        Open();Check(fit_reference_body(h,ConvertSamples(localPoints),localPoints==null?0:localPoints.Length));
    }
    public int PrimaryCount(int layer) {
        Open();int n=fit_reference_size(h,layer);if(n<=0)throw new ArgumentOutOfRangeException(nameof(layer));
        return n;
    }
    public void MeasureTravel(int layer,float[] result){
        Open();if(result==null||result.Length!=PrimaryCount(layer))throw new ArgumentException("Expected primary display point count");
        Check(fit_reference_measure(h,layer,result,result.Length));
    }
    public void SetTravel(int layer,float[] travel){
        Open();if(travel!=null&&travel.Length!=PrimaryCount(layer))throw new ArgumentException("Travel array length");
        Check(fit_reference_budget(h,layer,travel,travel==null?0:travel.Length));
    }
    // Supports: each pair is (samples in support, lower prefix). Pass points in Unity local metres.
    public void Transition(int layer,Vector3[] samples,int[] layout,float blend,float height=.25f,float extra=0f){
        Open();if(samples==null||layout==null||layout.Length<2||layout.Length>8||layout.Length%2!=0)
            throw new ArgumentException("Expected 1 to 4 support pairs");
        long n=0;
        for(int j=0;j<layout.Length;j+=2){
            if(layout[j]<2||layout[j+1]<1||layout[j+1]>layout[j])throw new ArgumentException("Invalid support");
            n+=layout[j];
        }
        if(n!=samples.Length)throw new ArgumentException("Sample count mismatch");
        Check(fit_reference_transition(h,layer,ConvertSamples(samples),layout,layout.Length/2,blend,height,extra));
    }
    // High-detail desktop guide only. Share a native pool across owners if scaling up.
    public void LinkWorkers(int[] layerSpans) {
        Open();if(layerSpans==null||layerSpans.Length!=4*LayerCount)
            throw new ArgumentException("Expected start, total, control, columns per layer");
        int total=0;
        for(int k=0;k<layerSpans.Length;k+=4){
            if(layerSpans[k+1]<1||layerSpans[k+1]>16)throw new ArgumentException("Lane count");
            total+=layerSpans[k+1];
        }
        var p=fit_pool_open(total,IntPtr.Zero);
        if(p==IntPtr.Zero)throw new InvalidOperationException("Cannot create worker pool");
        try{Check(fit_pool_link(h,p,layerSpans,LayerCount));}finally{fit_pool_close(p);}
    }
    public int WorkerStatus { get {Open();return fit_pool_status(h);} }
    IntPtr h,d;
    readonly float[] options={0,0,0,0,0,0,1,1,1.38f,1};
    readonly float[] wind=new float[28],shapes=new float[64*8];
    readonly Vector3[][] poses,points,normals;
    readonly float[][] scratch;
    public readonly Mesh[] Meshes;
    public int LayerCount => poses.Length;
    static Vector3 Sim(Vector3 p)=>new Vector3(p.x,p.z,p.y);
    static void Check(int code) { if(code!=0)throw new InvalidOperationException("ThreadFit error "+code); }
    void Open(){if(h==IntPtr.Zero)throw new ObjectDisposedException("ThreadFitRuntime");}
    public ThreadFitRuntime(byte[] fabric,byte[] display,int substeps=4) {
        if(fabric==null||display==null)throw new ArgumentNullException();
        h=fit_open(fabric,fabric.Length,substeps,0,60);
        if(h==IntPtr.Zero)throw new ArgumentException("Invalid DRF3 data");
        try {
            d=fit_draw_open(h,display,display.Length,1);
            if(d==IntPtr.Zero)throw new ArgumentException("Incompatible MSH1 data");
            poses=new Vector3[fit_parts(h)][];
            for(int i=0;i<poses.Length;i++){
                poses[i]=new Vector3[fit_count(h,i)];
                Check(fit_lock_cut(h,i,1));
            }
            Check(fit_set_incidence(h,.37f));
            Inertia(.45f,.4f);
            int k=fit_draw_count(d);
            Meshes=new Mesh[k];points=new Vector3[k][];normals=new Vector3[k][];scratch=new float[k][];
            for(int i=0;i<k;i++){
                int n=fit_draw_read(d,i,2).ToInt32(),ni=fit_draw_read(d,i,3).ToInt32();
                var mesh=Meshes[i]=new Mesh{name="ThreadFit "+i,indexFormat=n>65535?IndexFormat.UInt32:IndexFormat.UInt16};
                mesh.MarkDynamic();
                int[] triangles=new int[ni];Marshal.Copy(fit_draw_read(d,i,4),triangles,0,ni);
                for(int j=0;j<ni;j+=3){int v=triangles[j+1];triangles[j+1]=triangles[j+2];triangles[j+2]=v;}
                points[i]=new Vector3[n];normals[i]=new Vector3[n];scratch[i]=new float[3*n];
                var uv=new Vector2[n];Marshal.Copy(fit_draw_read(d,i,6),scratch[i],0,2*n);
                for(int j=0;j<n;j++)uv[j]=new Vector2(scratch[i][j*2],1-scratch[i][j*2+1]);
                mesh.vertices=points[i];mesh.triangles=triangles;mesh.uv=uv;
            }
        } catch {Dispose();throw;}
    }
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_local_sleep(IntPtr h,int ticks);
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_sleeping(IntPtr h,int part);
    /// Enable exact sleep on independent stable parts. Set 0 to disable.
    /// Configure once. Keep submitting poses, contacts and wind every tick.
    public void LocalSleep(int quietSteps=8) {Open();Check(fit_local_sleep(h,quietSteps));}
    /// True when the last update reused this part's exact state.
    public bool Sleeping(int part) {
        Open();
        if(part<0||part>=LayerCount)throw new ArgumentOutOfRangeException(nameof(part));
        int state=fit_sleeping(h,part);
        if(state<0)Check(state);
        return state==1;
    }
    public void Inertia(float linear,float angular){Open();Check(fit_inertia(h,linear,angular));}
    public void MotionAir(bool linear,bool angular){Open();Check(fit_motion_air(h,(linear?1:0)+(angular?2:0)));}
    public void Teleport(bool clearCloth=false){Open();published=false;if(clearCloth)fit_reset(h);else fit_discontinuity(h);}
    public void Force(Vector3 localAcceleration){var a=Sim(localAcceleration);options[3]=a.x;options[4]=a.y;options[5]=a.z;}
    public void SetWind(int slot,Vector3 localVelocity,Vector3 localGradient=default,float bias=1){
        if(slot<0||slot>=4||localVelocity.sqrMagnitude>324.001f)throw new ArgumentOutOfRangeException();
        int b=7*slot;var v=Sim(localVelocity);var g=Sim(localGradient);
        wind[b]=v.x;wind[b+1]=v.y;wind[b+2]=v.z;wind[b+3]=g.x;wind[b+4]=g.y;wind[b+5]=g.z;wind[b+6]=bias;
    }
    public void SetCapsule(int i,Vector3 start,float r0,Vector3 end,float r1){
        if(i<0||i>=64||r0<0||r1<0)throw new ArgumentOutOfRangeException();
        int b=8*i;var s=Sim(start);var e=Sim(end);
        shapes[b]=s.x;shapes[b+1]=s.y;shapes[b+2]=s.z;shapes[b+3]=r0;
        shapes[b+4]=e.x;shapes[b+5]=e.y;shapes[b+6]=e.z;shapes[b+7]=r1;
    }
    [DllImport(Dll, CallingConvention=CC)] static extern int fit_nodes(IntPtr h,int layer);
    [DllImport(Dll, CallingConvention=CC)] static extern IntPtr fit_motion(IntPtr h,int layer);
    [DllImport(Dll, CallingConvention=CC, EntryPoint="fit_pose")]
    static extern int fit_pose_planes(IntPtr h,int layer,Vector3[] xyz,int n,Vector4[] planes);
    Vector4[] simPlanes;
    float[] motionScratch;
    public int ControlCount(int layer){
        Open();int n=fit_nodes(h,layer);if(n<=0)throw new ArgumentOutOfRangeException(nameof(layer));
        return n;
    }
    [DllImport(Dll,CallingConvention=CC)] static extern int fit_control_map(IntPtr h,int part,int n,
        [Out] int[] driver,[Out] Vector3[] rest,[Out] Vector3[] bind);
    // Query once per asset. Driver IDs point into the dense local pose, not a
    // renderer with independently reordered vertices.
    public void ControlMap(int layer,int[] driver,Vector3[] rest,Vector3[] bindAtDriver){
        int n=ControlCount(layer);
        if(driver==null||rest==null||bindAtDriver==null||driver.Length!=n||
            rest.Length!=n||bindAtDriver.Length!=n||ReferenceEquals(rest,bindAtDriver))
            throw new ArgumentException("Need separate control-sized buffers");
        Check(fit_control_map(h,layer,n,driver,rest,bindAtDriver));
        for(int i=0;i<n;i++){
            rest[i]=Sim(rest[i]);
            bindAtDriver[i]=Sim(bindAtDriver[i]);
        }
    }
    // Read before Pose. This is the last solved display displacement, not
    // positions. For different control and display grids sample it at driver IDs.
    public void Displacement(int layer,Vector3[] result){
        Open();if(result==null||result.Length!=poses[layer].Length)throw new ArgumentException("Expected a pose-sized output");
        int size=3*result.Length;
        if(motionScratch==null||motionScratch.Length<size)motionScratch=new float[size];
        var src=fit_motion(h,layer);
        if(src==IntPtr.Zero)throw new InvalidOperationException("Cannot read displacement");
        Marshal.Copy(src,motionScratch,0,size);
        for(int i=0;i<result.Length;i++)result[i]=new Vector3(motionScratch[i*3],motionScratch[i*3+2],motionScratch[i*3+1]);
    }
    // For ordinary garment mode only. One plane per control, one pose per
    // display vertex. In Unity coordinates planes are (nx,ny,nz,gapMetres).
    public void Pose(int layer,Vector3[] localSkin,Vector4[] contacts){
        int n=ControlCount(layer);
        if(contacts==null||contacts.Length!=n||localSkin==null||localSkin.Length!=poses[layer].Length)
            throw new ArgumentException("Control plane / pose length mismatch");
        var a=poses[layer];
        if(simPlanes==null||simPlanes.Length<n)simPlanes=new Vector4[n];
        for(int i=0;i<a.Length;i++)a[i]=Sim(localSkin[i]);
        for(int i=0;i<n;i++){
            Vector4 p=contacts[i];simPlanes[i]=new Vector4(p.x,p.z,p.y,p.w);
        }
        Check(fit_pose_planes(h,layer,a,a.Length,simPlanes));
    }
    public void Pose(int layer, Vector3[] localSkin){
        Open();var a=poses[layer];if(a.Length!=localSkin.Length)throw new ArgumentException("Pose vertex order/count must match bind surface");
        for(int i=0;i<a.Length;i++)a[i]=Sim(localSkin[i]);
        Check(fit_pose(h,layer,a,a.Length,IntPtr.Zero));
    }
    void Read(int part,int field,Vector3[] output){
        var a=scratch[part];Marshal.Copy(fit_draw_read(d,part,field),a,0,a.Length);
        for(int j=0;j<output.Length;j++)output[j]=new Vector3(a[3*j],a[3*j+1],a[3*j+2])*(field==8?-1f:1f);
    }
    // Local Unity axes, m/s and rad/s. Call once per 1/60 s after each pose update.
    public void Step60(Vector3 rootVelocity=default,Vector3 angularVelocity=default,Vector3 pivot=default,int capsuleCount=0,bool publish=true){
        Open();if(capsuleCount<0||capsuleCount>64)throw new ArgumentOutOfRangeException();
        var v=Sim(rootVelocity);var w=-Sim(angularVelocity);var p=Sim(pivot);
        Check(fit_set_root_velocity(h,v.x,v.y,v.z));Check(fit_set_frame_spin(h,w.x,w.y,w.z,p.x,p.y,p.z));
        published=false;
        Check(fit_step_winds(h,options,shapes,capsuleCount,wind,4));
        ++SimulationStep;
        if(!publish)return;
        Check(fit_draw_update(d,h));
        for(int i=0;i<Meshes.Length;i++){
            Read(i,7,points[i]);Read(i,8,normals[i]);
            Meshes[i].vertices=points[i];Meshes[i].normals=normals[i];Meshes[i].RecalculateBounds();
        }
        published=true;
    }
    // Per instance, incremented only by successful fixed steps. Not a global clock.
    public long SimulationStep {get; private set;}
    bool published;
    internal Vector3[] PublishedPoints(int i) {
        Open();if(!published)throw new InvalidOperationException("Publish the current step before contact");
        return points[i];
    }
    public void Dispose(){
        if(d!=IntPtr.Zero){fit_draw_close(d);d=IntPtr.Zero;}
        if(h!=IntPtr.Zero){fit_close(h);h=IntPtr.Zero;}
        if(Meshes!=null)for(int i=0;i<Meshes.Length;i++){
            var m=Meshes[i];if(m==null)continue;
            if(Application.isPlaying)UnityEngine.Object.Destroy(m);else UnityEngine.Object.DestroyImmediate(m);
            Meshes[i]=null;
        }
    }
}
}
