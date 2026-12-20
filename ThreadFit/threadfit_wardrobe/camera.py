"""Perspective view scheduling for Z-up worlds, positive forward. No solver LOD.
Bounds must include the whole motion envelope and wind-driven hems. Pass an
infinite radius when the caller cannot certify an envelope. Draw results of a
skipped actor must not be read until its next visible update.
"""
import numpy as np
class View:
    def __init__(self,eye,forward,up=(0,0,1),height=1080,aspect=16/9,fov_y=48,near=.05,far=100):
        def unit(a):
            v=np.asarray(a,dtype=float)
            if v.shape!=(3,) or not np.isfinite(v).all() or np.linalg.norm(v)<1e-8:raise ValueError('Bad view axis')
            return v/np.linalg.norm(v)
        self.eye=np.asarray(eye,dtype=float)
        if self.eye.shape!=(3,) or not np.isfinite(self.eye).all():raise ValueError('Bad eye position')
        if not(0<near<far and height>0 and aspect>0 and 0<fov_y<179 and np.isfinite([near,far,height,aspect]).all()):
            raise ValueError('Bad frustum')
        d=unit(forward);r=unit(np.cross(d,unit(up)));u=np.cross(r,d)
        self.axes=np.array([r,u,d])
        self.near,self.far=near,far
        self.sy=np.tan(np.deg2rad(.5*fov_y));self.sx=self.sy*aspect
        self.focal=height/(2*self.sy)
        v=np.eye(4);v[:3,:3]=self.axes;v[:3,3]=-self.axes@self.eye
        self.clip=np.array([[1/self.sx,0,0,0],[0,1/self.sy,0,0],[0,0,(far+near)/(far-near),-2*far*near/(far-near)],[0,0,1,0]])@v
    def classify(self,centres,radii,heights):
        p=np.asarray(centres,float)
        if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all():raise ValueError('Expected N x 3 centres')
        r=np.broadcast_to(np.asarray(radii,float),(len(p),))
        h=np.broadcast_to(np.asarray(heights,float),(len(p),))
        if not np.all(r>=0) or not np.all((h>0)&np.isfinite(h)):raise ValueError('Bad bounds')
        x,y,z=((p-self.eye)@self.axes.T).T
        # Expand rather than reject objects touching the clip plane.
        guard=r+1.e-4*(1+np.abs(x)+np.abs(y)+np.abs(z))
        visible=(z+guard>=self.near)&(z-guard<=self.far)&(np.abs(x)<=z*self.sx+guard*np.hypot(1,self.sx))&(np.abs(y)<=z*self.sy+guard*np.hypot(1,self.sy))
        size=self.focal*h/np.maximum(self.near,z)
        return visible,size,z

class CameraQueue:
    """Near/mid/far = 0/1/2. Hysteresis changes submission order only.
    Coverage is in viewport pixels, not fixed world metres. Extra shadow,
    mirror or split-screen passes must contribute to the union via force.
    """
    def __init__(self,n,near_px=340,mid_px=140,hysteresis=.08):
        if not (n>0 and near_px>mid_px>0 and 0<=hysteresis<.5):raise ValueError('Bad thresholds')
        self.band=np.full(n,-1,int);self.thresholds=(near_px,mid_px);self.hys=hysteresis
    def plan(self,view,centres,radii,heights,force=False,priority=False):
        vis,size,z=view.classify(centres,radii,heights)
        if len(vis)!=len(self.band):raise ValueError('Wrong actor count')
        vis|=np.asarray(force,bool)
        new=np.zeros_like(self.band)
        for k,limit in enumerate(self.thresholds):
            threshold=limit*np.where(self.band<0,1.,np.where(self.band<=k,1-self.hys,1+self.hys))
            new+=size<threshold
        new[np.broadcast_to(priority,vis.shape)]=0
        self.band=new
        ix=np.flatnonzero(vis)
        self.order=ix[np.lexsort((z[ix],new[ix]))]
        self.visible=vis;self.pixels=size;self.depth=z
        return vis
    def advance(self,team,view,centres,radii,heights,*,force=False,priority=False,**step_inputs):
        """Advance everyone. Submit camera-visible objects in self.order."""
        if len(team.members)!=len(self.band):raise ValueError('Wrong team size')
        mask=self.plan(view,centres,radii,heights,force,priority)
        team.step(draw=mask,order=self.order if step_inputs.get('submit') is not None else None,**step_inputs)
        return self.order
