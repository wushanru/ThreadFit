"""Explicit post-fit contact between two *ordered* display or proxy meshes."""
import ctypes as c
from pathlib import Path
import numpy as np

P=c.c_void_p
I=c.c_int
F=c.c_float

class Stats(c.Structure):
    _fields_=[(k,I) for k in 'candidates point edge blocked degenerate moved limited passes'.split()]+[
        ('maxPush',F),('maxDemand',F)]

def faces(a,n):
    t=np.asarray(a)
    if t.ndim!=2 or t.shape[1]!=3 or t.dtype.kind not in 'iu' or not len(t):
        raise ValueError("Use a non-empty integer triangle array (nt,3)")
    if t.min()<0 or t.max()>=n:raise ValueError("Face out of bounds")
    return np.ascontiguousarray(t,np.int32)

def xyz(a,n):
    t=np.ascontiguousarray(a,np.float32)
    if t.shape!=(n,3):raise ValueError("Expected (%d,3) world positions or directions"%n)
    return t

class LayerPair:
    def __init__(self,inner,inner_tri,outer,outer_tri,name='ThreadFit'):
        self.h=None
        a,b=faces(inner_tri,inner),faces(outer_tri,outer)
        lib=self.lib=c.CDLL(str(Path(__file__).parent/'src'/(str(name)+'.dll')))
        lib.fit_surface_open.argtypes=[I,P,I,I,P,I];lib.fit_surface_open.restype=P
        lib.fit_surface_close.argtypes=[P];lib.fit_surface_close.restype=None
        lib.fit_surface_project.argtypes=[P,P,I,P,I,P,P,P,F,F,F,I,I,P,P]
        lib.fit_surface_project.restype=I
        self.n=int(inner);self.m=int(outer)
        self.h=lib.fit_surface_open(self.n,a.ctypes.data,a.size,self.m,b.ctypes.data,b.size)
        if not self.h:raise ValueError("Cannot create contact pair")

    def project(self,inner,outer,directions,*,gap=.003,search=.03,slope=.25,passes=2,smooth=4,
                movable=None,weld=None):
        if not self.h:raise ValueError("Closed surface pair")
        u,v,d=xyz(inner,self.n),xyz(outer,self.m),xyz(directions,self.m)
        y=np.empty_like(v);st=Stats()
        m=w=None
        if movable is not None:
            m=np.ascontiguousarray(movable,np.float32)
            if m.shape!=(self.m,):raise ValueError("One travel weight per outer vertex")
        if weld is not None:
            w=np.asarray(weld)
            if w.dtype.kind not in 'iu' or w.shape!=(self.m,) or w.min()<0 or w.max()>=self.m:
                raise ValueError("Invalid weld representatives")
            w=np.ascontiguousarray(w,np.int32)
        code=self.lib.fit_surface_project(self.h,u.ctypes.data,self.n,v.ctypes.data,self.m,d.ctypes.data,
                None if m is None else m.ctypes.data,None if w is None else w.ctypes.data,
                gap,search,slope,passes,smooth,y.ctypes.data,c.byref(st))
        if code:raise ValueError("Surface projection error %d"%code)
        return y,{k:getattr(st,k)for k,_ in st._fields_}

    def close(self):
        if self.h:
            self.lib.fit_surface_close(self.h)
            self.h=None
    def __enter__(self):return self
    def __exit__(self,*_):self.close()
    def __del__(self):self.close()
