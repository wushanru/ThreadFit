"""Portable authoring of regular panels. Public coordinate convention: metres, RH, Z up.
For irregular display surfaces use threadfit_materials.compile_panel with authored panel UV.
"""
from dataclasses import dataclass
from pathlib import Path
import json, tempfile
import numpy as np
from threadfit_materials import codec, make_panel, get
from threadfit_wardrobe.live import Outfit

@dataclass
class Panel:
    control: np.ndarray
    pin: np.ndarray
    material: str = 'cotton'
    reach: float = .35
    planes: object = None
    closed: bool = False
    parent: int = -1
    links: object = None
    clearance: float = .005
    extension: float = .047
    self_contact: bool = False
    exposure: object = 1.
    preload: float = 1.
    restore: float = 1.
    bias_guard: bool = False

def compile_outfit(directory, panels, *, stem='Fabric'):
    """Author a DRF3 profile and MSH1 display mesh once. Link rows map outer -> inner.
    A linked outer needs authored outward normal and free gap at every control in planes.
    Parent displacement is evaluated every step, so neither layer needs motion caches.
    """
    root=Path(directory)
    if not stem or Path(stem).name!=stem or stem in ('.','..') or ':' in stem:raise ValueError('Expected a local stem')
    root.mkdir(parents=True,exist_ok=True)
    dest=[root/(stem+e) for e in ('.bytes','.mesh.bytes','.json')]
    if any(x.exists() for x in dest):raise FileExistsError('Choose a new stem or output directory')
    if not 1<=len(panels)<=16:raise ValueError('Need 1..16 panels')
    layers=[]; meshes=[]; meta=[]
    for k,p in enumerate(panels):
        x=np.ascontiguousarray(p.control,'f')
        if x.ndim!=3 or x.shape[-1]!=3 or min(x.shape[:2])<3:raise ValueError('Expected H,W,3 control')
        h,w=x.shape[:2];n=h*w
        if p.links is not None and p.parent<0:raise ValueError('Support links require a parent')
        if n>200000 or np.shape(p.pin)!=(h,w) or not np.isfinite(x).all():raise ValueError('Check grid, pin, finite coordinates')
        if not (0<p.reach<=3 and 0<=p.extension<=1 and 0<=p.preload<=5 and 0<=p.restore<=5):raise ValueError('Check layer settings')
        planes=None
        if p.planes is not None:
            planes=np.asarray(p.planes,'f').reshape(n,4)
            lengths=np.linalg.norm(planes[:,:3],axis=1)
            if not np.isfinite(planes).all() or not np.all((lengths<1.e-6)|(np.abs(lengths-1)<.001)):
                raise ValueError('Use unit contact normals or zero to disable')
        z=make_panel(x,p.material,pin=p.pin,reach=p.reach,closed=p.closed,planes=planes,
                     clearance=p.clearance,air_mask=p.exposure)
        z['props'][:,11]*=p.preload
        z['props'][:,4]*=p.restore
        faces=codec.triangles(h,w,p.closed)
        edge=z['edges'].view('i')[:,:2]
        lengths=np.linalg.norm(x.reshape(n,3)[edge[:,0]]-x.reshape(n,3)[edge[:,1]],axis=1)
        axial=np.ascontiguousarray(edge[:(h-1)*w+h*(w if p.closed else w-1)])
        if p.bias_guard:
            # Include both diagonals. Testing only one triangulation would
            # favour one shear direction when the garment twists or reflects.
            q=np.arange(n,dtype='i').reshape(h,w);r=np.roll(q,-1,axis=1)
            width=w if p.closed else w-1
            forward=np.stack([q[:-1,:width],r[1:,:width]],axis=-1).reshape(-1,2)
            backward=np.stack([r[:-1,:width],q[1:,:width]],axis=-1).reshape(-1,2)
            axial=np.vstack([axial,forward,backward])
        z['stretch']=(axial,4,p.extension,.000035)
        if p.self_contact:
            s=float(np.median(lengths[:len(axial)]))
            z['self']=(s*1.33,s*.6,float(get(p.material).physics.friction),.94)
        if p.parent!=-1:
            if not 0<=p.parent<k or planes is None:raise ValueError('Supply planes and an earlier inner layer')
            m=len(layers[p.parent]['bind'])
            if p.links is None and m!=n:raise ValueError('Specify links for layers of different size')
            ids=np.arange(n) if p.links is None else np.asarray(p.links).reshape(n)
            if ids.dtype.kind not in 'iu' or ids.min()<-1 or ids.max()>=m:raise ValueError('Invalid support index')
            active=(ids>=0)&(np.linalg.norm(planes[:,:3],axis=1)>.99)
            if np.any((ids>=0)&~active):raise ValueError('Active supports need normals')
            z['parent']=p.parent
            z['supports']=codec.table(ids.astype('i'),active.astype('f'))
            z['walls']=codec.table(np.flatnonzero(active),ids[active].astype('i'),planes[active,:3],planes[active,3])
        layers.append(z)
        row,col=np.mgrid[:h,:w]
        uv=np.c_[col.ravel()/(w if p.closed else w-1),row.ravel()/(h-1)].astype('f')
        rgb=bytes.fromhex(get(p.material).surface.color[1:])
        meshes.append(dict(group=1,part=k,n=n,tri=faces,color=[*rgb,255],uv=uv))
        meta.append(dict(rows=h,cols=w,material=p.material,part=k,closed=p.closed,parent=p.parent))
    with tempfile.TemporaryDirectory(dir=root) as temp:
        a,b,c=(Path(temp)/f.name for f in dest)
        codec.write(a,layers);codec.write_mesh(b,meshes)
        c.write_text(json.dumps(meta,ensure_ascii=False,indent=2),'utf8')
        if len(codec.read(a))!=len(layers) or len(codec.read_mesh(b))!=len(meshes):raise RuntimeError('Round trip failed')
        for src,final in zip((a,b,c),dest):
            with final.open('xb') as f:f.write(src.read_bytes())
    return dest[:2]

class Cloth(Outfit):
    """One explicitly owned, mutable simulation. Returned arrays are live native views."""
    def __init__(self,profile,mesh,*,accelerated=True,weather='worn',substeps=4,rate=60):
        super().__init__(profile,mesh,accelerated=accelerated,weather=weather,substeps=substeps,rate=rate)
        self.inertia(.45,.40)
    def _rest_mode(self,name,value):
        import ctypes as c
        a=self.actor
        if not a.h:raise ValueError('Closed outfit')
        if not hasattr(a.api,name):raise RuntimeError('Rebuild ThreadFit with local sleep support')
        fn=getattr(a.api,name)
        fn.argtypes=[c.c_void_p,c.c_int]
        fn.restype=c.c_int
        result=fn(a.h,value)
        if result<0:raise ValueError('Invalid sleep operation')
        return result
    def local_sleep(self,quiet_steps=8):
        """Opt into exact, per-part sleep. 0 wakes and disables it."""
        from operator import index
        n=index(quiet_steps)
        if n and not 2<=n<=36000:raise ValueError('Expected 0 or 2..36000 quiet ticks')
        self._rest_mode('fit_local_sleep',n)
    def sleeping(self):
        """Which parts reused their result on the last step, in simulation order."""
        return tuple(bool(self._rest_mode('fit_sleeping',i))for i in range(self.actor.n))
    def control_map(self,part):
        """Copy driver indices, rest positions and display bind at the drivers.
        Use at setup. Operate in actor-local space, one ordinary panel at a time.
        """
        import ctypes as c
        from operator import index
        k=index(part)
        if not 0<=k<self.actor.n:raise ValueError('Layer out of range')
        get=self.actor.api.fit_nodes
        get.argtypes=[c.c_void_p,c.c_int];get.restype=c.c_int
        n=get(self.actor.h,k)
        if n<=0:raise ValueError('No controls')
        ids=np.empty(n,'i');x=np.empty((n,3),'f');b=np.empty_like(x)
        fn=self.actor.api.fit_control_map
        fn.argtypes=[c.c_void_p,c.c_int,c.c_int]+[c.c_void_p]*3
        fn.restype=c.c_int
        if fn(self.actor.h,k,n,ids.ctypes.data,x.ctypes.data,b.ctypes.data):
            raise ValueError('Invalid control map')
        return ids,x,b
    def surface_policy(self,part,passes=0,movable=None):
        """Regular mode. Weights on primary display vertices, excluding seam copies.
        Pass 0 and no mask to return to the asset's default extension guard.
        """
        import ctypes as c
        from operator import index
        k=index(part);s=index(passes)
        if not 0<=k<self.actor.n or not(s==0 or 2<=s<=96):
            raise ValueError('Expected part and passes 0 or 2..96')
        m=None
        if movable is not None:
            m=np.ascontiguousarray(movable,'f')
            if m.ndim!=1 or not 0<len(m)<=500000 or not s:
                raise ValueError('One movement weight per primary vertex and 2..96 sweeps')
        fn=self.actor.api.fit_surface_policy
        fn.argtypes=[c.c_void_p,c.c_int,c.c_int,c.c_void_p,c.c_int]
        fn.restype=c.c_int
        rc=fn(self.actor.h,k,s,None if m is None else m.ctypes.data,0 if m is None else len(m))
        if rc:raise ValueError('Check regular guard, weights, and primary mesh size: %d'%rc)
    def force(self,acceleration=(0,0,0)):
        a=np.asarray(acceleration,'f')
        if a.shape!=(3,) or not np.isfinite(a).all():raise ValueError('Expected local acceleration XYZ')
        self.actor.q[3:6]=a

def save_obj(path, vertices, triangles):
    with Path(path).open('x',encoding='utf8') as out:
        np.savetxt(out,vertices,fmt='v %.7f %.7f %.7f')
        np.savetxt(out,triangles+1,fmt='f %d %d %d')
