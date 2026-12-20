"""Independent minimum separation from the *round* fit capsules.
The display mannequin is inscribed. Testing only that tessellation could miss
a cloth edge traversing a cap or a triangle wholly inside a limb.
"""
import numpy as np
from pathlib import Path
import sys

def dot(x,y):
    return np.sum(x*y,axis=-1)
def div(a,b):
    return np.divide(a,b,out=np.zeros_like(a),where=b!=0)

def seg_faces(p,q,t):
    """Squared distances between capsules' axes and each triangle, double precision.
    Candidates are endpoints over a face, a segment through a face, and closest
    points on edge pairs (including all edge endpoints)."""
    u=q-p
    e=t[:,1]-t[:,0];f=t[:,2]-t[:,0]
    normal=np.cross(e,f);z=dot(normal,normal)
    a=p-t[:,0];b=q-t[:,0]
    height=dot(normal,a);dh=dot(normal,u)
    crossing=-div(height,dh)
    best=np.full(len(t),np.inf)
    for r,x2 in [(a,div(height**2,z)),(b,div(dot(normal,b)**2,z)),
                 (a+crossing[:,None]*u,np.where((dh!=0)&(crossing>=0)&(crossing<=1),0.,np.inf))]:
        s=dot(np.cross(r,f),normal);w=dot(np.cross(e,r),normal)
        inside=(z>0)&(s>=0)&(w>=0)&(s+w<=z)
        best=np.minimum(best,np.where(inside,x2,np.inf))
    g=t;v=np.roll(t,-1,axis=1)-t;r=p[:,None,:]-g
    u=u[:,None,:];m=dot(u,u);n=dot(v,v);uv=dot(u,v);ur=dot(u,r);vr=dot(v,r)
    det=m*n-uv*uv
    left=div(uv*vr-n*ur,det)
    right=div(m*vr-uv*ur,det)
    h=r+left[:,:,None]*u-right[:,:,None]*v
    interior=(det>0)&(left>=0)&(left<=1)&(right>=0)&(right<=1)
    dist=np.where(interior,dot(h,h),np.inf)
    for h in [r,np.add(r,u)]:
        x=h-v*np.clip(div(dot(h,v),n),0,1)[:,:,None]
        dist=np.minimum(dist,dot(x,x))
    # All three vertices of a triangle are starts of its oriented edges.
    x=r+u*np.clip(-div(ur,m),0,1)[:,:,None]
    dist=np.minimum(dist,dot(x,x))
    return np.minimum(best,dist.min(axis=1))

def measure(x,f,cap,span=.012):
    """Minimum signed separation, clamped above at span, one per frame/capsule."""
    answer=np.full((len(x),cap.shape[1]),span)
    for i,c in enumerate(cap.transpose(1,0,2)):
        r=c[:,3,None];p=c[:,0:3];q=c[:,4:7]
        if not np.array_equal(c[:,3],c[:,7]):raise ValueError('Equal-radius segments only')
        for j in range(0,len(x),24):
            h=slice(j,j+24);t=x[h][:,f].astype('d')
            bound=r[h]+span
            mn=np.minimum(p[h],q[h])-bound;mx=np.maximum(p[h],q[h])+bound
            k,u=np.nonzero(((t.max(axis=2)>=mn[:,None])&(t.min(axis=2)<=mx[:,None])).all(axis=2))
            if len(k)==0:continue
            kk=k+j
            # Batch all surviving pairs, with a different axis per triangle.
            d=np.sqrt(seg_faces(p[kk],q[kk],t[k,u]))-r[kk,0]
            np.minimum.at(answer[:,i],kk,d)
    return answer

def audit(directory,stage=2):
    d=Path(directory)
    with np.load(d/'motion.npz')as a:
        c=a['caps'].astype('d')
        if len(c)!=len(a['x0']) or not np.isfinite(c).all() or not (c[:,:,3]>0).all():
            raise ValueError('Invalid analytic capsule sequence')
        for i in (1,2,3):
            if not np.isfinite(a['x'+str(i)]).all():raise ValueError('Non-finite mesh')
        result=np.stack([measure(a['x'+str(i)][:,stage],a['f'+str(i)],c)
                         for i in (1,2,3)],axis=1)
    lo=result.min(axis=0)
    count=(result<-.000001).any(axis=2).sum(axis=0)
    print('Minimum round-body gap, mm (clipped at +12), frame count below -1 um per garment')
    print(np.round(lo*1000,4));print(count)
    np.savetxt(d/('round'+str(stage)+'.csv'),result.reshape(len(c),-1),fmt='%.9g',delimiter=',',
        header=','.join('cloth%d.cap%d_m'%(i+1,j)for i in range(3)for j in range(c.shape[1])),comments='')
    return result

def test():
    tri=np.array([[[0.,0.,0.],[2.,0.,0.],[0.,2.,0.]]]*6)
    p=np.array([[.25,.25,-.2],[.25,.25,.2],[1.,-1.,.1],[3.,0.,0.],[1.,1.,.6],[.4,.4,.3]])
    q=np.array([[.25,.25,.4],[.25,.25,.5],[1.,1.,.1],[4.,0.,0.],[2.,2.,.6],[.4,.4,.3]])
    expected=np.square([0.,.2,.1,1.,.6,.3])
    for a,b in [(p,q),(q,p)]:
        for t in [tri,tri[:,::-1]]:np.testing.assert_allclose(seg_faces(a,b,t),expected,atol=1.e-14)
    # Two long edges pass closest in their interiors, away from all vertices.
    p=np.array([[-1.,1.,-.1]]);q=np.array([[1.,1.,-.1]])
    np.testing.assert_allclose(seg_faces(p,q,tri[:1]),[.01],atol=1.e-14)
    c=np.c_[p,[.102],q,[.102]][:,None,:]
    np.testing.assert_allclose(measure(tri[:1],np.array([[0,1,2]]),c),[[-.002]],atol=1.e-14)

if __name__=='__main__':
    test()
    x=audit(sys.argv[1])
    if '--inspect'not in sys.argv:
        assert np.isfinite(x).all()and x.min()>=-.000001
        print('PASS analytic round form')
