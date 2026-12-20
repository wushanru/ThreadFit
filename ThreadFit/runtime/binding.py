import os,ctypes as ct
import numpy as np
from pathlib import Path
root=Path(__file__).resolve().parent
I=ct.c_int;P=ct.c_void_p
def library(name):
    lib=ct.CDLL(str(root/'src'/(name+'.dll')))
    for k,r,p in [('fit_open',P,[P,I,I,I,I]),('fit_nodes',I,[P,I]),('fit_parts',I,[P]),('fit_count',I,[P,I]),
        ('fit_step',I,[P,P,P,I]),('fit_pose',I,[P,I,P,I,P]),('fit_xyz',P,[P,I]),('fit_motion',P,[P,I]),
        ('fit_stats',P,[P,I]),('fit_reset',None,[P]),('fit_close',None,[P])]:
        q=getattr(lib,k);q.argtypes=p;q.restype=r
    if hasattr(lib,'fit_capsule_limits'):
        f=lib.fit_capsule_limits;f.argtypes=[P,I,I,ct.c_float,ct.c_float];f.restype=I
    if hasattr(lib,'fit_step_winds'):
        f=lib.fit_step_winds;f.argtypes=[P,P,P,I,P,I];f.restype=I
    if hasattr(lib,'fit_sample_wind'):
        lib.fit_sample_wind.argtypes=[P,I,ct.c_float,ct.c_float,ct.c_uint32,P]
        lib.fit_sample_wind.restype=I
        lib.fit_set_incidence.argtypes=[P,ct.c_float]
        lib.fit_set_incidence.restype=I
    return lib
def ptr(x):return x.ctypes.data if x is not None else None
def array(a,n):
    return np.ctypeslib.as_array((ct.c_float*n).from_address(a))
class Actor:
    def __init__(self,profile='Curtain',sub=4,it=0,name='ThreadFit',hz=60,profile_file=None):
        self.api=lib=library(name)
        self.hz=hz;self.substeps=sub;self.ticks=0;self.weather=None
        b=(Path(profile_file) if profile_file is not None else root/'data'/(profile+'.bytes')).read_bytes()
        self.h=h=lib.fit_open(b,len(b),sub,it,hz)
        if not h:raise ValueError('Invalid data: '+profile)
        self.n=n=lib.fit_parts(h)
        self.stats=[array(lib.fit_stats(h,i),32)for i in range(n)]
        self.count=[lib.fit_count(h,i)for i in range(n)]
        self.x=[array(lib.fit_xyz(h,i),3*m).reshape(m,3) for i,m in enumerate(self.count)]
        self.d=[array(lib.fit_motion(h,i),3*m).reshape(m,3) for i,m in enumerate(self.count)]
        self.q=np.array([0,0,0,0,0,0,1,1,1,1],'f')
    def use_wind(self,model='worn',*,natural=True,seed=None,intensity=None):
        """Choose an aerodynamic model without changing a garment's cut."""
        from threadfit_materials import wind_preset
        p=wind_preset(model)
        if seed is not None:p['seed']=int(seed)
        if intensity is not None:p['intensity']=float(intensity)
        if not natural:p['intensity']=0.
        if not 0<=p['intensity']<=.4 or not 0<=p['seed']<2**32:raise ValueError('Invalid wind variation or seed')
        if not self.h or self.api.fit_set_incidence(self.h,p['incidence']):raise ValueError('Invalid actor or incidence')
        self.q[8]=p['gain'];self.weather=p
        return self
    def sample_wind(self,mean,seconds=None):
        """Sample 1 to 4 wind sources. Each contains vx,vy,vz,gx,gy,gz,bias."""
        if not self.h or self.weather is None:raise ValueError('Select a model with use_wind first')
        a=np.ascontiguousarray(mean,'f').reshape(-1,7);out=np.empty_like(a)
        t=self.ticks/self.hz if seconds is None else float(seconds)
        if not np.isfinite(t) or t<0 or not 1<=len(a)<=4:raise ValueError('Invalid wind clock or source count')
        if self.api.fit_sample_wind(ptr(a),len(a),t%86400,self.weather['intensity'],self.weather['seed'],ptr(out)):
            raise ValueError('Invalid wind inputs')
        return out
    def step_weather(self,mean,colliders=None,*,seconds=None):
        """Use one deterministic sample for this time step, then solve contact."""
        return self.step(sources=self.sample_wind(mean,seconds),colliders=colliders)
    def controls(self,i):
        if not self.h:raise ValueError("Closed cloth instance")
        n=self.api.fit_nodes(self.h,i)
        if n<1:raise ValueError('Invalid layer')
        dst=np.empty((n,3),'f')
        f=self.api.fit_control_xyz;f.argtypes=[P,I,P,I];f.restype=I
        if f(self.h,i,ptr(dst),n):raise RuntimeError('Cannot get control points')
        return dst
    def step(self,wind=None,colliders=None,*,sources=None):
        if not self.h:raise ValueError('Closed cloth instance')
        if not isinstance(self.q,np.ndarray) or self.q.dtype!=np.dtype('f') or self.q.shape!=(10,) or not self.q.flags.c_contiguous:
            raise ValueError('Force input must be 10 contiguous float32 values')
        if wind is not None:self.q[:3]=wind
        if colliders is not None:
            colliders=np.ascontiguousarray(colliders,'f').reshape(-1,8)
        count=0 if colliders is None else len(colliders)
        if sources is None:
            k=self.api.fit_step(self.h,ptr(self.q),ptr(colliders),count)
        else:
            if wind is not None:raise ValueError('Specify sources or a single wind')
            sources=np.ascontiguousarray(sources,'f').reshape(-1,7)
            if not 1<=len(sources)<=4:raise ValueError('Expected 1 to 4 sources')
            k=self.api.fit_step_winds(self.h,ptr(self.q),ptr(colliders),count,ptr(sources),len(sources))
        if k!=0:raise ValueError('bad step '+str(k))
        self.ticks+=1
        return self.x
    def capsule_limits(self,layer,passes=16,ratio=1.03,slip=3.0):
        """Optional free-edge treatment. Pass 0 passes for the default path."""
        if not self.h:raise ValueError("Closed cloth instance")
        if not hasattr(self.api,'fit_capsule_limits'):raise RuntimeError('Rebuild the library for capsule limits')
        if self.api.fit_capsule_limits(self.h,layer,passes,ratio,slip):raise ValueError("Invalid capsule limits")
    def pose(self,i,x,walls=None):
        if not self.h:raise ValueError("Closed cloth instance")
        x=np.ascontiguousarray(x,'f').reshape(-1,3)
        if not 0<=i<self.n or len(x)!=self.count[i] or not np.isfinite(x).all():raise ValueError('Invalid layer pose or vertex count')
        if walls is not None:
            walls=np.ascontiguousarray(walls,'f').reshape(-1,4)
            if len(walls)!=self.api.fit_nodes(self.h,i):raise ValueError('Invalid control planes')
        if self.api.fit_pose(self.h,i,ptr(x),len(x),ptr(walls)):raise ValueError('bad pose')
    def fitted(self,display):
        """Enable an already fitted moving guide before the first pose or step.
        display is an MSH1 file with matching vertex order. Connectivity is copied.
        """
        if not self.h:raise ValueError('Closed cloth instance')
        lib=self.api
        for name,res,args in (
            ('fit_draw_open',P,[P,P,I,I]),('fit_draw_close',None,[P]),
            ('fit_reference_mode',I,[P,I]),('fit_reference_topology',I,[P,P]),
            ('fit_lock_cut',I,[P,I,I]),('fit_reference_size',I,[P,I]),
            ('fit_reference_body',I,[P,P,I]),
            ('fit_reference_transition',I,[P,I,P,P,I,ct.c_float,ct.c_float,ct.c_float]),
            ('fit_reference_measure',I,[P,I,P,I]),('fit_reference_budget',I,[P,I,P,I])):
            f=getattr(lib,name);f.argtypes=args;f.restype=res
        buf=Path(display).read_bytes()
        d=lib.fit_draw_open(self.h,buf,len(buf),0)
        if not d:raise ValueError('MSH1 and DRF3 do not agree')
        try:
            if lib.fit_reference_mode(self.h,1):raise RuntimeError('Enable before posing and stepping')
            if lib.fit_reference_topology(self.h,d):raise ValueError('Invalid reference topology')
            for i in range(self.n):
                if lib.fit_lock_cut(self.h,i,1):raise RuntimeError('Cannot lock neutral metrics')
            self.primary=[lib.fit_reference_size(self.h,i) for i in range(self.n)]
        finally:lib.fit_draw_close(d)
        return self

    def _require_fitted(self,i=0):
        if not self.h or not hasattr(self,'primary') or not (0<=i<self.n):
            raise ValueError('Expected an open fitted garment and a valid layer')

    def reference_body(self,points=None):
        self._require_fitted()
        xyz=None
        if points is not None:
            xyz=np.ascontiguousarray(points,'f')
            if xyz.ndim!=2 or xyz.shape[1]!=3 or not np.isfinite(xyz).all():
                raise ValueError('Expected finite (n,3) collision samples')
        if self.api.fit_reference_body(self.h,ptr(xyz),len(xyz) if xyz is not None else 0):
            raise ValueError('Invalid sample extent or count')

    def reference_measure(self,layer):
        self._require_fitted(layer)
        dst=np.empty(self.primary[layer],'f')
        if self.api.fit_reference_measure(self.h,layer,ptr(dst),len(dst)):
            raise ValueError('Measure only after supplying a live point cloud')
        return dst

    def reference_budget(self,layer,distances=None):
        self._require_fitted(layer)
        d=None if distances is None else np.ascontiguousarray(distances,'f')
        if d is not None and d.shape!=(self.primary[layer],):raise ValueError('Number of primary points differs')
        if self.api.fit_reference_budget(self.h,layer,ptr(d),0 if d is None else len(d)):
            raise ValueError('Invalid primary travel distances')

    def transition(self,layer,groups,blend,height=.25,padding=0.):
        """groups is a list of (current_points, number_in_bottom_group)."""
        self._require_fitted(layer)
        if not 1<=len(groups)<=4:raise ValueError('Expected 1..4 supports')
        arrays=[];layout=[]
        for cloud,n in groups:
            a=np.ascontiguousarray(cloud,'f')
            if a.ndim!=2 or a.shape[1]!=3 or not isinstance(n,(int,np.integer)) or not 0<n<=len(a):
                raise ValueError('Expected finite (n,3) points and a lower prefix size')
            arrays.append(a);layout.extend([len(a),n])
        xyz=np.concatenate(arrays,axis=0);bounds=np.asarray(layout,'i')
        if self.api.fit_reference_transition(self.h,layer,ptr(xyz),ptr(bounds),len(groups),blend,height,padding):
            raise ValueError('Check band topology, support samples, blend and clearance')

    def link_workers(self,plan):
        """Optional private worker team. For sharing across instances use the native API."""
        self._require_fitted()
        lib=self.api
        for key,res,args in (('fit_pool_open',P,[I,P]),('fit_pool_close',None,[P]),
                             ('fit_pool_link',I,[P,P,P,I]),('fit_pool_status',I,[P])):
            f=getattr(lib,key);f.restype=res;f.argtypes=args
        spec=np.asarray(plan)
        if spec.shape!=(self.n,4) or spec.dtype.kind not in 'iu' or spec.min()<0 or spec.max()>16:
            raise ValueError('Expected (start,total,control,columns) integers per layer')
        a=np.ascontiguousarray(spec,'i');pool=lib.fit_pool_open(int(a[:,1].sum()),None)
        if not pool:raise ValueError('Cannot create pool (max 16 lanes)')
        try:
            if lib.fit_pool_link(self.h,pool,ptr(a),self.n):raise ValueError('Invalid lane coverage or already prepared')
        finally:lib.fit_pool_close(pool)

    def worker_status(self):
        self._require_fitted()
        f=self.api.fit_pool_status;f.argtypes=[P];f.restype=I
        return f(self.h)

    def reset(self):
        if not self.h:raise ValueError("Closed cloth instance")
        self.api.fit_reset(self.h);self.ticks=0
    def close(self):
        if self.h:
            self.api.fit_close(self.h);self.h=None
            self.stats=[];self.x=[];self.d=[]
    def __enter__(self):return self
    def __exit__(self,*_):self.close()
