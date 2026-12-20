"""Synchronous actor-space physics on distinct Outfit handles. SI, Z-up.
Create once. All Outfits must be open, owned by the calling thread, and
remain alive during step(). No per-frame DLL loading or thread creation.
"""
import ctypes as ct
from pathlib import Path
import numpy as np
P,I=ct.c_void_p,ct.c_int
_Publish=ct.CFUNCTYPE(I,P,I)
_JOB=np.dtype([('actor',np.uintp),('draw',np.uintp),('capsules',np.uintp),('winds',np.uintp),
               ('params','f',10),('root','f',3),('nc','i'),('nw','i'),('weight','f'),('result','i')],align=True)

class Crowd:
    def __init__(self,outfits,lanes=4,*,priority_pool=False):
        self._team=None
        self.members=tuple(outfits)
        n=len(self.members)
        if not 1<=n<=8192 or not isinstance(lanes,int) or not 1<=lanes<=64:
            raise ValueError("Expected 1..8192 outfits and 1..64 lanes")
        self._actors=a=tuple(x.actor for x in self.members)
        if any(not o.h for o in a) or len(set(o.h for o in a))!=n:
            raise ValueError('Use different live handles')
        dll=a[0].api
        if any(o.api._handle!=dll._handle for o in a):raise ValueError('One solver version per team')
        d=ct.CDLL(str(Path(__file__).resolve().parents[1]/'runtime/src'/('Priority.dll' if priority_pool else 'Crowd.dll')))
        self._dll=d
        d.fit_team_open.argtypes=[I,I,P];d.fit_team_open.restype=P
        d.fit_team_close.argtypes=[P];d.fit_team_close.restype=None
        d.fit_team_step.argtypes=[P,P,I];d.fit_team_step.restype=I
        d.fit_team_stream.argtypes=[P,P,I,P,I,_Publish,P];d.fit_team_stream.restype=I
        d.fit_team_ready.argtypes=[P,P,I,P,I,_Publish,P];d.fit_team_ready.restype=I
        if _JOB.itemsize!=d.fit_team_sizeof_job():raise RuntimeError('Crowd ABI mismatch')
        ops=(P*3)(*[ct.cast(f,P)for f in (dll.fit_set_root_velocity,dll.fit_step_winds,dll.fit_draw_update)])
        self._jobs=j=np.zeros(n,dtype=_JOB)
        for i,o in enumerate(a):
            j['actor'][i]=o.h
            j['weight'][i]=sum(o.count)
            j['params'][i]=o.q
        self.lanes=min(n,lanes)
        self._team=d.fit_team_open(self.lanes,n,ops)
        if not self._team:raise RuntimeError("Failed to open thread pool")
    def step(self,air=(0,0,0),root=(0,0,0),*,capsules=None,streams=None,draw=True,poses=None,planes=None,submit=None,order=None,unordered=False,angular=None,pivot=(0,0,0)):
        """air and root broadcast from XYZ or N x 3. capsules are N x C x 8
        or shared C x 8. A list of N arrays (or None per actor) supports
        different counts. streams uses the same convention, width 7.
        poses and optional planes: {actor_index:{layer_index:array}}.
        draw=False or N boolean flags skip just invisible draw buffers.
        submit(index) runs on the caller as soon as the next visible mesh
        is ready. Do not close, mutate or re-enter while the team is busy.
        """
        if not self._team:raise ValueError('Closed team')
        if getattr(self,'_busy',False):raise RuntimeError('Busy team')
        j=self._jobs;n=len(j)
        if any(not a.h or a.h!=h for a,h in zip(self._actors,j['actor'])):raise ValueError("Closed outfit")
        visible=np.broadcast_to(np.asarray(draw,dtype=bool),(n,))
        if submit is not None:
            seq=np.flatnonzero(visible)
            ids=np.asarray(seq if order is None else order)
            if not callable(submit) or ids.ndim!=1 or (ids.size and ids.dtype.kind not in 'iu') or not np.array_equal(np.sort(ids),seq):
                raise ValueError('Expected visible indices once each')
            ids=np.ascontiguousarray(ids,dtype='i')
        elif order is not None:raise ValueError('order requires submit')
        j['draw']=[(o.draw or 0) if on else 0 for o,on in zip(self.members,visible)]
        for ix,actor in enumerate(self._actors):j['params'][ix,3:]=actor.q[3:]
        j['params'][:,:3]=air
        j['root']=root
        for v in (j['params'][:,:3],j['root']):
            if not np.isfinite(v).all() or (v*v).sum(1).max()>324.01:raise ValueError('Invalid velocity')
        refs=[]
        def rows(src,width,key,count,limit):
            j[key]=0;j[count]=0
            if src is None:return
            def validate(data):
                if data.shape[-1]!=width or data.shape[-2]>limit or not np.isfinite(data).all():
                    raise ValueError('Invalid '+key)
                if width==8 and (np.any(data[...,3]<0) or np.any(data[...,7]<0)):
                    raise ValueError('Negative radius')
                if width==7 and np.any(np.sum(data[...,:3]**2,axis=-1)>324.01):
                    raise ValueError('Invalid source velocity')
                refs.append(data)
            if isinstance(src,(list,tuple)) and len(src)==n and all(x is None or np.ndim(x)==2 for x in src):
                for i,x in enumerate(src):
                    if x is None:continue
                    t=np.ascontiguousarray(x,dtype='f')
                    validate(t)
                    j[key][i]=t.ctypes.data;j[count][i]=len(t)
            else:
                t=np.ascontiguousarray(src,dtype='f')
                if t.ndim not in (2,3) or (t.ndim==3 and len(t)!=n):raise ValueError('Bad array shape')
                validate(t)
                j[key]=t.ctypes.data
                if t.ndim==3:j[key]+=np.arange(n,dtype=np.uintp)*t.strides[0]
                j[count]=t.shape[-2]
        rows(capsules,8,'capsules','nc',64)
        rows(streams,7,'winds','nw',4)
        if streams is not None and np.any(j['params'][j['nw']>0,:3]):raise ValueError('Supply streams or wind per actor')
        if planes and set(planes)-set(poses or {}):raise ValueError('Planes require a pose')
        for i,layers in (poses or {}).items():
            if not 0<=i<n:raise ValueError("Invalid actor")
            walls=(planes or {}).get(i,{})
            if set(walls)-set(layers):raise ValueError('Planes require a layer pose')
            for k,x in layers.items():self._actors[i].pose(k,x,walls.get(k))
        # Crowd inputs are local. Callers can use spin_from_basis per root.
        if angular is not None:
            turns=np.broadcast_to(np.asarray(angular,'f'),(n,3))
            pivots=np.broadcast_to(np.asarray(pivot,'f'),(n,3))
            if not np.isfinite(turns).all() or np.any((turns*turns).sum(1)>1024.) or not np.isfinite(pivots).all() or np.any((pivots*pivots).sum(1)>1e6):
                raise ValueError('Invalid turn')
            for o,w,r in zip(self.members,turns,pivots):o.frame_spin(w,r)
        else:
            for o in self.members:
                if o._spinning:o.frame_spin()
        for o in self.members:o._basis=None
        if submit is None:rc=self._dll.fit_team_step(self._team,j.ctypes.data,n)
        else:
            errors=[]
            @_Publish
            def callback(_,i):
                try:submit(i)
                except BaseException as exc:
                    errors.append(exc);return 1
                return 0
            self._busy=True
            dispatch=self._dll.fit_team_ready if unordered else self._dll.fit_team_stream
            try:rc=dispatch(self._team,j.ctypes.data,n,ids.ctypes.data,len(ids),callback,None)
            finally:self._busy=False
            if errors:
                for o in self._actors:o.ticks+=1
                raise errors[0]
        if rc:raise RuntimeError(f'Batch failed ({rc}). Reset the team before retrying.')
        for o in self._actors:o.ticks+=1
    def close(self):
        if getattr(self,'_busy',False):raise RuntimeError('Busy team')
        if self._team:
            self._dll.fit_team_close(self._team)
            self._team=None
    def __enter__(self):return self
    def __exit__(self,*_):self.close()
    def __del__(self):self.close()
