"""One way, ordered contact across independent sources. One frame, one owner.
All panels share a metre coordinate system. Directional contact is local to
each declared search band. Use an independent intersection test on all meshes.
"""
import ctypes as c
from pathlib import Path
from operator import index
import numpy as np
from .surfaces import P,I,F,faces,xyz

class Summary(c.Structure):
    _fields_=[(k,I) for k in 'moved degenerate count unresolved'.split()]+[
        ('maxPush',F),('remaining',F)]
class Contact(c.Structure):
    _fields_=[(k,I) for k in 'inner outer before after blocked limited edge passes'.split()]+[
        ('demand',F),('remaining',F)]

def integer(x):
    i=index(x)
    if i<0 or i>0x7fffffff:raise ValueError('Index must be in 0..2147483647')
    return i

def addr(x):return None if x is None else x.ctypes.data
def record(x):return {k:getattr(x,k) for k,_ in x._fields_}

class Layers:
    def __init__(self,count,name='ThreadFit'):
        self.h=None
        n=integer(count)
        if not 2<=n<=128:raise ValueError('Declare 2 to 128 ordered panels')
        lib=self.lib=c.CDLL(str(Path(__file__).parent/'src'/(str(name)+'.dll')))
        for method,ret,args in (
            ('open',P,[I]),('close',None,[P]),
            ('panel',I,[P,I,I,P,I,F,P,P]),('contact',I,[P,I,I,F,F]),
            ('begin',I,[P,I,I,I,F]),('reset',I,[P]),('put',I,[P,I,I,P,I,P]),
            ('planes',I,[P,I,I,P,I,P,P,F,F,P]),
            ('solve',I,[P,c.POINTER(Summary)]),('read',I,[P,I,P,I]),
            ('report',I,[P,c.POINTER(Contact),I])):
            f=getattr(lib,'fit_layers_'+method);f.argtypes=args;f.restype=ret
        self.h=lib.fit_layers_open(n)
        if not self.h:raise RuntimeError('Cannot allocate layer group')
        self.counts=[0]*n
        self.links=[]
        self.stats=None
    def _call(self,key,*args):
        if not self.h:raise ValueError('Group is closed')
        v=getattr(self.lib,'fit_layers_'+key)(self.h,*args)
        if v:
            reason={-1:'index, shape or order',-2:'parameter range',-3:'invalid geometry, direction, mobility or weld',
                    -4:'allocation failed',-5:'incomplete, duplicate or out-of-order contact operation'}
            raise ValueError('fit_layers_'+key+': '+reason.get(v,str(v)))
    def _id(self,i):
        i=integer(i)
        if i>=len(self.counts):raise ValueError('Bad layer number')
        return i
    def panel(self,i,n,triangles,*,max_push=.025,movable=None,weld=None):
        i=self._id(i);n=integer(n)
        if not 1<=n<=2000000:raise ValueError('Invalid vertex count')
        t=faces(triangles,n)
        if t.size>12000000:raise ValueError('Too many faces')
        m=w=None
        if movable is not None:
            m=np.ascontiguousarray(movable,np.float32)
            if m.shape!=(n,):raise ValueError('One mobility per vertex')
        if weld is not None:
            w=np.asarray(weld)
            if w.shape!=(n,) or w.dtype.kind not in 'iu' or w.min()<0 or w.max()>=n:
                raise ValueError('Invalid weld representatives')
            w=np.ascontiguousarray(w,np.int32)
        self._call('panel',i,n,addr(t),t.size,max_push,addr(m),addr(w))
        self.counts[i]=n
    def contact(self,inner,outer,*,gap=.003,search=.03):
        a,b=self._id(inner),self._id(outer)
        self._call('contact',a,b,gap,search)
        self.links.append((a,b))
        self.stats=(Contact*len(self.links))()
    def begin(self,tick,*,passes=3,smooth=6,slope=.14):
        self._call('begin',integer(tick),integer(passes),integer(smooth),slope)
    def reset(self):self._call('reset')
    def put(self,i,tick,positions,escape=None):
        i=self._id(i);n=self.counts[i]
        p=xyz(positions,n);d=None
        if escape is not None:
            d=np.asarray(escape)
            if d.shape==(3,):d=np.broadcast_to(d,(n,3))
            d=xyz(d,n)
        self._call('put',i,integer(tick),addr(p),n,addr(d))
    def planes(self,i,tick,guide,escape,*,offset=None,reach=.1,padding=0.):
        """After putting all earlier panels, sample current inner supports.
        Pass the resulting array as planes to the regular pose function.
        """
        p=np.ascontiguousarray(guide,'f')
        if p.ndim!=2 or p.shape[1]!=3 or not 0<len(p)<=2000000:
            raise ValueError('Guide must be n current control positions')
        n=len(p);d=np.asarray(escape)
        if d.shape==(3,):d=np.broadcast_to(d,(n,3))
        d=xyz(d,n)
        v=None if offset is None else xyz(offset,n)
        q=np.empty((n,4),'f')
        self._call('planes',self._id(i),integer(tick),addr(p),n,addr(d),addr(v),reach,padding,addr(q))
        return q
    def solve(self):
        result=Summary()
        self._call('solve',c.byref(result))
        self._call('report',self.stats,len(self.links))
        out=record(result)
        out['pairs']={str(p.inner)+'>'+str(p.outer):record(p) for p in self.stats}
        out['ok']=not(out['unresolved'] or out['degenerate'])
        return out
    def read(self,i,out=None):
        n=self.counts[self._id(i)]
        if out is None:out=np.empty((n,3),'f')
        if not (isinstance(out,np.ndarray) and out.shape==(n,3) and out.dtype==np.dtype('f')
                and out.flags.c_contiguous and out.flags.writeable):
            raise ValueError('Expected writable contiguous float32 output (n,3)')
        self._call('read',i,addr(out),n)
        return out
    def close(self):
        if self.h:
            self.lib.fit_layers_close(self.h);self.h=None
    def __enter__(self):return self
    def __exit__(self,*_):self.close()
    def __del__(self):self.close()
