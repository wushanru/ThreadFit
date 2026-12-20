"""Per-actor physical quality and continuous projection-based transitions.
Z up, metres. Material settings, layer topology, wind, contact data and
velocities stay on one handle. Reduced display geometry is optional.
"""
from pathlib import Path
from hashlib import sha256
import ctypes as C
import numpy as np
from .camera import CameraQueue
P,I,F=C.c_void_p,C.c_int,C.c_float
def bind(api):
    if getattr(api,'lod_bound',False):return
    for name,args,ret in [('fit_detail',[P,F],I),('fit_draw_outputs',[P,I],I),('fit_compact',[P,I],I),('fit_lod_prepare',[P,P],I),
        ('fit_lod_mesh',[P,I,I,P,I,P,I],I),('fit_lod_read',[P,I,I,I],P)]:
        f=getattr(api,name);f.argtypes=args;f.restype=ret
    api.lod_bound=True
def load_levels(profile,mesh,archive):
    # No project-specific keys. A different topology requires a fresh cook.
    from threadfit_materials.codec import read_mesh
    signature=sha256(Path(profile).read_bytes()+Path(mesh).read_bytes()).digest()
    packed={}
    with np.load(archive,allow_pickle=False)as z:
        if z['asset'].tobytes()!=signature:raise ValueError('Rebuild LOD for these assets')
        for i,g in enumerate(read_mesh(mesh)):
            ids=np.r_[np.arange(g['n'],dtype='i'),g['split'].ravel()]
            for level in (1,2):
                u=z[f'u{i}_{level}'];tri=z[f't{i}_{level}']
                if (u.dtype!=np.int32 or u.ndim!=1 or len(u)<3 or u.min()<0 or u.max()>=len(ids)
                    or tri.dtype!=np.int32 or tri.ndim!=2 or tri.shape[1]!=3 or not len(tri)
                    or tri.min()<0 or tri.max()>=len(u)):raise ValueError("Bad reduced mesh")
                packed[i,level]=dict(take=u,source=ids[u],tri=np.ascontiguousarray(tri),color=g['color'][u],uv=g['uv'][u],
                                     part=g['part'],group=g['group'])
    return packed
def attach(outfit,levels):
    a=outfit.actor
    if not outfit.draw or not a.h:raise ValueError('Open an outfit and its render mesh')
    api=a.api;bind(api)
    views={}
    for (i,level),g in levels.items():
        if g['part']<0:continue
        tri=g['tri'];u=g['source'];n=len(u)
        if tri.dtype!=np.int32 or u.dtype!=np.int32 or not tri.flags.c_contiguous or not u.flags.c_contiguous:
            raise ValueError('Expected contiguous int32 mapping and indices')
        if api.fit_lod_mesh(outfit.draw,i,level,u.ctypes.data,n,tri.ctypes.data,tri.size):raise ValueError('LOD registration failed')
        def read(norm):
            p=api.fit_lod_read(outfit.draw,i,level,norm)
            if not p:raise ValueError('Missing buffer')
            return np.ctypeslib.as_array((F*(3*n)).from_address(p)).reshape(-1,3)
        views[i,level]=(read(0),read(1))
    if api.fit_lod_prepare(a.h,outfit.draw):raise ValueError('Incomplete reduced topology')
    outfit._lod=views
    return views
def curve(x):
    a=np.clip(x,0.,1.)
    return a*a*(3.-2.*a)
class DistanceQueue(CameraQueue):
    """Set priority for the player and important actors. Use force for other
    passes. The near threshold is a hard guarantee even for camera cuts.
    """
    def __init__(self,n,near_px=340,mid_px=140,compact=True,cylinder=None):
        super().__init__(n,near_px,mid_px)
        if mid_px>.55*near_px:raise ValueError('Allow space for the two transition zones')
        self.compact=compact
        self.cylinder=cylinder
        self.last=None;self.detail=np.zeros(n)
        self.mask=np.ones(n,'i');self.mix=np.zeros(n)
    def configure(self,team,view,centres,radii,heights,*,priority=False,force=False):
        if len(team.members)!=len(self.band):raise ValueError('Wrong team size')
        vis=self.plan(view,centres,radii,heights,force,priority)
        if self.cylinder is not None:
            # Intersect the sphere test with a conservative Z-up cylinder.
            # Only provide this envelope when certified for the whole pose.
            radius,half=self.cylinder
            ext=np.stack(np.broadcast_arrays(radius,half),axis=-1)
            if not np.isfinite(ext).all() or np.min(ext)<=0:raise ValueError('Bad cylinder')
            mat=view.clip
            planes=np.vstack((mat[3]+mat[:3],mat[3]-mat[:3]))
            extent=np.stack([np.hypot(planes[:,0],planes[:,1]),np.abs(planes[:,2])],axis=1)
            dist=np.asarray(centres)@planes[:,:3].T+planes[:,3]
            hit=np.all(dist+ext@extent.T>=-1e-4,axis=1)
            vis&=hit|np.asarray(force,bool)
            self.order=self.order[vis[self.order]]
        px=self.pixels;near,mid=self.thresholds
        # Anticipate approach using the last measured angular speed. Start the
        # full control solve ahead of the high mesh. Accelerate promotion and
        # limit demotion to avoid quality oscillation at the boundary.
        velocity=0 if self.last is None else np.clip(px-self.last,0,near*.06)
        look=px+velocity*6
        goal=curve((near*.985-look)/(near*.091))+curve((mid*1.07-look)/(mid*.38))
        goal[np.broadcast_to(priority,vis.shape)]=0.
        # Keep a medium-distance physics state just outside the view.
        hidden=~vis&~np.broadcast_to(priority,vis.shape)
        goal[hidden]=np.maximum(goal[hidden],1.)
        self.detail=goal if self.last is None else np.minimum(goal,self.detail+.12)
        self.last=px
        self.mix=curve((near*.985-px)/(.088*near))+curve((mid*1.094-px)/(.216*mid))
        self.mix[np.broadcast_to(priority,vis.shape)]=0.
        self.mix[hidden]=2.
        if not self.compact:self.mix.fill(0)
        self.mask=(1<<np.floor(self.mix).astype('i'))|(1<<np.ceil(self.mix).astype('i'))
        dll=team.members[0].actor.api;bind(dll)
        if (self.compact and hasattr(dll,'fit_detail_many') and
            all(o.actor.h and o.draw and hasattr(o,'_lod')for o in team.members)):
            handles=np.array([(o.actor.h,o.draw) for o in team.members],dtype=np.uintp)
            if not getattr(dll,'batch_bound',False):
                dll.fit_detail_many.argtypes=[P,I,P,P];dll.fit_detail_many.restype=I
                dll.batch_bound=True
            sizes=np.ascontiguousarray(self.detail,dtype='d')
            masks=np.ascontiguousarray(self.mask,dtype='i')
            if dll.fit_detail_many(handles.ctypes.data,len(handles),sizes.ctypes.data,masks.ctypes.data):
                raise ValueError('Invalid batch LOD inputs')
            return vis
        for i,o in enumerate(team.members):
            if not o.actor.h:raise ValueError('Closed handle')
            if dll.fit_detail(o.actor.h,float(self.detail[i])):raise RuntimeError('detail')
            if o.draw:
                if vis[i] and self.mask[i]!=1 and not hasattr(o,'_lod'):raise ValueError('Call attach or use compact=False')
                if dll.fit_draw_outputs(o.draw,int(self.mask[i])):raise RuntimeError('draw mask')
                mode=(2 if self.mask[i]==4 else 1)if self.compact and hasattr(o,'_lod') and not(self.mask[i]&1)else 0
                if dll.fit_compact(o.actor.h,mode):raise RuntimeError('compact state')
        return vis
    def advance(self,team,view,centres,radii,heights,*,force=False,priority=False,**inputs):
        vis=self.configure(team,view,centres,radii,heights,priority=priority,force=force)
        team.step(draw=vis,order=self.order if inputs.get('submit')is not None else None,**inputs)
        return self.order
    def full(self,team):
        self.last=None
        for o in team.members:
            dll=o.actor.api;bind(dll)
            if not o.actor.h or dll.fit_detail(o.actor.h,0):raise ValueError('Invalid actor')
            if o.draw and dll.fit_draw_outputs(o.draw,1):raise ValueError('Invalid draw')
            dll.fit_compact(o.actor.h,0)
        self.detail.fill(0);self.mix.fill(0);self.mask.fill(1)
