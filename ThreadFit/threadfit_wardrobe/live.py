"""Game-facing usage of the native ThreadFit API. One actor per loaded outfit.
The only serialized data required are fitted garment assets. No animation samples
or garment-specific frame schedule are consumed by this module.
"""
import ctypes as ct
from pathlib import Path
import numpy as np
from runtime.binding import Actor
P=ct.c_void_p
I=ct.c_int
F=ct.c_float
def vector(v):
    a=np.asarray(v,dtype='f')
    if a.shape!=(3,)or not np.isfinite(a).all():raise ValueError("Expected a finite XYZ vector")
    return a
def basis(b):
    if b is None:return None
    a=np.asarray(b,dtype='f')
    if a.shape!=(3,3) or not np.allclose(a.T@a,np.eye(3),atol=.0002)or np.linalg.det(a)<0.999:
        raise ValueError('Expected a proper rotation; columns are actor axes in the world')
    return a
def local_vector(world,orientation=None):
    b=basis(orientation)
    return vector(world) if b is None else vector(world)@b
def spin_from_basis(prev,now,rate):
    """Angular velocity from current and previous local-to-world bases."""
    if prev is None or now is None:return np.zeros(3,'f')
    d=prev.T@now
    a=.5*np.array([d[2,1]-d[1,2],d[0,2]-d[2,0],d[1,0]-d[0,1]],'f')
    sn=float(np.linalg.norm(a));cs=float((np.trace(d)-1.)*.5)
    theta=np.arctan2(sn,cs)
    if theta*rate>32.:raise ValueError('Rotation jump: call discontinuity before teleport')
    return a*(rate if sn<1.e-7 else float(rate*theta/sn))
def world_sources(sources,orientation=None):
    """Rotate stream velocities. Spatial weights (local gradient and bias) stay on the outfit."""
    b=basis(orientation)
    x=np.array(sources,dtype='f',copy=True,order='C')
    if x.ndim!=2 or x.shape[1]!=7 or not 1<=len(x)<=4 or not np.isfinite(x).all():raise ValueError('Provide 1..4 rows [vx,vy,vz,gx,gy,gz,bias]')
    if b is not None:x[:,:3]=x[:,:3]@b
    return x
def bind(lib):
    for name,ret,args in [('fit_set_root_velocity',I,(P,F,F,F)),('fit_lock_cut',I,(P,I,I)),('fit_surface_passes',I,(P,I,I)),
      ('fit_draw_open',P,(P,P,I,I)),('fit_draw_close',None,(P,)),('fit_draw_count',I,(P,)),
      ('fit_draw_update',I,(P,P)),('fit_draw_read',ct.c_ssize_t,(P,I,I))]:
        f=getattr(lib,name);f.restype=ret;f.argtypes=args
class Outfit:
    def __init__(self,profile,mesh=None,*,cut=True,substeps=4,rate=60,unity=False,weather=None,passes=0,baseline=False,accelerated=False):
        self.draw=None;self._basis=None;self._spinning=False
        if baseline:raise ValueError('Historical benchmark libraries are not distributed. Use accelerated=False for full precision baseline.')
        self.actor=a=Actor(profile_file=profile,sub=substeps,hz=rate,name='Accelerated' if accelerated else 'ThreadFit')
        try:
            bind(a.api)
            if hasattr(a.api,'fit_inertia'):
                a.api.fit_inertia.argtypes=[P,F,F];a.api.fit_inertia.restype=I
                a.api.fit_discontinuity.argtypes=[P];a.api.fit_discontinuity.restype=None
                a.api.fit_set_frame_spin.argtypes=[P]+[F]*6;a.api.fit_set_frame_spin.restype=I
            lock=set(range(a.n))if cut is True else set() if cut is False else set(cut)
            if lock-set(range(a.n)):raise ValueError('Unknown cut layer')
            for k in lock:
                if a.api.fit_lock_cut(a.h,k,1):raise RuntimeError('Invalid neutral metric')
            if passes:
                for i in range(a.n):
                    if a.api.fit_surface_passes(a.h,i,int(passes))!=0:raise ValueError('Cook surface guards for each part before setting adaptive passes')
            if weather:a.use_wind(weather,natural=False)
            if mesh:self.attach(mesh,unity)
        except BaseException:
            self.close()
            raise
    def attach(self,mesh,unity=False):
        if not self.actor.h:raise ValueError('Closed outfit')
        if self.draw:raise ValueError('Draw data already loaded')
        a=self.actor;b=Path(mesh).read_bytes()
        self.draw=a.api.fit_draw_open(a.h,b,len(b),int(unity))
        if not self.draw:raise ValueError('Mesh does not match this profile')
    def visible_layers(self,indices=None):
        """Choose layer indices to publish next update. Hidden layers keep simulating."""
        if not self.draw or not hasattr(self.actor.api,'fit_draw_layers'):
            raise ValueError('A current native draw adapter is required')
        layers=set(range(self.actor.n) if indices is None else indices)
        if layers-set(range(self.actor.n)):raise ValueError('Invalid layer')
        f=self.actor.api.fit_draw_layers
        f.argtypes=[P,ct.c_uint32];f.restype=I
        if f(self.draw,sum(1<<int(i) for i in layers)):raise RuntimeError('Draw selection failed')
    def update(self):
        a=self.actor
        if not a.h:raise ValueError('Closed outfit')
        if self.draw and a.api.fit_draw_update(self.draw,a.h):raise RuntimeError('Draw update failed')
    def reference_mode(self,enabled=True):
        """Optional locally solved pose overlay, before the first pose after reset."""
        a=self.actor
        f=a.api.fit_reference_mode
        f.argtypes=[P,I];f.restype=I
        if not a.h or f(a.h,int(enabled)):raise ValueError('Select mode before first pose and step')
        if enabled and self.draw and hasattr(a.api,'fit_reference_topology'):
            link=a.api.fit_reference_topology
            link.argtypes=[P,P];link.restype=I
            if link(a.h,self.draw):raise ValueError('Invalid reference topology')
    def reference_body(self,points):
        """Optional sampled body and footwear for an already fitted guide."""
        cloud=np.empty((0,3),'f') if points is None else np.ascontiguousarray(points,dtype='f')
        if cloud.ndim!=2 or cloud.shape[1]!=3:raise ValueError('expected N x 3 local points')
        a=self.actor
        f=a.api.fit_reference_body
        f.argtypes=[P,P,I];f.restype=I
        if not a.h or f(a.h,cloud.ctypes.data,len(cloud)):raise ValueError('Invalid reference cloud or mode')
    def guard(self,layer,points):
        cloud=np.empty((0,3),'f') if points is None else np.ascontiguousarray(points,dtype='f')
        if cloud.ndim!=2 or cloud.shape[1]!=3:raise ValueError('expected N x 3 local points')
        a=self.actor
        f=a.api.fit_reference_guard
        f.argtypes=[P,I,P,I];f.restype=I
        if not a.h or f(a.h,int(layer),cloud.ctypes.data,len(cloud)):raise ValueError('Invalid guard')
    def motion_air(self,translation=True,rotation=True):
        """Default True for both normal and reference mode. Only turn off
        components already simulated in your guide or for controlled tests.
        """
        a=self.actor
        if not a.h or not hasattr(a.api,'fit_motion_air'):raise RuntimeError('Motion air API unavailable')
        f=a.api.fit_motion_air;f.argtypes=[P,I];f.restype=I
        if f(a.h,int(bool(translation))+2*int(bool(rotation))):raise ValueError('Invalid motion air flags')
    def step_at(self,previous_position,position,**kwargs):
        """World pivot positions in metres one physics tick apart. Never
        difference across a teleport. Call discontinuity and rebase."""
        before=np.asarray(previous_position,dtype='d')
        after=np.asarray(position,dtype='d')
        if before.shape!=(3,) or after.shape!=(3,) or 'root' in kwargs:
            raise ValueError('Provide two XYZ positions instead of root velocity')
        return self.step(root=(after-before)*self.actor.hz,**kwargs)
    def inertia(self,translation=1.,rotation=1.):
        """Independent gains [0..1]. Use zero for pre-solved channels."""
        a=self.actor
        if not a.h or not hasattr(a.api,'fit_inertia'):raise RuntimeError('Inertia API unavailable')
        if a.api.fit_inertia(a.h,float(translation),float(rotation)):raise ValueError('Expected inertia gains in [0,1]')
    def discontinuity(self):
        a=self.actor
        if not a.h:raise ValueError('closed outfit')
        a.api.fit_discontinuity(a.h)
        self._basis=None;self._spinning=False
    def frame_spin(self,angular=None,pivot=(0,0,0)):
        if angular is None and not self._spinning:return
        w=(0.,0.,0.)if angular is None else vector(angular)
        a=self.actor
        if not a.h or a.api.fit_set_frame_spin(a.h,*w,*vector(pivot)):raise ValueError('Invalid angular velocity or pivot')
        self._spinning=angular is not None
    def step(self,air=(0,0,0),root=(0,0,0),*,rotation=None,streams=None,capsules=None,
             poses=None,planes=None,draw=True,angular=None,pivot=(0,0,0)):
        """Supply unbaked skinning in actor space. Pass each layer as index -> (n,3).
        Single air or spatial streams in world axes. Input root is translational
        velocity of pivot, not a displacement. Rotation maps local to world.
        Optional angular (local rad/s) overrides rotation differencing. Pivot is local. Pass ambient air once. Use motion_air() for pre-solved components.
        """
        a=self.actor
        if not a.h:raise ValueError('Closed outfit')
        rot=basis(rotation)
        v=vector(root);w=vector(air)
        if rot is not None:v=v@rot;w=w@rot
        if streams is not None and np.any(w):raise ValueError('Use air or streams, never both')
        fields=world_sources(streams,rot) if streams is not None else None
        if fields is not None and np.max(np.sum(fields[:,:3]**2,axis=1))>324.01:
            raise ValueError('A stream exceeds 18 m/s')
        if np.dot(w,w)>324.01:raise ValueError('Wind exceeds 18 m/s')
        if planes and (not poses or set(planes)-set(poses)):raise ValueError('Plane update without pose')
        if capsules is not None:
            capsules=np.ascontiguousarray(capsules,'f').reshape(-1,8)
            if len(capsules)>64 or not np.isfinite(capsules).all()or np.any(capsules[:,[3,7]]<0):raise ValueError('Bad collision capsules')
        if angular is None and rot is not None and hasattr(a.api,'fit_inertia'):
            angular=spin_from_basis(self._basis,rot,a.hz)
        self.frame_spin(angular,pivot)
        if a.api.fit_set_root_velocity(a.h,*v):raise ValueError('Root exceeds 18 m/s')
        if poses:
            for i,x in poses.items():a.pose(i,x,None if not planes else planes.get(i))
        if fields is not None:a.step(sources=fields,colliders=capsules)
        else:a.step(w,colliders=capsules)
        self._basis=None if rot is None else rot.copy()
        if draw:self.update()
        return a.x
    def reset(self):
        self.actor.reset()
        self._basis=None;self._spinning=False
    def close(self):
        if self.draw:
            self.actor.api.fit_draw_close(self.draw)
            self.draw=None
        self.actor.close()
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
class Wardrobe:
    """Load outside the frame loop. Simulate only the selected garment.
    Calls must run on a single owner thread. Keep the old renderer visible
    until swap returns. Inactive outfits hold memory but consume no solver ticks.
    """
    def __init__(self):
        self.pool={};self.active=None;self.pending={}
    def preload(self,name,profile,mesh=None,**kwargs):
        if name in self.pool:raise ValueError('Outfit key already used')
        obj=Outfit(profile,mesh,**kwargs);self.pool[name]=obj
        return obj
    def stage(self,name,revision,*,ticks=1,**state):
        """Prepare an inactive outfit without touching the old one.
        Revision is the caller's ID for the complete pose, contacts and wind.
        A stale first frame cannot be presented for another state.
        """
        if not isinstance(revision,(str,int)):raise ValueError('Need a state revision')
        if name==self.active:raise ValueError('Cannot stage the active outfit')
        if not isinstance(ticks,int)or ticks<1:raise ValueError('At least one start step')
        self.pending.pop(name,None)
        obj=self.pool[name]
        obj.reset()
        for it in range(ticks):obj.step(**state,draw=(it+1==ticks))
        self.pending[name]=revision
        return obj
    def present(self,name,revision):
        """Publish already computed CPU buffers. No simulation or rendering performed here."""
        if name not in self.pending or self.pending[name]!=revision:raise ValueError('First frame is absent or out of date')
        obj=self.pool[name]
        del self.pending[name]
        self.active=name
        return obj
    def swap(self,name,*,ticks=1,**state):
        self.pending.pop(name,None)
        if not isinstance(ticks,int)or ticks<1:raise ValueError('At least one start step')
        obj=self.pool[name]
        obj.reset()
        for it in range(ticks):obj.step(**state,draw=(it+1==ticks))
        self.active=name
        return obj
    def step(self,**state):
        if self.active is None:raise RuntimeError('Select an outfit first')
        return self.pool[self.active].step(**state)
    def drop(self,name):
        self.pending.pop(name,None)
        self.pool.pop(name).close()
        if self.active==name:self.active=None
    def close(self):
        for k in list(self.pool):self.drop(k)
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
